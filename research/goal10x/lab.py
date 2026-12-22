"""Documented crypto edges on ALL Binance USDT coins (delisted included). Universe is point-in-time.
Signal on daily close t -> position earns open(t+1)->open(t+2). Test period 2022+ was not used to choose the family settings."""
import os, sys, numpy as np, pandas as pd
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(D, "..", ".."))
from engine.market import STABLE, is_stock_token
H = os.path.join(D, "..", "hist")
u = pd.read_csv(f"{H}/universe_1d.csv.gz"); u["base"] = u.sym.str[:-4]
bad = lambda b: b in STABLE or is_stock_token(b) or b.endswith(("UP", "DOWN", "BULL", "BEAR", "USD")) or b in {"EUR", "GBP", "AUD", "TRY", "BRL", "PAXG", "WBTC", "WBETH", "BETH", "XAUT", "USD1", "AEUR", "EURI", "BIDR", "UAH", "NGN", "RUB"}
u = u[~u.base.map(bad)]
# same ticker after a trading gap = different/redenominated coin (LUNA, COCOS...) -> new column
u = u.sort_values(["base", "day"]); g = u.groupby("base").day.diff().fillna(1); u["seg"] = (g > 1).groupby(u.base).cumsum(); u["id"] = u.base + "#" + u.seg.astype(str)
P = {c: u.pivot(index="day", columns="id", values=c) for c in ("open", "high", "low", "close", "qvol")}
ix = pd.to_datetime(P["open"].index, unit="D", utc=True)
for k in P: P[k].index = ix
O, C, Q = P["open"], P["close"], P["qvol"]
R = (O.shift(-2) / O.shift(-1) - 1)                       # return earned by a position decided at close t
last = O.shift(-1).notna() & O.shift(-2).isna(); R = R.where(~last, C.shift(-1) / O.shift(-1) - 1)   # delisting day: out at close
R = R.where(O.shift(-1).notna())
age = C.notna().cumsum(); liq = Q.rolling(30, min_periods=20).median()
vol = C.pct_change(fill_method=None).rolling(30, min_periods=20).std()
rk = liq.where((age >= 60) & (vol > .005)).rank(axis=1, ascending=False)
f = pd.read_csv(f"{H}/funding.csv.gz"); f["d"] = pd.to_datetime(f.ts, unit="s", utc=True).dt.floor("1D"); FD = f.pivot_table(index="d", columns="coin", values="rate", aggfunc="sum")
COST = .0010                                              # per side (futures fee .05% + slippage .05%)


def pnl(W, cost=COST):
    W = W.fillna(0.0)
    fund = pd.DataFrame(0.0, W.index, W.columns)
    for c in FD: 
        if c + "#0" in fund: fund[c + "#0"] = FD[c].reindex(W.index).shift(-1).fillna(0.0001 * 3)
    other = [c for c in fund if c.split("#")[0] not in FD]; fund[other] = 0.0001 * 3    # assume the usual 0.01%/8h
    gross = (W * R.reindex(columns=W.columns).fillna(0)).sum(axis=1); turn = (W - W.shift().fillna(0)).abs().sum(axis=1)
    return (gross - turn * cost - (W * fund).sum(axis=1)).iloc[:-2]


def st(r):
    e = (1 + r).cumprod(); y = len(r) / 365
    m = e.resample("30D").last().pct_change().dropna()
    return dict(CAGR=(e.iloc[-1] ** (1 / y) - 1) * 100, DD=(e / e.cummax() - 1).min() * 100, Sh=r.mean() / r.std() * 365 ** .5 if r.std() else 0, best30=m.max() * 100, worst30=m.min() * 100, posM=(m > 0).mean() * 100)


def trend(N, ls, look=(10, 20, 40, 80), tv=.30, cap=1.5):
    s = sum(np.sign(C / C.shift(k) - 1) for k in look) / len(look)
    if not ls: s = s.clip(lower=0)
    W = s.where(rk <= N) / (vol * 365 ** .5)
    W = W * tv / N * 2.0                                   # rough diversification factor
    return W.mul((cap / W.abs().sum(axis=1)).clip(upper=1), axis=0)


def xs(N, look, k, hold=7, ls=True):
    m = (C / C.shift(look) - 1).where(rk <= N); a, b = m.rank(axis=1, ascending=False), m.rank(axis=1)
    W = (a <= k) * .5 / k - ((b <= k) * .5 / k if ls else 0)
    W = W[m.notna().sum(axis=1) >= 2 * k].reindex(W.index).fillna(0)
    return sum(W.shift(i) for i in range(hold)) / hold     # staggered weekly rebalancing


S = {"BTC hold": pd.DataFrame({"BTC#0": 1.0}, C.index),
     "Trend top10 long-only": trend(10, 0), "Trend top30 long-only": trend(30, 0), "Trend top10 long/short": trend(10, 1), "Trend top30 long/short": trend(30, 1),
     "XS momentum 7d": xs(30, 7, 5), "XS momentum 14d": xs(30, 14, 5), "XS momentum 28d": xs(30, 28, 5), "XS reversal 1d": -xs(30, 1, 5, 1), "XS reversal 3d": -xs(30, 3, 5, 3)}
RET = {k: pnl(W) for k, W in S.items()}
# carry: long spot + short perp BTC/ETH (needs 2 legs: capital split 1/2 spot, 1/2 margin => funding earned on half)
ca = FD[["BTC", "ETH"]].mean(axis=1) * .5; ca.iloc[0] -= .003; RET["Funding carry BTC+ETH"] = ca
# 21:00-23:00 UTC effect on BTC (hourly)
h = pd.read_csv(f"{H}/binance_btcusdt.csv.gz"); h.index = pd.to_datetime(h.ts, unit="s", utc=True); a, b = h.open[h.index.hour == 21], h.open[h.index.hour == 23]
a.index, b.index = a.index.floor("1D"), b.index.floor("1D"); sr = (b / a - 1).dropna(); RET["BTC 21-23h (no fee)"] = sr; RET["BTC 21-23h (with fee)"] = sr - 2 * COST
if __name__ == "__main__":
    print("coins", C.shape[1], C.index[0].date(), C.index[-1].date(), "| extreme daily returns >+300%:", int((R > 3).sum().sum()))
    for a, b in (("2019-01-01", "2021-12-31"), ("2022-01-01", "2026-12-31")):
        print("=====", a, b); print(pd.DataFrame({k: st(r[a:b]) for k, r in RET.items() if len(r[a:b]) > 200}).T.round(2).to_string())
    mix = pd.concat([RET["Trend top30 long/short"], RET["XS momentum 14d"], RET["XS momentum 28d"]], axis=1)
    print("yearly %"); print(pd.DataFrame({k: ((1 + r).groupby(r.index.year).prod() - 1) * 100 for k, r in RET.items()}).round(0).to_string())
    pd.to_pickle(RET, "/tmp/RET.pkl")
