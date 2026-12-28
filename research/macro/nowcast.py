import json, sys, re, numpy as np, pandas as pd
D = sys.argv[1]; c = np.load(f"{D}/m1.npy"); t0 = int(open(f"{D}/t0").read()); E = pd.read_csv(f"{D}/events.csv")
def px(ts): i = (np.asarray(ts) - t0) // 60 - 1; ok = (i >= 0) & (i < len(c)); r = np.full(len(i), np.nan); r[ok] = c[i[ok]]; return r
rows = []
for f, m in (("month", {"CPI Inflation": "CPI", "Core CPI Inflation": "CoreCPI", "Core PCE Inflation": "PCE"}), ("year", {"CPI Inflation": "CPIyy", "Core CPI Inflation": "CoreCPIyy"})):
    for ch in json.load(open(f"{f}_src.json" if False else f"nowcast_{f}.json")):
        y, mo = map(int, ch["chart"]["subcaption"].split("-")); lab = [z["label"] for z in ch["categories"][0]["category"] if not z.get("vline")]
        for s in ch["dataset"]:
            if s["seriesname"] not in m: continue
            for l, v in zip(lab, s["data"]):
                if v.get("value") in ("", None): continue
                a, b = map(int, l.split("/")); yy = y + (1 if a < mo else 0); rows.append((m[s["seriesname"]], y * 12 + mo, pd.Timestamp(yy, a, b), float(v["value"])))
N = pd.DataFrame(rows, columns=["k", "ref", "day", "v"]); out = []
for k, g in E[E.k.isin(N.k.unique()) & E.forecast.notna() & E.actual.notna()].groupby("k"):
    n = N[N.k == k]
    for r in g.itertuples():
        d = pd.Timestamp(r.ts, unit="s").normalize(); z = n[(n.day < d) & (n.day >= d - pd.Timedelta(days=12))]   # known the day before
        if not len(z): continue
        ref = z.ref.min(); z = z[z.ref == ref].sort_values("day"); out.append((k, r.ts, r.actual, r.forecast, r.previous, z.v.iloc[-1], ref, d.year * 12 + d.month - ref))
T = pd.DataFrame(out, columns="k ts actual forecast prev now ref lag".split()); T["y"] = pd.to_datetime(T.ts, unit="s").dt.year; T.to_csv("nowcast_vs_consensus.csv", index=False)
print(T.groupby("k").lag.value_counts().to_string()); print("rounded nowcast equals actual / consensus equals actual"); T["nr"] = T.now.round(1)
for k, g in T.groupby("k"): print(k, len(g), "nowcast exact %.0f%% consensus exact %.0f%% | MAE nowcast %.3f consensus %.3f" % (100 * (abs(g.nr - g.actual) < .05).mean(), 100 * (abs(g.forecast - g.actual) < .05).mean(), abs(g.nr - g.actual).mean(), abs(g.forecast - g.actual).mean()))
T["gap"] = T.now - T.forecast; T["sur"] = np.sign((T.actual - T.forecast).round(6))
print("\nsurprise side when the nowcast differs from consensus: right / in line / wrong")
for k, g in T.groupby("k"):
    for th in (.03, .05, .08, .1, .15):
        for A, B in ((2013, 2019), (2020, 2023), (2024, 2026), (2013, 2026)):
            z = g[(g.gap.abs() > th) & (g.y >= A) & (g.y <= B)]
            if len(z) and (B - A > 9 or th in (.05, .1)): h = np.sign(z.gap) * z.sur; print(f"{k:9} gap>{th:.2f} {A}-{B} n{len(z):3} right {100*(h>0).mean():3.0f}% inline {100*(h==0).mean():3.0f}% wrong {100*(h<0).mean():3.0f}%  of-surprises {100*(h>0).sum()/max(1,(h!=0).sum()):3.0f}%")
print("\nTRADE: nowcast below consensus -> long before the release, above -> short. cost 0.15%")
X = T.pivot_table(index="ts", columns="k", values="gap"); 
for nm, cols, th in (("headline m/m", ["CPI"], .05), ("core m/m", ["CoreCPI"], .05), ("headline y/y", ["CPIyy"], .05), ("core y/y", ["CoreCPIyy"], .05), ("avg of 4", ["CPI", "CoreCPI", "CPIyy", "CoreCPIyy"], .03), ("avg of 4 strong", ["CPI", "CoreCPI", "CPIyy", "CoreCPIyy"], .06), ("PCE", ["PCE"], .03)):
    z = X[cols].mean(axis=1).dropna(); z = z[z.abs() > th]; ts = z.index.values; sd = -np.sign(z.values); y = pd.to_datetime(ts, unit="s").year
    for a, b in ((-60, 5), (-5, 15), (-5, 60), (-1440, 60), (-5, 1440)):
        q = sd * (px(ts + b * 60) / px(ts + a * 60) - 1) - .0015; o = []
        for A, B in ((2013, 2019), (2020, 2021), (2022, 2023), (2024, 2026), (2013, 2026)):
            w = q[(y >= A) & (y <= B)]; w = w[np.isfinite(w)]; o.append(f"{A%100}-{B%100}: n{len(w)} {100*(w>0).mean():.0f}% {100*w.mean():+.2f}% t{w.mean()/w.std()*len(w)**.5:+.1f}" if len(w) > 2 else "")
        print(f"{nm:16}{a:>6}->{b:<5}", " | ".join(o))
print("\nupcoming (latest nowcast):"); print(N[N.ref == 2026 * 12 + 12].sort_values("day").groupby("k").tail(1).to_string())
