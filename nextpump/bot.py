"""Agla pump: which Binance coin (futures AND spot) looks like the coins that pumped before. PAPER RECORD ONLY (public data, no keys, no order code).

Rule 2 (31 Dec 2026, research/fut_all.py -> fut_angles.py -> fut_model.py): 546 coins with futures, ten months, 20 measurements in 8 angles -> one score.
On months it had not seen, the daily top 5 touched +50% within 7 days in 12% of cases (all others 3%), +100% in 6% (1%). Average after 7 days +5.8%, but without the best 3 of 330 about zero, and 14% fell 30%+.
Two lists each day: top 5 of all coins (nearly always futures-only) and top 3 of the coins that also trade on spot. A coin comes back after 7 days at the earliest. Control: 10 random coins of the same day.
Binance's own files (data.binance.vision) are one day late, as in the test. State: branch next-live -> next.json (docs/next.html) + hist.json.gz"""
import gzip, io, json, os, random, re, sys, threading, time, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd, requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from pump import bot as B  # noqa: E402
from nextpump import score as K  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__)); SPOT, FUT = "https://data-api.binance.vision/api/v3/", "https://data.binance.vision/data/futures/um/daily/"; UA = {"User-Agent": "Mozilla/5.0"}
WEEK, TOP, TOPSPOT, CONTROLS, COST, KEEP, PAGE = 7 * 86400, 5, 3, 10, .004, 210, B.PAGE.replace("pump.html", "next.html"); L = threading.local(); MX = {}


def http(u, **p):
    if not hasattr(L, "s"): L.s = requests.Session()
    for k in range(3):
        try:
            r = L.s.get(u, params=p or None, timeout=25)
            if r.status_code in (200, 404): return r
        except requests.RequestException: pass
        time.sleep(1 + k)
    return None


def rows(u):
    """One daily file as a table without header trouble (None = not there)."""
    r = http(u)
    if r is None: raise RuntimeError("no answer: " + u[-60:])
    if r.status_code != 200: return None
    z = zipfile.ZipFile(io.BytesIO(r.content)); d = pd.read_csv(z.open(z.namelist()[0]), header=None, low_memory=False); a = str(d.iloc[0, 0])
    if not a[:1].isdigit(): d.columns = d.iloc[0]; d = d.iloc[1:]
    return d


def one_day(s, d):
    """-> (candle [close, high, low, dollars, taker buys] or None, futures [oi, oi $, long/short, top long/short, gap] or None)"""
    f = lambda x: float(f"{x:.6g}") if x == x else None; k = rows(f"{FUT}klines/{s}/1d/{s}-1d-{d}.zip"); m = rows(f"{FUT}metrics/{s}/{s}-metrics-{d}.zip"); c = x = None
    if k is not None and len(k): v = k.iloc[0].tolist(); c = [f(float(v[i])) for i in (4, 2, 3, 7, 10)]
    if m is not None and len(m):
        m = m.sort_values("create_time"); g = lambda n: f(float(pd.to_numeric(m[n], errors="coerce").tail(12).mean())); p = rows(f"{FUT}premiumIndexKlines/{s}/1h/{s}-1h-{d}.zip")
        x = [g("sum_open_interest"), g("sum_open_interest_value"), g("count_long_short_ratio"), g("count_toptrader_long_short_ratio"), f(float(pd.to_numeric(p.iloc[:, 4], errors="coerce").mean())) if p is not None else None]
    return c, x


def put(h, d, c, x):
    """Add one day to a coin's history (a missing candle stays an empty day)."""
    n = (pd.Timestamp(d) - pd.Timestamp(h["d0"])).days
    while len(h["c"]) < n: [h[k].append(None) for k in "chlqb"]
    if len(h["c"]) == n: [h[k].append(v) for k, v in zip("chlqb", c or [None] * 5)]
    if c: h["ath"] = max(h.get("ath") or 0, c[1])
    if x: h["m"][d] = x
    e = len(h["c"]) - KEEP
    if e > 0:
        for k in "chlqb": h[k] = h[k][e:]
        h["d0"] = str((pd.Timestamp(h["d0"]) + pd.Timedelta(days=e)).date()); h["age"] += e
    old = str((pd.Timestamp(d) - pd.Timedelta(days=106)).date()); h["m"] = {k: v for k, v in h["m"].items() if k >= old}


def names():
    """All USDT perpetuals that ever had a file."""
    S, m, pre = [], "", "data/futures/um/daily/metrics/"
    while True:
        x = http("https://s3-ap-northeast-1.amazonaws.com/data.binance.vision", delimiter="/", prefix=pre, marker=m).text; p = re.findall(re.escape(f"<Prefix>{pre}") + r"([^<]+)/</Prefix>", x); S += p
        if "<IsTruncated>true" not in x or not p: return [s for s in S if s.endswith("USDT")]
        m = pre + p[-1] + "/"


def supplies():
    """name -> [(source, price, coins in circulation, tag)]: Binance spot list, Binance Alpha list, CoinGecko. Stocks and metals are in none of them."""
    o = {}
    for x in requests.get("https://www.binance.com/bapi/asset/v2/public/asset-service/product/get-products?includeEtf=false", timeout=30, headers=UA).json()["data"]:
        if x["q"] == "USDT" and x.get("cs"): o.setdefault(x["b"], []).append(("spot", float(x["c"]), float(x["cs"]), next((t for t in ("Monitoring", "Seed") if t in (x.get("tags") or [])), "")))
    try:
        for x in requests.get("https://www.binance.com/bapi/defi/v1/public/wallet-direct/buw/wallet/cex/alpha/all/token/list", timeout=30, headers=UA).json()["data"]:
            if x.get("circulatingSupply") and not x.get("stockState"): o.setdefault(x["symbol"].upper(), []).append(("alpha", float(x["price"] or 0), float(x["circulatingSupply"]), ""))
    except Exception as e: B.log("alpha list", repr(e)[:80])  # noqa: BLE001
    for p in range(1, 11):
        for k in range(3):
            r = requests.get("https://api.coingecko.com/api/v3/coins/markets", params=dict(vs_currency="usd", per_page=250, page=p), timeout=30)
            if r.status_code == 200: break
            time.sleep(35)
        for x in r.json() if r.status_code == 200 else []: o.setdefault(x["symbol"].upper(), []).append(("cg", float(x["current_price"] or 0), float(x["circulating_supply"] or 0), ""))
        time.sleep(8)
    return o


def split(s): m = re.match(r"^(10+)(?=\D)", s[:-4]); return (s[:-4][len(m.group(1)):], int(m.group(1))) if m else (s[:-4], 1)


def match(s, px, sup):
    """The entry of the supply lists that is really this coin (Binance spot name, else price within 30%), or None."""
    n, k = split(s); v = [x for x in sup.get(n, []) if x[1] > 0 and x[2] > 0]; c = [(0., q) for z, _, q, _ in v if z == "spot"] or [(abs(p / (px / k) - 1), q) for _, p, q, _ in v]; c = [x for x in c if x[0] < .3]; return float(f"{min(c)[1] / k:.6g}") if c else None


def roll(H, today):
    """Add the newest published days. A day is only taken when it is complete for nearly all coins. -> True when something was added"""
    new = False
    while (pd.Timestamp(H["day"]) + pd.Timedelta(days=1)).date() < today.date():
        d = str((pd.Timestamp(H["day"]) + pd.Timedelta(days=1)).date())
        if rows(f"{FUT}metrics/BTCUSDT/BTCUSDT-metrics-{d}.zip") is None: break
        C = list(H["s"])
        with ThreadPoolExecutor(40) as ex: X = dict(zip(C, ex.map(lambda s: one_day(s, d), C)))
        a = sum(c is not None for c, _ in X.values()); b = sum(x is not None and x[4] is not None for _, x in X.values()); B.log("day", d, "candles", a, "futures", b, "of", len(C))
        if a < .9 * len(C) or b < .9 * len(C):
            if (today - pd.Timestamp(d, tz="UTC")).days < 4: break
        for s, (c, x) in X.items(): put(H["s"][s], d, c, x)
        H["day"] = d; new = True
    if new or "sup_day" not in H:
        sup = supplies(); H["tags"] = {n: x[3] for n, v in sup.items() for x in v if x[0] == "spot" and x[3]}
        for s in [s for s, h in H["s"].items() if s != "BTCUSDT" and not any(h["c"][-5:])]: del H["s"][s]                # delisted
        for s, h in H["s"].items(): q = match(s, h["c"][-1], sup) if h["c"][-1] else None; h["sup"] = q or h["sup"]
        ds = [str((pd.Timestamp(H["day"]) - pd.Timedelta(days=k)).date()) for k in range(45)][::-1]; miss = [s for s in names() if s not in H["s"] and s not in H.get("no", {})]; H.setdefault("no", {})
        def fresh(s):
            c = one_day(s, H["day"])
            if c[0] is None: return s, None
            q = match(s, c[0][0], sup)
            return s, (q, [(d, *one_day(s, d)) for d in ds]) if q else None
        with ThreadPoolExecutor(24) as ex: N = list(ex.map(fresh, miss))
        for s, v in N:
            if not v: H["no"][s] = H["day"]; continue
            z = [x for x in v[1] if x[1]]; h = dict(d0=z[0][0], age=0, ath=0, sup=v[0], name=split(s)[0], mul=split(s)[1], c=[], h=[], l=[], q=[], b=[], m={}); [put(h, *x) for x in v[1] if x[0] >= z[0][0]]; H["s"][s] = h; B.log("new coin", s, len(z), "days")
        H["no"] = {s: d for s, d in H["no"].items() if d > str((pd.Timestamp(H["day"]) - pd.Timedelta(days=7)).date())}                    # look again after a week
        H["sup_day"] = H["day"]
    return new


def pumps(c, f, since):
    """Moves of +100% within 7 days. Start = the last close before the first +20% day."""
    f = f[f.index >= since]; px, h, t = f.px.values, f.h.values, f.index; i, o = 0, []
    while i < len(f) - 1:
        e = min(i + 7, len(f) - 1)
        if h[i + 1:e + 1].max() / px[i] < 2: i += 1; continue
        j = i
        while j < e - 1 and h[j + 1] / px[j] < 1.2: j += 1
        k = j + 1 + int(np.argmax(h[j + 1:j + 15])); o.append(dict(top=float(h[k]), day=str(t[j].date()), up=float(h[k] / px[j] - 1), d=k - j, now=float(px[-1] / h[k] - 1))); i = k + 10
    return o


def follow(p, z, now):
    """z = hourly candles since the pick. -> True when its 7 days are over."""
    z = z[z.ts >= p["t"] * 1000]
    if len(z): p["max"] = max(p["max"], float(z.high.max()) / p["px"] - 1); p["last"] = float(z.close.iloc[-1]); p["ok"] = int(now)
    if now - p["t"] < WEEK: return False
    e = z[z.ts < (p["t"] + WEEK) * 1000]; p["max"] = max(0., float(e.high.max()) / p["px"] - 1) if len(e) else p["max"]; p["ret"] = (float(e.close.iloc[-1]) if len(e) else p["last"]) / p["px"] - 1 - COST; p["end"] = int(now); return True


def total(P):
    d = [p for p in P if "ret" in p]; n = len(d)
    return dict(n=n, open=len(P) - n, hit=sum(p["max"] >= .5 for p in d), win=sum(p["ret"] > 0 for p in d), avg=sum(p["ret"] for p in d) / n if n else 0, sd=float(np.std([p["ret"] for p in d])) if n else 0)


def proven(a, c): return bool(a["n"] >= 50 and c["n"] >= 50 and a["avg"] - 1.96 * a["sd"] / a["n"] ** .5 > 0 and a["avg"] > c["avg"])


def live(H, spot):
    """Current price of every coin, in units of its futures contract: Binance spot where it exists, else MEXC futures (matched by price)."""
    o = {}; sp = {x["symbol"]: float(x["price"]) for x in http(SPOT + "ticker/price").json()}
    try: mx = {x["symbol"]: float(x["lastPrice"]) for x in http("https://contract.mexc.com/api/v1/contract/ticker").json()["data"]}
    except Exception as e: B.log("mexc", repr(e)[:80]); mx = {}  # noqa: BLE001
    for s, h in H["s"].items():
        if s in spot: o[s] = sp[h["name"] + "USDT"] * h["mul"]; continue
        c = next((x for x in h["c"][::-1] if x), None)
        for k in (h["mul"], 1, 1000, 10000, 1000000):
            m = f"{'' if k == 1 else k}{h['name']}_USDT"
            if c and mx.get(m) and .2 < mx[m] * h["mul"] / k / c < 5: o[s] = mx[m] * h["mul"] / k; MX[s] = (m, h["mul"] / k); break
    return o


def hours(s, h, spot, start):
    """Hourly candles since the pick (None = no source right now)."""
    if s in spot:
        r = http(SPOT + "klines", symbol=h["name"] + "USDT", interval="1h", limit=200, startTime=int(start * 1000)); k = h["mul"]
        if r is None or r.status_code != 200 or not r.json(): return None
        return pd.DataFrame([[float(x[0]), float(x[2]) * k, float(x[4]) * k] for x in r.json()], columns=["ts", "high", "close"])
    if s not in MX: return None
    r = http("https://contract.mexc.com/api/v1/contract/kline/" + MX[s][0], interval="Min60", start=int(start), end=int(time.time())); d = (r.json().get("data") or {}) if r is not None and r.status_code == 200 else {}
    return pd.DataFrame(dict(ts=[t * 1000. for t in d["time"]], high=[x * MX[s][1] for x in d["high"]], close=[x * MX[s][1] for x in d["close"]])) if d.get("time") else None


def warn(r, tag, did, spot):
    o = []
    if r["ret1"] < -.3: o.append(f"Ek din mein {-r['ret1']*100:.0f}% gira. Rug bhi ho sakta hai.")
    if did: o.append(f"Haal hi mein pehle hi +{did['up']*100:.0f}% pump kar chuka hai.")
    if tag == "Monitoring": o.append("Monitoring tag: Binance isay hata bhi sakta hai.")
    if r["mcap"] < 3e6: o.append("Bohot chhota coin, thore paise se bhi price hilti hai.")
    return o


def load():
    """-> (state, history). The first start uses the committed base; the old one-rule list is kept apart."""
    S = dict(rule=2, start=int(time.time()), picks=[], control=[], cdays=[], old=[]); base = lambda: json.load(gzip.open(os.path.join(HERE, "base.json.gz"), "rt"))
    if not B.git("ls-remote", "origin", "refs/heads/next-live"): return S, base()
    B.git("fetch", "-q", "--depth", "1", "origin", "next-live"); O = json.loads(B.git("show", "FETCH_HEAD:next.json"))
    if O.get("rule") != 2: S["old"] = O["picks"]; return S, base()
    r = B.git("show", "FETCH_HEAD:hist.b64") if "hist.b64" in B.git("ls-tree", "--name-only", "FETCH_HEAD") else None
    if r: import base64; return O, json.loads(gzip.decompress(base64.b64decode(r)))
    return O, base()


def save(S, H, blob=None):
    """blob = the unchanged history file of the last save, so 4 MB are not packed again every 20 minutes."""
    import base64
    cl = lambda v: {k: cl(x) for k, x in v.items()} if isinstance(v, dict) else [cl(x) for x in v] if isinstance(v, (list, tuple)) else None if isinstance(v, (float, np.floating)) and v != v else float(v) if isinstance(v, np.floating) else int(v) if isinstance(v, np.integer) else bool(v) if isinstance(v, np.bool_) else v
    blob = blob or B.git("hash-object", "-w", "--stdin", inp=base64.b64encode(gzip.compress(json.dumps(H, separators=(",", ":")).encode(), 6)).decode()); b = B.git("hash-object", "-w", "--stdin", inp=json.dumps(cl(S), separators=(",", ":"), allow_nan=False))
    t = B.git("mktree", inp=f"100644 blob {blob}\thist.b64\n100644 blob {b}\tnext.json\n"); B.git("push", "-q", "-f", "origin", f"{B.git('commit-tree', t, '-m', 'next')}:refs/heads/next-live"); return blob


def analyse(H, spot):
    """Once per new day: all angles of all coins, the ranking, and what the last 90 days of pumps had in common."""
    F = {s: K.table(h) for s, h in H["s"].items() if s != "BTCUSDT"}; ts = pd.Timestamp(H["day"], tz="UTC"); R = {s: f.loc[ts].to_dict() for s, f in F.items() if ts in f.index and f.px[ts] == f.px[ts]}
    ok = [s for s, r in R.items() if K.ready(r)]; P = {s: K.score(R[s], s in spot) for s in ok}; rank = sorted(ok, key=lambda s: -P[s]); since = ts - pd.Timedelta(days=90); ev = []
    for s, f in F.items():
        g = f[f.px.notna()]
        for e in pumps(s, g, since):
            r = f.loc[pd.Timestamp(e["day"], tz="UTC")].to_dict()
            if not r["qv30"] >= 2e5 or not r["days"] >= 10: continue
            n = pd.Timestamp(e["day"], tz="UTC") + pd.Timedelta(days=1); n = f.loc[n] if n in f.index else None; e.update(s=s, c=H["s"][s]["name"], spot=s in spot, mcap=r["mcap"], ang=K.angles(r, s in spot) if all(r[k] == r[k] for k in ("oi3", "prem3", "oim", "ls", "topc", "rng", "vsp", "ret7", "mcap")) else [])
            e["on"] = dict(oi=float(n.oi / r["oi"] - 1), prem=float(n.prem)) if n is not None and n.oi == n.oi and n.prem == n.prem and r["oi"] else None; ev.append((e, r))
    ev.sort(key=lambda x: x[0]["day"], reverse=True); A = [(s, r) for s, f in F.items() for r in f[f.index >= since].iloc[::7].to_dict("records") if r["qv30"] >= 2e5 and r["days"] >= 10]; E = [(e["s"], r) for e, r in ev]
    sh = lambda z, t: round(100 * sum(bool(t(s, r)) for s, r in z) / max(1, len(z))); T = [("Sirf futures mein, spot pe nahi", lambda s, r: s not in spot), ("Market cap $50M se kam", lambda s, r: r["mcap"] < 5e7), ("6 mahine mein pehle bhi pump", lambda s, r: r["prev"] > 0), ("Futures bara: market cap ka 10%+", lambda s, r: r["oim"] > .1), ("30 din ki range 50%+", lambda s, r: r["rng"] > .5), ("7 din mein 25%+ gir chuka", lambda s, r: r["ret7"] < -.25), ("Ek din pehle volume 3x", lambda s, r: r["vsp"] >= 3)]
    on = [e["on"] for e, _ in ev if e["on"]]; mx = [((f.h[::-1].rolling(7, min_periods=7).max()[::-1].shift(-1) / f.px - 1)[f.index >= since], s) for s, f in F.items()]; ba = lambda q: round(100 * float(np.mean(pd.concat([m.dropna() for m, s in mx if q(s)]) >= .5)), 1)
    return dict(R=R, rank=rank, P=P, ev=[e for e, _ in ev], common=[[n, sh(E, t), sh(A, t)] for n, t in T], on=dict(n=len(on), oi=round(100 * sum(x["oi"] > .25 for x in on) / max(1, len(on))), sq=round(100 * sum(x["prem"] < -.001 for x in on) / max(1, len(on)))),
                npumps=len(ev), nfut=sum(not e["spot"] for e, _ in ev), peak3=round(100 * sum(e["d"] <= 3 for e, _ in ev) / max(1, len(ev))), base=[ba(lambda s: s not in spot), ba(lambda s: s in spot)])


def choose(A, spot, have, tested=(TOP, TOPSPOT)):
    """As in the test: the day's top 5 of all coins + top 3 with a spot pair; coins still running from the last 7 days are not repeated."""
    a = A["rank"][:tested[0]]; b = [s for s in A["rank"] if s in spot][:tested[1]]; return [(s, "fut") for s in a if s not in have] + [(s, "spot") for s in b if s not in have and s not in a]


def cycle(S, H, C, now=None):
    now = now or time.time(); today = pd.Timestamp(now, unit="s", tz="UTC"); new = roll(H, today); info = http(SPOT + "exchangeInfo", permissions="SPOT").json()["symbols"]; tr = {x["baseAsset"] for x in info if x["status"] == "TRADING" and x["quoteAsset"] == "USDT"}
    spot = {s for s, h in H["s"].items() if h["name"] in tr}
    if new or not C: C.clear(); C.update(analyse(H, spot))
    R, day, px, tags = C["R"], H["day"], live(H, spot), H.get("tags", {})
    if len(R) < 300 or len(C["rank"]) < 50: raise RuntimeError(f"not enough data: {len(R)} coins, {len(C['rank'])} ready")
    def rec(s, kind):
        r = R[s]; e = next((e for e in C["ev"] if e["s"] == s and e["day"] >= str((pd.Timestamp(day) - pd.Timedelta(days=21)).date())), None); did = dict(day=e["day"], up=e["up"]) if e else None; tag = tags.get(H["s"][s]["name"], "")
        return dict(s=s, c=H["s"][s]["name"], kind=kind, spot=s in spot, t=int(now), day=day, px=px[s], last=px[s], max=0., mcap=r["mcap"], rank=C["rank"].index(s) + 1, p=C["P"][s], ang=K.angles(r, s in spot), warn=warn(r, tag, did, s in spot))
    if day not in S["cdays"]:
        have = {p["s"] for p in S["picks"] if now - p["t"] < WEEK}
        for s, k in choose(C, spot, have):
            if s not in px: B.log("no live price", s); continue
            S["picks"].append(rec(s, k)); B.log("PICK", k, s, round(C["P"][s], 2))
        pool = sorted(s for s in C["rank"][TOP:] if s in px and s not in {p["s"] for p in S["picks"] if now - p["t"] < WEEK}); S["control"] += [{k: v for k, v in rec(s, "random").items() if k not in ("ang", "warn")} for s in random.Random(day).sample(pool, min(CONTROLS, len(pool)))]; S["cdays"] = (S["cdays"] + [day])[-30:]
    byname = {h["name"]: s for s, h in H["s"].items()}; op = [p for p in S["picks"] + S["control"] + S["old"] if "ret" not in p]
    def path(p): s = p.get("s") or byname.get(p["c"]); return hours(s, H["s"][s], spot, p["t"] - 3600) if s in H["s"] else None
    with ThreadPoolExecutor(8) as ex: Z = list(ex.map(path, op))
    for p, z in zip(op, Z):
        if z is not None: follow(p, z, now)
        elif now - p["t"] > WEEK + 2 * 86400: p["ret"] = p["last"] / p["px"] - 1 - COST; p["end"] = int(now)                 # delisted: last known price
    S["next"] = [dict(c=H["s"][s]["name"], spot=s in spot, px=px.get(s), mcap=R[s]["mcap"], rank=i + 1) for i, s in enumerate(C["rank"][:30]) if s not in {p["s"] for p in S["picks"] if "ret" not in p}][:8]
    S.update({k: C[k] for k in ("common", "on", "npumps", "nfut", "peak3", "base")}); S["pumps"] = C["ev"][:30]
    for e in S["pumps"]: e["now"] = px[e["s"]] / e["top"] - 1 if e["s"] in px else e["now"]
    S["rec"] = {k: total([p for p in S["picks"] if p["kind"] == k]) for k in ("fut", "spot")}; S["crec"] = total(S["control"]); S["orec"] = total(S["old"]); S["proven"] = {k: proven(v, S["crec"]) for k, v in S["rec"].items()}
    S["control"] = S["control"][-1500:]; S.update(updated=int(now), day=day, scanned=len(R), nspot=len(spot), ready=len(C["rank"]))
    f = [p for p in S["picks"] if p["t"] == int(now) and S["proven"][p["kind"]]]
    if f: B.push(f"🚀 Agla pump list: {', '.join(p['c'] for p in f[:4])}", "Score ki wajah app mein dekhein.\nSIRF PAPER TEST, guarantee nahi.", PAGE, 4)
    return new


def main():
    end = time.time() + float(os.environ.get("RUN_MINUTES", "330")) * 60; S, H = load(); err, C, blob = 0, {}, None
    while time.time() < end:
        t0 = time.time()
        try:
            if cycle(S, H, C): blob = None
            blob = save(S, H, blob); err = 0; B.log("cycle", round(time.time() - t0), "s | coins", S["scanned"], "spot", S["nspot"], "ready", S["ready"], "day", S["day"], "|", S["rec"], "control", S["crec"], "pumps", S["npumps"], "base", S["base"])
        except Exception as e:  # noqa: BLE001
            err += 1; B.log("error", repr(e)[:300]); import traceback; traceback.print_exc(); time.sleep(min(600, 60 * err)); continue
        time.sleep(max(5, min(1200 - (time.time() - t0), end - time.time())))


if __name__ == "__main__": main()
