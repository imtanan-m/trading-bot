import sys, numpy as np, pandas as pd
D = sys.argv[1]; c = np.load(f"{D}/m1.npy"); v = np.load(f"{D}/v1.npy"); t0 = int(open(f"{D}/t0").read())
E = pd.read_csv(f"{D}/events.csv"); E["t"] = pd.to_datetime(E.t); E["yr"] = E.t.dt.year
def px(ts):                                              # last close BEFORE the minute ts (what you see at ts)
    i = (np.asarray(ts) - t0) // 60 - 1; ok = (i >= 0) & (i < len(c)); r = np.full(len(i), np.nan); r[ok] = c[i[ok]]; return r
def ret(ts, a, b): return px(ts + b * 60) / px(ts + a * 60) - 1
E["s"] = np.sign((E.actual - E.forecast).round(6)); E["exp"] = np.sign((E.forecast - E.previous).round(6)); E["chg"] = np.sign((E.actual - E.previous).round(6))
H = [5, 15, 60, 240, 1440, 10080]
print("== timing check: BTC minute volume / |move| around release, 2022+ CPI")
x = E[(E.k == "CPI") & (E.yr >= 2020)].ts.values
for m in range(-3, 5): i = (x - t0) // 60 + m; print(m, round(float(np.median(v[i])), 2), "|r| %.3f%%" % (100 * np.mean(np.abs(c[i] / c[i - 1] - 1))))
print("\n== 1. FORECAST KITNI SAHI (2010-2026)")
r = []
for k, g in E.dropna(subset=["actual", "forecast"]).groupby("k"):
    q = g[(g.exp != 0) & g.previous.notna()]; w = q[q.chg != 0]
    r.append([k, len(g), (g.s == 0).mean(), (g.s > 0).mean(), (g.s < 0).mean(), len(q), (q.chg == q.exp).mean(), (w.chg == w.exp).mean()])
print(pd.DataFrame(r, columns="k n exact higher lower n_dir dir_ok dir_ok_excl_unch".split()).round(3).to_string())
print("\nby era CPI/Core/NFP/Unemp: exact / higher / lower")
E["era"] = pd.cut(E.yr, [2009, 2012, 2016, 2019, 2021, 2023, 2026], labels=["10-12", "13-16", "17-19", "20-21", "22-23", "24-26"])
for k in ("CPI", "CoreCPI", "CPIyy", "NFP", "Unemp", "PCE"): print(k, {e: (len(g), *[round((g.s == z).mean(), 2) for z in (0, 1, -1)]) for e, g in E[(E.k == k) & E.actual.notna() & E.forecast.notna()].groupby("era", observed=True)})
# surprise score per release moment
P = E.pivot_table(index="ts", columns="k", values="s", aggfunc="first"); sd = E.assign(z=(E.actual - E.forecast)); 
Z = {}
for k, g in sd.dropna(subset=["z"]).groupby("k"):
    g = g.sort_values("ts"); past = g.z.expanding().std().shift(1); Z.update({(t, k): a * b / s for t, a, b, s in zip(g.ts, g.z, g.sg, past) if s and s > 0})   # + = soft/dovish, scaled only with past data
W = pd.Series(Z).unstack()
def blk(cols): return W[[x for x in cols if x in W]].mean(axis=1, skipna=True).dropna()
S = {"CPI (core+headline)": blk(["CPI", "CoreCPI", "CPIyy", "CoreCPIyy"]), "Jobs (NFP+unemp+wages)": blk(["NFP", "Unemp", "AHE"]), "NFP only": blk(["NFP"]), "Unemp only": blk(["Unemp"]), "PCE": blk(["PCE"]), "PPI": blk(["PPI", "CorePPI"]), "Retail": blk(["Retail"]), "ISM m": blk(["ISMm"]), "ISM s": blk(["ISMs"]), "ADP": blk(["ADP"]), "JOLTS": blk(["JOLTS"]), "Claims": blk(["Claims"]), "GDP": blk(["GDP"])}
import pickle; pickle.dump(S, open(f"{D}/S.pkl", "wb"))
eras = [("2012-16", 2012, 2016), ("2017-19", 2017, 2019), ("2020-21", 2020, 2021), ("2022-23", 2022, 2023), ("2024-26", 2024, 2026), ("ALL", 2012, 2026)]
print("\n== 2. SURPRISE KE BAAD BTC (soft/dovish surprise => up expected): n, % right direction, mean signed %, t")
for nm, s in S.items():
    s = s[s.abs() > 1e-9]; ts = s.index.values; y = pd.to_datetime(ts, unit="s").year; print("--", nm)
    for e, a, b in eras:
        m = (y >= a) & (y <= b); o = []
        for h in H:
            q = ret(ts[m], 0, h) * np.sign(s.values[m]); q = q[np.isfinite(q)]; nz = q[q != 0]; o.append(f"{h:>5}m {100*(nz>0).mean():4.0f}% {100*q.mean():+.2f} t{q.mean()/q.std()*len(q)**.5:+.1f}")
        print(f"  {e:8}{m.sum():4}", " | ".join(o))
print("\n== volatility: |60m move| event vs same clock-time other weekdays")
for nm in ("CPI (core+headline)", "Jobs (NFP+unemp+wages)", "PCE", "PPI", "ISM s"):
    ts = S[nm].index.values; o = []
    for e, a, b in eras[:-1]:
        y = pd.to_datetime(ts, unit="s").year; z = ts[(y >= a) & (y <= b)]; ctl = np.concatenate([z + 86400 * j for j in (-7, 7, -14, 14)]); o.append(f"{e} {100*np.nanmean(abs(ret(z,0,60))):.2f}/{100*np.nanmean(abs(ret(ctl,0,60))):.2f}")
    print(nm, o)
print("\n== FOMC decisions")
F = E[(E.k == "FOMC") & E.actual.notna()].copy(); F["dec"] = np.where(F.actual > F.previous, "hike", np.where(F.actual < F.previous, "cut", "hold")); print("forecast exact:", (F.s == 0).mean(), len(F[F.forecast.notna()]), "surprises:", F[(F.s != 0) & F.forecast.notna()][["t", "actual_raw", "forecast_raw", "previous_raw"]].to_string())
for e, a, b in eras:
    for dec, g in F[(F.yr >= a) & (F.yr <= b)].groupby("dec"):
        o = [];
        for h0, h in ((-1440, 0), (0, 60), (0, 120), (0, 1440), (0, 10080), (0, 43200)):
            q = ret(g.ts.values, h0, h); q = q[np.isfinite(q)]; o.append(f"{h0}->{h} up {100*(q>0).mean():3.0f}% {100*q.mean():+.2f}")
        print(e, dec, len(g), " | ".join(o))
