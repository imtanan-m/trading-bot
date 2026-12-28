import sys, pickle, numpy as np, pandas as pd
D = sys.argv[1]; c = np.load(f"{D}/m1.npy"); t0 = int(open(f"{D}/t0").read()); S = pickle.load(open(f"{D}/S.pkl", "rb")); E = pd.read_csv(f"{D}/events.csv")
def px(ts): i = (np.asarray(ts) - t0) // 60 - 1; ok = (i >= 0) & (i < len(c)); r = np.full(len(i), np.nan); r[ok] = c[i[ok]]; return r
COST = .0015
def show(nm, ts, side, a, b, frm=(2017, 2020, 2022, 2024)):
    y = pd.to_datetime(ts, unit="s").year; q = side * (px(ts + b * 60) / px(ts + a * 60) - 1) - COST; o = []
    for A, B in ((2013, 2016), (2017, 2019), (2020, 2021), (2022, 2023), (2024, 2026), (2017, 2026)):
        z = q[(y >= A) & (y <= B)]; z = z[np.isfinite(z)]
        o.append(f"{str(A)[2:]}-{str(B)[2:]}: n{len(z)} {100*(z>0).mean():.0f}% {100*z.mean():+.2f}%" + (f" t{z.mean()/z.std()*len(z)**.5:+.1f}" if len(z) > 5 else "")) if len(z) else 0
    print(f"{nm:44}", " | ".join(o))
print("cost 0.15% per round trip. A) follow the surprise AFTER it is known")
for nm in ("CPI (core+headline)", "NFP only", "Jobs (NFP+unemp+wages)", "PCE", "PPI"):
    s = S[nm]; s = s[s.abs() > .25]; 
    for a, b in ((0, 60), (1, 60), (2, 15), (2, 60), (2, 240), (5, 60), (5, 1440), (60, 1440), (2, 10080)): show(f"{nm[:14]} enter+{a}m exit+{b}m", s.index.values, np.sign(s.values), a, b)
print("\nB) BEFORE the release: trade the forecast direction (expected lower inflation / weaker jobs = long)")
for k in ("CPIyy", "CPI", "CoreCPI", "NFP", "Unemp", "PCE"):
    g = E[(E.k == k)].dropna(subset=["forecast", "previous"]); g = g[g.forecast != g.previous]; sd = np.sign(g.forecast - g.previous).values * g.sg.values
    for a, b in ((-1440, 0), (-1440, 60), (-60, 60), (0, 1440)): show(f"{k} {a}->{b}", g.ts.values, sd, a, b)
print("\nC) always LONG around the event")
for nm, ts in [(n, S[n].index.values) for n in ("CPI (core+headline)", "Jobs (NFP+unemp+wages)", "PCE")] + [("FOMC", E[E.k == "FOMC"].ts.values)]:
    for a, b in ((-1440, 0), (-240, 0), (0, 1440), (-1440, 1440)): show(f"{nm[:14]} long {a}->{b}", ts, np.ones(len(ts)), a, b)
print("\nD) follow / fade the first move of BTC itself")
for nm, ts in [(n, S[n].index.values) for n in ("CPI (core+headline)", "Jobs (NFP+unemp+wages)")] + [("FOMC", E[E.k == "FOMC"].ts.values)]:
    for w, b in ((5, 60), (15, 240), (60, 1440)): show(f"{nm[:14]} follow first {w}m -> {b}m", ts, np.sign(px(ts + w * 60) / px(ts) - 1), w, b)
print("\nE) can the surprise be known before? (sign match, past only)")
def pred(nm, x, tgt):
    j = pd.concat([x, tgt], axis=1).dropna(); j = j[(j.iloc[:, 0] != 0) & (j.iloc[:, 1] != 0)]; y = pd.to_datetime(j.index, unit="s").year; h = np.sign(j.iloc[:, 0]) == np.sign(j.iloc[:, 1])
    print(f"{nm:46} all {len(h)} {100*h.mean():.0f}% | " + " | ".join(f"{A}-{B} n{((y>=A)&(y<=B)).sum()} {100*h[(y>=A)&(y<=B)].mean():.0f}%" for A, B in ((2010, 2016), (2017, 2021), (2022, 2026))))
def lastbefore(src, idx, maxd): 
    r = []
    for t in idx: z = src[(src.index < t) & (src.index > t - maxd * 86400)]; r.append(z.iloc[-1] if len(z) else np.nan)
    return pd.Series(r, index=idx)
C, N = S["CPI (core+headline)"], S["NFP only"]; J = S["Jobs (NFP+unemp+wages)"]
pred("last CPI surprise -> next CPI surprise", C.shift(1), C); pred("mean of last 3 CPI surprises", C.rolling(3).mean().shift(1), C); pred("last NFP surprise -> next", N.shift(1), N); pred("mean last 3 NFP", N.rolling(3).mean().shift(1), N)
pred("ADP surprise (same week) -> NFP", lastbefore(S["ADP"], N.index, 6), N); pred("ISM services -> NFP", lastbefore(S["ISM s"], N.index, 6), N); pred("PPI surprise (days before) -> CPI", lastbefore(S["PPI"], C.index, 6), C); pred("CPI surprise -> PCE", lastbefore(C, S["PCE"].index, 25), S["PCE"])
for nm, s in (("CPI", C), ("NFP", N), ("Jobs", J)):
    for a in (1440, 240, 60): pred(f"BTC move {a}m before -> {nm} surprise side", pd.Series(px(s.index.values) / px(s.index.values - a * 60) - 1, index=s.index), s)
