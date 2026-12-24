"""BOS breakout rules, identical to research/smc/eng.c (type 1, filter 3, swing 10). Uses CLOSED candles only."""
import math

N, MINBARS = 10, 900          # swing = 10 candles each side; no signals before the averages have settled
RMIN, RMAX = .002, .15        # allowed stop distance


def scan(O, H, L, C, V):
    """-> per closed candle: dict(side, stop) setup or None, trailing-stop levels, and the state after the last candle."""
    atr, ema, va, sh, sl = 0., C[0], V[0], None, None
    shi = sli = -1; shb = slb = True; setups = [None]; trail = [(None, None)]
    for t in range(1, len(C)):
        tr = max(H[t] - L[t], abs(H[t] - C[t-1]), abs(L[t] - C[t-1])); atr = tr if t < 15 else atr + (tr - atr) / 14
        ema += (C[t] - ema) * 2 / 801; vr = V[t] / (va + 1e-12); va += (V[t] - va) / 50
        p = t - N
        if p >= N:
            if all(H[i] < H[p] for i in range(p - N, t + 1) if i != p): sh, shi = H[p], p; shb = any(C[i] > sh for i in range(p + 1, t))
            if all(L[i] > L[p] for i in range(p - N, t + 1) if i != p): sl, sli = L[p], p; slb = any(C[i] < sl for i in range(p + 1, t))
        trail.append((sl - .1 * atr if sl is not None and sl < C[t] else None, sh + .1 * atr if sh is not None and sh > C[t] else None))
        up, dn, s = (not shb and C[t] > sh), (not slb and C[t] < sl), None
        if t > MINBARS and (up or dn):
            side = 1 if up else -1
            leg = min(L[shi:t+1]) if up else max(H[sli:t+1])
            if (C[t] >= ema if up else C[t] <= ema) and vr >= 1.5: s = dict(side=side, stop=leg - side * .1 * atr, level=sh if up else sl, vr=vr)
        setups.append(s)
        if up: shb = True
        if dn: slb = True
    st = dict(close=C[-1], ema=ema, atr=atr, vol_need=1.5 * va, trend=1 if C[-1] >= ema else -1,
              up=None if shb or sh is None else sh, dn=None if slb or sl is None else sl)
    if st["up"]: st["up_stop"] = min(L[shi:]) - .1 * atr
    if st["dn"]: st["dn_stop"] = max(H[sli:]) + .1 * atr
    return setups, trail, st


def valid(side, entry, stop):
    r = (entry - stop) * side / entry
    return r if RMIN < r < RMAX and math.isfinite(r) else None
