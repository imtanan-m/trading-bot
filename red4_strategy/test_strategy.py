"""Checks of the rules on hand-made candles. Run: python test_strategy.py"""
import numpy as np, pandas as pd
from strategy import attempts, bankroll


def mk(moves):
    p, o, c = 100.0, [], []
    for m in moves: o.append(p); p += m; c.append(p)
    ix = pd.date_range("2024-01-01", periods=len(o), freq="5min", tz="UTC")
    return pd.DataFrame(dict(open=o, high=np.maximum(o, c), low=np.minimum(o, c), close=c, volume=1.0), ix)


t = attempts(mk([-1] * 4 + [1] + [1] * 5)); assert len(t) == 1 and t.ei[0] == 4 and t.win[0]                       # enters only after the 4th red has closed
t = attempts(mk([-1] * 3 + [1, -1, -1, 1])); assert len(t) == 0                                                        # 3 reds: no trade
t = attempts(mk([-1] * 9 + [1] * 3)); assert len(t) == 5 and not t.win.any()                                           # five losses, sequence stops
r, dead = bankroll(t, "5-10-15-20-25", .95); assert r.stake.tolist() == [5, 10, 15, 20, 25] and r.balance.iloc[-1] == 25 and not dead
t = attempts(mk([-1] * 6 + [1] + [1] * 4)); assert t.attempt.tolist() == [1, 2, 3] and t.win.tolist() == [False, False, True]
assert abs(bankroll(t, "5-10-15-20-25", .95)[0].pnl.sum() - (-5 - 10 + 15 * .95)) < 1e-9
t = attempts(mk([-1] * 4 + [1] + [-1] * 3 + [1])); assert len(t) == 1                                                  # after a win 4 NEW reds are needed
d = mk([-1] * 4 + [1] * 4); d.iloc[4] = np.nan; assert len(attempts(d)) == 0                                           # missing candle: no trade
t = attempts(mk([-1] * 4 + [-1, 3, 1]), k=2); assert t.win[0] and t.si[0] - t.ei[0] == 1                               # 10-minute duration
r, dead = bankroll(attempts(mk(([-1] * 9 + [1] * 2) * 4)), "5-10-15-20-25", .95); assert dead and r.balance.min() >= 0 # never negative
print("all rule checks passed")
