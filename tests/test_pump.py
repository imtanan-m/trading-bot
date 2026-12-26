import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pump import bot as B, model as M  # noqa: E402

g = lambda: dict(t=0, entry=None, status="open", reserve=20000)
a = g(); assert B.step(a, 1., 2e4, 30) is None and a["entry"] is None          # nobody can buy before 60 s
B.step(a, 1.5, 2e4, 61); assert a["entry"] == 1.5                               # buys the later price, not the alert price
assert B.step(a, 9., 6e4, 120) == "closed" and .9 < a["ret"] < .96              # a jump over 2x still only pays 2x, minus costs
a = g(); B.step(a, 1., 2e4, 61); assert B.step(a, .2, 2e4, 99) == "closed" and a["ret"] < -.8     # a crash through the stop is booked at the real price
a = g(); B.step(a, 1., 2e4, 61); assert B.step(a, 1., 50, 99) == "closed" and a["why"].startswith("RUG") and a["ret"] < -.2
a = g(); B.step(a, 1., 2e4, 61); assert B.step(a, 30000., 40, 99) == "closed" and a["why"].startswith("RUG") and a["ret"] > -1 and a["peak"] == 1   # Pilly: spike in an empty pool
a = g(); B.step(a, 1., 2e4, 61); assert B.step(a, 30000., 2, 99) == "closed" and a["ret"] < -.88
a = g(); B.step(a, 1., 2e4, 61); assert B.step(a, 2.5, 8e3, 99) is None and B.step(a, 2.5, 3e4, 160) == "closed" and a["why"] == "2x"                  # waits until the pool confirms the rise
a = g(); B.step(a, 1., 2e4, 61); assert B.step(a, 1.1, 2e4, 1800 + 99) == "closed" and a["why"] == "30 minute"
a = g(); B.step(a, 1., 2e4, 700); assert a["status"] == "skipped"
a = g(); B.step(a, 1., 2e4, 61); B.step(a, .004, 2e4, 99); assert a["why"].startswith("RUG")
assert B.clean("<img onerror=x> / SOL") == "img onerrorx"
c = lambda *k: dict(seen=1000, candles=[list(x) for x in k])
R = lambda *k, **q: M.result(dict(dict(seen=1000, reserve=20000, candles=[list(x) for x in k]), **q))
assert .9 < R([1080, 1, 1, 1, 1, 99], [1140, 1, 2.1, 1, 2.05, 99], [1200, 2, 2, 2, 2, 99]) < .97 and R([1080, 1, 1, 1, 1, 99], [1140, 1, 2.1, 1, 1.1, 99]) < .1      # a touch of 2x is not a sale
assert R([1080, 1, 1, 1, 1, 99], [1140, 1, 9000, 1, 9000, 99]) == -1 and R([1080, 1, 1, .01, .01, 99]) < -.95 and R() is None                                      # emptied pools are losses
assert not B.proven(dict(n=99, sum=500., sq=9000.)) and B.proven(dict(n=200, sum=400., sq=8000.)) and not B.proven(dict(n=200, sum=60., sq=16000.))
assert len(M.feats(dict(seen=1, created="2026-12-22T13:51:56Z"))) == len(M.FEATS)
print("pump checks passed")
if len(sys.argv) > 1: P = M.load(sys.argv[1]); print(M.train(P)[1])
