"""What a brand-new Solana coin is worth buying for, learned from the recorded random sample (branch meme-data).
Target (since 26 Dec): the real result of the paper trade itself, rug pulls included. The first version learned "does it double?",
and so it picked creator-owned pools that double just as often as they are emptied (research/pumpfun/8_rug_cause.py)."""
import calendar, glob, gzip, json, time

import numpy as np

FEATS = ["reserve", "fdv", "buys_m5", "sells_m5", "buyers_m5", "sellers_m5", "vol_m5", "chg_m5", "age", "pump", "swap", "dev", "gt", "ratio"]
HOLD, STAKE = 1800, 10.


def num(x):
    try: return float(x)
    except (TypeError, ValueError): return np.nan


def feats(p):
    i = p.get("info") or {}
    try: age = p["seen"] - calendar.timegm(time.strptime(p["created"], "%Y-%m-%dT%H:%M:%SZ"))
    except (KeyError, TypeError, ValueError): age = np.nan
    d = dict(p, age=age, pump=p.get("dex") == "pump-fun", swap=p.get("dex") == "pumpswap", dev=i.get("developer_holding_percentage"), gt=i.get("gt_score"), reserve=p.get("reserve") or 0, ratio=(num(p.get("fdv")) / p["reserve"]) if p.get("reserve") else np.nan)   # market cap / liquidity: ~0.5 = the creator put the whole supply in his own pool
    return [num(d.get(k)) for k in FEATS]


def result(p, delay=60, tp=2.):
    """Honest paper result per $1: 2x counts only when the minute closes there with volume, an emptied pool is a total loss. None = no price."""
    c, t, res = p.get("candles") or [], p["seen"] + delay, p.get("reserve") or 0
    done = [k for k in c if k[0] + 60 <= t]; nx = next((k for k in c if k[0] >= t), None)
    px = nx[1] if nx and nx[0] <= t + 120 else done[-1][4] if done else 0
    if px <= 0: return None
    im = STAKE / (max(res, 1) / 2 + STAKE); net = lambda x: x * (1 - .015 - im) / (1.015 + im) - 1; prev = px
    for j, k in enumerate(c):
        if k[0] < t - 59: continue
        if k[0] > t + HOLD: break
        o, h, l, cl, v = k[1:6]; n = c[j + 1] if j + 1 < len(c) else None
        if h > 20 * prev: return net(0.)
        if cl >= tp * px and v >= 2 * STAKE and h <= 5 * max(prev, min(o, 5 * prev)) and (n is None or n[4] >= .5 * cl): return net(tp)
        if l <= .5 * px: return net(max(l / px, 0) if l <= .1 * px else min(.5, l / px))
        prev = cl
    return net(min(prev / px, tp))


def load(folder):
    P = {}
    for f in glob.glob(f"{folder}/pools/*/*.jsonl.gz"):
        for line in gzip.open(f, "rt"): p = json.loads(line); P[p["id"]] = p
    return sorted(P.values(), key=lambda p: p["seen"])


def new_model():
    from sklearn.ensemble import HistGradientBoostingRegressor as G
    return G(max_iter=120, learning_rate=.05, max_leaf_nodes=6, min_samples_leaf=40, l2_regularization=20, random_state=0)


def train(pools, min_res=5000):
    """-> model, facts. The limit comes from later coins scored by a model trained only on earlier ones."""
    d = [(feats(p), y) for p in pools if (p.get("reserve") or 0) >= min_res and (y := result(p)) is not None]; X = np.array([a for a, _ in d]); y = np.array([b for _, b in d]); s = np.full(len(y), np.nan); h = np.array_split(np.arange(len(y)), 5)
    for k in range(1, 5): tr = np.concatenate(h[:k]); s[h[k]] = new_model().fit(X[tr], y[tr]).predict(X[h[k]])
    ok = ~np.isnan(s); lim = float(np.quantile(s[ok], .97)); top = ok & (s >= lim)
    return new_model().fit(X, y), dict(coins=len(y), base=float(y.mean()), limit=lim, pre=float(np.quantile(s[ok], .85)), top_n=int(top.sum()), top_avg=float(y[top].mean()), top_se=float(y[top].std() / top.sum() ** .5))
