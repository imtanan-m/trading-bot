"""events.csv + minute prices -> docs/data/macro_events.json for docs/news.html"""
import sys, json, numpy as np, pandas as pd
D = sys.argv[1]; c = np.load(f"{D}/m1.npy"); t0 = int(open(f"{D}/t0").read()); E = pd.read_csv(f"{D}/events.csv")
m = pd.read_csv(f"{D}/cm.csv", usecols=["time", "PriceUSD"]).dropna(); day = pd.Series(m.PriceUSD.pct_change().values, index=pd.to_datetime(m.time))
def px(t): i = (t - t0) // 60 - 1; return c[i] if 0 <= i < len(c) else np.nan
def f(x): return None if x is None or not np.isfinite(x) else round(float(x), 3)
def show(k, v): return None if not np.isfinite(v) else (f"{v/1000:.0f}K" if k == "NFP" else f"{v:.2f}%" if k == "FOMC" else f"{v:.1f}%")
main = E[E.k.isin(["CPI", "NFP", "FOMC", "PCE"])]                       # a few rows carry a wrong clock time: use the time of the main number that day
E["day"] = E["t"].str[:10]; fix = {(r.k, r.t[:10]): r.ts for r in main.itertuples()}
E["ts"] = [fix.get(({"CoreCPI": "CPI", "CPIyy": "CPI", "CoreCPIyy": "CPI", "Unemp": "NFP"}.get(k, k), d), t) for k, d, t in zip(E.k, E.day, E.ts)]
G = {"CPI": [("CPI", "CPI mahana"), ("CoreCPI", "Core mahana"), ("CPIyy", "CPI salana"), ("CoreCPIyy", "Core salana")], "NFP": [("NFP", "Nayi jobs"), ("Unemp", "Berozgari")], "FOMC": [("FOMC", "Rate")], "PCE": [("PCE", "Core PCE")]}
out = []
for g, ks in G.items():
    for t, e in E[E.k.isin([k for k, _ in ks])].groupby("ts"):
        e = e.set_index("k"); L = []; s = 0; n = 0
        for k, nm in ks:
            if k in e.index and np.isfinite(e.actual[k]):
                L.append([nm, show(k, e.forecast[k]), show(k, e.actual[k]), show(k, e.previous[k])])
                if np.isfinite(e.forecast[k]) and not (g == "NFP" and k == "Unemp"): s += int(np.sign(round(e.actual[k] - e.forecast[k], 6))); n += 1
        if not L: continue
        p = px(t); r = [f(100 * (px(t + h * 60) / p - 1)) for h in (5, 60, 1440)]; d = pd.Timestamp(t, unit="s")
        if r[2] is None: z = day.get(d.normalize()); r[2] = f(100 * z) if z is not None else None
        out.append(dict(g=g, d=d.strftime("%Y-%m-%d"), v=L, s=int(np.sign(s)) if n else None, r=r, dec=(int(np.sign(e.actual["FOMC"] - e.previous["FOMC"])) if g == "FOMC" else None)))
out.sort(key=lambda x: x["d"], reverse=True); json.dump(out, open("docs/data/macro_events.json", "w"), separators=(",", ":")); print(len(out), out[0], pd.Series([x["g"] for x in out]).value_counts().to_dict())
