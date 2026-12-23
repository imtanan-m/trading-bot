"""Step 5 - does the candle edge survive the market's own settlement rule? And what happened in REAL recorded rounds?"""
import glob, gzip, json, os, sys
import numpy as np, pandas as pd
from clean_data import load, HERE
from stats import wilson, pval


def minute_avg(index):
    m = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{HERE}/data/binance_1m_avg_*.csv.gz"))]).drop_duplicates("ts").set_index("ts").avg
    t = index.astype("datetime64[s, UTC]").astype("int64").values
    return pd.Series(m.reindex(t - 60).values, index)      # average price in the 60 s BEFORE each 5-minute boundary


def proxy(d, k=1):
    """UP by the market rule: avg(last 60 s of the round) >= avg(60 s before the round starts)."""
    p = minute_avg(d.index); a, b = p.values, p.shift(-k).values
    return pd.Series(np.where(np.isnan(a) | np.isnan(b), np.nan, b >= a), d.index)


def recorded(folder):
    """Real Polymarket rounds recorded by our own recorder (branch pred-data): official result + UP ask for a $25 order, ~3 s after the open."""
    out = []
    for f in glob.glob(f"{folder}/rounds/*/*.json.gz"):
        r = json.load(gzip.open(f)); cost = None
        for q in r.get("snaps") or []:
            q = dict(zip(r["cols"], q))
            if q["tr"] <= 297:
                if q["tr"] > 285 and q["uasks"]:
                    need, sh = 25.0, 0.0
                    for px, sz in sorted(q["uasks"]):
                        x = min(need, px * sz); sh += x / px; need -= x
                        if need < 1e-9: break
                    cost = 25 / sh if need < 1e-9 else None
                break
        if r.get("result") in ("UP", "DOWN"): out.append((pd.Timestamp(r["start"], unit="s", tz="UTC"), r["result"] == "UP", cost))
    return pd.DataFrame(out, columns=["start", "up", "ask"]).set_index("start").sort_index()


def red_run(d):
    red = (d.close < d.open).values; run = np.zeros(len(d), int)
    for i in range(len(d)): run[i] = run[i - 1] + 1 if red[i] and i else int(red[i])
    return pd.Series(run, d.index).shift(1).fillna(0)       # known at the open of this candle
