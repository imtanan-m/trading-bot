"""Live rules must give the same trades as the backtest engine. Needs 15m data: python tests/test_signals.py /tmp/smc /tmp/eng.so (without it only the unit checks run)."""
import os, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R)
from signals import bot as B  # noqa: E402

g = B.open_signal("BTC", "1h", 0, dict(side=1, stop=99., level=100), 100., 0); assert abs(g["tp1"] - 103) < 1e-9
assert B.walk(g, [[60, 100, 104, 100, 103.5]]) == ["tp1"] and g["half"]
assert B.move_stop(g, (102, None)) and not B.move_stop(g, (101, None)) and g["stop"] == 102
assert B.walk(g, [[120, 103, 103, 101, 101.5]]) == ["closed"] and g["exit"] == 102 and 2.2 < g["R"] < 2.5
g = B.open_signal("BTC", "1h", 0, dict(side=-1, stop=101., level=100), 100., 0); assert B.walk(g, [[60, 100, 105, 90, 100]]) == ["closed"] and g["R"] < -1   # both hit: stop counts
assert B.open_signal("BTC", "1h", 0, dict(side=1, stop=99.95, level=100), 100., 0) is None                                                                  # stop too tight
for k in ("new", "stop", "tp1"): assert B.text(g, k)[0]
import random; random.seed(1); from signals.votes import votes, NAMES  # noqa: E401,E402
w = [100.]; [w.append(w[-1] * (1 + random.gauss(.0004, .01))) for _ in range(1300)]
q = [w[:-1], [max(a, b) * 1.002 for a, b in zip(w, w[1:])], [min(a, b) * .998 for a, b in zip(w, w[1:])], w[1:], [1.] * 1300]; v = votes(1, *q, q, .03); assert set(v) == set(NAMES) and set(v.values()) <= {0, 1}
S = dict(signals=[], done={}, watch={}); B.scan = lambda *a: ([dict(side=1, stop=w[-1] * .97, level=1, vr=2)], [(None, None)], {}); k = [[3600 * i for i in range(1300)]] + q
ev = B.on_close(S, "BTC", "1h", k, 1300 * 3600 + 5, w[-1], big=k); g = ev[0][0]; assert ev[0][1] == "new" and len(g["yes"]) + len(g["no"]) == 10 and g["strong"] == (len(g["yes"]) >= 9) and "/10" in B.text(g, "new")[0]
from signals.rules import scan; B.scan = scan  # noqa: E402
print("unit checks passed")
if len(sys.argv) > 1:
    sys.path.insert(0, R + "/research/smc"); import smc, numpy as np  # noqa: E401,E402
    for coin, tf in (("BTC", "1h"), ("ETH", "4h"), ("SOL", "1h"), ("LINK", "4h")):
        X = smc.D[coin]; b, M, ts = X["b"], smc.TF[tf], X["ts"]; q = [list(map(float, v)) for v in X[tf]]; setups, trail, _ = B.scan(*q); out = []; g = None
        for t in range(len(q[0]) - 1):
            if g and B.move_stop(g, trail[t]): pass
            if not g and setups[t]:
                j = (t + 1) * M; g = B.open_signal(coin, tf, 0, setups[t], b[0][j], ts[j]); 
                if g: g["checked"] = ts[j]; g["i"] = j
            if g:
                for j in range((t + 1) * M, min((t + 2) * M, len(b[0]))):
                    B.walk(g, [[ts[j]] + [b[i][j] for i in range(4)]])
                    if g["status"] == "closed": out.append((g["i"], g["side"], g["R"])); g = None; break
        x = smc.run(coin, tf, 10, 1, 3, -3.); m = {(a, s): r for a, s, r in out}; hit = [(m[(a, s)], r) for a, s, r in zip(x.ei, x.side, x.R) if (a, s) in m]
        d = np.array(hit); print(coin, tf, "backtest", len(x), "live rules", len(out), "same entries", len(hit), "R sums", round(x.R.sum(), 2), round(sum(o[2] for o in out), 2), "max diff", abs(d[:, 0] - d[:, 1]).max().round(4))
        assert len(x) == len(out) == len(hit)
    print("live rules = backtest")
