"""Offline checks for the memecoin paper test."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pred import meme  # noqa: E402

S = {s["id"]: s for s in meme.STRATS}
T0 = 1_800_000_000


def pool(path, reserve=20000, **kw):
    c = [[T0 + 60 * i, o, max(o, cl), min(o, cl), cl, 100] for i, (o, cl) in enumerate(path)]
    p = {"id": "x", "seen": T0 - 20, "reserve": reserve, "dex": "pump-fun", "candles": c, "buyers_m5": 30, "buys_m5": 40,
         "sells_m5": 10, "info": {"mint_authority": "no", "freeze_authority": "no", "is_honeypot": "no",
                                   "developer_holding_percentage": "2"}}
    p.update(kw)
    return p


ok = 0
def check(c, m):
    global ok
    assert c, m
    ok += 1
    print("ok -", m)


up = pool([(1, 1.2), (1.2, 1.6), (1.6, 2.3), (2.3, 2.5)])
t = meme.simulate(up, S["SNIPE_ALL_2X"])
imp = meme.impact(20000)
check(t["why"] == "tp" and abs(t["ret"] - (2 * (1 - meme.COST_SIDE - imp) / (1 + meme.COST_SIDE + imp) - 1)) < 1e-9,
      "2x take-profit after fees + price impact on both sides")
rug = pool([(1, 1.1), (1.1, 0.01)])
t = meme.simulate(rug, S["SNIPE_ALL_2X"])
check(t["why"] == "rug" and t["ret"] < -0.95, "rug pull: stop cannot save you, exit at the crash price")
dip = pool([(1, 0.9), (0.9, 0.45), (0.45, 0.4)])
check(meme.simulate(dip, S["SNIPE_ALL_2X"])["why"] == "stop", "normal -50% stop")
flat = pool([(1, 1.0)] * 5)
t = meme.simulate(flat, S["SNIPE_ALL_2X"])
check(t["why"] == "6h" and t["ret"] < -0.03, "nothing happens: fees still cost money")
check(meme.simulate(dict(up, info={"mint_authority": "yes"}), S["SNIPE_SAFE_2X"]) is None, "safe filter skips mintable tokens")
check(meme.simulate(up, S["GRADUATED_2X"]) is None, "graduated filter skips pump.fun bonding-curve pools")
late = pool([(1, 5)], seen=T0 + 7200, candles=[])
check(meme.simulate(late, S["SNIPE_ALL_2X"]) is None, "no price data -> no trade")
m = pool([(1, 1.0), (1.0, 1.3), (1.3, 2.1), (2.1, 2.2), (2.2, 4.5)])
t = meme.simulate(m, S["MOMENTUM_CHASE"])
check(t["entered"] and t["why"] == "tp" and t["ret"] < 1, "momentum chase buys after the 2x minute, sells at the target")
spike = pool([(1, 1.0), (1.0, 1.0)])
spike["candles"][1] = [T0 + 60, 1.0, 15000.0, 1.0, 15000.0, 0.01]
check(meme.simulate(spike, S["SNIPE_ALL_2X"])["ret"] < 0, "a 15,000x tick without volume is not a profit (CAR bug)")
before = pool([(1, 30.0), (30.0, 30.0)], seen=T0 + 45)
t = meme.simulate(before, S["MOMENTUM_CHASE"])
check(not t["entered"] or t["ret"] < 1, "a jump before/while we saw the coin cannot be bought at the old price")
check(meme.impact(200) == meme.MAX_IMPACT or meme.impact(200) > 0.05, "tiny pools: big price impact")
print(f"\n{ok} checks passed")
