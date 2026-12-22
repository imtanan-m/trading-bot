"""Pick settings ONLY on data before 2022. 2022-2026 stays sealed until final.py."""
import itertools, sys, time, pickle
import numpy as np, pandas as pd
from core import *
END = "2022-01-01"
PER = {"bitstamp_btcusd": [("2012-01-01", "2015-01-01"), ("2015-01-01", "2018-07-01"), ("2018-07-01", END)],
       "bitstamp_ethusd": [("2018-01-01", "2020-01-01"), ("2020-01-01", END)]}
grid = [dict(K=K, ls=ls, pb=pb, sl=sl, tp=tp, trail=tr, ex=ex)
        for K, ls, pb, sl, tp, tr, ex in itertools.product([5, 7, 9, 10, 11], [0, 1], [0, 1], [1.5, 2.5, 4, 0], [1, 2, 4, 8, 0], [0, 3, 6], [-99, -3, 0, 3])
        if not (ex == -99 and sl == 0 and tr == 0)]
print("settings", len(grid))
for tf in ("1h", "4h"):
    X = {k: features(load(k, tf)) for k in PER}
    pickle.dump(X, open(f"/tmp/X_{tf}.pkl", "wb"))
    rows = []
    for p in grid:
        r = dict(p)
        for k, pers in PER.items():
            for j, (a, b) in enumerate(pers):
                s = stats(run(X[k], p, a, b)); q = k[9:12] + str(j)
                for m in ("n", "win", "cagr", "dd", "pf", "sharpe"): r[q + m] = s[m]
        rows.append(r)
    T = pd.DataFrame(rows); T.to_pickle(f"/tmp/T_{tf}.pkl")
    P = ["btc0", "btc1", "btc2", "eth0", "eth1"]
    T["minsh"] = T[[q + "sharpe" for q in P]].min(axis=1); T["avgsh"] = T[[q + "sharpe" for q in P]].mean(axis=1)
    T["minwin"] = T[[q + "win" for q in P]].min(axis=1); T["N"] = T[[q + "n" for q in P]].sum(axis=1); T["maxdd"] = T[[q + "dd" for q in P]].min(axis=1)
    T["allpf"] = T[[q + "pf" for q in P]].min(axis=1)
    c = ["K", "ls", "pb", "sl", "tp", "trail", "ex", "minsh", "avgsh", "minwin", "allpf", "N", "maxdd"]
    print("=====", tf, "share of settings with profit in every period: %.3f" % (T[[q + "cagr" for q in P]].min(axis=1) > 0).mean(), " median avg sharpe %.2f" % T.avgsh.median())
    for by in ("ls", "pb", "K", "sl", "tp", "trail", "ex"): print(by, T.groupby(by).avgsh.mean().round(2).to_dict(), "min:", T.groupby(by).minsh.mean().round(2).to_dict())
    print(T.sort_values("minsh", ascending=False)[c].head(12).round(2).to_string())
    print("highest win rate with N>=150 and profitable everywhere:"); print(T[(T.N >= 150) & (T.allpf > 1.05)].sort_values("minwin", ascending=False)[c].head(10).round(2).to_string())
