"""Settings were frozen from search.py (data before 2022). This opens the sealed 2022-2026 period."""
import pickle
from core import *
Z = dict(ls=0, pb=0, trail=0)
A = dict(Z, K=10, sl=4.0, tp=0.0, ex=3)
CAND = {"A trend (let winners run)": A, "A + 2% risk sizing": dict(A, risk=.02), "B high win rate (2 ATR target)": dict(Z, K=10, sl=0.0, tp=2.0, ex=-3)}
X = pickle.load(open("/tmp/X_4h.pkl", "rb"))
X["binance_btcusdt"], X["binance_ethusdt"] = (features(load(k, "4h")) for k in ("binance_btcusdt", "binance_ethusdt"))
f = lambda s: f"n={s['n']:4d} win={s['win']*100:4.0f}% x{s['mult']:9.2f} CAGR={s['cagr']*100:6.1f}% DD={s['dd']*100:5.0f}% PF={s['pf']:.2f} Sh={s['sharpe']:.2f}"
def hold(X, a, b):
    c = X["d"].close[a:b]; e = c / c.iloc[0]; return f"x{e.iloc[-1]:.2f} DD={(e/e.cummax()-1).min()*100:.0f}%"
for k, a in (("bitstamp_btcusd", "2012-01-01"), ("bitstamp_ethusd", "2018-01-01"), ("binance_btcusdt", None), ("binance_ethusdt", None)):
    print("#####", k)
    for pa, pb in ((a, "2022-01-01"), ("2022-01-01", None)):
        if pa is None: continue
        print("--", pa, "->", pb or "now", "| HOLD", hold(X[k], pa, pb))
        for n, p in CAND.items(): print(f"   {n:32s}", f(stats(run(X[k], p, pa, pb))))
print("##### yearly, bitstamp, A | A risk | B | hold")
for k in ("bitstamp_btcusd", "bitstamp_ethusd"):
    R = [run(X[k], p, "2012-01-01" if "btc" in k else "2018-01-01") for p in CAND.values()]
    c = X[k]["d"].close
    for y in range(2012, 2027):
        out = []
        for e in [r["eq"] for r in R] + [c]:
            s = e[f"{y}-01-01":f"{y}-12-31"]
            if len(s) < 100: break
            prev = e[:f"{y-1}-12-31"]; out.append(s.iloc[-1] / (prev.iloc[-1] if len(prev) else s.iloc[0]) - 1)
        if len(out) == 4: print(k[9:12], y, " ".join(f"{x*100:8.0f}%" for x in out))
print("##### how many confirmations are needed (rest of A same)  before-2022 | 2022+")
for K in range(1, 12):
    print(K, " || ".join(f"{k[9:12]} {f(stats(run(X[k], dict(A, K=K, ex=min(3, K-1)), a, b)))}" for k in ("bitstamp_btcusd", "bitstamp_ethusd") for a, b in (("2022-01-01", None),)))
print("##### costs x2:", {k[9:12]: f(stats(run(X[k], A, "2022-01-01", None, cost=.003))) for k in ("bitstamp_btcusd", "bitstamp_ethusd")})
print("##### random entries with same number/length of trades, 2022+ (2000 runs)")
rng = np.random.default_rng(1)
for k in ("bitstamp_btcusd", "bitstamp_ethusd"):
    r = run(X[k], A, "2022-01-01"); o = X[k]["d"].open.values; L = r["tx"] - r["te"]; lo = r["ix"].searchsorted(pd.Timestamp("2022-01-01", tz="UTC")); N = len(o)
    m = []
    for _ in range(2000):
        q = rng.permutation(L); gaps = rng.multinomial(N - 1 - lo - q.sum(), np.ones(len(q) + 1) / (len(q) + 1)); s = lo + np.cumsum(gaps[:-1]) + np.r_[0, np.cumsum(q)[:-1]]
        m.append(np.prod(o[s + q] / o[s] * (1 - COST) ** 2))
    print(k, "strategy x%.2f" % r["eq"].iloc[-1], "random median x%.2f" % np.median(m), "beats %.1f%% of random" % (np.mean(np.array(m) < r["eq"].iloc[-1]) * 100))
T = pd.read_pickle("/tmp/T_4h.pkl"); cols = ["K", "ls", "pb", "sl", "tp", "trail", "ex"]
T["m"] = T[["btc0sharpe", "btc1sharpe", "btc2sharpe", "eth0sharpe", "eth1sharpe"]].min(axis=1); top = T.sort_values("m", ascending=False).head(50)
o = []
for _, t in top.iterrows():
    p = {c: (int(t[c]) if c in ("K", "ls", "pb", "ex") else float(t[c])) for c in cols}
    o.append([stats(run(X[k], p, "2022-01-01"))["cagr"] for k in ("bitstamp_btcusd", "bitstamp_ethusd")])
o = np.array(o); print("top-50 old settings on 2022+: profitable btc %.0f%% eth %.0f%% median CAGR btc %.1f%% eth %.1f%%" % (*((o > 0).mean(0) * 100), *(np.median(o, 0) * 100)))
