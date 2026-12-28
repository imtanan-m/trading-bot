import sys, numpy as np, pandas as pd, pickle
D = sys.argv[1]; c = np.load(f"{D}/m1.npy"); t0 = int(open(f"{D}/t0").read()); E = pd.read_csv(f"{D}/events.csv")
def px(ts): i = (np.asarray(ts) - t0) // 60 - 1; ok = (i >= 0) & (i < len(c)); r = np.full(len(i), np.nan); r[ok] = c[i[ok]]; return r
E["s"] = np.sign((E.actual - E.forecast).round(6)); E = E.dropna(subset=["actual", "forecast"])
P = E.pivot_table(index="ts", columns="k", values="s"); y = pd.to_datetime(P.index, unit="s").year
def line(nm, m):
    ts = P.index.values[m]; o = []
    for h in (5, 60, 240, 1440, 10080): q = px(ts + h * 60) / px(ts) - 1; q = q[np.isfinite(q)]; o.append(f"{h}m up{100*(q>0).sum()/max(1,(q!=0).sum()):4.0f}% {100*q.mean():+.2f} med{100*np.median(q):+.2f}" if len(q) else "-")
    print(f"{nm:34} n{m.sum():3}", " | ".join(o))
cp = P[["CPI", "CoreCPI", "CPIyy", "CoreCPIyy"]].sum(axis=1, min_count=1).values
for A, B in ((2013, 2019), (2020, 2021), (2022, 2026), (2024, 2026)):
    e = (y >= A) & (y <= B)
    for l, m in (("soft (lower)", cp < 0), ("in line/mixed", cp == 0), ("hot (higher)", cp > 0)): line(f"CPI {A}-{B} {l}", e & m)
    for l, m in (("weak jobs", P.NFP.values < 0), ("strong jobs", P.NFP.values > 0), ("weak NFP & unemp up", (P.NFP.values < 0) & (P.Unemp.values > 0)), ("strong NFP & unemp down", (P.NFP.values > 0) & (P.Unemp.values < 0))): line(f"NFP {A}-{B} {l}", e & m)
print("\nlast 14 CPI"); w = E.pivot_table(index="ts", columns="k", values=["forecast", "actual"])
for t in [t for t in w.index if np.isfinite(w.loc[t, ("actual", "CPI")])][-14:]:
    g = lambda k: f"{k} f{w.loc[t,('forecast',k)]} a{w.loc[t,('actual',k)]}"; p = px(np.array([t]) + np.array([0, 5, 60, 1440, 10080]) * 60); print(pd.Timestamp(t, unit="s"), g("CPI"), g("CoreCPI"), g("CPIyy"), g("CoreCPIyy"), np.round(100 * (p[1:] / p[0] - 1), 2))
print("\nlast 8 NFP")
for t in [t for t in w.index if np.isfinite(w.loc[t, ("actual", "NFP")])][-8:]:
    g = lambda k: f"{k} f{w.loc[t,('forecast',k)]:.10g} a{w.loc[t,('actual',k)]:.10g}"; p = px(np.array([t]) + np.array([0, 5, 60, 1440, 10080]) * 60); print(pd.Timestamp(t, unit="s"), g("NFP"), g("Unemp"), np.round(100 * (p[1:] / p[0] - 1), 2))
print("\n2010-2011 daily (Coin Metrics close), CPI day / next day")
m = pd.read_csv(f"{D}/cm.csv", usecols=["time", "PriceUSD"]).dropna(); m["time"] = pd.to_datetime(m.time); r = m.set_index("time").PriceUSD.pct_change()
for k, col in (("CPI", cp), ("NFP", P.NFP.values)):
    e = (y <= 2012); d = pd.to_datetime(P.index, unit="s").normalize()
    for l, mm in (("lower", col < 0), ("higher", col > 0)): q = r.reindex(d[e & mm]).dropna(); print(k, l, len(q), f"up {100*(q>0).mean():.0f}% mean {100*q.mean():+.2f} median {100*q.median():+.2f}")
print("first BTC price", m.time.iloc[0].date())
import math; print("ETH/SOL cross-check 15m")
E2 = P.index.values
import subprocess, gzip, io
for s in ("BTC", "ETH", "SOL", "XRP"):
    b = pd.read_csv(io.BytesIO(gzip.decompress(subprocess.check_output(["git", "show", f"origin/smc-data:{s}.csv.gz"])))).set_index("ts")
    for A, B in ((2022, 2026), (2024, 2026)):
        for l, mm in (("soft", cp < 0), ("hot", cp > 0)):
            ts = E2[(y >= A) & (y <= B) & mm]; o = b.open.reindex(ts).values; q15 = b.close.reindex(ts).values / o - 1; q60 = b.close.reindex(ts + 2700).values / o - 1; ok = np.isfinite(q60); print(s, A, B, l, ok.sum(), f"15m up {100*(q15[ok]>0).mean():.0f}% {100*q15[ok].mean():+.2f} | 60m up {100*(q60[ok]>0).mean():.0f}% {100*q60[ok].mean():+.2f}")
