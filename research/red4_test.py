"""4 red 5-min rounds -> buy UP, $5/10/15/20/25. A) direction on all candles  B) REAL recorded books  C) assumed prices."""
import gzip, json, glob, sys, os, random, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pred import sim
L = gzip.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "hist/btc5m_dir.txt.gz"), "rt").read().split("\n"); t0, s = int(L[0]), L[1]
up = lambda ch: ch in "U="          # tie counts as Up (market rule: >=)
yr = lambda i: time.gmtime(t0 + 300 * i).tm_year
print("A) P(next up)")
for name, f in (("all", lambda y: True), ("2017-21", lambda y: y < 2022), ("2022-26", lambda y: y >= 2022), ("2026", lambda y: y == 2026)):
    o = []
    for n in range(0, 9):
        w = k = 0
        for i in range(n, len(s)):
            if s[i] == "." or not f(yr(i)) or s[i - n:i] != "D" * n: continue
            k += 1; w += up(s[i])
        o.append(f"{n}red {w / k * 100:.2f}% (n={k})")
    print(name, " | ".join(o))
BETS = [5, 10, 15, 20, 25]
def play(seq, price, fee, mode, start=100.0):
    """seq: list of (is_up, ask or None); mode 'cont' = keep buying UP next rounds until win; 'signal' = each attempt waits for a new 4-red signal"""
    bal, att, active, red = start, 0, False, 0; peak, dd, tr, wins, bust5 = start, 0, 0, 0, 0; per = []
    for u, ask in seq:
        if u is None: red = 0; active = False; continue
        go = (active or red >= 4) if mode == "cont" else red >= 4
        p = ask if price is None else price
        if go and p and p < 1:
            b = BETS[att]
            if bal < b * 1.03: return bal, tr, wins, dd, bust5, True, per
            sh = b / p; pnl = (sh if u else 0) - b - fee(p, sh); bal += pnl; tr += 1; wins += u; per.append((att, u, p, pnl))
            if u: att, active = 0, False
            else:
                att += 1; active = True
                if att == 5: att, active, bust5 = 0, False, bust5 + 1
            peak = max(peak, bal); dd = min(dd, bal - peak)
        red = 0 if u else red + 1
    return bal, tr, wins, dd, bust5, False, per
poly = lambda p, n: .05 * p * (1 - p) * n; pf = lambda p, n: .02 * min(p, 1 - p) * n; nofee = lambda p, n: 0.0
R = {}
for f in glob.glob("/tmp/pd/rounds/*/*.json.gz"):
    r = json.load(gzip.open(f)); a = None
    if r.get("result") in ("UP", "DOWN"):
        x = next((q for q in sim.snaps_of(r) if q["tr"] <= 297), None) if r.get("snaps") else None
        if x and x["tr"] > 280 and x["uasks"]:
            sp, sh, _ = sim.walk_asks(x["uasks"], 25); a = sp / sh if sh and sp > 24 else None
        R[r["start"]] = (r["result"] == "UP", a)
T = sorted(R); seq = [R.get(t, (None, None)) for t in range(T[0], T[-1] + 1, 300)]
print("B) REAL rounds", len(T), time.strftime("%d %b %H:%M", time.gmtime(T[0])), "->", time.strftime("%d %b %H:%M", time.gmtime(T[-1])), "UTC; mean ask at open", round(sum(a for _, a in R.values() if a) / sum(1 for _, a in R.values() if a), 4))
k = w = 0; asks = []
for i in range(4, len(seq)):
    if all(seq[j][0] is False for j in range(i - 4, i)) and seq[i][0] is not None: k += 1; w += seq[i][0]; asks.append(seq[i][1])
A = [a for a in asks if a]; print("after 4 down: n", k, "up", w, round(w / k * 100, 1), "% mean UP ask", round(sum(A) / len(A), 4))
for mode in ("cont", "signal"):
    for nm, fe in (("no fee", nofee), ("polymarket fee", poly), ("predict.fun fee 2%", pf)):
        b, tr, wi, dd, b5, broke, per = play(seq, None, fe, mode); print(mode, nm, f"balance {b:.2f} trades {tr} win {wi / max(1, tr) * 100:.1f}% maxDD {dd:.2f} five-loss {b5} broke {broke}", "flat$5 pnl", round(sum(q[3] * 5 / BETS[q[0]] for q in per), 2))
print("C) SIMULATED: real candle directions 2022+, assumed price at which UP is bought every time")
i0 = (1640995200 - t0) // 300; S2 = [(None if ch == "." else up(ch), 1) for ch in s[i0:]]
for p in (.4, .5, .505, .51, .6, .7, .8, .9):
    st = [play(S2[j:j + 8640], p, pf, "cont") for j in range(0, len(S2) - 8640, 2016)]; b = sorted(x[0] for x in st)
    print(p, "30-day starts", len(st), "median end", round(b[len(b) // 2], 1), "broke", round(sum(x[5] for x in st) / len(st) * 100), "%", "in profit", round(sum(x > 100 for x in b) / len(b) * 100), "%", "break-even win", round((p + .02 * min(p, 1 - p)) * 100, 1))
