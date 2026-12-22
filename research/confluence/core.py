"""Confluence ("many confirmations") strategy: indicators, score, C backtester wrapper, metrics."""
import ctypes, os
import numpy as np, pandas as pd
D = os.path.dirname(os.path.abspath(__file__))
_l = ctypes.CDLL(os.path.join(D, "bt.so"))
dp, ip = np.ctypeslib.ndpointer(np.float64), np.ctypeslib.ndpointer(np.int32)
_l.run.argtypes = [ctypes.c_int, dp, dp, dp, dp, dp, ip, ip] + [ctypes.c_int] * 3 + [ctypes.c_double] * 3 + [ctypes.c_int] + \
                  [ctypes.c_double] * 3 + [ctypes.c_int] * 2 + [dp, ip, ip, ip, dp, ctypes.c_int]
COST = 0.0015     # each side: 0.10% fee + 0.05% slippage
NAMES = ["EMA200", "EMA50>200", "MACD", "RSI>50", "Supertrend", "ADX/DI", "Donchian55", "Ichimoku", "Daily EMA50", "OBV", "ROC90"]


def load(name, tf="1h"):
    d = pd.read_csv(os.path.join(D, "..", "hist", name + ".csv.gz"))
    d.index = pd.to_datetime(d.ts, unit="s", utc=True)
    d = d.drop(columns="ts").astype(float)
    if tf != "1h":
        d = d.resample(tf).agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    return d


def ema(s, n): return s.ewm(span=n, adjust=False, min_periods=n).mean()
def rma(s, n): return s.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def features(d):
    o, h, l, c, v = d.open, d.high, d.low, d.close, d.volume
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = rma(tr, 14)
    f = {}
    e200, e50 = ema(c, 200), ema(c, 50)
    f["EMA200"] = np.sign(c - e200)
    f["EMA50>200"] = np.sign(e50 - e200)
    m = ema(c, 12) - ema(c, 26)
    f["MACD"] = np.sign(m - m.ewm(span=9, adjust=False).mean())
    def rsi(n):
        x = c.diff(); return 100 - 100 / (1 + rma(x.clip(lower=0), n) / rma(-x.clip(upper=0), n))
    r14 = rsi(14)
    f["RSI>50"] = np.sign(r14 - 50)
    # supertrend 10,3
    a10 = rma(tr, 10).values; mid = ((h + l) / 2).values; cv = c.values
    ub, lb, st = mid + 3 * a10, mid - 3 * a10, np.zeros(len(c))
    fu, fl, s = np.nan, np.nan, 1
    for i in range(len(cv)):
        if np.isnan(a10[i]): continue
        if np.isnan(fu): fu, fl = ub[i], lb[i]
        else:
            fu = ub[i] if ub[i] < fu or cv[i - 1] > fu else fu
            fl = lb[i] if lb[i] > fl or cv[i - 1] < fl else fl
        if cv[i] > fu: s = 1
        elif cv[i] < fl: s = -1
        st[i] = s
    f["Supertrend"] = pd.Series(st, c.index)
    up, dn = h.diff(), -l.diff()
    pdm, ndm = up.where((up > dn) & (up > 0), 0.0), dn.where((dn > up) & (dn > 0), 0.0)
    pdi, ndi = 100 * rma(pdm, 14) / atr, 100 * rma(ndm, 14) / atr
    adx = rma(100 * (pdi - ndi).abs() / (pdi + ndi), 14)
    f["ADX/DI"] = np.sign(pdi - ndi).where(adx > 20, 0)
    hh, ll = h.rolling(55).max().shift(), l.rolling(55).min().shift()
    x = pd.Series(np.where(c > hh, 1.0, np.where(c < ll, -1.0, np.nan)), c.index).ffill()
    f["Donchian55"] = x
    ten, kij = (h.rolling(9).max() + l.rolling(9).min()) / 2, (h.rolling(26).max() + l.rolling(26).min()) / 2
    sa, sb = ((ten + kij) / 2).shift(26), ((h.rolling(52).max() + l.rolling(52).min()) / 2).shift(26)
    top, bot = np.maximum(sa, sb), np.minimum(sa, sb)
    f["Ichimoku"] = pd.Series(np.where(c > top, 1.0, np.where(c < bot, -1.0, 0.0)), c.index)
    day = c.resample("1D").last().dropna(); de = np.sign(day - ema(day, 50)).shift()   # only finished days
    f["Daily EMA50"] = de.reindex(c.index, method="ffill")
    obv = (np.sign(c.diff()).fillna(0) * v).cumsum()
    f["OBV"] = np.sign(obv - ema(obv, 50))
    f["ROC90"] = np.sign(c - c.shift(90))
    F = pd.DataFrame(f)[NAMES].fillna(0)
    ready = de.reindex(c.index, method="ffill").notna() & e200.notna()
    F[~ready] = 0
    r3 = rsi(3)      # pullback trigger: short-term dip inside the trend
    trig = np.where(r3 < 20, 1, np.where(r3 > 80, -1, 0)).astype(np.int32)
    return dict(d=d, F=F, score=F.sum(axis=1).astype(np.int32).values.copy(), trig=trig,
                atr=atr.fillna(0).values.copy(), hours=(c.index[1] - c.index[0]).total_seconds() / 3600)


def run(X, p, t0=None, t1=None, cost=COST, score=None):
    d = X["d"]; n = len(d); ix = d.index
    i0 = 1 if t0 is None else max(1, ix.searchsorted(pd.Timestamp(t0, tz="UTC")))
    i1 = n if t1 is None else ix.searchsorted(pd.Timestamp(t1, tz="UTC"))
    M = 40000
    eq = np.ones(n); te, tx, ts = (np.zeros(M, np.int32) for _ in range(3)); tr = np.zeros(M)
    A = [d[k].values.copy() for k in ("open", "high", "low", "close")]
    k = _l.run(n, *A, X["atr"], X["score"] if score is None else score, X["trig"], p["K"], p["ls"], p["pb"], p["sl"], p["tp"], p["trail"], p["ex"],
               cost, 0.0001 * X["hours"] / 8, p.get("risk", 0.0), i0, i1, eq, te, tx, ts, tr, M)
    k = min(k, M)
    return dict(eq=pd.Series(eq[i0:i1], ix[i0:i1]), te=te[:k], tx=tx[:k], ts=ts[:k], tr=tr[:k], ix=ix)


def stats(R):
    e, t = R["eq"], R["tr"]
    yrs = (e.index[-1] - e.index[0]).days / 365.25
    dd = float((e / e.cummax() - 1).min()); tot = float(e.iloc[-1])
    cagr = tot ** (1 / yrs) - 1 if tot > 0 else -1
    dr = e.resample("1D").last().pct_change().dropna()
    g, b = t[t > 0].sum(), -t[t < 0].sum()
    return dict(n=len(t), win=float((t > 0).mean()) if len(t) else 0, mult=tot, cagr=cagr, dd=dd, pf=g / b if b > 0 else 99,
                sharpe=float(dr.mean() / dr.std() * 365 ** .5) if dr.std() > 0 else 0, avg=float(t.mean()) if len(t) else 0)
