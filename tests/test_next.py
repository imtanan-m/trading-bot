import gzip, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from nextpump import bot as M, score as K
n = 0
def ok(c, m):
    global n; assert c, m; n += 1
H = json.load(gzip.open(os.path.join(M.HERE, "base.json.gz"), "rt")); h = H["s"]["TRUTHUSDT"]; f = K.table(h); r = f.iloc[-1].to_dict()
ok(K.ready(r) and abs(K.score(r, False) - 1.696) < .01, "same score as the research"); ok(not K.ready(dict(r, ret7=.5)) and not K.ready(dict(r, oi3=float("nan"))) and not K.ready(dict(r, mcap=float("nan"))), "ran already / unknown")
a = K.angles(r, False); ok(len(a) == 8 and all(x[2] in (-1, 0, 1) for x in a), "eight angles"); ok(K.score(dict(r, rng=.1, prev=0.), False) < K.score(r, False), "quiet coin without history scores lower")
# one more day
g = json.loads(json.dumps(h)); c0, k0 = len(g["c"]), g["age"]; M.put(g, "2026-12-30", [1., 9., .5, 2e6, 1e6], [1., 2., 3., 4., .1]); t = K.table(g); ok(str(t.index[-1].date()) == "2026-12-30" and len(g["c"]) <= M.KEEP and t.days.iloc[-1] == f.days.iloc[-1] + 1 and g["ath"] == max(9., h["ath"]) and t.px.iloc[-1] == 1., "new day"); M.put(g, "2027-01-02", None, None); ok(len(K.table(g)) and str(K.table(g).index[-1].date()) == "2027-01-02" and K.table(g).px.iloc[-1] != K.table(g).px.iloc[-1], "gap stays empty")
ok(M.split("1000BONKUSDT") == ("BONK", 1000) and M.split("1INCHUSDT") == ("1INCH", 1) and M.split("42USDT") == ("42", 1), "names"); ok(M.match("1000BONKUSDT", .02, {"BONK": [("cg", 2e-5, 9e13, ""), ("cg", 5., 1e6, "")]}) == 9e10 and M.match("MUUSDT", 400., {"MU": [("cg", .02, 1e9, "")]}) is None, "supply only when the price fits")
A = dict(rank=["a", "b", "c", "d", "e", "f", "g", "h"]); ok(M.choose(A, {"b", "f", "g", "h"}, {"a"}) == [("b", "fut"), ("c", "fut"), ("d", "fut"), ("e", "fut"), ("f", "spot"), ("g", "spot")], "two lists, no repeats")
i = pd.date_range("2026-10-01", periods=40, tz="UTC"); px = np.ones(40); px[20:] = 2.5; hh = px * 1.01; hh[21] = 3.; e = M.pumps("C", pd.DataFrame(dict(px=px, h=hh), index=i), i[0]); ok(len(e) == 1 and e[0]["day"] == str(i[19].date()) and abs(e[0]["up"] - 2) < 1e-9 and e[0]["d"] == 2, "pump start and top")
t0 = 1_800_000_000; Z = lambda hi, cl, k: pd.DataFrame(dict(ts=[(t0 + 3600 * j) * 1000. for j in range(k)], high=hi, close=cl))
p = dict(t=t0, px=1., last=1., max=0.); ok(not M.follow(p, Z([1.6, 1.2], [1.2, 1.1], 2), t0 + 7200) and abs(p["max"] - .6) < 1e-9 and "ret" not in p, "open")
hi = [1.1] * 200; hi[180] = 9.; q = dict(t=t0, px=1., last=1., max=0.); ok(M.follow(q, Z(hi, [.9] * 200, 200), t0 + 200 * 3600) and abs(q["max"] - .1) < 1e-9 and abs(q["ret"] + .104) < 1e-9, "nothing after day 7 counts")
v = lambda n, a, s: dict(n=n, avg=a, sd=s); ok(M.proven(v(60, .1, .2), v(99, -.05, .2)) and not M.proven(v(60, .01, .3), v(99, -.05, .2)) and not M.proven(v(60, .1, .2), v(99, .2, .2)) and not M.proven(v(49, .1, .2), v(99, 0, .2)), "proof")
s = open(M.__file__).read(); ok("api/v3/order" not in s and "signature" not in s and "apiKey" not in s and "fapi" not in s, "no order code"); print("ok -", n, "checks")
