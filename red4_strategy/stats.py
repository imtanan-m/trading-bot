"""Step 4 - statistics."""
import math
import numpy as np
from strategy import pnl


def wilson(w, n, z=1.96):
    if not n: return (np.nan, np.nan)
    p = w / n; d = 1 + z * z / n; m = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d; return m - h, m + h


def pval(w, n, p0):
    """two-sided test: is the win rate different from p0?"""
    return math.erfc(abs(w / n - p0) / math.sqrt(p0 * (1 - p0) / n) / math.sqrt(2)) if n else np.nan


def summary(t, prog="5-10-15-20-25", payout=.95):
    b, p = pnl(t, prog, payout); n, w = len(t), int(t.win.sum()); lo, hi = wilson(w, n); eq = np.cumsum(p); nseq = t.sequence.nunique()
    lose = int(((t.attempt == 5) & ~t.win).sum()); loss = -p[p < 0].sum(); x = (~t.win.values).astype(int); best = cur = 0
    for v in x: cur = cur + 1 if v else 0; best = max(best, cur)
    return dict(predictions=n, wins=w, losses=n - w, win_rate=w / n, ci_low=lo, ci_high=hi, loss_rate=1 - w / n, ev_per_prediction=p.mean(), sequences=nseq,
                ev_per_sequence=p.sum() / nseq, net_if_unlimited_money=p.sum(), net_per_dollar_staked=p.sum() / b.sum(), profit_factor=p[p > 0].sum() / loss if loss else np.nan,
                max_drawdown_unlimited=float((eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min()), five_loss_sequences=lose, five_loss_rate=lose / nseq,
                five_loss_expected=(1 - w / n) ** 5, longest_losing_streak=best)
