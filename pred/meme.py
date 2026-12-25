"""Memecoin "sniping" paper test (Solana new pools). PAPER ONLY: reads public data, never trades.

What it does, 24/7 (runs as a thread inside the prediction recorder):
  1. every 2 min: take the 20 newest Solana pools from GeckoTerminal (public API) = a random sample of new coins,
     with what is known at that moment (liquidity, buyers/sellers, volume) + token safety info
     (mint/freeze authority, honeypot flag, developer holding, GeckoTerminal score).
  2. 6 hours later: download the coin's 1-minute price candles (the real trades).
  3. simulate simple sniping strategies on it: buy shortly after we SAW the coin (no look-ahead), with fees,
     slippage and price impact, exit at take-profit / stop-loss / 6 h.

Data:    branch `meme-data` -> pools/YYYY-MM-DD/<HHMM>-<run>.jsonl.gz (finished pools), pending/<run>.json
Output:  branch `meme-live` -> meme.json (read by docs/meme.html)
"""
import glob, gzip, json, os, random, subprocess, threading, time

import requests

G = "https://api.geckoterminal.com/api/v2"
H = {"Accept": "application/json;version=20230302"}
MDATA = os.environ.get("MEME_DATA_DIR", "mdata")
HOLD_H = 6
STAKE = 10.0            # USDT per trade (memecoins: tiny size)
COST_SIDE = 0.015       # DEX/launchpad fee ~1% + priority/MEV tip ~0.5%, each way
MAX_IMPACT = 0.25


def log(*a):
    print(time.strftime("%H:%M:%S"), "[meme]", *a, flush=True)


def git(*args, cwd=".", check=True, inp=None):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, input=inp)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()[:300]}")
    return r.stdout.strip()


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- simulation
def impact(reserve):
    """Price impact of a STAKE-sized market order on a constant-product pool (reserve = both sides in USD)."""
    q = (reserve or 0) / 2
    return MAX_IMPACT if q <= 0 else min(MAX_IMPACT, STAKE / (q + STAKE))


def simulate(p, strat):
    """One pool, one strategy -> trade dict or None (filter said no).

    Fixed 23 Dec: only uses candles that had FINISHED when we act (the old version could use a high from before we saw
    the coin), buys at the next available price instead of exactly at the 2x line, never sells better than the target,
    and ignores price spikes nobody could sell into (no real volume, or >100x inside one minute)."""
    c = p.get("candles") or []           # [ts, o, h, l, c, vol] ascending, only minutes with trades
    if not c or not strat["filter"](p):
        return None
    t = p["seen"] + 30                   # we act 30 s after we saw the coin
    done = [k for k in c if k[0] + 60 <= t]
    nxt = next((i for i, k in enumerate(c) if k[0] >= t), len(c))
    if done:
        px = done[-1][4]                 # last traded price at that moment
    elif nxt < len(c) and c[nxt][0] <= t + 300:
        px = c[nxt][1]
    else:
        return {"entered": False}
    if strat.get("momo"):                # wait for a minute that CLOSES at 2x within 30 min, buy after it
        i0 = next((i for i, k in enumerate(c) if k[0] + 60 > t), len(c))
        hit = next((i for i in range(i0, len(c)) if c[i][0] <= t + 1800 and c[i][4] >= px * strat["momo"]), None)
        if hit is None:
            return {"entered": False}
        nxt = hit + 1
        quick = nxt < len(c) and c[nxt][0] <= c[hit][0] + 60
        px = max(c[hit][4], c[nxt][1]) if quick else c[hit][4]
        t = c[hit][0] + 60
    if px <= 0:
        return {"entered": False}
    imp = impact(p.get("reserve"))
    buy_px = px * (1 + COST_SIDE + imp)
    tp, sl = px * strat["tp"], px * strat["sl"]
    exit_px, why, prev, peak = px, "6h", px, px
    for k in c[nxt:]:
        if k[0] > t + HOLD_H * 3600:
            break
        o, h, l, cl, v = k[1:6]
        real = v >= 2 * STAKE and h <= 100 * max(o if o <= 100 * prev else prev, prev)
        if real:
            peak = max(peak, h)
        if l <= sl:                      # stop first if both in one candle (conservative)
            if l < px * 0.2:             # crash / rug inside the candle: assume we got out at the low
                exit_px, why = l, "rug"
            else:
                exit_px, why = min(sl, o), "stop"
            break
        if h >= tp and real:
            exit_px, why = tp, "tp"
            break
        if real or cl < exit_px:
            exit_px = min(cl, tp)
        prev = cl
    ret = exit_px * (1 - COST_SIDE - imp) / buy_px - 1
    return {"entered": True, "ret": ret, "pnl": STAKE * ret, "why": why, "id": p["id"], "name": p.get("name"),
            "seen": p["seen"], "dex": p.get("dex"), "peak": peak / px}


def safe(p):
    i = p.get("info") or {}
    return (i.get("mint_authority") == "no" and i.get("freeze_authority") == "no" and i.get("is_honeypot") != "yes"
            and (fnum(i.get("developer_holding_percentage")) or 0) < 10 and (p.get("reserve") or 0) >= 2000
            and (p.get("buyers_m5") or 0) >= 15 and (p.get("buys_m5") or 0) >= 1.2 * max(1, p.get("sells_m5") or 0))


STRATS = [
    {"id": "SNIPE_ALL_2X", "label": "Har naya coin khareedo. 2x pe becho, -50% pe stop, warna 6 ghante baad",
     "filter": lambda p: True, "tp": 2.0, "sl": 0.5},
    {"id": "SNIPE_ALL_5X", "label": "Har naya coin. 5x ka intezar, -50% stop", "filter": lambda p: True, "tp": 5.0, "sl": 0.5},
    {"id": "SNIPE_SAFE_2X", "label": "Sirf 'safe' coins (mint/freeze band, honeypot nahi, dev <10%, liquidity $2k+, "
     "zyada buyers). 2x / -50%", "filter": safe, "tp": 2.0, "sl": 0.5},
    {"id": "GRADUATED_2X", "label": "Sirf jo pump.fun se nikal kar asal DEX pe aa chuke (pumpswap/raydium). 2x / -50%",
     "filter": lambda p: p.get("dex") not in ("pump-fun",), "tp": 2.0, "sl": 0.5},
    {"id": "MOMENTUM_CHASE", "label": "Dekhne ke 30 min ke andar 2x ho jaye to khareedo (pump ke peeche bhaagna). "
     "+100% / -40%", "filter": lambda p: True, "tp": 2.0, "sl": 0.6, "momo": 2.0},
]


def summarize(trades):
    t = [x for x in trades if x.get("entered")]
    n = len(t)
    if not n:
        return {"trades": 0}
    pnl = [x["pnl"] for x in t]
    wins = sum(1 for x in pnl if x > 0)
    eq, peak, dd = 0.0, 0.0, 0.0
    for x in sorted(t, key=lambda x: x["seen"]):
        eq += x["pnl"]
        peak = max(peak, eq)
        dd = min(dd, eq - peak)
    return {"trades": n, "wins": wins, "win_rate": wins / n, "pnl": sum(pnl), "avg_ret": sum(x["ret"] for x in t) / n,
            "best": max(t, key=lambda x: x["ret"])["ret"], "worst": min(x["ret"] for x in t), "max_dd": dd,
            "rugs": sum(1 for x in t if x["why"] == "rug"), "tp_hits": sum(1 for x in t if x["why"] == "tp"),
            "invested": STAKE * n}


# ---------------------------------------------------------------- collector
class MemeCollector:
    def __init__(self, run_id, stop_discovery):
        self.run_id = run_id
        self.stop_discovery = stop_discovery     # callable: True after hand-over to the next recorder run
        self.sess = requests.Session()
        self.pending = {}                         # pool id -> pool dict (waiting 6 h for candles)
        self.done_ids = set()
        self.buffer = []                          # finished pools not yet written
        self.trades = {s["id"]: [] for s in STRATS}
        self.pools_done = 0
        self.last_err = ""
        self.calls = []

    def get(self, path, params=None):
        for attempt in range(4):
            now = time.time()
            self.calls = [t for t in self.calls if t > now - 60]
            if len(self.calls) >= 26:              # stay under GeckoTerminal's free 30 calls/min
                time.sleep(61 - (now - self.calls[0]))
            self.calls.append(time.time())
            r = self.sess.get(G + path, params=params, headers=H, timeout=20)
            if r.status_code == 429:
                time.sleep(15 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        raise RuntimeError("429 too many requests")

    # ---- step 1: sample new pools
    def discover(self):
        js = self.get("/networks/solana/new_pools", {"page": 1, "include": "base_token,dex"})
        seen = time.time()
        for d in js.get("data") or []:
            pid = d["id"]
            if pid in self.pending or pid in self.done_ids:
                continue
            a = d["attributes"]
            tx = (a.get("transactions") or {}).get("m5") or {}
            p = {"id": pid, "address": a["address"], "name": a.get("name"), "seen": seen,
                 "created": a.get("pool_created_at"), "dex": d["relationships"]["dex"]["data"]["id"],
                 "token": d["relationships"]["base_token"]["data"]["id"].split("_", 1)[1],
                 "price": fnum(a.get("base_token_price_usd")), "reserve": fnum(a.get("reserve_in_usd")),
                 "fdv": fnum(a.get("fdv_usd")), "vol_m5": fnum((a.get("volume_usd") or {}).get("m5")),
                 "buys_m5": tx.get("buys"), "sells_m5": tx.get("sells"), "buyers_m5": tx.get("buyers"),
                 "sellers_m5": tx.get("sellers"), "chg_m5": fnum((a.get("price_change_percentage") or {}).get("m5"))}
            try:
                i = self.get(f"/networks/solana/tokens/{p['token']}/info")["data"]["attributes"]
                p["info"] = {k: i.get(k) for k in ("mint_authority", "freeze_authority", "is_honeypot",
                                                    "developer_holding_percentage", "gt_score")}
            except Exception as e:
                p["info_error"] = str(e)[:100]
            self.pending[pid] = p

    # ---- step 2: candles after 6 h
    def finalize_due(self, limit=12):
        due = sorted((p for p in self.pending.values() if time.time() > p["seen"] + HOLD_H * 3600 + 600),
                     key=lambda p: p["seen"])[:limit]
        for p in due:
            try:
                js = self.get(f"/networks/solana/pools/{p['address']}/ohlcv/minute",
                              {"aggregate": 1, "limit": 1000, "currency": "usd",
                               "before_timestamp": int(p["seen"] + (HOLD_H + 1) * 3600)})
                ol = (((js.get("data") or {}).get("attributes") or {}).get("ohlcv_list")) or []
                p["candles"] = sorted([[int(k[0])] + [float(x) for x in k[1:6]] for k in ol
                                       if p["seen"] - 300 <= k[0] <= p["seen"] + (HOLD_H + 1) * 3600])
            except Exception as e:
                if "404" in str(e):
                    p["candles"] = []
                else:
                    self.last_err = f"{time.strftime('%H:%M')} candles: {e}"
                    continue
            self.pending.pop(p["id"], None)
            self.done_ids.add(p["id"])
            self.add_result(p)
            self.buffer.append(p)

    def add_result(self, p):
        self.pools_done += 1
        for s in STRATS:
            t = simulate(p, s)
            if t is not None:
                self.trades[s["id"]].append(t)

    # ---- git
    def setup(self):
        if os.path.isdir(MDATA):
            return
        if subprocess.run(["git", "fetch", "-q", "--depth=1", "origin", "+meme-data:refs/remotes/origin/meme-data"],
                          capture_output=True).returncode == 0:
            git("worktree", "add", "-q", "--detach", MDATA, "origin/meme-data")
        else:
            git("worktree", "add", "-q", "--detach", MDATA, "HEAD")
            git("checkout", "-q", "--orphan", "meme-data", cwd=MDATA)
            git("rm", "-rq", "--cached", ".", cwd=MDATA)
            for f in os.listdir(MDATA):
                if f != ".git":
                    subprocess.run(["rm", "-rf", os.path.join(MDATA, f)])
            open(os.path.join(MDATA, "README.md"), "w").write("Memecoin paper-test samples (public data only).\n")
            git("add", "README.md", cwd=MDATA)
            git("commit", "-qm", "start meme data", cwd=MDATA)
            git("push", "-q", "origin", "HEAD:meme-data", cwd=MDATA)

    def load(self):
        """Finished pools of all earlier runs (results) + pending pools of other runs (take them over)."""
        n = 0
        for f in sorted(glob.glob(f"{MDATA}/pools/*/*.jsonl.gz")):
            for line in gzip.open(f, "rt"):
                p = json.loads(line)
                if p["id"] in self.done_ids:
                    continue
                self.done_ids.add(p["id"])
                self.add_result(p)
                n += 1
        self.take_over()
        log(f"loaded {n} finished pools, {len(self.pending)} pending")

    def take_over(self):
        for f in glob.glob(f"{MDATA}/pending/*.json"):
            if f.endswith(f"/{self.run_id}.json"):
                continue
            try:
                for p in json.load(open(f)):
                    if p["id"] not in self.done_ids and p["id"] not in self.pending:
                        self.pending[p["id"]] = p
            except Exception:
                pass

    def save(self):
        for attempt in range(4):
            git("fetch", "-q", "--depth=1", "origin", "+meme-data:refs/remotes/origin/meme-data", cwd=MDATA, check=False)
            git("reset", "-q", "--hard", "origin/meme-data", cwd=MDATA)
            self.take_over()
            os.makedirs(f"{MDATA}/pending", exist_ok=True)
            json.dump(list(self.pending.values()), open(f"{MDATA}/pending/{self.run_id}.json", "w"), separators=(",", ":"))
            if self.buffer:
                day = time.strftime("%Y-%m-%d", time.gmtime())
                os.makedirs(f"{MDATA}/pools/{day}", exist_ok=True)
                path = f"{MDATA}/pools/{day}/{time.strftime('%H%M', time.gmtime())}-{self.run_id}-{attempt}.jsonl.gz"
                with gzip.open(path, "wt") as fh:
                    for p in self.buffer:
                        fh.write(json.dumps(p, separators=(",", ":")) + "\n")
            git("add", "-A", ".", cwd=MDATA)
            if not git("status", "--porcelain", cwd=MDATA):
                return
            git("commit", "-qm", f"meme {len(self.buffer)} pools", cwd=MDATA)
            if subprocess.run(["git", "push", "-q", "origin", "HEAD:meme-data"], cwd=MDATA, capture_output=True).returncode == 0:
                self.buffer = []
                return
            time.sleep(3 + random.random() * 5)
        raise RuntimeError("meme push failed")

    def publish(self):
        out = {"updated": time.time(), "stake": STAKE, "cost_side": COST_SIDE, "hold_h": HOLD_H,
               "pools_finished": self.pools_done, "pools_pending": len(self.pending), "last_error": self.last_err,
               "strategies": []}
        for s in STRATS:
            tr = [t for t in self.trades[s["id"]] if t.get("entered")]
            out["strategies"].append({"id": s["id"], "label": s["label"], "m": summarize(self.trades[s["id"]]),
                                      "recent": sorted(tr, key=lambda x: -x["seen"])[:60],
                                      "best": sorted(tr, key=lambda x: -x["ret"])[:5]})
        sha = git("hash-object", "-w", "--stdin", inp=json.dumps(out, separators=(",", ":")))
        tsha = git("mktree", inp=f"100644 blob {sha}\tmeme.json\n")
        csha = git("commit-tree", tsha, "-m", "meme", inp="")
        git("push", "-q", "-f", "origin", f"{csha}:refs/heads/meme-live")

    def loop(self):
        try:
            self.setup()
            self.load()
        except Exception as e:
            log("setup failed", e)
            return
        last_disc = last_save = last_pub = 0
        while True:
            try:
                now = time.time()
                if not self.stop_discovery() and now - last_disc > (120 if len(self.pending) < 2500 else 600):    # catch up when behind
                    self.discover()
                    last_disc = now
                self.finalize_due()
                if now - last_save > 900:
                    self.save()
                    last_save = now
                if not self.stop_discovery() and now - last_pub > 600:
                    self.publish()
                    last_pub = now
            except Exception as e:
                self.last_err = f"{time.strftime('%H:%M')} {e}"
                log("error", e)
            time.sleep(10)

    def final_save(self):
        try:
            self.save()
        except Exception as e:
            log("final save failed", e)
