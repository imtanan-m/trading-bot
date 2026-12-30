"""Agla pump: which Binance coin looks like the coins that pumped before. PAPER RECORD ONLY (public data, no keys, no order code).

Rule (fixed 31 Dec 2026 from research/pump_deriv.py, 281 past cases: 9% touched +50% in 7 days against ~3% for any coin, average after 7 days -5.7%):
small coin (market cap under $60M) that has not moved yet, open interest up 15%+ in 3 days, and futures trading 0.1%+ under spot (shorts pressing).
Futures files (data.binance.vision) are one day late, exactly as in the test. Every pick is followed for 7 days next to random small coins that did NOT fit the rule.
State: branch next-live -> next.json (docs/next.html)"""
import io, json, os, random, sys, threading, time, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd, requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
from pump import bot as B  # noqa: E402

SPOT, FUT = "https://data-api.binance.vision/api/v3/klines", "https://data.binance.vision/data/futures/um/daily/"
WEEK, CONTROLS, COST, PAGE = 7 * 86400, 10, .004, B.PAGE.replace("pump.html", "next.html"); L = threading.local(); CACHE, SYM = {}, {}


def http(u, **p):
    if not hasattr(L, "s"): L.s = requests.Session()
    for k in range(3):
        try:
            r = L.s.get(u, params=p or None, timeout=25)
            if r.status_code in (200, 404): return r
        except requests.RequestException: pass
        time.sleep(1 + k)
    return None


def kl(c, i, n=1000, start=None):
    r = http(SPOT, symbol=c + "USDT", interval=i, limit=n, **({"startTime": int(start * 1000)} if start else {}))
    if r is None or r.status_code != 200 or not r.json(): return None
    z = pd.DataFrame([[float(v) for v in x[:8]] for x in r.json()]).iloc[:, [0, 1, 2, 3, 4, 7]]; z.columns = ["ts", "open", "high", "low", "close", "qv"]; z.index = pd.to_datetime(z.ts, unit="ms", utc=True); return z


def features(d, w, supply):
    c = d.close; f = pd.DataFrame(index=d.index); q30 = d.qv.rolling(30).mean().shift(1); ath = pd.concat([d.high.cummax(), w.high.cummax().shift(1).reindex(d.index, method="ffill")], axis=1).max(axis=1)
    f["px"], f["h"] = c, d.high; f["ret1"], f["ret7"], f["ret30"] = c / c.shift(1) - 1, c / c.shift(7) - 1, c / c.shift(30) - 1; f["low30"] = c / d.low.rolling(30).min() - 1
    f["below"] = c / ath - 1; f["mcap"] = c * (supply or np.nan); f["qvol30"] = q30; f["vspike"] = d.qv / q30; f["days"] = (d.index - w.index[0]).days
    up = (d.high.rolling(7).max() / c.shift(7) - 1 >= .5); f["prev"] = up.rolling(180, min_periods=30).max(); return f


def fut_day(a):
    """Open interest and futures-spot gap of one coin on one day (None = no file)."""
    c, d = a
    if a in CACHE: return CACHE[a]
    if SYM.get(c) == "": return None
    for s in ([SYM[c]] if c in SYM else [c + "USDT", "1000" + c + "USDT"]):
        r = http(f"{FUT}metrics/{s}/{s}-metrics-{d}.zip")
        if r is None or r.status_code != 200: continue
        try:
            rd = lambda b: (lambda z: pd.read_csv(z.open(z.namelist()[0])))(zipfile.ZipFile(io.BytesIO(b))); m = rd(r.content).sort_values("create_time"); g = lambda k: float(pd.to_numeric(m[k], errors="coerce").tail(12).mean())
            p = http(f"{FUT}premiumIndexKlines/{s}/1h/{s}-1h-{d}.zip"); pr = float(pd.to_numeric(rd(p.content).iloc[:, 4], errors="coerce").mean()) if p is not None and p.status_code == 200 else None
        except (zipfile.BadZipFile, KeyError, ValueError, IndexError): continue
        SYM[c] = s; CACHE[a] = dict(oi=g("sum_open_interest"), oiv=g("sum_open_interest_value"), prem=pr); return CACHE[a]
    return None


def fut(c, day):
    """-> dict(oi3, oim value, prem3) as in the research: OI against 3 days earlier, mean gap of the last 3 days."""
    ds = [str((pd.Timestamp(day) - pd.Timedelta(days=k)).date()) for k in range(4)]; x = [fut_day((c, d)) for d in ds]
    if not x[0]: return {}
    pr = [v["prem"] for v in x[:3] if v and v["prem"] is not None and v["prem"] == v["prem"]]
    return dict(oiv=x[0]["oiv"], oi3=x[0]["oi"] / x[3]["oi"] - 1 if x[3] and x[3]["oi"] else None, prem3=sum(pr) / len(pr) if len(pr) == 3 else None)


def calm(r): return bool(r["ret7"] < .2 and r["ret1"] < .12 and r["low30"] < .4 and r["mcap"] < 6e7 and r["qvol30"] >= 5e4)


def fits(r, x): return bool(calm(r) and x.get("oi3") is not None and x.get("prem3") is not None and x["oi3"] > .15 and x["prem3"] < -.001)


def why(r, x, tag=""):
    """Plain reasons, the same list for past pumps and for today's names. Order = strength."""
    o = []
    if x.get("prem3") is not None and x["prem3"] < -.001: o.append(f"Shorts ka dabao (futures spot se {-x['prem3']*100:.1f}% neeche)")
    if x.get("oi3") is not None and x["oi3"] > .15: o.append(f"Futures mein naye sauday: 3 din mein +{x['oi3']*100:.0f}%")
    if x.get("oiv") and r["mcap"] == r["mcap"] and x["oiv"] / r["mcap"] > .1: o.append(f"Futures bohot bara: market cap ka {x['oiv']/r['mcap']*100:.0f}%")
    if r["mcap"] < 5e7: o.append(f"Chhota coin: ${r['mcap']/1e6:.0f}M market cap")
    if r["below"] < -.9: o.append(f"All time high se {min(99.9, -r['below']*100):.{1 if r['below'] < -.99 else 0}f}% neeche")
    if r["ret30"] < -.25: o.append(f"30 din mein {-r['ret30']*100:.0f}% gir chuka")
    if r["vspike"] >= 3: o.append(f"Volume {r['vspike']:.0f}x")
    if r["prev"] > 0: o.append("6 mahine mein pehle bhi pump hua")
    if r["days"] < 800: o.append("Binance pe naya (800 din se kam)")
    if tag: o.append(f"Binance ka {tag} tag (risky)")
    return o


def during(c, day):
    """What the futures did on the first pump day (None = file not published yet, or no futures)."""
    a, b = fut_day((c, day)), fut_day((c, str((pd.Timestamp(day) + pd.Timedelta(days=1)).date())))
    return dict(oi=b["oi"] / a["oi"] - 1, prem=b["prem"]) if a and b and a["oi"] and b["prem"] is not None else None


def pumps(c, f, since):
    """Moves of +100% within 7 days. Start = the last close before the first +20% day."""
    f = f[f.index >= since]; px, h, t = f.px.values, f.h.values, f.index; i, o = 0, []
    while i < len(f) - 1:
        e = min(i + 7, len(f) - 1)
        if h[i + 1:e + 1].max() / px[i] < 2: i += 1; continue
        j = i
        while j < e - 1 and h[j + 1] / px[j] < 1.2: j += 1
        k = j + 1 + int(np.argmax(h[j + 1:j + 15])); o.append(dict(c=c, day=str(t[j].date()), up=h[k] / px[j] - 1, d=k - j, now=px[-1] / h[k] - 1)); i = k + 10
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


def supplies():
    r = requests.get("https://www.binance.com/bapi/asset/v2/public/asset-service/product/get-products?includeEtf=false", timeout=30, headers={"User-Agent": "Mozilla/5.0"}); r.raise_for_status()
    return {x["b"]: (x.get("cs"), next((t for t in ("Monitoring", "Seed") if t in (x.get("tags") or [])), "")) for x in r.json()["data"] if x["q"] == "USDT"}


def load():
    if not B.git("ls-remote", "origin", "refs/heads/next-live"): return dict(start=int(time.time()), picks=[], control=[], cdays=[])
    B.git("fetch", "-q", "--depth", "1", "origin", "next-live"); return json.loads(B.git("show", "FETCH_HEAD:next.json"))


def save(S):
    cl = lambda v: {k: cl(x) for k, x in v.items()} if isinstance(v, dict) else [cl(x) for x in v] if isinstance(v, list) else None if isinstance(v, float) and v != v else float(v) if isinstance(v, np.floating) else int(v) if isinstance(v, np.integer) else v
    b = B.git("hash-object", "-w", "--stdin", inp=json.dumps(cl(S), separators=(",", ":"), allow_nan=False)); t = B.git("mktree", inp=f"100644 blob {b}\tnext.json\n"); B.git("push", "-q", "-f", "origin", f"{B.git('commit-tree', t, '-m', 'next')}:refs/heads/next-live")


def cycle(S, now=None):
    from pump_research import all_usdt_coins
    now = now or time.time(); META = supplies(); coins = [c.split("/")[0] for c in all_usdt_coins()]

    def one(c):
        d, w = kl(c, "1d"), kl(c, "1w"); return (c, features(d, w, META.get(c, (None, ""))[0])) if d is not None and w is not None and len(d) >= 60 else None
    with ThreadPoolExecutor(8) as ex: F = dict(x for x in ex.map(one, coins) if x)
    today = pd.Timestamp(now, unit="s", tz="UTC").normalize(); day = next((d for d in (str((today - pd.Timedelta(days=k)).date()) for k in (1, 2, 3)) if fut_day(("BTC", d))), None)
    if len(F) < 200 or not day: raise RuntimeError(f"not enough data: {len(F)} coins, futures day {day}")
    ts = pd.Timestamp(day, tz="UTC"); row = {c: f.loc[ts].to_dict() for c, f in F.items() if ts in f.index}; tag = lambda c: META.get(c, (0, ""))[1]
    small = [c for c, r in row.items() if calm(r)]
    with ThreadPoolExecutor(24) as ex: X = dict(zip(small, ex.map(lambda c: fut(c, day), small)))
    px = {c: float(f.px.iloc[-1]) for c, f in F.items()}; moved = lambda c: px[c] / row[c]["px"] - 1
    good = [c for c in small if fits(row[c], X[c])]; have = {p["c"] for p in S["picks"] if now - p["t"] < WEEK}
    rec = lambda c: dict(c=c, t=int(now), day=day, px=px[c], last=px[c], max=0., mcap=row[c]["mcap"], oi3=X[c].get("oi3"), prem3=X[c].get("prem3"), tag=tag(c), why=why(row[c], X[c], tag(c)))
    new = [c for c in good if c not in have and abs(moved(c)) < .15]                              # already ran since the futures file: too late
    for c in new: S["picks"].append(rec(c)); B.log("PICK", c, S["picks"][-1]["why"])
    if day not in S["cdays"] and sum(bool(x) for x in X.values()) >= .7 * len(small):
        rnd = random.Random(day); pool = sorted(c for c in small if X[c] and c not in good and c not in have); S["control"] += [{k: v for k, v in rec(c).items() if k != "why"} for c in rnd.sample(pool, min(CONTROLS, len(pool)))]; S["cdays"] = (S["cdays"] + [day])[-30:]
    op = [p for p in S["picks"] + S["control"] if "ret" not in p]
    with ThreadPoolExecutor(8) as ex: Z = list(ex.map(lambda p: kl(p["c"], "1h", 200, p["t"] - 3600), op))
    for p, z in zip(op, Z):
        if z is not None: follow(p, z, now)
    # what recent pumps had in common the day before
    since = today - pd.Timedelta(days=90); ev = sorted((e for c, f in F.items() for e in pumps(c, f, since) if f.qvol30.get(pd.Timestamp(e["day"], tz="UTC"), 0) >= 5e4), key=lambda e: e["day"], reverse=True); E = []
    with ThreadPoolExecutor(12) as ex: EX = list(ex.map(lambda e: fut(e["c"], e["day"]), ev))
    for e, x in zip(ev, EX): r = F[e["c"]].loc[pd.Timestamp(e["day"], tz="UTC")].to_dict(); e.update(mcap=r["mcap"], why=why(r, x, tag(e["c"]))); E.append((r, x, tag(e["c"])))
    with ThreadPoolExecutor(12) as ex: DU = list(ex.map(lambda e: during(e["c"], e["day"]), ev))
    for e, x in zip(ev, DU): e["on"] = x
    kn = [x for x in DU if x]; S["on"] = dict(n=len(kn), oi=round(100 * sum(x["oi"] > .25 for x in kn) / max(1, len(kn))), sq=round(100 * sum(x["prem"] < -.001 for x in kn) / max(1, len(kn))))
    A = [(r, None, tag(c)) for c, f in F.items() for r in f[f.index >= since].iloc[::7].to_dict("records") if r["qvol30"] >= 5e4]
    sh = lambda z, t: 100 * sum(bool(t(*v)) for v in z) / max(1, len(z)); T = [("Market cap $5M se $50M", lambda r, x, g: 5e6 <= r["mcap"] <= 5e7), ("All time high se 90%+ neeche", lambda r, x, g: r["below"] < -.9), ("Binance pe 800 din se kam", lambda r, x, g: r["days"] < 800), ("Seed ya Monitoring tag", lambda r, x, g: g), ("6 mahine mein pehle bhi pump", lambda r, x, g: r["prev"] > 0), ("Ek din pehle volume 3x", lambda r, x, g: r["vspike"] >= 3)]
    S["common"] = [[n, round(sh(E, t)), round(sh(A, t))] for n, t in T]; S["pumps"] = ev[:25]; S["npumps"] = len(ev); S["peak3"] = round(100 * sum(e["d"] <= 3 for e in ev) / max(1, len(ev)))
    S["base"] = round(100 * np.mean([float((f.h[::-1].rolling(7, min_periods=7).max()[::-1].shift(-1) / f.px - 1)[f.index >= since].dropna().ge(.5).mean()) for f in F.values() if (f.index >= since).sum() > 20]), 1)
    # near misses: one of the two futures conditions already true
    nm = [c for c in small if c not in good and X[c].get("oi3") is not None and X[c].get("prem3") is not None and (X[c]["oi3"] > .15 or X[c]["prem3"] < -.001) and abs(moved(c)) < .15]
    nm.sort(key=lambda c: -(min(X[c]["oi3"] / .15, 1) + min(max(-X[c]["prem3"], 0) / .001, 1))); S["near"] = [dict(c=c, px=px[c], mcap=row[c]["mcap"], oi3=X[c]["oi3"], prem3=X[c]["prem3"]) for c in nm[:6]]
    for p in S["picks"]:
        p["fit"] = p["c"] in good; e = next((e for e in ev if e["c"] == p["c"] and pd.Timestamp(e["day"], tz="UTC") >= pd.Timestamp(p["day"], tz="UTC") - pd.Timedelta(days=21) and e["day"] < p["day"]), None); p["did"] = dict(day=e["day"], up=e["up"]) if e else None
    S["rec"] = total(S["picks"]); S["crec"] = total(S["control"]); S["proven"] = proven(S["rec"], S["crec"]); S["control"] = S["control"][-1500:]
    S.update(updated=int(now), day=day, scanned=len(F), small=len(small))
    if S["proven"] and new: B.push(f"🚀 Agla pump list: {', '.join(new[:4])}", "Wajah: " + "; ".join(S["picks"][-1]["why"][:3]) + "\nSIRF PAPER TEST, guarantee nahi.", PAGE, 4)
    for k in [k for k in CACHE if k[1] < str((today - pd.Timedelta(days=100)).date())]: del CACHE[k]
    return S


def main():
    end = time.time() + float(os.environ.get("RUN_MINUTES", "330")) * 60; S = load(); err = 0
    while time.time() < end:
        t0 = time.time()
        try: cycle(S); save(S); err = 0; B.log("cycle", round(time.time() - t0), "s | coins", S["scanned"], "small calm", S["small"], "futures day", S["day"], "| picks", S["rec"], "control", S["crec"], "pumps", S["npumps"], "base", S["base"])
        except Exception as e:  # noqa: BLE001
            err += 1; B.log("error", repr(e)[:300]); time.sleep(min(600, 60 * err)); continue
        time.sleep(max(5, min(1200 - (time.time() - t0), end - time.time())))


if __name__ == "__main__": main()
