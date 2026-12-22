"""Equal mix of the documented edges (no picking of winners) and what $100 / monthly saving becomes."""
from lab import *
m = pd.concat([RET[k] for k in ("Trend top10 long-only", "Trend top30 long-only", "Trend top10 long/short", "Trend top30 long/short", "XS momentum 7d", "XS momentum 14d", "XS momentum 28d")], axis=1).mean(axis=1)
for a, b in (("2019", "2021"), ("2022", "2026")):
    for L in (1, 2, 3): print(a, b, f"x{L}", {k: round(v, 2) for k, v in st(L * m[a:b]).items()}, "$100 ->", round(100 * (1 + L * m[a:b]).prod(), 1))
print("yearly x1", ((1 + m).groupby(m.index.year).prod() - 1).mul(100).round(1).to_dict())
t = m["2022":]; print("t-stat 2022+", round(t.mean() / t.std() * len(t) ** .5, 2))
half = pd.concat([pnl(W, .002) for k, W in S.items() if k.startswith(("Trend", "XS mom"))], axis=1).mean(axis=1)["2022":]; print("double cost", {k: round(v, 2) for k, v in st(half).items()})
import math
for g in (.08, .15, .25): print("10x at", g, "per year:", round(math.log(10) / math.log(1 + g), 1), "years")
