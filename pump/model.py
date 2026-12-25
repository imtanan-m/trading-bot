"""Pump chance of a brand-new Solana coin, learned from the recorded random sample (branch meme-data).
Target: price doubles (with real volume behind it) within 6 h, measured from 60 s after we first saw the coin."""
import calendar, glob, gzip, json, time

import numpy as np

FEATS = ["reserve", "fdv", "buys_m5", "sells_m5", "buyers_m5", "sellers_m5", "vol_m5", "chg_m5", "age", "pump", "swap", "dev", "gt"]
HOLD, STAKE = 6 * 3600, 10.


def num(x):
    try: return float(x)
    except (TypeError, ValueError): return np.nan


def feats(p):
    i = p.get("info") or {}
    try: age = p["seen"] - calendar.timegm(time.strptime(p["created"], "%Y-%m-%dT%H:%M:%SZ"))
    except (KeyError, TypeError, ValueError): age = np.nan
    d = dict(p, age=age, pump=p.get("dex") == "pump-fun", swap=p.get("dex") == "pumpswap", dev=i.get("developer_holding_percentage"), gt=i.get("gt_score"), reserve=p.get("reserve") or 0)
    return [num(d.get(k)) for k in FEATS]


def doubled(p, delay=60):
    """-> 1/0, or None when there was no price to buy at."""
    c, t = p.get("candles") or [], p["seen"] + delay
    done = [k for k in c if k[0] + 60 <= t]; nx = next((k for k in c if k[0] >= t), None)
    px = nx[1] if nx and nx[0] <= t + 120 else done[-1][4] if done else c[0][4] if c else 0
    if px <= 0: return None
    prev = px
    for k in c:
        if t <= k[0] <= t + HOLD:
            if k[5] >= 2 * STAKE and k[2] >= 2 * px and k[2] <= 100 * max(min(k[1], 100 * prev), prev): return 1
            prev = k[4]
    return 0


def load(folder):
    P = {}
    for f in glob.glob(f"{folder}/pools/*/*.jsonl.gz"):
        for line in gzip.open(f, "rt"): p = json.loads(line); P[p["id"]] = p
    return sorted(P.values(), key=lambda p: p["seen"])


def new_model():
    from sklearn.ensemble import HistGradientBoostingClassifier as G
    return G(max_iter=120, learning_rate=.05, max_leaf_nodes=6, min_samples_leaf=50, l2_regularization=20, random_state=0)


def train(pools):
    """-> model, facts. The score limits come from out-of-fold scores, i.e. from coins the model had not seen."""
    d = [(feats(p), y) for p in pools if (y := doubled(p)) is not None]; X = np.array([a for a, _ in d]); y = np.array([b for _, b in d]); s = np.zeros(len(y)); h = np.array_split(np.arange(len(y)), 5)
    for k in range(5): tr = np.concatenate([h[j] for j in range(5) if j != k]); s[h[k]] = new_model().fit(X[tr], y[tr]).predict_proba(X[h[k]])[:, 1]
    lim = float(np.quantile(s, .99)); top = s >= lim
    return new_model().fit(X, y), dict(coins=len(y), base=float(y.mean()), limit=lim, pre=float(np.quantile(s, .95)), top_n=int(top.sum()), top_hit=float(y[top].mean()))
