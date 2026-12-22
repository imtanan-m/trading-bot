"""24/7 recorder for the Polymarket crypto Up/Down markets (BTC 5m/15m, ETH 5m/15m) (Polymarket public data) + paper results.

PAPER ONLY: this file only READS public data (no keys, no order endpoints) and writes JSON files to git.

Data:   branch `pred-data`  -> rounds[_<market>]/YYYY-MM-DD/<start>.json.gz  (raw, one file per round, kept forever)
Output: branch `pred-live`  -> live[_<market>].json + results[_<market>].json (btc5 has no suffix); replaced on every
        update (single commit, no history), read by docs/predictions.html.
"""
import gzip, json, os, random, subprocess, sys, threading, time, traceback
from datetime import datetime, timezone

import requests
import websocket

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pred import sim  # noqa: E402
from pred.strategies import STRATEGIES  # noqa: E402

GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"
PRICE = "https://polymarket.com/api/crypto/crypto-price"
BIN_WS = "wss://data-stream.binance.vision/stream?streams="
BIN_REST = "https://data-api.binance.vision/api/v3/ticker/bookTicker"
PDATA = os.environ.get("PRED_DATA_DIR", "pdata")
RUN_MIN = float(os.environ.get("RUN_MINUTES", "345"))
HANDOVER_MIN = float(os.environ.get("HANDOVER_MINUTES", "320"))
REPO = os.environ.get("GITHUB_REPOSITORY", "")
TOKEN = os.environ.get("GH_TOKEN", "")
RUN_ID = int(os.environ.get("GITHUB_RUN_ID", "0") or 0)
SETTINGS = json.load(open(os.path.join(os.path.dirname(__file__), "config.json")))
ISO = "%Y-%m-%dT%H:%M:%SZ"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def git(*args, cwd=".", check=True, inp=None):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, input=inp)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()[:400]}")
    return r.stdout.strip()


# ---------------------------------------------------------------- markets
# key: how the dashboard / files name it. btc5 keeps the original file names (rounds/, results.json, live.json).
MARKETS = {
    "btc5":  {"coin": "BTC", "tf": "5m",  "sec": 300, "bn": "btcusdt", "cb": "BTC-USD", "fee_rate": 0.05},
    "btc15": {"coin": "BTC", "tf": "15m", "sec": 900, "bn": "btcusdt", "cb": "BTC-USD", "fee_rate": 0.05},
    "eth5":  {"coin": "ETH", "tf": "5m",  "sec": 300, "bn": "ethusdt", "cb": "ETH-USD", "fee_rate": 0.01},
    "eth15": {"coin": "ETH", "tf": "15m", "sec": 900, "bn": "ethusdt", "cb": "ETH-USD", "fee_rate": 0.01},
}


def suffix(key):
    return "" if key == "btc5" else "_" + key


def settings_for(key):
    return dict(SETTINGS, poly_fee_rate=MARKETS[key]["fee_rate"])


# ---------------------------------------------------------------- price feeds
class Binance:
    """Latest best bid/ask per symbol from the Binance public websocket (REST fallback)."""

    def __init__(self, syms):
        self.syms = sorted(set(syms))
        self.q = {s: (None, None, 0.0) for s in self.syms}
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        url = BIN_WS + "/".join(f"{s}@bookTicker" for s in self.syms)
        while True:
            try:
                websocket.WebSocketApp(url, on_message=self._msg).run_forever(ping_interval=20, ping_timeout=10)
            except Exception as e:
                log("binance ws error", e)
            time.sleep(2)

    def _msg(self, _ws, m):
        d = json.loads(m).get("data") or {}
        if d.get("s"):
            self.q[d["s"].lower()] = (float(d["b"]), float(d["a"]), time.time())

    def mid(self, sym):
        b, a, ts = self.q.get(sym, (None, None, 0))
        if time.time() - ts > 3:
            try:
                d = requests.get(BIN_REST, params={"symbol": sym.upper()}, timeout=0.8).json()
                b, a = float(d["bidPrice"]), float(d["askPrice"])
                self.q[sym] = (b, a, time.time())
            except Exception:
                return None
        return round((b + a) / 2, 4) if b else None


class Coinbase:
    """Latest USD price per product (closer to the Chainlink USD reference than Binance's USDT price)."""
    URL = "wss://ws-feed.exchange.coinbase.com"

    def __init__(self, products):
        self.products = sorted(set(products))
        self.px = {}
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            try:
                ws = websocket.WebSocketApp(self.URL, on_message=self._msg, on_open=lambda w: w.send(json.dumps(
                    {"type": "subscribe", "product_ids": self.products, "channels": ["ticker"]})))
                ws.run_forever(ping_interval=20, ping_timeout=10)
            except Exception as e:
                log("coinbase ws error", e)
            time.sleep(2)

    def _msg(self, _ws, m):
        d = json.loads(m)
        if d.get("type") == "ticker" and d.get("best_bid") and d.get("best_ask"):
            self.px[d["product_id"]] = (round((float(d["best_bid"]) + float(d["best_ask"])) / 2, 4), time.time())

    def price(self, product):
        p, ts = self.px.get(product, (None, 0))
        return p if time.time() - ts < 5 else None


def slug_of(key, start):
    m = MARKETS[key]
    return f"{m['coin'].lower()}-updown-{m['tf']}-{start}"


def get_market(key, start, closed=False):
    params = {"slug": slug_of(key, start)}
    if closed:
        params["closed"] = "true"
    r = requests.get(f"{GAMMA}/markets", params=params, timeout=10)
    r.raise_for_status()
    js = r.json()
    return js[0] if js else None


def event_prices(key, start):
    """Official price to beat / final price from the event metadata (what Polymarket shows)."""
    r = requests.get(f"{GAMMA}/events", params={"slug": slug_of(key, start)}, timeout=10)
    r.raise_for_status()
    js = r.json()
    return (js[0].get("eventMetadata") or {}) if js else {}


def crypto_price(key, start):
    m = MARKETS[key]
    r = requests.get(PRICE, params={"symbol": m["coin"], "variant": "fiveminute" if m["sec"] == 300 else "fifteenminute",
                                    "eventStartTime": time.strftime(ISO, time.gmtime(start)),
                                    "endDate": time.strftime(ISO, time.gmtime(start + m["sec"]))}, timeout=10)
    r.raise_for_status()
    return r.json()


DATA = "https://data-api.polymarket.com/v2"


def fetch_trades(cid, start, end, max_pages=20):
    """All public trades of a round: [[ts, outcome_index, +1 buy/-1 sell (taker side), price, size], ...]."""
    rows, cur = [], None
    for _ in range(max_pages):
        params = {"condition": cid, "limit": 1000}
        if cur:
            params["cursor"] = cur
        r = requests.get(f"{DATA}/trades", params=params, timeout=15)
        r.raise_for_status()
        js = r.json()
        rows += js.get("data") or []
        pg = js.get("pagination") or {}
        cur = pg.get("next_cursor")
        if not pg.get("has_more") or not cur:
            break
    out = [[int(x["timestamp"]), int(x["outcome_index"]), 1 if x["side"] == "BUY" else -1, float(x["price"]),
            round(float(x["size"]), 2)] for x in rows if start - 600 <= int(x["timestamp"]) <= end + 5]
    return sorted(out)


def parse_book(b):
    asks = sorted(((float(x["price"]), float(x["size"])) for x in b.get("asks") or []), key=lambda x: x[0])
    bids = sorted(((float(x["price"]), float(x["size"])) for x in b.get("bids") or []), key=lambda x: -x[0])
    return (bids[0][0] if bids else None, asks[0][0] if asks else None,
            [[p, round(s, 2)] for p, s in asks[:5]], int(b.get("timestamp") or 0) / 1000)


# ---------------------------------------------------------------- recorder
class Recorder:
    def __init__(self):
        self.bn = Binance(m["bn"] for m in MARKETS.values())
        self.cb = Coinbase(m["cb"] for m in MARKETS.values())
        self.sess = requests.Session()
        self.markets = {}      # (key, start) -> market info
        self.rounds = {}       # (key, start) -> round dict being recorded / waiting for resolution
        self.unpushed = {}     # (key, start) -> finished round not yet in git
        self.summaries = {k: {} for k in MARKETS}   # key -> round id -> sim summary (no raw data)
        self.lock = threading.Lock()
        self.t0 = time.time()
        self.handed_over = False
        self.last_err = ""
        self.recorded = {k: 0 for k in MARKETS}
        self.live = {}
        self.next_try = {}
        self.dirty_keys = set()
        self._res = {}

    # ---- market discovery
    def market(self, key, start):
        if (key, start) not in self.markets:
            m = get_market(key, start)
            if not m:
                return None
            outs = json.loads(m["outcomes"])
            toks = json.loads(m["clobTokenIds"])
            up = outs.index("Up") if "Up" in outs else 0
            self.markets[(key, start)] = {"id": m["slug"], "market_id": m.get("id"), "tokens": [toks[up], toks[1 - up]],
                                          "question": m.get("question"), "end_date": m.get("endDate"),
                                          "fee_schedule": m.get("feeSchedule"), "resolution": m.get("resolutionSource"),
                                          "min_size": m.get("orderMinSize"), "tick": m.get("orderPriceMinTickSize"),
                                          "condition_id": m.get("conditionId")}
        return self.markets[(key, start)]

    def new_round(self, key, start, mk):
        M = MARKETS[key]
        return {"id": mk["id"], "market": key, "coin": M["coin"], "start": start, "end": start + M["sec"],
                "market_id": mk["market_id"], "condition_id": mk.get("condition_id"), "tokens": mk["tokens"],
                "question": mk["question"], "fee_schedule": mk["fee_schedule"], "resolution_source": mk["resolution"],
                "order_min_size": mk["min_size"], "tick": mk["tick"],
                "ptb": None, "ptb_source": "gamma event priceToBeat (Chainlink 60s TWAP)",
                "close_ref": None, "result": None, "result_source": None, "resolved_at": None,
                "cols": sim.COLS, "snaps": [], "recorded_by": RUN_ID,
                "notes": f"chainlink live per-second is not public -> cl=null; spot = Binance {M['bn'].upper()} mid; "
                         f"usd = Coinbase {M['cb']} mid"}

    # ---- 1-second snapshots (one request for every market's order books)
    def snap_loop(self):
        while True:
            now = time.time()
            time.sleep(1 - (now % 1) + 0.02)
            try:
                self.snap_once()
            except Exception as e:
                self.last_err = f"{time.strftime('%H:%M')} snap: {e}"
                log("snap error", e)

    def snap_once(self):
        t_send = time.time()
        cur = {}
        for key, M in MARKETS.items():
            start = int(t_send // M["sec"] * M["sec"])
            mk = self.markets.get((key, start))
            if mk is None:
                try:
                    mk = self.market(key, start)      # normally pre-fetched by the slow loop
                except Exception:
                    mk = None
            if mk is not None:
                cur[key] = (start, mk)
        if not cur:
            return
        toks = [t for _s, mk in cur.values() for t in mk["tokens"]]
        r = self.sess.post(f"{CLOB}/books", json=[{"token_id": t} for t in toks], timeout=0.9)
        r.raise_for_status()
        t_recv = time.time()
        books = {b["asset_id"]: b for b in r.json()}
        t = round((t_send + t_recv) / 2, 3)
        for key, (start, mk) in cur.items():
            if not all(x in books for x in mk["tokens"]):
                continue
            M = MARKETS[key]
            ub, ua, uasks, bts1 = parse_book(books[mk["tokens"][0]])
            db, da, dasks, bts2 = parse_book(books[mk["tokens"][1]])
            tr = round(start + M["sec"] - t, 2)
            row = [t, tr, self.bn.mid(M["bn"]), None, ub, ua, uasks, db, da, dasks, round(max(bts1, bts2), 3),
                   self.cb.price(M["cb"])]
            with self.lock:
                rnd = self.rounds.get((key, start))
                if rnd is None:
                    rnd = self.rounds[(key, start)] = self.new_round(key, start, mk)
                rnd["snaps"].append(row)
                self.live[key] = {"id": mk["id"], "start": start, "end": start + M["sec"], "ptb": rnd["ptb"], "tr": tr,
                                  "t": t, "spot": row[2], "usd": row[11], "ub": ub, "ua": ua, "db": db, "da": da,
                                  "tokens": mk["tokens"]}

    # ---- slow jobs: discovery, price to beat, resolution, saving, publishing
    def slow_loop(self):
        last_pub = last_push = 0
        while True:
            time.sleep(2)
            now = time.time()
            for key, M in MARKETS.items():
                cur = int(now // M["sec"] * M["sec"])
                try:
                    for s in (cur, cur + M["sec"]):
                        if (key, s) not in self.markets:
                            self.market(key, s)
                except Exception as e:
                    self.last_err = f"{time.strftime('%H:%M')} gamma {key}: {e}"
            with self.lock:
                todo = list(self.rounds.values())
            for rnd in todo:
                try:
                    if self.progress(rnd, now):
                        self.dirty_keys.add(rnd["market"])
                except Exception as e:
                    self.last_err = f"{time.strftime('%H:%M')} round {rnd['id']}: {e}"
                    log("progress error", rnd["id"], e)
            if self.unpushed and (now - last_push > 300 or len(self.unpushed) >= 8):
                try:
                    self.push_data()
                    last_push = now
                except Exception as e:
                    self.last_err = f"{time.strftime('%H:%M')} push data: {e}"
                    log("push data failed", e)
            if not self.handed_over and (now - last_pub > 30 or self.dirty_keys):
                try:
                    keys, self.dirty_keys = self.dirty_keys, set()
                    self.publish(keys)
                    last_pub = now
                except Exception as e:
                    self.last_err = f"{time.strftime('%H:%M')} publish: {e}"
                    log("publish failed", e)
            for k in [k for k in self.markets if k[1] < now - 7200]:
                self.markets.pop(k, None)

    def progress(self, rnd, now):
        """Fill price-to-beat / close / official result. Returns True when the round got finished."""
        key, st = rnd["market"], rnd["start"]
        nt = self.next_try.setdefault((key, st), {})
        due = lambda k, every: now >= nt.get(k, 0) and not nt.__setitem__(k, now + every)  # noqa: E731
        if rnd["ptb"] is None and now > st + 3 and due("ptb", 12):
            meta = event_prices(key, st)
            if meta.get("priceToBeat") is not None:
                rnd["ptb"] = round(float(meta["priceToBeat"]), 4)
            elif now > st + 40:
                d = crypto_price(key, st)
                if d.get("openPrice") is not None:
                    rnd["ptb"] = round(float(d["openPrice"]), 4)
                    rnd["ptb_source"] = "polymarket crypto-price openPrice (fallback)"
        if now < rnd["end"] + 20:
            return False
        if rnd["close_ref"] is None and due("close", 30):
            meta = event_prices(key, st)
            if meta.get("finalPrice") is not None:
                rnd["close_ref"] = round(float(meta["finalPrice"]), 4)
            if rnd["ptb"] is None and meta.get("priceToBeat") is not None:
                rnd["ptb"] = round(float(meta["priceToBeat"]), 4)
        if rnd["result"] is None and due("res", 15):
            m = get_market(key, st, closed=True)
            if m and m.get("closed"):
                outs = json.loads(m["outcomes"])
                px = [float(x) for x in json.loads(m["outcomePrices"])]
                if sorted(px) == [0.0, 1.0]:
                    rnd["result"] = outs[px.index(1.0)].upper()
                    rnd["result_source"] = "gamma-api market outcomePrices (official settlement)"
                    rnd["resolved_at"] = m.get("closedTime")
        if rnd["result"] is not None and "trades" not in rnd and rnd.get("condition_id") and due("trades", 60):
            rnd["trades"] = fetch_trades(rnd["condition_id"], st, rnd["end"])
            rnd["trades_source"] = "data-api.polymarket.com/v2/trades (public)"
        live_tail = [r for r in rnd["snaps"] if r[5] is not None or r[8] is not None]
        rnd["trading_cutoff"] = {"rule": "no early cutoff in market rules; trading until end time",
                                 "last_book_tr": live_tail[-1][1] if live_tail else None}
        if rnd["result"] is not None and ((rnd["close_ref"] is not None and "trades" in rnd) or now > rnd["end"] + 900):
            self.finish(rnd)
            return True
        if now > rnd["end"] + 3600:   # never resolved: keep the raw data, flagged
            self.finish(rnd)
            return True
        return False

    def finish(self, rnd):
        key = rnd["market"]
        with self.lock:
            self.rounds.pop((key, rnd["start"]), None)
        self.next_try.pop((key, rnd["start"]), None)
        self.unpushed[(key, rnd["start"])] = rnd
        self.summaries[key][rnd["id"]] = sim.summarize_round(rnd, STRATEGIES, settings_for(key))
        self.recorded[key] += 1
        ok, why = sim.check_round(rnd)
        log(f"round {rnd['id']} done: {rnd['result']} ptb={rnd['ptb']} snaps={len(rnd['snaps'])} ok={ok} {why}")

    # ---- git: raw data branch
    def push_data(self):
        for attempt in range(4):
            before = git("rev-parse", "HEAD", cwd=PDATA)
            git("fetch", "-q", "--depth=1", "origin", "+pred-data:refs/remotes/origin/pred-data", cwd=PDATA, check=False)
            if git("rev-parse", "--verify", "-q", "origin/pred-data", cwd=PDATA, check=False):
                git("reset", "-q", "--hard", "origin/pred-data", cwd=PDATA)
                self.absorb(git("diff", "--name-only", before, "HEAD", cwd=PDATA, check=False).split())
            wrote = 0
            for (key, st), rnd in sorted(self.unpushed.items()):
                path = round_path(key, st)
                if os.path.exists(path):
                    try:
                        old = json.load(gzip.open(path))
                        if len(old.get("snaps") or []) >= len(rnd["snaps"]) and old.get("result"):
                            continue   # the other recorder run kept a better copy
                    except Exception:
                        pass
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with gzip.open(path, "wt") as f:
                    json.dump(rnd, f, separators=(",", ":"))
                wrote += 1
            if wrote:
                git("add", "-A", ".", cwd=PDATA)
                git("commit", "-qm", f"rounds {time.strftime('%Y-%m-%d %H:%M', time.gmtime())} ({wrote})", cwd=PDATA)
                r = subprocess.run(["git", "push", "-q", "origin", "HEAD:pred-data"], cwd=PDATA, capture_output=True, text=True)
                if r.returncode:
                    log("push race, retrying", r.stderr.strip()[:200])
                    time.sleep(3 + random.random() * 5)
                    continue
            self.unpushed.clear()
            log(f"pushed {wrote} rounds")
            return
        raise RuntimeError("could not push rounds after 4 tries")

    # ---- git: dashboard branch (single commit, force-pushed)
    def publish(self, keys=()):
        files = {}
        with self.lock:
            live = {k: dict(v) for k, v in self.live.items()}
            pending = {}
            for (k, _s) in self.rounds:
                pending[k] = pending.get(k, 0) + 1
        for key, M in MARKETS.items():
            files[f"live{suffix(key)}.json"] = {
                "updated": time.time(), "market": key, "sec": M["sec"], "coin": M["coin"], "round": live.get(key, {}),
                "run_id": RUN_ID, "run_started": self.t0, "rounds_this_run": self.recorded[key],
                "waiting_result": pending.get(key, 0), "last_error": self.last_err, "next": self.next_markets(key)}
            if key in keys or key not in self._res:
                self._res[key] = sim.build_results(list(self.summaries[key].values()), STRATEGIES, settings_for(key),
                                                   extra={"updated": time.time(), "market": key, "sec": M["sec"],
                                                          "coin": M["coin"], "source": source_info(key)})
            files[f"results{suffix(key)}.json"] = self._res[key]
        tree = []
        for name, obj in sorted(files.items()):
            sha = git("hash-object", "-w", "--stdin", inp=json.dumps(obj, separators=(",", ":"), default=float))
            tree.append(f"100644 blob {sha}\t{name}")
        tsha = git("mktree", inp="\n".join(tree) + "\n")
        csha = git("commit-tree", tsha, "-m", "live", inp="")
        git("push", "-q", "-f", "origin", f"{csha}:refs/heads/pred-live")

    def absorb(self, paths):
        """Round files another recorder run pushed: take them into the results if they are better."""
        for p in paths:
            if not p.endswith(".json.gz"):
                continue
            try:
                rnd = json.load(gzip.open(os.path.join(PDATA, p)))
                key = rnd.get("market", "btc5")
                old = self.summaries[key].get(rnd["id"])
                if old is None or (not old["ok"] and len(rnd.get("snaps") or []) >= old["n"]) or \
                        ("trades" in rnd and not old.get("has_trades")):
                    self.summaries[key][rnd["id"]] = sim.summarize_round(rnd, STRATEGIES, settings_for(key))
                    self.dirty_keys.add(key)
            except Exception as e:
                log("absorb failed", p, e)

    def next_markets(self, key):
        sec = MARKETS[key]["sec"]
        return [{"start": s, "id": m["id"], "tokens": m["tokens"]} for (k, s), m in sorted(self.markets.items())
                if k == key and s >= time.time() // sec * sec][:3]

    # ---- startup: load summaries of everything already recorded
    def load_history(self):
        for key in MARKETS:
            n = 0
            for root, _d, files in os.walk(os.path.join(PDATA, "rounds" + suffix(key))):
                for fn in files:
                    if not fn.endswith(".json.gz"):
                        continue
                    try:
                        rnd = json.load(gzip.open(os.path.join(root, fn)))
                        self.summaries[key][rnd["id"]] = sim.summarize_round(rnd, STRATEGIES, settings_for(key))
                        n += 1
                    except Exception as e:
                        log("bad file", fn, e)
            log(f"{key}: loaded {n} recorded rounds")

    def run(self):
        threading.Thread(target=self.snap_loop, daemon=True).start()
        self.meme = None
        if os.environ.get("MEME", "1") == "1":
            from pred.meme import MemeCollector
            self.meme = MemeCollector(RUN_ID, lambda: self.handed_over)
            threading.Thread(target=self.meme.loop, daemon=True).start()
        self.load_history()
        threading.Thread(target=self.slow_loop, daemon=True).start()
        while True:
            time.sleep(10)
            el = (time.time() - self.t0) / 60
            if not self.handed_over and el > HANDOVER_MIN:
                start_next_run()
                self.handed_over = True   # the next run publishes the dashboard from now on
            if el > RUN_MIN:
                break
        try:
            self.push_data()
        except Exception as e:
            log("final push failed", e)
        if self.meme:
            self.meme.final_save()
        log("recorder finished")


def round_path(key, start):
    return os.path.join(PDATA, "rounds" + suffix(key), time.strftime("%Y-%m-%d", time.gmtime(start)), f"{start}.json.gz")


def source_info(key):
    M = MARKETS[key]
    return {"market": f"Polymarket '{M['coin']} Up or Down' {M['tf']} ({slug_of(key, 0)[:-1]}<start>)",
            "book": "clob.polymarket.com /books (public, every 1 s)", "result": "gamma-api official outcomePrices",
            "ptb": f"Chainlink {M['coin']}/USD 60s TWAP (gamma event priceToBeat)",
            "spot": f"Binance {M['bn'].upper()} best bid/ask mid", "usd": f"Coinbase {M['cb']} mid (used for gap filters)",
            "fee_rate": M["fee_rate"], "chainlink_live": "not public (needs login), not recorded"}


# ---------------------------------------------------------------- run chaining
def gh_api(method, path, **kw):
    r = requests.request(method, f"https://api.github.com/repos/{REPO}/{path}", timeout=20,
                         headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"}, **kw)
    r.raise_for_status()
    return r.json() if r.text else {}


def start_next_run():
    try:
        gh_api("POST", "actions/workflows/predictions.yml/dispatches", json={"ref": "main"})
        log("next recorder run requested")
    except Exception as e:
        log("could not start next run", e)


def duplicate_running():
    """True if another healthy recorder run is already going (then this one exits)."""
    try:
        runs = gh_api("GET", "actions/workflows/predictions.yml/runs", params={"status": "in_progress", "per_page": 20})
    except Exception as e:
        log("run check failed", e)
        return False
    now = datetime.now(timezone.utc)
    for r in runs.get("workflow_runs", []):
        if r["id"] == RUN_ID:
            continue
        started = datetime.strptime(r["run_started_at"], ISO).replace(tzinfo=timezone.utc)
        age = (now - started).total_seconds() / 60
        if age < HANDOVER_MIN - 10 and r["id"] < RUN_ID:
            log(f"run {r['id']} already recording ({age:.0f} min old) -> exiting")
            return True
    return False


def setup_data_branch():
    if os.path.isdir(os.path.join(PDATA, ".git")) or os.path.isfile(os.path.join(PDATA, ".git")):
        return
    has = subprocess.run(["git", "fetch", "-q", "--depth=1", "origin", "pred-data:refs/remotes/origin/pred-data"],
                         capture_output=True).returncode == 0
    if has:
        git("worktree", "add", "-q", "--detach", PDATA, "origin/pred-data")
    else:
        git("worktree", "add", "-q", "--detach", PDATA, "HEAD")
        git("checkout", "-q", "--orphan", "pred-data", cwd=PDATA)
        git("rm", "-rq", "--cached", ".", cwd=PDATA)
        for f in os.listdir(PDATA):
            if f != ".git":
                subprocess.run(["rm", "-rf", os.path.join(PDATA, f)])
        open(os.path.join(PDATA, "README.md"), "w").write(
            "Raw recordings of Polymarket BTC Up/Down 5-minute rounds (1 snapshot per second). Paper test data only.\n")
        git("add", "README.md", cwd=PDATA)
        git("commit", "-qm", "start prediction data", cwd=PDATA)
        git("push", "-q", "origin", "HEAD:pred-data", cwd=PDATA)


if __name__ == "__main__":
    if duplicate_running():
        sys.exit(0)
    git("config", "user.name", "prediction-recorder")
    git("config", "user.email", "trading-bot@users.noreply.github.com")
    setup_data_branch()
    try:
        Recorder().run()
    except Exception:
        traceback.print_exc()
        raise
