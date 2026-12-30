import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from nextpump import bot as M
n = 0
def ok(c, m):
    global n; assert c, m; n += 1
r = dict(ret1=0., ret7=.05, ret30=-.3, low30=.2, mcap=1.6e7, qvol30=3e5, below=-.95, vspike=1., prev=1., days=500); x = dict(oi3=.5, prem3=-.004, oiv=3e6)
ok(M.fits(r, x), "fits"); ok(not M.fits(dict(r, ret7=.6), x), "already ran"); ok(not M.fits(dict(r, mcap=float("nan")), x), "unknown market cap"); ok(not M.fits(r, dict(x, oi3=.1)), "no new positions"); ok(not M.fits(r, {}), "no futures"); ok(not M.fits(r, dict(x, prem3=None)), "no gap data")
w = M.why(r, x, "Seed"); ok("Shorts" in w[0] and "+50%" in w[1] and len(w) == 9, "reasons"); ok(M.why(dict(r, mcap=float("nan")), {}), "reasons without futures")
i = pd.date_range("2026-10-01", periods=40, tz="UTC"); px = np.ones(40); px[20:] = 2.5; h = px * 1.01; h[21] = 3.; f = pd.DataFrame(dict(px=px, h=h), index=i); e = M.pumps("C", f, i[0]); ok(len(e) == 1 and e[0]["day"] == str(i[19].date()) and abs(e[0]["up"] - 2) < 1e-9 and e[0]["d"] == 2, "pump start and top")
t0 = 1_800_000_000; H = lambda hi, cl, k: pd.DataFrame(dict(ts=[(t0 + 3600 * j) * 1000. for j in range(k)], high=hi, close=cl))
p = dict(t=t0, px=1., last=1., max=0.); ok(not M.follow(p, H([1.6, 1.2], [1.2, 1.1], 2), t0 + 7200) and abs(p["max"] - .6) < 1e-9 and "ret" not in p, "open")
hi = [1.1] * 200; hi[180] = 9.; ok(M.follow(dict(p), H(hi, [.9] * 200, 200), t0 + M.WEEK + 1), "ends"); q = dict(t=t0, px=1., last=1., max=0.); M.follow(q, H(hi, [.9] * 200, 200), t0 + 200 * 3600); ok(abs(q["max"] - .1) < 1e-9 and abs(q["ret"] + .104) < 1e-9, "nothing after day 7 counts")
g = lambda n, a, s: dict(n=n, avg=a, sd=s); ok(M.proven(g(60, .1, .2), g(99, -.05, .2)), "proven"); ok(not M.proven(g(60, .01, .3), g(99, -.05, .2)), "luck"); ok(not M.proven(g(60, .1, .2), g(99, .2, .2)), "control better"); ok(not M.proven(g(49, .1, .2), g(99, 0, .2)), "few")
s = open(M.__file__).read(); ok("api/v3/order" not in s and "signature" not in s and "apiKey" not in s, "no order code"); print("ok -", n, "checks")
