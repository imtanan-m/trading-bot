"""Paper simulation of the prediction strategies on recorded rounds (PAPER ONLY, no order code).

Fill rule (spec section 6): the entry fills against the recorded order book `latency` seconds AFTER the
signal, walking the ask levels best-first. If the recorded depth is too small, the fill is partial;
if there is nothing to buy (or the round is over), it is a "no fill".
"""
import math

COLS = ["t", "tr", "spot", "cl", "ub", "ua", "uasks", "db", "da", "dasks", "bts", "usd"]
DEFAULTS = {"stake": 1.0, "latency": 1.5, "fee_pct": 2.0, "poly_fee_rate": 0.05}
GRID_LAT = [0.5, 1.5, 3.0]
GRID_STAKE = [1.0, 10.0, 100.0]
MIN_TRADES = 300


def snaps_of(rnd):
    cols = rnd.get("cols", COLS)
    return [dict(zip(cols, row)) for row in rnd["snaps"]]


def check_round(rnd):
    """Data-quality check. Returns (ok, reason)."""
    if rnd.get("result") not in ("UP", "DOWN"):
        return False, "no official result"
    rows = rnd.get("snaps") or []
    if not rows:
        return False, "no snapshots"
    D = rnd["end"] - rnd["start"]
    secs = {int(r[1]) for r in rows if r[1] is not None and 0 <= r[1] <= D}
    if len(secs) < D * 0.95:
        return False, "missing snapshots"
    ts = [r[0] for r in rows]
    gaps = [b - a for a, b in zip(ts, ts[1:])]
    first_gap = rows[0][1] is not None and rows[0][1] < D - 5
    last_gap = rows[-1][1] is not None and rows[-1][1] > 5
    if (gaps and max(gaps) > 5) or first_gap or last_gap:
        return False, "missing snapshots"
    if rnd.get("ptb") is None:
        return False, "no price to beat"
    return True, ""


def walk_asks(asks, budget):
    """Buy with `budget` USDT walking ask levels best-first. Returns (spent, shares, poly_fee_base)."""
    spent = shares = feeb = 0.0
    for p, s in sorted(asks or [], key=lambda x: x[0]):
        if p is None or s is None or p <= 0 or p >= 1 or s <= 0:
            continue
        left = budget - spent
        if left <= 1e-9:
            break
        take = min(s, left / p)
        spent += take * p
        shares += take
        feeb += take * p * (1 - p)
    return spent, shares, feeb


def find_signal(strat, rnd, snaps):
    """First snapshot where the strategy wants in: (index, side) or None."""
    for i, s in enumerate(snaps):
        side = strat.should_enter(s, rnd)
        if side is not None:
            return i, side
    return None


def fill(rnd, snaps, i, side, stake, latency):
    s = snaps[i]
    want = s["t"] + latency
    j = next((k for k in range(i, len(snaps)) if snaps[k]["t"] >= want), None)
    tr = {"start": rnd["start"], "side": side, "sig_tr": round(s["tr"], 1), "fill": "none",
          "spent": 0.0, "shares": 0.0, "feeb": 0.0, "won": rnd["result"] == side}
    if j is None or snaps[j]["t"] - want > 3:
        tr["why"] = "round khatam / data nahi"
        return tr
    f = snaps[j]
    spent, shares, feeb = walk_asks(f["uasks"] if side == "UP" else f["dasks"], stake)
    if shares <= 0:
        tr["why"] = "order book khali"
        return tr
    tr.update(spent=spent, shares=shares, feeb=feeb, fill="full" if spent >= stake * 0.999 else "partial",
              fill_tr=round(f["tr"], 1))
    return tr


def simulate_round(strat, rnd, snaps, stake, latency):
    """Returns None (no signal) or a trade dict."""
    sig = find_signal(strat, rnd, snaps)
    return None if sig is None else fill(rnd, snaps, sig[0], sig[1], stake, latency)


def fee_of(tr, fee_mode, fee_pct, poly_rate):
    return tr["feeb"] * poly_rate if fee_mode == "poly" else tr["spent"] * fee_pct / 100


def wilson(k, n, z=1.96):
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def metrics(trades, fee_mode="pct", fee_pct=DEFAULTS["fee_pct"], poly_rate=DEFAULTS["poly_fee_rate"]):
    fills = [t for t in trades if t["shares"] > 0]
    n = len(fills)
    out = {"signals": len(trades), "fills": n, "partial": sum(t["fill"] == "partial" for t in fills),
           "nofill": len(trades) - n}
    if not n:
        return out
    wins = sum(t["won"] for t in fills)
    spent = sum(t["spent"] for t in fills)
    shares = sum(t["shares"] for t in fills)
    fees = sum(fee_of(t, fee_mode, fee_pct, poly_rate) for t in fills)
    eq, peak, dd, streak, best_streak, worst = 0.0, 0.0, 0.0, 0, 0, 0.0
    curve = []
    for t in fills:
        pnl = (t["shares"] if t["won"] else 0) - t["spent"] - fee_of(t, fee_mode, fee_pct, poly_rate)
        eq += pnl
        curve.append(eq)
        peak = max(peak, eq)
        dd = min(dd, eq - peak)
        worst = min(worst, pnl)
        streak = 0 if t["won"] else streak + 1
        best_streak = max(best_streak, streak)
    lo, hi = wilson(wins, n)
    # per-dollar average: one cheap fill (e.g. 0.02) must not drag the break-even down for everyone
    be = sum((t["spent"] / t["shares"]) * (t["spent"] + fee_of(t, fee_mode, fee_pct, poly_rate)) for t in fills) / spent
    avg_entry = sum(t["spent"] * t["spent"] / t["shares"] for t in fills) / spent
    out.update(wins=wins, win_rate=wins / n, ci=[lo, hi], avg_entry=avg_entry, breakeven=be,
               pnl=eq, roi=eq / (spent + fees), worst=worst, max_dd=dd, lose_streak=best_streak,
               enough=n >= MIN_TRADES)
    if n < MIN_TRADES:
        out["verdict"] = "not enough data"
    elif lo > be:
        out["verdict"] = "yes"
    elif wins / n < be:
        out["verdict"] = "no"
    else:
        out["verdict"] = "unclear"
    return out


def round_trades(rnd, strategies, st):
    """All simulated trades of one valid round: {strategy_id: {"lat|stake": trade}}."""
    snaps = snaps_of(rnd)
    out = {}
    for s in strategies:
        if hasattr(s, "simulate"):      # maker (limit order) strategies have their own fill model
            combos = {}
            for lat in sorted(set(GRID_LAT + [st["latency"]])):
                for stake in sorted(set(GRID_STAKE + [st["stake"]])):
                    t = s.simulate(rnd, snaps, stake, lat)
                    if t is not None:
                        combos[f"{lat:g}|{stake:g}"] = t
            if combos:
                out[s.id] = combos
            continue
        sig = find_signal(s, rnd, snaps)
        if sig is None:
            continue
        out[s.id] = {f"{lat:g}|{stake:g}": fill(rnd, snaps, sig[0], sig[1], stake, lat)
                     for lat in sorted(set(GRID_LAT + [st["latency"]]))
                     for stake in sorted(set(GRID_STAKE + [st["stake"]]))}
    return out


def summarize_round(rnd, strategies, st):
    """Small summary of one round (no raw snapshots) incl. all simulated trades when valid."""
    ok, why = check_round(rnd)
    out = {"id": rnd["id"], "start": rnd["start"], "result": rnd.get("result"), "ptb": rnd.get("ptb"),
           "close": rnd.get("close_ref"), "n": len(rnd.get("snaps") or []), "ok": ok, "why": why,
           "has_trades": "trades" in rnd}
    if ok:
        out["trades"] = round_trades(rnd, strategies, st)
    return out


def aggregate(summaries, strategies, st):
    dkey = f"{st['latency']:g}|{st['stake']:g}"
    bad = {}
    trades = {s.id: [] for s in strategies}
    grid = {s.id: {} for s in strategies}
    valid = 0
    for sm in sorted(summaries, key=lambda x: x["start"]):
        if not sm["ok"]:
            bad[sm["why"]] = bad.get(sm["why"], 0) + 1
            continue
        valid += 1
        for sid, combos in sm["trades"].items():
            if sid not in grid:
                continue
            for key, t in combos.items():
                g = grid[sid].setdefault(key, [0, 0, 0, 0.0, 0.0, 0.0, 0.0])
                # signals, fills, wins, spent, win_shares, poly_fee_base, shares
                g[0] += 1
                if t["shares"] > 0:
                    g[1] += 1
                    g[2] += t["won"]
                    g[3] += t["spent"]
                    g[4] += t["shares"] if t["won"] else 0
                    g[5] += t["feeb"]
                    g[6] += t["shares"]
            if dkey in combos:
                trades[sid].append(combos[dkey])
    quality = {"rounds_total": len(summaries), "rounds_valid": valid, "excluded": bad}
    return trades, grid, quality


def run_all(rounds, strategies, settings=None):
    st = dict(DEFAULTS, **(settings or {}))
    trades, grid, quality = aggregate([summarize_round(r, strategies, st) for r in rounds], strategies, st)
    return trades, grid, quality, st


def build_results(summaries, strategies, st, extra=None):
    """The JSON the dashboard reads. Per-trade arrays are compact so the app can re-apply another fee."""
    trades, grid, quality = aggregate(summaries, strategies, st)
    out = {"settings": st, "grid_lat": GRID_LAT, "grid_stake": GRID_STAKE, "min_trades": MIN_TRADES,
           "quality": quality, "strategies": []}
    for s in strategies:
        tl = [t for t in trades[s.id]]
        f = [t for t in tl if t["shares"] > 0]
        out["strategies"].append({
            "id": s.id, "label": s.label, "kind": s.kind,
            "m_pct": metrics(tl, "pct", st["fee_pct"], st["poly_fee_rate"]),
            "m_poly": metrics(tl, "poly", st["fee_pct"], st["poly_fee_rate"]),
            "nofill_why": _count(t.get("why", "") for t in tl if t["shares"] <= 0),
            "t": {"start": [t["start"] for t in f], "side": "".join(t["side"][0] for t in f),
                  "won": "".join("1" if t["won"] else "0" for t in f),
                  "spent": [round(t["spent"], 5) for t in f], "shares": [round(t["shares"], 5) for t in f],
                  "feeb": [round(t["feeb"], 6) for t in f], "part": "".join("1" if t["fill"] == "partial" else "0" for t in f),
                  "sig": [t["sig_tr"] for t in f]},
            "grid": {k: [round(x, 5) if isinstance(x, float) else x for x in v] for k, v in grid[s.id].items()},
        })
    out["data_from"] = min((x["start"] for x in summaries), default=None)
    recent = sorted(summaries, key=lambda x: -x["start"])[:60]
    out["recent"] = [{k: r.get(k) for k in ("id", "start", "result", "ptb", "close", "n", "ok", "why")} for r in recent]
    if extra:
        out.update(extra)
    return out


def _count(it):
    d = {}
    for x in it:
        d[x] = d.get(x, 0) + 1
    return d
