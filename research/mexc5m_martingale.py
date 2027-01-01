"""User's strategy on 5-minute Up/Down: after 2 Ups in a row buy Down at the start (only if it pays 1.5x+): $10, after each loss +$5 on the next round, after a win back to $10 and wait for 2 Ups again. Start $100."""
import glob, gzip, json, math, sys
import numpy as np, pandas as pd
LAUNCH, FEE = pd.Timestamp("2026-07-24 10:00").timestamp(), pd.Timestamp("2026-08-21 16:00").timestamp(); STOP = pd.Timestamp("2026-08-21 04:00").timestamp(); day = lambda t: pd.to_datetime(t, unit="s").strftime("%d %b %H:%M")
D = {c: pd.read_csv(f"research/hist/mexc5m_{c}.csv.gz") for c in ("btc", "eth")}
print("== does the rebuilt round match real MEXC pages (start, baseline, final)?")
for s, b, f in (("2026-09-01 13:00", 2445.68, 2440.18), ("2026-09-01 09:15", 2444.99, 2444.20), ("2026-09-01 09:00", 2447.79, 2445.33), ("2026-09-01 04:50", 2471.31, 2470.10), ("2026-09-28 21:55", 2674.46, 2673.25), ("2026-11-05 04:10", 2418.91, 2418.06), ("2026-08-06 00:25", 1911.71, 1913.32)):
    r = D["eth"][D["eth"].ts == pd.Timestamp(s).timestamp()].iloc[0]; print(s, "MEXC", b, f, round(f - b, 2), "| ours avg", r.avg_before, r.avg_end, round(r.avg_end - r.avg_before, 2), "| start price", r.open, "close", r.close)
def prep(d):
    d = d[(d.ts >= LAUNCH) & ~((d.ts >= STOP) & (d.ts < FEE))].reset_index(drop=True).copy(); d["up"] = d.avg_end > d.avg_before; d["up_open"] = d.avg_end > d.open
    v = np.log(d.close / d.open).abs().rolling(48, min_periods=6).mean().shift(1).fillna(.0008).clip(lower=1e-4); d["z"] = (np.log(d.p10 / d.avg_before) / v).clip(-4, 4); X = d.z.values; y = d.up.values.astype(float); a = b = 0.
    for _ in range(30): p = 1 / (1 + np.exp(-(a + b * X))); W = p * (1 - p); g = np.array([(y - p).sum(), ((y - p) * X).sum()]); H = np.array([[W.sum(), (W * X).sum()], [(W * X).sum(), (W * X * X).sum()]]); a, b = np.array([a, b]) + np.linalg.solve(H, g)
    d["pd"] = 1 - 1 / (1 + np.exp(-(a + b * X))); return d
def play(t, up, pay, start=100., step=5., base=10., need=2, trace=None, unlimited=False, minpay=1.5):
    """pay = what $1 on Down returns when it wins. -> dict. Never below zero: the last bet is what is left, then it is over."""
    bal, k, run, n, w, peak, low, bust, last, lev = start, 0, 0, 0, 0, start, start, None, None, []
    for i in range(len(t)):
        if last is not None and t[i] - last != 300: run = 0; k = 0
        last = t[i]
        if (k > 0 or run >= need) and pay[i] >= minpay:
            st = base + step * k; st = st if unlimited else min(st, bal); n += 1; win = not up[i]; bal += st * (pay[i] - 1) if win else -st; w += win; lev.append((k, win))
            if trace is not None: trace.append((t[i], st, win, pay[i], bal))
            k = 0 if win else k + 1; peak = max(peak, bal); low = min(low, bal)
            if not unlimited and bal < 1: bust = t[i]; break
        run = run + 1 if up[i] else 0
    return dict(end=round(bal, 2), n=n, win=round(100 * w / max(1, n), 2), peak=round(peak, 2), low=round(low, 2), bust=bust and day(bust), t=bust, maxk=max([a for a, _ in lev], default=0) + 1, lev=lev)
if __name__ == "__main__":
    B = {}
    for f in sorted(glob.glob("/tmp/pd/rounds/*/*.json.gz")):
        r = json.load(gzip.open(f))
        if r.get("market") != "btc5" or r.get("result") not in ("UP", "DOWN"): continue
        ix = {c: i for i, c in enumerate(r["cols"])}; x = next((q for q in r.get("snaps") or [] if 285 <= q[ix["tr"]] <= 297 and q[ix["dasks"]]), None); a = None
        if x:
            left, sh = 20., 0.
            for p, z in x[ix["dasks"]]: u = min(left, p * z); sh += u / p; left -= u
            a = 20 / sh if left < .01 else None
        B[r["start"]] = (r["result"] == "UP", a)
    T = np.array(sorted(B)); bu = np.array([B[t][0] for t in T]); ba = np.array([B[t][1] or np.nan for t in T]); print("\nrecorded Polymarket rounds", len(T), day(T[0]), "->", day(T[-1]), "mean Down ask", np.nanmean(ba).round(4))
    E = {c: prep(d) for c, d in D.items()}; m = E["btc"].merge(pd.DataFrame(dict(ts=T, bu=bu, ba=ba)), on="ts"); print("same winner as the official result:", (m.up == m.bu).mean().round(4), "| our fair Down price vs real ask: mean", m.pd.mean().round(4), m.ba.mean().round(4), "corr", m.pd.corr(m.ba).round(3), "abs diff of ask-(p+.01)", (m.ba - m.pd - .01).abs().mean().round(4))
    for c, d in E.items():
        t, u = d.ts.values, d.up.values; print(f"\n##### {c.upper()} {day(t[0])} -> {day(t[-1])}, rounds {len(d)}, Up share {u.mean():.4f}")
        r = np.zeros(len(u), int)
        for i in range(1, len(u)): r[i] = r[i - 1] + 1 if u[i - 1] and t[i] - t[i - 1] == 300 else 0
        print("P(Down) after k Ups:", {k: (round(100 * (~u[r == k]).mean(), 2), int((r == k).sum())) for k in range(2, 10)}, "longest Up run", r.max() + 1); print("P(Down) after k Ups, baseline = start price:", {k: round(100 * (~d.up_open.values[r == k]).mean(), 2) for k in range(2, 6)})
        fee = np.where(t >= FEE, .975, 1.); ask = np.clip(d.pd.values + .01, .02, .99); S = {"REAL-LIKE odds (fair +1c, MEXC fee)": fee / ask, "flat 51c + fee": fee / .51, "flat 50c + fee": fee / .5, "flat 50c, never a fee": np.full(len(t), 2.)}
        for n, pay in S.items():
            tr = []; x = play(t, u, pay, trace=tr); q = play(t, u, pay, unlimited=True); L = pd.DataFrame(q["lev"], columns=["k", "w"]); print(f"{n:36s} end ${x['end']} bets {x['n']} win {x['win']}% peak ${x['peak']} bust {x['bust']} | bottomless pocket: P&L {q['end'] - 100:.0f} bets {q['n']} win {q['win']}% lowest {q['low'] - 100:.0f} most losses in a row {q['maxk']}")
            st = np.searchsorted(t, np.arange(t[0], t[-1] - 30 * 86400, 86400 / 4)); Z = [play(t[i:i + 8640], u[i:i + 8640], pay[i:i + 8640]) for i in st]; h = np.array([(z["t"] - t[i]) / 3600 if z["t"] else 9e9 for z, i in zip(Z, st)]); print(f"      {len(Z)} different start times, 30 days each: bust in 24h {100 * (h < 24).mean():.0f}% 3d {100 * (h < 72).mean():.0f}% 7d {100 * (h < 168).mean():.0f}% 30d {100 * (h < 720).mean():.0f}%, median life {np.median(h):.0f}h, median peak ${np.median([z['peak'] for z in Z]):.0f}, reached $200 {100 * np.mean([z['peak'] >= 200 for z in Z]):.0f}%, in profit after 30d {100 * np.mean([z['end'] > 100 for z in Z]):.0f}%")
            if n.startswith("REAL"): print("      first bets:", [(day(a), b, "WIN" if w else "LOSS", round(p, 2), round(e, 1)) for a, b, w, p, e in tr[:8]], "\n      last bets:", [(day(a), round(b, 1), "WIN" if w else "LOSS", round(p, 2), round(e, 1)) for a, b, w, p, e in tr[-8:]])
    print("\n##### recorded real prices (BTC, Polymarket books), MEXC fee and no fee")
    for n, f in (("MEXC fee", .975), ("no fee", 1.)):
        pay = np.where(np.isnan(ba), 0, f / ba); x = play(T, bu, pay); q = play(T, bu, pay, unlimited=True); print(n, {k: v for k, v in x.items() if k not in ("lev", "t")}, "| bottomless", q["end"] - 100, q["n"], q["win"])
    r = np.zeros(len(bu), int)
    for i in range(1, len(bu)): r[i] = r[i - 1] + 1 if bu[i - 1] and T[i] - T[i - 1] == 300 else 0
    g = r >= 2; print("after 2+ Ups: n", g.sum(), "Down won", (~bu[g]).mean().round(4), "mean Down ask", np.nanmean(ba[g]).round(4), "pays 1.5x+ (with fee)", np.nanmean(.975 / ba[g] >= 1.5).round(3))
