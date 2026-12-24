"""Ten classic tools, each says yes (1) or no (0) to a trade direction. Closed candles only."""
NAMES = ["RSI", "EMA 20/50/200", "Bollinger", "MACD", "ADX", "Bara chart trend", "Demand/supply zone", "Support/resistance", "Fibonacci", "VWAP"]


def ema(a, n):
    e, o = a[0], []
    for x in a: e += (x - e) * 2 / (n + 1); o.append(e)
    return o


def pivots(H, L, n=5):
    hi, lo = [], []
    for p in range(n, len(H) - n):
        if H[p] == max(H[p-n:p+n+1]): hi.append(p)
        if L[p] == min(L[p-n:p+n+1]): lo.append(p)
    return hi, lo


def votes(side, O, H, L, C, V, big, risk):
    """big = candles of the next bigger chart; risk = stop distance as a fraction. For shorts the chart is mirrored, so one set of rules serves both."""
    if side < 0: O, H, L, C = [-x for x in O], [-x for x in L], [-x for x in H], [-x for x in C]; big = [[-x for x in big[0]], [-x for x in big[2]], [-x for x in big[1]], [-x for x in big[3]], big[4]]
    c, n = C[-1], len(C); d = [C[i] - C[i-1] for i in range(1, n)]; u = g = tr = pd = nd = adx = 0.
    for i in range(1, n):
        x = d[i-1]; u += (max(x, 0) - u) / 14; g += (max(-x, 0) - g) / 14
        up, dn = H[i] - H[i-1], L[i-1] - L[i]; tr += (max(H[i] - L[i], abs(H[i] - C[i-1]), abs(L[i] - C[i-1])) - tr) / 14
        pd += ((up if up > dn and up > 0 else 0) - pd) / 14; nd += ((dn if dn > up and dn > 0 else 0) - nd) / 14; adx += (100 * abs(pd - nd) / (pd + nd + 1e-12) - adx) / 14
    rsi = 100 * u / (u + g + 1e-12); e20, e50, e200 = (ema(C, k)[-1] for k in (20, 50, 200)); m = [a - b for a, b in zip(ema(C, 12), ema(C, 26))]; hist = m[-1] - ema(m, 9)[-1]
    w = C[-20:]; mid = sum(w) / 20; sd = (sum((x - mid) ** 2 for x in w) / 20) ** .5
    hi, lo = pivots(H, L); j = min(range(max(0, n - 40), n), key=lambda i: L[i])          # start of the current move
    low = L[j]; r = abs(c) * risk
    # demand zone: the move started inside the last opposite candle before an earlier strong push
    zones = [(L[i], max(O[i], C[i])) for i in range(max(1, j - 300), j - 3) if C[i] < O[i] and max(C[i+1:i+4]) - C[i] > 2 * tr]
    zone = any(a - .2 * tr <= low <= b for a, b in zones)
    sup = any(abs(L[p] - low) <= .5 * tr for p in lo if j - 300 < p < j - 5)
    room = min([H[p] for p in hi if H[p] > c + .1 * tr and p > n - 400], default=c + 99 * r) - c
    top = max(H[max(0, j - 60):j + 1]); k = max(range(max(0, j - 60), j + 1), key=lambda i: H[i]); base = min(L[max(0, k - 100):k + 1]); ret = (top - low) / (top - base + 1e-12)
    vw = V[-120:]; tp = [(H[i] + L[i] + C[i]) / 3 for i in range(n - len(vw), n)]; vwap = sum(a * b for a, b in zip(tp, vw)) / (sum(vw) + 1e-12)
    b = big[3]; be = ema(b, 50) if b else [c]
    return dict(zip(NAMES, map(int, (50 < rsi < 80, e20 > e50 > e200, c > mid + sd, hist > 0, adx > 25 and pd > nd, bool(b) and b[-1] > be[-1] and be[-1] > be[max(-len(be), -6)],
                                     zone, sup or room >= 2 * r, .35 <= ret <= .7, c > vwap))))
