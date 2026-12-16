"""24/7 recorder for the BTC Up/Down 5-minute prediction market (Polymarket public data) + paper results.

PAPER ONLY: this file only READS public data (no keys, no order endpoints) and writes JSON files to git.

Data:   branch `pred-data`  -> rounds/YYYY-MM-DD/<start>.json.gz  (raw, one file per round, kept forever)
Output: branch `pred-live`  -> live.json (current round) + results.json (strategy results); replaced on every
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
BIN_WS = "wss://data-stream.binance.vision/ws/btcusdt@bookTicker"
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


# ---------------------------------------------------------------- market data
class Binance:
    """Latest BTCUSDT best bid/ask from the Binance public websocket (REST fallback)."""

    def __init__(self):
        self.bid = self.ask = None
        self.ts = 0.0
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            try:
                ws = websocket.WebSocketApp(BIN_WS, on_message=self._msg)
                ws.run_forever(ping_interval=20, ping_timeout=10)
            except Exception as e:
                log("binance ws error", e)
            time.sleep(2)

    def _msg(self, _ws, m):
        d = json.loads(m)
        self.bid, self.ask, self.ts = float(d["b"]), float(d["a"]), time.time()

    def mid(self):
        if time.time() - self.ts > 3:
            try:
                d = requests.get(BIN_REST, params={"symbol": "BTCUSDT"}, timeout=0.8).json()
                self.bid, self.ask, self.ts = float(d["bidPrice"]), float(d["askPrice"]), time.time()
            except Exception:
                return None
        return round((self.bid + self.ask) / 2, 2) if self.bid else None


class Coinbase:
    """Latest BTC-USD price (US dollars, closer to the Chainlink BTC/USD reference than Binance's USDT price)."""
    URL = "wss://ws-feed.exchange.coinbase.com"

    def __init__(self):
        self.px, self.ts = None, 0.0
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            try:
                ws = websocket.WebSocketApp(self.URL, on_message=self._msg, on_open=lambda w: w.send(json.dumps(
                    {"type": "subscribe", "product_ids": ["BTC-USD"], "channels": ["ticker"]})))
                ws.run_forever(ping_interval=20, ping_timeout=10)
            except Exception as e:
                log("coinbase ws error", e)
            time.sleep(2)

    def _msg(self, _ws, m):
        d = json.loads(m)
        if d.get("type") == "ticker" and d.get("best_bid") and d.get("best_ask"):
            self.px, self.ts = round((float(d["best_bid"]) + float(d["best_ask"])) / 2, 2), time.time()

    def price(self):
        return self.px if time.time() - self.ts < 5 else None


def get_market(start, closed=False):
    params = {"slug": f"btc-updown-5m-{start}"}
    if closed:
        params["closed"] = "true"
    r = requests.get(f"{GAMMA}/markets", params=params, timeout=10)
    r.raise_for_status()
    js = r.json()
    return js[0] if js else None


def crypto_price(start):
    r = requests.get(PRICE, params={"symbol": "BTC", "variant": "fiveminute",
                                    "eventStartTime": time.strftime(ISO, time.gmtime(start)),
                                    "endDate": time.strftime(ISO, time.gmtime(start + 300))}, timeout=10)
    r.raise_for_status()
    return r.json()


def parse_book(b):
    asks = sorted(((float(x["price"]), float(x["size"])) for x in b.get("asks") or []), key=lambda x: x[0])
    bids = sorted(((float(x["price"]), float(x["size"])) for x in b.get("bids") or []), key=lambda x: -x[0])
    return (bids[0][0] if bids else None, asks[0][0] if asks else None,
            [[p, round(s, 2)] for p, s in asks[:5]], int(b.get("timestamp") or 0) / 1000)


# ---------------------------------------------------------------- recorder
class Recorder:
    def __init__(self):
        self.bn = Binance()
        self.cb = Coinbase()
        self.sess = requests.Session()
        self.markets = {}      # start -> market info
        self.rounds = {}       # start -> round dict being recorded / waiting for resolution
        self.unpushed = {}     # start -> finished round not yet in git
        self.summaries = {}    # round id -> sim summary (all rounds ever, no raw data)
        self.lock = threading.Lock()
        self.t0 = time.time()
        self.handed_over = False
        self.last_err = ""
        self.recorded = 0
        self.live = {}
        self.next_try = {}

    # ---- market discovery
    def market(self, start):
        if start not in self.markets:
            m = get_market(start)
            if not m:
                return None
            outs = json.loads(m["outcomes"])
            toks = json.loads(m["clobTokenIds"])
            up = outs.index("Up") if "Up" in outs else 0
            self.markets[start] = {"id": m["slug"], "market_id": m.get("id"), "tokens": [toks[up], toks[1 - up]],
                                   "question": m.get("question"), "end_date": m.get("endDate"),
                                   "fee_schedule": m.get("feeSchedule"), "resolution": m.get("resolutionSource"),
                                   "min_size": m.get("orderMinSize"), "tick": m.get("orderPriceMinTickSize")}
        return self.markets[start]

    def new_round(self, start, mk):
        return {"id": mk["id"], "start": start, "end": start + 300, "market_id": mk["market_id"], "tokens": mk["tokens"],
                "question": mk["question"], "fee_schedule": mk["fee_schedule"], "resolution_source": mk["resolution"],
                "order_min_size": mk["min_size"], "tick": mk["tick"],
                "ptb": None, "ptb_source": "polymarket crypto-price openPrice (Chainlink BTC/USD 60s TWAP)",
                "close_ref": None, "result": None, "result_source": None, "resolved_at": None,
                "cols": sim.COLS, "snaps": [], "recorded_by": RUN_ID,
                "notes": "btc_chainlink live per-second is not public (needs Polymarket API login) -> cl=null; spot = Binance BTCUSDT mid; usd = Coinbase BTC-USD mid"}

    # ---- 1-second snapshots
    def snap_loop(self):
        while True:
            now = time.time()
            time.sleep(1 - (now % 1) + 0.02)
            try:
                self.snap_once()
            except Exception as e:
                self.last_err = f"snap: {e}"
                log("snap error", e)

    def snap_once(self):
        t_send = time.time()
        start = int(t_send // 300 * 300)
        mk = self.markets.get(start)
        if mk is None:
            mk = self.market(start)      # normally pre-fetched by the slow loop
            if mk is None:
                return
        r = self.sess.post(f"{CLOB}/books", json=[{"token_id": t} for t in mk["tokens"]], timeout=0.9)
        r.raise_for_status()
        t_recv = time.time()
        books = {b["asset_id"]: b for b in r.json()}
        if not all(t in books for t in mk["tokens"]):
            return
        ub, ua, uasks, bts1 = parse_book(books[mk["tokens"][0]])
        db, da, dasks, bts2 = parse_book(books[mk["tokens"][1]])
        t = round((t_send + t_recv) / 2, 3)
        tr = round(start + 300 - t, 2)
        row = [t, tr, self.bn.mid(), None, ub, ua, uasks, db, da, dasks, round(max(bts1, bts2), 3), self.cb.price()]
        with self.lock:
            rnd = self.rounds.get(start)
            if rnd is None:
                rnd = self.rounds[start] = self.new_round(start, mk)
            rnd["snaps"].append(row)
            self.live = {"id": mk["id"], "start": start, "end": start + 300, "ptb": rnd["ptb"], "tr": tr, "t": t,
                         "spot": row[2], "usd": row[11], "ub": ub, "ua": ua, "db": db, "da": da, "tokens": mk["tokens"]}

    # ---- slow jobs: discovery, price to beat, resolution, saving, publishing
    def slow_loop(self):
        last_pub = last_push = 0
        dirty = False
        while True:
            time.sleep(2)
            now = time.time()
            cur = int(now // 300 * 300)
            try:
                for s in (cur, cur + 300, cur + 600):
                    if s not in self.markets:
                        self.market(s)
            except Exception as e:
                self.last_err = f"gamma: {e}"
            with self.lock:
                todo = list(self.rounds.values())
            for rnd in todo:
                try:
                    dirty |= self.progress(rnd, now)
                except Exception as e:
                    self.last_err = f"round {rnd['id']}: {e}"
                    log("progress error", rnd["id"], e)
            if self.unpushed and (now - last_push > 300 or len(self.unpushed) >= 6):
                try:
                    self.push_data()
                    last_push = now
                except Exception as e:
                    self.last_err = f"push data: {e}"
                    log("push data failed", e)
            dirty |= getattr(self, "dirty", False)
            self.dirty = False
            if not self.handed_over and (now - last_pub > 30 or dirty):
                try:
                    self.publish(results=dirty)
                    last_pub, dirty = now, False
                except Exception as e:
                    self.last_err = f"publish: {e}"
                    log("publish failed", e)
            for s in [k for k in self.markets if k < cur - 7200]:
                self.markets.pop(s, None)

    def progress(self, rnd, now):
        """Fill price-to-beat / close / official result. Returns True when the round got finished."""
        st = rnd["start"]
        nt = self.next_try.setdefault(st, {})
        due = lambda k, every: now >= nt.get(k, 0) and not nt.__setitem__(k, now + every)  # noqa: E731
        if rnd["ptb"] is None and now > st + 3 and due("ptb", 12):
            d = crypto_price(st)
            if d.get("openPrice") is not None:
                rnd["ptb"] = round(float(d["openPrice"]), 4)
        if now < rnd["end"] + 20:
            return False
        if rnd["close_ref"] is None and due("close", 45):
            d = crypto_price(st)
            if d.get("closePrice") is not None:
                rnd["close_ref"] = round(float(d["closePrice"]), 4)
                if rnd["ptb"] is None and d.get("openPrice") is not None:
                    rnd["ptb"] = round(float(d["openPrice"]), 4)
        if rnd["result"] is None and due("res", 15):
            m = get_market(st, closed=True)
            if m and m.get("closed"):
                outs = json.loads(m["outcomes"])
                px = [float(x) for x in json.loads(m["outcomePrices"])]
                if sorted(px) == [0.0, 1.0]:
                    rnd["result"] = outs[px.index(1.0)].upper()
                    rnd["result_source"] = "gamma-api market outcomePrices (official settlement)"
                    rnd["resolved_at"] = m.get("closedTime")
        live_tail = [r for r in rnd["snaps"] if r[5] is not None or r[8] is not None]
        rnd["trading_cutoff"] = {"rule": "no early cutoff in market rules; trading until end time",
                                 "last_book_tr": live_tail[-1][1] if live_tail else None}
        if rnd["result"] is not None and (rnd["close_ref"] is not None or now > rnd["end"] + 900):
            self.finish(rnd)
            return True
        if now > rnd["end"] + 3600:   # never resolved: keep the raw data, flagged
            self.finish(rnd)
            return True
        return False

    def finish(self, rnd):
        with self.lock:
            self.rounds.pop(rnd["start"], None)
        self.next_try.pop(rnd["start"], None)
        self.unpushed[rnd["start"]] = rnd
        self.summaries[rnd["id"]] = sim.summarize_round(rnd, STRATEGIES, SETTINGS)
        self.recorded += 1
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
            for st, rnd in sorted(self.unpushed.items()):
                path = round_path(st)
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
    def publish(self, results=False):
        with self.lock:
            live = dict(self.live)
            pending = len(self.rounds)
        files = {"live.json": {"updated": time.time(), "round": live, "run_id": RUN_ID,
                               "run_started": self.t0, "rounds_this_run": self.recorded, "waiting_result": pending,
                               "last_error": self.last_err, "next": self.next_markets()}}
        if results or not hasattr(self, "_res"):
            self._res = sim.build_results(list(self.summaries.values()), STRATEGIES, SETTINGS,
                                          extra={"updated": time.time(), "source": source_info()})
        files["results.json"] = self._res
        tree = []
        for name, obj in files.items():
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
                old = self.summaries.get(rnd["id"])
                if old is None or (not old["ok"] and len(rnd.get("snaps") or []) >= old["n"]):
                    self.summaries[rnd["id"]] = sim.summarize_round(rnd, STRATEGIES, SETTINGS)
                    self.dirty = True
            except Exception as e:
                log("absorb failed", p, e)

    def next_markets(self):
        return [{"start": s, "id": m["id"], "tokens": m["tokens"]} for s, m in sorted(self.markets.items())
                if s >= time.time() // 300 * 300][:3]

    # ---- startup: load summaries of everything already recorded
    def load_history(self):
        n = 0
        for root, _d, files in os.walk(os.path.join(PDATA, "rounds")):
            for fn in files:
                if not fn.endswith(".json.gz"):
                    continue
                try:
                    rnd = json.load(gzip.open(os.path.join(root, fn)))
                    self.summaries[rnd["id"]] = sim.summarize_round(rnd, STRATEGIES, SETTINGS)
                    n += 1
                except Exception as e:
                    log("bad file", fn, e)
        log(f"loaded {n} recorded rounds")

    def run(self):
        threading.Thread(target=self.snap_loop, daemon=True).start()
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
        log("recorder finished")


def round_path(start):
    return os.path.join(PDATA, "rounds", time.strftime("%Y-%m-%d", time.gmtime(start)), f"{start}.json.gz")


def source_info():
    return {"market": "Polymarket 'Bitcoin Up or Down' 5 minute (btc-updown-5m-<start>)",
            "book": "clob.polymarket.com /books (public, every 1 s)", "result": "gamma-api official outcomePrices",
            "ptb": "Chainlink BTC/USD 60s TWAP open price (as shown by Polymarket)", "spot": "Binance BTCUSDT best bid/ask mid", "usd": "Coinbase BTC-USD mid (used for the gap filter)",
            "chainlink_live": "not public (needs login), not recorded"}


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
