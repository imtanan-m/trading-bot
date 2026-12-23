"""Step 3 - strategy rules and bankroll. No look-ahead: a signal uses only CLOSED candles, entry is the OPEN of a later candle.
Settlement: UP wins if close(settlement candle) >= open(entry candle) (tie = UP, as in the prediction-market rules)."""
import numpy as np, pandas as pd
PROG = {"5-10-15-20-25": [5, 10, 15, 20, 25], "fixed 5": [5, 5, 5, 5, 5], "5-10-20-40-80": [5, 10, 20, 40, 80]}
PAYOUTS = [0.80, 0.90, 0.95, 1.00]


def attempts(d, reds=4, k=1, delay=0, tie_up=True, max_att=5, settle=None):
    """All attempts of all non-overlapping sequences, ignoring money. k = duration in candles, delay = candles waited after the signal.
    settle: optional array of 1/0/nan per entry candle that replaces the candle rule (used for the 60-second-average rule)."""
    o, c = d.open.values, d.close.values; n = len(o); ok = ~np.isnan(o); red = np.zeros(n, bool); red[ok] = c[ok] < o[ok]
    out = []; i = run = seq = 0
    while i < n:
        run = run + 1 if red[i] else 0; i += 1
        if run < reds: continue
        e = i + delay; run = 0                      # entry candle; the count starts fresh after the sequence
        for a in range(max_att):
            s = e + k - 1
            if s >= n or not (ok[e:s + 1].all()) or (settle is not None and np.isnan(settle[e])): break          # data hole: attempt is void, sequence dropped here
            win = bool(settle[e]) if settle is not None else (c[s] >= o[e] if tie_up else c[s] > o[e])
            out.append((seq, a + 1, e, s, o[e], c[s], win)); e = s + 1
            if win: break
        seq += 1; i = max(i, e)
    t = pd.DataFrame(out, columns=["sequence", "attempt", "ei", "si", "entry_price", "settle_price", "win"]).astype({"ei": int, "si": int, "win": bool})
    t["entry_time"] = d.index[t.ei]; t["settle_time"] = d.index[t.si] + pd.Timedelta(minutes=5); t["ret_bps"] = (t.settle_price / t.entry_price - 1) * 1e4
    return t


def pnl(t, prog, payout):
    b = np.array(PROG[prog], float)[t.attempt.values - 1]
    return b, np.where(t.win.values, b * payout, -b)


def bankroll(t, prog, payout, start=100.0):
    """Real $100 account: a bet is never placed without enough money; the first impossible bet = bankroll depleted, account stops."""
    b, p = pnl(t, prog, payout); before = start + np.r_[0, np.cumsum(p)[:-1]]; bad = before < b
    m = int(bad.argmax()) if bad.any() else len(b)
    r = t.iloc[:m].copy(); r["stake"], r["stake_pct_of_start"], r["pnl"], r["balance"] = b[:m], b[:m] / start, p[:m], before[:m] + p[:m]
    return r, bool(bad.any())


def survival(t, prog, payout, days, start=100.0):
    """Open a fresh $100 account every Monday: how many are depleted within `days`?"""
    b, p = pnl(t, prog, payout); cum = np.r_[0, np.cumsum(p)]; et = t.entry_time.values.astype("datetime64[s]").astype("int64")
    first = t.attempt.values == 1; dead = tot = up = 0; ends = []; nb = []
    for s in range(int(et[0]) // 604800 * 604800 + 4 * 86400, int(et[-1]) - days * 86400, 604800):
        i = np.searchsorted(et, s)
        while i < len(first) and not first[i]: i += 1
        j = np.searchsorted(et, s + days * 86400); tot += 1
        bal = start + cum[i:j] - cum[i]; bad = bal < b[i:j]
        if bad.any(): m = int(bad.argmax()); dead += 1; nb.append(m); ends.append(bal[m])
        else: ends.append(start + cum[j] - cum[i])
    return dict(accounts=tot, depleted=dead / tot, in_profit=float(np.mean(np.array(ends) > start)), median_end=float(np.median(ends)), median_bets_to_depletion=float(np.median(nb)) if nb else None)
