"""Wide strategy search with a sealed final exam. Choose on data to 31 Dec 2024 only; 2025-2026 is the exam.
Daily universe = every Binance USDT coin incl. delisted, point-in-time; costs 0.10% per side + funding. PAPER research only."""
import sys, os, itertools, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D + "/../goal10x")
from lab import C, O, Q, R, P, rk, liq, vol, age, FD, H, COST
cols = C.columns; ix = C.index; NF = len(ix)
FU = pd.DataFrame(.0003, ix, cols)
for c in FD:
    if c + "#0" in FU: FU[c + "#0"] = FD[c].reindex(ix).shift(-1).fillna(.0003)
Rn = R.fillna(0).values; Fn = FU.values; av = vol.values * 365 ** .5; OUT = {}; Wkeep = {}
cl, hi, lo = C, P["high"], P["low"]


def net(W, cost=COST):
    W = np.nan_to_num(W, nan=0., posinf=0, neginf=0); t = np.abs(np.diff(W, axis=0, prepend=np.zeros((1, W.shape[1])))).sum(1)
    return pd.Series((W * Rn).sum(1) - t * cost - (W * Fn).sum(1), ix).iloc[:-2]


def add(fam, name, W, smooth=1):
    W = np.nan_to_num(np.asarray(W, float), posinf=0, neginf=0)
    if smooth > 1:
        c = np.cumsum(W, 0); c[smooth:] -= c[:-smooth].copy(); W = c / smooth
    OUT[(fam, name)] = net(W)


mask = {n: (rk <= n).values for n in (1, 2, 5, 10, 20, 30, 50)}
mom = {k: (cl / cl.shift(k) - 1) for k in (1, 2, 3, 5, 7, 10, 14, 20, 28, 40, 60, 90, 120, 180)}
btc = cl["BTC#0"]; bull = {k: (btc > btc.rolling(k).mean()).values[:, None] for k in (50, 100, 200)}


def scale(s, n, tv=.3, cap=1.5):
    W = np.nan_to_num(np.where(mask[n], s / av, 0)) * tv / n * (2 if n > 2 else 1); g = np.abs(W).sum(1, keepdims=True); return W * np.minimum(1, cap / np.maximum(g, 1e-9))


# 1 trend following
sets = {"fast": (5, 10, 20), "mid": (10, 20, 40), "slow": (20, 40, 90), "vslow": (60, 120, 180), "all": (10, 20, 40, 90, 180)}
for (sn, L), n, ls in itertools.product(sets.items(), (1, 2, 5, 10, 20, 30, 50), ("long", "longshort")):
    s = sum(np.sign(mom[k].values) for k in L) / len(L); s = np.clip(s, 0, 1) if ls == "long" else s; add("trend", f"{sn} top{n} {ls}", scale(s, n))
# 2 breakout (Donchian)
for k, x, n, ls in itertools.product((10, 20, 40, 80), (.5, 1), (1, 5, 10, 30), ("long", "longshort")):
    up = (cl >= cl.rolling(k).max()); dn = (cl <= cl.rolling(k).min()); e = max(2, int(k * x / 2)); xu = (cl <= cl.rolling(e).min()); xd = (cl >= cl.rolling(e).max())
    a = pd.DataFrame(np.where(up, 1., np.where(xu, 0., np.nan)), ix, cols).ffill().fillna(0); b = pd.DataFrame(np.where(dn, 1., np.where(xd, 0., np.nan)), ix, cols).ffill().fillna(0)
    add("breakout", f"{k}/{e} top{n} {ls}", scale(a.values - (b.values if ls != "long" else 0), n))
# 3 cross-sectional ranks


def xs(sig, n, k, ls):
    m = pd.DataFrame(np.where(mask[n], sig, np.nan), ix, cols); a, b = m.rank(axis=1, ascending=False).values, m.rank(axis=1).values; ok = (m.notna().sum(axis=1).values >= 2 * k)[:, None]
    w = np.where(a <= k, .5 / k, 0) - (np.where(b <= k, .5 / k, 0) if ls else 0); return np.where(ok, w, 0)


dv = cl.pct_change(fill_method=None)
feats = {f"mom{k}": mom[k].values for k in (3, 7, 14, 28, 60, 90)}; feats.update({f"rev{k}": -mom[k].values for k in (1, 2, 3, 5)})
feats.update({"lowvol": -vol.values, "volsurge": (Q.rolling(5).mean() / Q.rolling(60).mean()).values, "volfade": -(Q.rolling(5).mean() / Q.rolling(60).mean()).values, "old": age.values.astype(float),
              "max7(lottery short)": -dv.rolling(7).max().values, "near60high": (cl / cl.rolling(60).max()).values, "riskadj28": (mom[28] / vol).values, "resid": (dv - dv.mean(axis=1).values[:, None]).rolling(14).sum().values,
              "skew": -dv.rolling(30).skew().values})
for (fn, s), n, k, hold, ls in itertools.product(feats.items(), (20, 50), (3, 5), (1, 7), (0, 1)): add("ranking", f"{fn} top{n} k{k} hold{hold} {'LS' if ls else 'long'}", xs(s, n, k, ls), hold)
# 4 long BTC / short alts, short new listings
ba = cols.get_loc("BTC#0")
for n, h in itertools.product((10, 20, 30, 50), (.5, 1)):
    for rg in (None, 50, 200):
        W = -(mask[n] / np.maximum(1, mask[n].sum(1, keepdims=True))) * h; W[:, ba] += h; W = W if rg is None else W * ~bull[rg]; add("btc-vs-alts", f"top{n} x{h} {'always' if rg is None else f'BTC<MA{rg}'}", W, 7)
for a, b in ((3, 30), (7, 60), (14, 90), (30, 180)):
    m = ((age >= a) & (age <= b) & (Q > 2e6)).values
    for hedge in (0, 1): W = -(m / np.maximum(10, m.sum(1, keepdims=True))) * .5; W[:, ba] += hedge * -W.sum(1); add("short-new-coins", f"age{a}-{b} {'BTC hedged' if hedge else ''}", W, 3)
# 5 dips in an uptrend / RSI on majors
for k, z, n, rg in itertools.product((2, 3, 5), (1., 1.5, 2.), (1, 5, 10, 30), (None, 100, 200)):
    s = ((mom[k] / (vol * k ** .5)).values < -z).astype(float); s = s if rg is None else s * bull[rg]; add("buy-dip", f"{k}d<-{z}sd top{n} {'any' if rg is None else f'BTC>MA{rg}'}", np.where(mask[n], s, 0) / max(1, n) * 1.0, 3)
# 6 weekday / month-day on BTC
for w in range(7): W = np.zeros(C.shape); W[ix.weekday == w, ba] = 1; add("weekday", f"BTC long day{w}", W); W = -W; add("weekday", f"BTC short day{w}", W)
# 7 funding
fd = FD.reindex(ix)
for q in (1, 3, 7, 14):
    f_ = fd.rolling(q).mean()
    for k in (1, 2, 3):
        a, b = f_.rank(axis=1), f_.rank(axis=1, ascending=False); w = pd.DataFrame(0., ix, cols)
        for c in FD: w[c + "#0"] = ((a[c] <= k) * .5 / k - (b[c] <= k) * .5 / k).values
        add("funding-ranking", f"{q}d k{k}", w.values, 3)
for cset, nm in ((["BTC"], "BTC"), (["BTC", "ETH"], "BTC+ETH"), (list(FD.columns), "10 coins")):
    for thr in (None, 0, .0002, .0004):
        s = fd[cset].rolling(3).mean(); on = (s > thr).astype(float) if thr is not None else s.notna().astype(float)
        nxt = fd[cset].shift(-1).fillna(0); t = on.diff().abs().fillna(0); OUT[("funding-carry (hedged)", f"{nm} {'always' if thr is None else f'only>{thr}'}")] = ((on * nxt).mean(axis=1) * .5 - t.mean(axis=1) * .5 * .003).iloc[:-2]
# 8 BTC/ETH hourly rules
for coin in ("btc", "eth"):
    h = pd.read_csv(f"{H}/binance_{coin}usdt.csv.gz"); h.index = pd.to_datetime(h.ts, unit="s", utc=True); o = h.open.values; c = h.close; r1 = np.r_[o[1:] / o[:-1] - 1, 0]; S = {}
    for a, b in ((6, 24), (12, 48), (24, 96), (24, 168), (48, 240), (96, 480), (168, 720)): S[f"MA {a}/{b}"] = np.sign(c.rolling(a).mean() - c.rolling(b).mean()).values
    for k in (24, 48, 96, 168, 336, 720): S[f"breakout {k}h"] = pd.Series(np.where(c >= c.rolling(k).max(), 1., np.where(c <= c.rolling(k).min(), -1., np.nan))).ffill().values
    sd = c.pct_change().rolling(168).std()
    for k, z in itertools.product((1, 4, 12, 24), (2, 3)):
        m = c.pct_change(k) / (sd * k ** .5); S[f"fade {k}h {z}sd"] = pd.Series(-np.sign(m) * (m.abs() > z)).rolling(max(k, 4)).mean().values
    for k, w in ((14, 25), (14, 30), (2, 10)):
        d_ = c.diff(); up = d_.clip(lower=0).ewm(alpha=1 / k).mean(); dn = (-d_.clip(upper=0)).ewm(alpha=1 / k).mean(); rs = 100 * up / (up + dn); S[f"RSI{k} {w}"] = pd.Series(np.where(rs < w, 1., np.where(rs > 100 - w, -1., np.where((rs > 45) & (rs < 55), 0., np.nan)))).ffill().values
    for hh in range(0, 24, 2): S[f"hours {hh}-{hh+2}"] = np.isin(h.index.hour, (hh, hh + 1)).astype(float); 
    for n_, s in S.items():
        for mode in ("LS", "long"):
            if n_.startswith("hours") and mode == "LS": continue
            p = np.nan_to_num(np.r_[0, s[:-1]] if not n_.startswith("hours") else s); p = np.clip(p, 0, 1) if mode == "long" else p; q = p * r1 - np.abs(np.diff(p, prepend=0)) * .0007 - p * .0001 / 8
            OUT[(f"hourly {coin}", f"{n_} {mode}")] = pd.Series(q, h.index).groupby(h.index.floor("1D")).sum().reindex(ix).fillna(0).iloc[:-2]
A = pd.DataFrame(OUT)["2019":]; A.to_pickle("/tmp/A.pkl"); print("strategies", A.shape)
