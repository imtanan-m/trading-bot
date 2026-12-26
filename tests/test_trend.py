import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from trend import bot as T  # noqa: E402

th = lambda n, d="2026-12-27", t=("Harry Potter", "Bills"): T.theme(n, t, d)
assert th("Happy New Year") == "New Year 2027" and th("CAT 2027").startswith("New Year") and th("2027", "2027-01-20") is None and th("SHEEP").startswith("Chinese")
assert th("harrypotter coin") == "X: Harry Potter" and th("BILLS") == "X: Bills" and th("billsaver") is None and th("dog") is None
now = 10000; ok = dict(id="a", name="2027", created=0, res=3e4, mc=3e5, v1=5e4, buys=200, sells=150, buyers=90, info=dict(holders=dict(count=900, distribution_percentage=dict(top_10="25")), mint_authority="no", freeze_authority="no"))
assert T.checks(ok, [ok], now) == [True] * 10
bad = lambda **k: T.checks(dict(ok, **k), [ok], now)
assert not bad(mc=2.1e4, res=4e4)[2] and not bad(mc=6.8e8, res=2e4)[2] and not bad(sells=1)[5] and not bad(info=dict(holders=None, mint_authority="yes"))[8] and bad(info=None)[6] is None
assert not T.checks(ok, [ok, dict(ok, id="b", res=9e4)], now)[9]                       # a bigger coin with the same name exists
assert not bad(hist=[[0, 1.], [600, 1.001], [900, 1.], [1300, 1.002]])[3] and bad(hist=[[0, 1.], [600, 1.2], [900, 1.1], [1300, 1.3]])[3]      # wash trading: volume without movement
g = lambda: dict(t=0, res0=3e4, entry=None, status="open", a=None, b=None, half=None)
a = g(); T.step(a, 1., 3e4, 61); assert T.step(a, 2.2, 5e4, 200) == ["a"] and .85 < a["a"] < .97 and a["half"] is not None and a["b"] is None
T.step(a, 10., 1e5, 300); assert a["peak"] == 10 and T.step(a, 4.9, 7e4, 400) == ["b"] and 2 < a["b"] < 3 and a["status"] == "closed"       # half at 2x, half at 4.9x
a = g(); T.step(a, 1., 3e4, 61); assert T.step(a, 30000., 40, 200) == ["a", "b"] and a["a"] < 0 and a["b"] < 0 and a["a_why"] == "RUG"      # fake spike in an emptied pool
a = g(); T.step(a, 1., 3e4, 61); assert T.step(a, .4, 2e4, 200) == ["a", "b"] and a["b"] < -.55
print("trend checks passed")
