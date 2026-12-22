"""$100 -> $1000 in 30 days: how often, starting on EVERY day in history? And what happens to the rest?"""
import lab, numpy as np, pandas as pd
from lab import *
x = R.stack(); x = x[x > 3]; inU = [(d.date(), c, round(v, 1), rk.at[d, c]) for (d, c), v in x.items() if rk.at[d, c] <= 30]
print("extreme returns inside top-30 universe:", len(inU), inU[:8])
def windows(r, L, days=30, goal=10.0):
    r = r.values; out = []; fin = []
    for s in range(0, len(r) - days):
        e = 1.0; hit = 0
        for v in r[s:s + days]:
            e *= max(0.0, 1 + L * v)
            if e >= goal: hit = 1; break
            if e < .05: e = 0.0; break
        out.append(hit); fin.append(e)
    fin = np.array(fin); return np.mean(out) * 100, np.mean(fin < .05) * 100, np.mean(fin < .5) * 100, np.median(fin) * 100
print("A) diversified strategies, daily closes (liquidation inside the day ignored = optimistic)")
for k in ("Trend top30 long/short", "XS momentum 14d", "Trend top10 long-only"):
    for nm, a, b in (("2019-21", "2019", "2021"), ("2022-26", "2022", "2026")):
        for L in (1, 3, 5, 10, 20):
            h, z, hf, md = windows(RET[k][a:b], L); print(f"  {k:24s} {nm} x{L:<3d} 10x hit {h:5.2f}%  wiped {z:5.1f}%  lost half+ {hf:5.1f}%  median $100 -> ${md:.0f}")
print("B) one-coin all-in with the trend, hourly path + liquidation, re-leveraged after each trade; target $1000 or 30 days")
import gzip
def load(s):
    d = pd.read_csv(f"{H}/binance_{s}usdt.csv.gz"); d.index = pd.to_datetime(d.ts, unit="s", utc=True); return d
def bold(d, L, sl, tp, side_rule, a, b, fee=.001):
    o, h, l, c = (d[k].values for k in ("open", "high", "low", "close")); ma = d.close.ewm(span=200).mean().values; mom = np.sign(d.close - d.close.shift(24)).fillna(0).values
    i0, i1 = d.index.searchsorted(pd.Timestamp(a, tz="UTC")), d.index.searchsorted(pd.Timestamp(b, tz="UTC")); res = []; rng = np.random.default_rng(0)
    liq = 1 / L - .005; s_ = min(sl, liq)
    for s0 in range(i0, i1 - 720, 24):
        e, i, end = 1.0, s0, s0 + 720
        while i < end and .02 < e < 10:
            sd = {"trend": np.sign(c[i - 1] - ma[i - 1]), "mom": mom[i - 1], "random": rng.choice([-1, 1])}[side_rule] or 1
            ep = o[i]; x = None; j = i
            while j < end:
                adv, fav = (l[j], h[j]) if sd > 0 else (h[j], l[j])
                if sd * (adv / ep - 1) <= -s_: x = -s_; break
                if sd * (fav / ep - 1) >= tp: x = tp; break
                j += 1
            if x is None: x = sd * (c[end - 1] / ep - 1); j = end
            e *= max(0, 1 + L * x - 2 * fee * L) if not (s_ == liq and x == -s_) else 0
            i = j + 1
        res.append(e)
    r = np.array(res); return np.mean(r >= 9.9) * 100, np.mean(r < .05) * 100, np.mean(r < .5) * 100, np.median(r) * 100, r.mean() * 100
D2 = {k: load(k) for k in ("btc", "eth")}
for coin in D2:
    for L, sl, tp in ((5, .04, .12), (10, .02, .06), (10, .05, .10), (20, .02, .04), (50, .008, .02)):
        for rule in ("trend", "mom", "random"):
            t = [bold(D2[coin], L, sl, tp, rule, a, b) for a, b in (("2018-01-01", "2022-01-01"), ("2022-01-01", "2026-12-22"))]
            print(f"  {coin} x{L:<2d} SL{sl*100:.1f}% TP{tp*100:.0f}% {rule:6s} | " + " | ".join(f"hit {q[0]:4.1f}% wiped {q[1]:4.0f}% lost half+ {q[2]:4.0f}% median ${q[3]:.0f} avg ${q[4]:.0f}" for q in t))
