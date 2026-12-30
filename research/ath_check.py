"""Does a quiet-base breakout work better near the all-time high or far below it? (history = Binance spot since listing)"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pump_research as P
from engine import market
from engine.pump import FEATURES, features
btc = market.history("BTC/USDT", "1d", "2017-08-17"); R = []; now = []
for c in P.all_usdt_coins():
    try: d = market.history(c, "1d", "2017-08-17")
    except Exception as e: print("skip", c, repr(e)[:60]); continue
    if len(d) < 120: continue
    f = features(d, btc); ath = d["high"].cummax(); f["below"] = d["close"] / ath - 1; f["low1y"] = d["close"] / d["low"].rolling(365, min_periods=60).min() - 1
    x = pd.concat([f, P.labels(d)], axis=1); x["coin"] = c; x["px"] = d["close"]
    if c == "JST/USDT": print("JST ATH", d["high"].max(), d["high"].idxmax(), "1y ago", d["close"].iloc[-366], "1y low", d["low"].iloc[-365:].min(), "last", d["close"].iloc[-1], "\n", d["close"].resample("ME").last().tail(14).to_string())
    x = x[(x["qvol30"] >= 2e5)]; R.append(x[x.index >= pd.Timestamp("2019-01-01", tz="UTC")]); now.append(x.tail(4))
D = pd.concat(R); F = D.dropna(subset=["max30", "close30"] + FEATURES)
def show(n, m):
    z = F[m]
    if len(z) < 30: print(n, "n", len(z)); return
    by = z.groupby(z.index.to_period("Q"))["close30"].mean(); print(f"{n:42s} n {len(z):6d} coins {z.coin.nunique():4d} +50% {100*(z.max30>=.5).mean():5.1f} avg30 {100*z.close30.mean():6.1f} med {100*z.close30.median():6.1f} win {100*(z.close30>0).mean():5.1f} quarters+ {(by>0).mean():.2f}")
q = (F.range30 <= .35) & (F.brk60 >= 1)
for since in ("2019", "2023-06", "2025-06"):
    t = F.index >= pd.Timestamp(since, tz="UTC"); print("since", since); show("any coin-day", t); show("quiet base breakout, all", t & q)
    for a, b in ((-.1, .01), (-.3, -.1), (-.6, -.3), (-.85, -.6), (-1, -.85)): show(f"  breakout, {-b*100:.0f}..{-a*100:.0f}% below ATH", t & q & (F.below > a) & (F.below <= b))
    for lo, hi in ((0, .5), (.5, 1), (1, 2), (2, 99)): show(f"  breakout, {lo*100:.0f}..{hi*100:.0f}% above 1y low", t & q & (F.low1y >= lo) & (F.low1y < hi))
N = pd.concat(now); L = N[(N.range30 <= .35) & (N.brk60 >= 1)]
print("live breakouts last days\n", L[["coin", "px", "ret1", "ret30", "vspike", "below", "low1y", "qvol30"]].round(3).to_string())
