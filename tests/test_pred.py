"""Offline checks for the Prediction Paper-Test module (no network)."""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pred import sim  # noqa: E402
from pred.strategies import ALL_STRATEGIES as STRATEGIES  # noqa: E402

ok = 0


def check(cond, msg):
    global ok
    assert cond, msg
    ok += 1
    print("ok -", msg)


def make_round(start=1_800_000_000, result="UP", ptb=50000.0, up_path=None, depth=100.0, skip=()):
    """Synthetic round: Up ask follows up_path(tr) and Down ask = 1.01 - up."""
    rows = []
    for k in range(300):
        if k in skip:
            continue
        t = start + k + 0.1
        tr = 300 - k - 0.1
        ua = round(up_path(tr) if up_path else 0.5, 2)
        da = round(min(0.99, 1.01 - ua), 2)
        spot = ptb + (60 if result == "UP" else -60) * (k / 300)
        rows.append([t, tr, spot, None, round(ua - 0.01, 2), ua, [[ua, depth], [round(min(ua + 0.01, .99), 2), depth]],
                     round(da - 0.01, 2), da, [[da, depth]], t, spot])
    return {"id": f"btc-updown-5m-{start}", "start": start, "end": start + 300, "ptb": ptb, "close_ref": None,
            "result": result, "cols": sim.COLS, "snaps": rows}


S = {s.id: s for s in STRATEGIES}
st = dict(sim.DEFAULTS)

# favourite strategy: Up climbs to 0.98 in the last 20 s, then 0.99 from tr<=7
path = lambda tr: 0.99 if tr <= 7 else (0.98 if tr <= 20 else 0.6)  # noqa: E731
r = make_round(up_path=path)
snaps = sim.snaps_of(r)
t = sim.simulate_round(S["LAST10_FAV_97"], r, snaps, 1.0, 1.5)
check(t and t["side"] == "UP" and t["sig_tr"] <= 10, "LAST10_FAV_97 signals UP inside last 10 s")
check(abs(t["spent"] / t["shares"] - 0.98) < 1e-9, "fill uses the ASK 1.5 s after the signal (0.98 there)")
t2 = sim.simulate_round(S["LAST10_FAV_97"], r, snaps, 1.0, 3.0)
check(abs(t2["spent"] / t2["shares"] - 0.99) < 1e-9, "more latency -> later, worse ask (0.99)")
check(sim.simulate_round(S["LAST30_FAV_95"], r, snaps, 1, 1.5)["sig_tr"] <= 30, "LAST30_FAV_95 waits for last 30 s")

# depth: only 0.5 shares at best ask + 0.5 at next -> partial fill with stake 10
r2 = make_round(up_path=path, depth=0.5)
t3 = sim.simulate_round(S["LAST10_FAV_97"], r2, sim.snaps_of(r2), 10.0, 1.5)
check(t3["fill"] == "partial" and t3["shares"] == 1.0, "thin book -> partial fill, never more than the depth")
r3 = make_round(up_path=path, depth=0)
check(sim.simulate_round(S["LAST10_FAV_97"], r3, sim.snaps_of(r3), 1.0, 1.5)["fill"] == "none", "empty book -> no fill")

# signal in the last second, latency pushes past the end -> no fill
late = make_round(up_path=lambda tr: 0.99 if tr < 1 else 0.6)
check(sim.simulate_round(S["LAST10_FAV_97"], late, sim.snaps_of(late), 1, 1.5)["fill"] == "none",
      "signal too close to the end -> no fill (not a fake fill)")

# gap filter
check(sim.simulate_round(S["GAP_FILTER_20"], r, snaps, 1, 1.5)["side"] == "UP", "GAP_FILTER_20 buys the side BTC is on")
check(sim.simulate_round(S["GAP_FILTER_100"], r, snaps, 1, 1.5) is None, "GAP_FILTER_100 skips small gaps")
check(sim.simulate_round(S["ALWAYS_DOWN"], r, snaps, 1, 1.5)["sig_tr"] > 295, "ALWAYS_DOWN enters at the open")
rb = [sim.simulate_round(S["RANDOM_BASELINE"], make_round(start=1_800_000_000 + 300 * i), None or sim.snaps_of(make_round(start=1_800_000_000 + 300 * i)), 1, 1.5) for i in range(40)]
check(all(x["sig_tr"] <= 150 for x in rb) and 5 < sum(x["side"] == "UP" for x in rb) < 35, "RANDOM_BASELINE: t=150, mixed sides")

t5 = sim.simulate_round(S["LAST60_FAV_95_GAP100"], r, snaps, 1, 1.5)
check(t5 is None, "GAP100 skips when BTC is only ~$60 past the line")
far = make_round(up_path=path)
for row in far["snaps"]:
    row[11] = row[11] + (250 if row[1] < 200 else 0)   # BTC jumps $250 after the open
check(sim.simulate_round(S["LAST60_FAV_95_GAP100"], far, sim.snaps_of(far), 1, 1.5)["side"] == "UP", "GAP100 trades when BTC is $200+ past the line")

rb2 = make_round(up_path=lambda tr: 0.96 if tr <= 20 else 0.6)
band = sim.simulate_round(S["LAST60_FAV_95_98"], rb2, sim.snaps_of(rb2), 1, 1.5)
check(band["side"] == "UP" and band["sig_tr"] <= 20, "band strategy waits until the ask is inside 0.95-0.98")
check(sim.simulate_round(S["LAST60_FAV_90_95"], r, snaps, 1, 1.5) is None, "band 0.90-0.95 skips a round that jumps 0.60 -> 0.98")

# 15-minute ETH round: same strategies, timings follow the round length
r15 = make_round()
r15["end"] = r15["start"] + 900
r15["coin"] = "ETH"
r15["snaps"] = [[r15["start"] + k + 0.1, 900 - k - 0.1, 1400.0, None, 0.49, 0.5, [[0.5, 100]], 0.49, 0.5, [[0.5, 100]], 0, 1400 + (3 if k > 800 else 0)]
                for k in range(900)]
s15 = sim.snaps_of(r15)
check(sim.check_round(r15)[0], "complete 15-minute round passes the quality check")
check(sim.simulate_round(S["ALWAYS_UP"], r15, s15, 1, 1.5)["sig_tr"] > 895, "ALWAYS_UP enters at the open of a 15-minute round")
check(400 <= sim.simulate_round(S["RANDOM_BASELINE"], r15, s15, 1, 1.5)["sig_tr"] <= 450, "RANDOM_BASELINE enters mid-round (15m)")
check(sim.simulate_round(S["GAP_FILTER_20"], r15, s15, 1, 1.5)["side"] == "UP", "gap filter scales $20 BTC to ~0.044% for ETH ($3 move counts)")

# maker (limit order) strategies, filled only by real trades that come later
from pred import maker  # noqa: E402
M = {m.id: m for m in maker.MAKER_STRATEGIES}
rm = make_round(up_path=lambda tr: 0.92 if tr <= 50 else 0.6)   # Up best bid 0.91 in the last 50 s
rm["trades"] = []
smk = sim.snaps_of(rm)
check(M["MAKER_FAV_85_95_STRICT"].simulate(dict(rm, trades=[]), smk, 100, 1.5) is None, "maker needs trade data")
t_at = rm["start"] + 280
rm["trades"] = [[t_at, 0, -1, 0.91, 50]]          # someone sells Up exactly at our bid
mf = M["MAKER_FAV_85_95_STRICT"].simulate(rm, smk, 100, 1.5)
check(mf["fill"] == "none", "strict model: a trade AT our price does not fill us (queue unknown)")
check(M["MAKER_FAV_85_95_LOOSE"].simulate(rm, smk, 100, 1.5)["fill"] == "full", "loose model: a trade at our price fills us")
rm["trades"] = [[t_at, 1, 1, 0.10, 50]]           # someone buys Down at 0.10 > 1-0.91 -> matches our Up bid
mf = M["MAKER_FAV_85_95_STRICT"].simulate(rm, smk, 100, 1.5)
check(mf["fill"] == "full" and abs(mf["spent"] - 100) < 1e-9 and mf["feeb"] == 0, "Down buyer above 1-b fills our Up bid; no fee")
rm["trades"] = [[rm["start"] + 200, 0, -1, 0.5, 50]]   # trade BEFORE we placed the bid
check(M["MAKER_FAV_85_95_LOOSE"].simulate(rm, smk, 100, 1.5)["fill"] == "none", "trades before the bid cannot fill it")
rb = make_round()   # bids 0.49 (Up) / 0.50 (Down) at the open
rb["trades"] = [[rb["start"] + 60, 0, -1, 0.40, 10], [rb["start"] + 90, 1, -1, 0.40, 10]]
both = M["MAKER_BOTH_OPEN_STRICT"].simulate(rb, sim.snaps_of(rb), 100, 1.5)
check(both["side"] == "BOTH" and both["won"] and abs(both["shares"] - 100 / 0.99) < 1e-6, "both legs filled = locked profit (1 - 0.49 - 0.50)")
rb["trades"] = rb["trades"][:1]
one = M["MAKER_BOTH_OPEN_STRICT"].simulate(rb, sim.snaps_of(rb), 100, 1.5)
check(one["side"] == "UP" and one["fill"] == "partial", "one leg filled = a plain bet on that side")

# SAFE_Z: only when the coin is far from the line compared with its recent wiggle
calm = make_round(up_path=lambda tr: 0.92 if tr <= 60 else 0.6)        # steady climb, tiny wiggle -> high z
zt = sim.simulate_round(S["SAFE_Z2_FAV_90_95"], calm, sim.snaps_of(calm), 100, 1.5)
check(zt is not None and zt["side"] == "UP", "SAFE_Z trades when the move is big compared with the wiggle")
wild = make_round(up_path=lambda tr: 0.92 if tr <= 60 else 0.6)
for k, row in enumerate(wild["snaps"]):
    row[11] = 50000 + (40 if k % 2 else -40)                           # +-40 jumps every second, no net move
check(sim.simulate_round(S["SAFE_Z2_FAV_90_95"], wild, sim.snaps_of(wild), 100, 1.5) is None, "SAFE_Z skips when the coin sits near the line in a wild market")

# data quality
check(not sim.check_round(make_round(skip=range(100, 140)))[0], "round with a 40 s hole is excluded")
check(not sim.check_round(dict(r, result=None))[0], "round without official result is excluded")
check(sim.check_round(r)[0], "complete round passes")

# fee + metrics: win at 0.98 with 2 % fee
m = sim.metrics([t], "pct", 2.0)
exp = t["shares"] - t["spent"] - t["spent"] * 0.02
check(abs(m["pnl"] - exp) < 1e-9 and abs(m["breakeven"] - 0.98 * 1.02) < 1e-9, "fee applied; break-even = entry x (1+fee)")
mp = sim.metrics([t], "poly", 2.0, 0.05)
check(abs(mp["pnl"] - (t["shares"] - t["spent"] - t["shares"] * 0.05 * 0.98 * 0.02)) < 1e-9, "Polymarket fee curve 0.05*p*(1-p)")
lose = dict(t, won=False)
m2 = sim.metrics([t, lose, lose, t], "pct", 2.0)
check(m2["lose_streak"] == 2 and m2["max_dd"] < -1.9 and m2["verdict"] == "not enough data", "streak, drawdown, sample warning")
lo, hi = sim.wilson(50, 100)
check(0.39 < lo < 0.41 and 0.59 < hi < 0.61, "95% confidence range")

# end to end results JSON
rounds = [make_round(start=1_800_000_000 + 300 * i, result="UP" if i % 3 else "DOWN", up_path=path if i % 3 else None)
          for i in range(30)] + [make_round(start=1_800_100_000, skip=range(50, 120))]
sums = [sim.summarize_round(x, STRATEGIES, st) for x in rounds]
res = sim.build_results(sums, STRATEGIES, st)
check(res["quality"]["rounds_valid"] == 30 and res["quality"]["excluded"] == {"missing snapshots": 1}, "excluded rounds counted")
fav = next(x for x in res["strategies"] if x["id"] == "LAST10_FAV_97")
check(fav["m_pct"]["fills"] == len(fav["t"]["spent"]) == 20, "per-trade arrays match the fills")
check(set(fav["grid"]) == {f"{a:g}|{b:g}" for a in sim.GRID_LAT for b in sim.GRID_STAKE}, "latency x stake grid present")

# hard rule: no order placing code anywhere in the module
src = "".join(open(os.path.join("pred", f)).read() for f in os.listdir("pred") if f.endswith(".py"))
src += open("docs/predictions.html").read() if os.path.exists("docs/predictions.html") else ""
bad = re.findall(r"/order\b|post_order|create_order|place_order|private_key|api_secret|sign_order|POLY_API|/auth\b", src)
check(not bad, f"no order / key code in the prediction module {bad}")
print(f"\n{ok} checks passed")
