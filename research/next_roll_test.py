"""Take the last stored day away, let the bot fetch it again from Binance's files, and compare. Then run one full cycle for the following day (nothing is saved)."""
import gzip, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
from nextpump import bot as M, score as K
M.B.push = lambda *a, **k: print("PUSH?", a)
H = json.load(gzip.open(os.path.join(M.HERE, "base.json.gz"), "rt")); O = json.loads(json.dumps(H)); drop = ["TRUTHUSDT", "BANANAUSDT", "1000BONKUSDT"]
for s, h in H["s"].items(): [h[k].pop() for k in "chlqb"]; h["m"].pop("2026-12-29", None)
for s in drop: H["s"].pop(s, None)                       # must come back as "new coins"
H["day"] = "2026-12-28"; t = time.time(); print("added", M.roll(H, pd.Timestamp("2026-12-30", tz="UTC")), H["day"], round(time.time() - t), "s"); bad = n = 0
near = lambda a, b: a == b or (a is not None and b is not None and abs(a - b) <= 1e-4 * abs(b) + 1e-9)
for s, h in H["s"].items():
    o = O["s"].get(s)
    if not o or s in drop: continue
    for a, b in list(zip([h[k][-1] for k in "chlqb"], [o[k][-1] for k in "chlqb"])) + list(zip(h["m"].get("2026-12-29") or [], o["m"].get("2026-12-29") or [])): n += 1; bad += not near(a, b); bad < 8 and not near(a, b) and print(s, a, b)
print("compared", n, "different", bad, "| back:", {s: (len(H["s"][s]["c"]), H["s"][s]["sup"], O["s"].get(s, {}).get("sup")) for s in drop if s in H["s"]}, "| new coins", sorted(set(H["s"]) - set(O["s"])), "| gone", sorted(set(O["s"]) - set(H["s"])))
S = dict(rule=2, start=0, picks=[], control=[], cdays=[], old=[]); C = {}; M.cycle(S, H, C); print("picks", [(p["kind"], p["c"], p["rank"]) for p in S["picks"]]); S["cdays"] = []; [p.update(t=p["t"] - 86400) for p in S["picks"]]; M.cycle(S, H, C); print("same day again, 1 day later:", len(S["picks"]), S["rec"], [(p["c"], round(p["max"], 3), round(p["last"] / p["px"] - 1, 3)) for p in S["picks"]])
