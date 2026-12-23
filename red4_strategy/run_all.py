"""Step 6 - run every test, save CSVs + charts + results.json. Usage: python run_all.py [folder with recorded real rounds]"""
import json, os, sys
import warnings; warnings.filterwarnings("ignore", message="obj.round")
import numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from clean_data import load, HERE, END
from strategy import *
from stats import *
from market_check import proxy, recorded, red_run
R = f"{HERE}/results"; os.makedirs(R, exist_ok=True); MAIN = "5-10-15-20-25"; out = {}
f = lambda d: {k: (None if v is None or (isinstance(v, float) and np.isnan(v)) else v.item() if hasattr(v, "item") else v) for k, v in d.items()}
NAMES = {"binance_btcusdt": "Binance BTCUSDT", "bitstamp_btcusd": "Bitstamp BTC/USD"}
raw = {k: load(k) for k in NAMES}; out["data"] = [r for _, r in raw.values()]
D = {k: d[d.index < END] for k, (d, _) in raw.items()}; NEW = raw["binance_btcusdt"][0][END:]
bd = D["binance_btcusdt"]; BASE = attempts(bd); PX = {k: proxy(raw["binance_btcusdt"][0], k) for k in (1, 2, 3)}
out["base_rate"] = {k: float((d.close >= d.open)[d.open.notna() & (d.volume > 0)].mean()) for k, d in D.items()}

# 1 main results, both markets, all durations, two settlement rules
rows = []
for name, d in D.items():
    for k in (1, 2, 3): rows.append(dict(market=NAMES[name], period="to 2025", settle="candle", minutes=k * 5, **f(summary(attempts(d, 4, k)))))
for lab, x in (("to 2025", bd), ("2026 unseen", NEW)):
    for k in (1, 2, 3):
        if lab != "to 2025": rows.append(dict(market="Binance BTCUSDT", period=lab, settle="candle", minutes=k * 5, **f(summary(attempts(x, 4, k)))))
        rows.append(dict(market="Binance BTCUSDT", period=lab, settle="60s average", minutes=k * 5, **f(summary(attempts(x, 4, k, settle=PX[k].reindex(x.index).values)))))
out["main"] = rows
# 2 variations (each labelled, never combined)
v = []
for N in (3, 4, 5, 6): v.append((f"{'ABCD'[N - 3]}. {N} red candles", attempts(bd, N), MAIN))
for i, dl in enumerate((1, 2, 3)): v.append((f"{'EFG'[i]}. 4 red, wait {dl * 5} min, then UP", attempts(bd, 4, 1, dl), MAIN))
for p in PROG: v.append((f"H. 4 red, stakes {p}", BASE, p))
v.append(("Check: tie counts as loss", attempts(bd, 4, tie_up=False), MAIN))
out["variations"] = [dict(name=n, **f(summary(t, p))) for n, t, p in v]
# 3 yearly
yr = []
for lab, t in [("Binance BTCUSDT|candle", attempts(raw["binance_btcusdt"][0])), ("Binance BTCUSDT|60s average", attempts(raw["binance_btcusdt"][0], settle=PX[1].values)), ("Bitstamp BTC/USD|candle", attempts(raw["bitstamp_btcusd"][0]))]:
    for y, g in t.groupby(t.entry_time.dt.year): s = summary(g); yr.append(dict(series=lab, year=int(y), **f({k: s[k] for k in ("predictions", "wins", "win_rate", "ci_low", "ci_high", "sequences", "five_loss_sequences", "longest_losing_streak", "net_if_unlimited_money")})))
out["yearly"] = yr
# 4 market conditions - regimes use only information known before the trade
day = bd.close.resample("1D").last(); r90 = (day / day.shift(90) - 1).shift(1); reg = pd.Series(np.where(r90 > .2, "Bull (90d > +20%)", np.where(r90 < -.2, "Bear (90d < -20%)", np.where(r90.isna(), None, "Sideways"))), day.index)
v1 = (np.log(bd.close).diff().resample("1D").std()).shift(1); vol = pd.Series(np.where(v1 > v1.rolling(365, min_periods=90).median(), "High volatility", "Low volatility"), v1.index).where(v1.rolling(365, min_periods=90).median().notna())
A = {"candle": BASE.copy(), "60s average": attempts(bd, settle=PX[1].reindex(bd.index).values)}; cond = []
for st_, t in A.items():
    dd = t.entry_time.dt.floor("1D"); keys = {"Trend": dd.map(reg), "Volatility": dd.map(vol), "Month": t.entry_time.dt.month, "Weekday": t.entry_time.dt.day_name(), "Hour UTC": t.entry_time.dt.hour}
    p0 = t.win.mean()
    for g, key in keys.items():
        for kv, q in t.groupby(key.values):
            w = int(q.win.sum()); lo, hi = wilson(w, len(q)); cond.append(dict(settle=st_, group=g, value=str(kv), n=len(q), wins=w, win_rate=w / len(q), ci_low=lo, ci_high=hi, p_vs_average=pval(w, len(q), p0)))
out["conditions"] = cond
# 5 bankroll $100
bk, ST = [], {"candle": BASE, "60s average": A["60s average"]}
for sname, t in ST.items():
    for prog in PROG:
        for po in PAYOUTS:
            r, dead = bankroll(t, prog, po); eq = np.r_[100, r.balance.values]; peak = np.maximum.accumulate(eq)
            bk.append(dict(settle=sname, stakes=prog, payout=po, bets=len(r), depleted=dead, end_balance=float(eq[-1]), lowest=float(eq.min()), max_drawdown=float((eq - peak).min()), max_drawdown_pct=float((eq / peak - 1).min()),
                           last_bet=str(r.settle_time.iloc[-1])[:16] if len(r) else "", **{f"s90_{a}": b for a, b in survival(t, prog, po, 90).items()}, **{f"s365_{a}": b for a, b in survival(t, prog, po, 365).items()}))
            if prog == MAIN: r.drop(columns=["ei", "si"]).round(4).to_csv(f"{R}/trades_bankroll_{sname.replace(' ', '_')}_payout{po:.2f}.csv.gz", index=False)
out["bankroll"] = bk
# 6 walk-forward: choose reds x duration on PAST years only, trade the next year
C = {(st_, N, k): attempts(raw["binance_btcusdt"][0], N, k, settle=PX[k].values if st_ != "candle" else None) for st_ in ST for N in (3, 4, 5, 6) for k in (1, 2, 3)}
wf = []
for st_ in ST:
    for y in range(2020, 2027):
        best = max(((N, k) for N in (3, 4, 5, 6) for k in (1, 2, 3)), key=lambda q: C[(st_, *q)].pipe(lambda t: t[t.entry_time.dt.year < y]).pipe(lambda t: pnl(t, "fixed 5", .95)[1].mean()))
        t = C[(st_, *best)]; t = t[t.entry_time.dt.year == y]; s = summary(t); wf.append(dict(settle=st_, year=y, chosen=f"{best[0]} red, {best[1] * 5} min", **f({k: s[k] for k in ("predictions", "win_rate", "ci_low", "ci_high", "ev_per_prediction", "net_per_dollar_staked")})))
out["walkforward"] = wf
# 7 real recorded rounds
if len(sys.argv) > 1:
    d = raw["binance_btcusdt"][0]; j = recorded(sys.argv[1]).join(pd.DataFrame({"candle": (d.close >= d.open).where(d.open.notna()), "avg60": PX[1], "run": red_run(d)}), how="inner").dropna(subset=["candle", "avg60"])
    q = j[j.run >= 4]; w = int(q.up.sum()); lo, hi = wilson(w, len(q)); a = q.dropna(subset=["ask"]); fee = .05 * a.ask * (1 - a.ask)      # fee per share
    # the $100 progressive account on real rounds: every bet at the real recorded UP price, real result, taker fee included
    bal, seq_, cnt, i, led = 100.0, 0, 0, 0, []; J = j.reset_index().rename(columns={"index": "start"})
    while i < len(J):
        r = J.iloc[i]
        if seq_ == 0 and cnt < 4: cnt = 0 if r.candle else cnt + 1; i += 1; continue
        if pd.isna(r.ask): i += 1; continue
        b = PROG[MAIN][seq_]; sh = b / r.ask; fe = sh * .05 * r.ask * (1 - r.ask)
        if bal < b + fe: break
        p = (sh if r.up else 0) - b - fe; bal += p; led.append(dict(round_start=r.start, attempt=seq_ + 1, stake=b, up_price=r.ask, shares=sh, fee=fe, result="WIN" if r.up else "LOSS", payout=sh if r.up else 0, pnl=p, balance=bal)); i += 1
        seq_ = 0 if r.up or seq_ == 4 else seq_ + 1; cnt = 0
    L = pd.DataFrame(led); L.round(4).to_csv(f"{R}/trades_REAL_recorded_rounds.csv", index=False)
    real_acc = dict(acc_bets=len(L), acc_wins=int((L.result == "WIN").sum()), acc_end=float(bal), acc_low=float(L.balance.min()), acc_stopped=i < len(J), acc_five=int(((L.attempt == 5) & (L.result == "LOSS")).sum()))
    out["real"] = f(dict(**real_acc, rounds=len(j), first=str(j.index[0])[:16], last=str(j.index[-1])[:16], agree_candle=float((j.candle == j.up).mean()), agree_avg=float((j.avg60 == j.up).mean()), n=len(q), wins=w, win_rate=w / len(q), ci_low=lo, ci_high=hi,
        ask_all=float(j.ask.mean()), ask_signal=float(a.ask.mean()), breakeven=float((a.ask + fee).mean()), flat5_net=float((5 / a.ask * a.up - 5 - 5 / a.ask * fee).sum()), implied_payout=float(((1 - a.ask - fee) / (a.ask + fee)).mean())))
for k, t in {"binance_candle": BASE, "binance_60s_average": A["60s average"], "bitstamp_candle": attempts(D["bitstamp_btcusd"])}.items(): t.drop(columns=["ei", "si"]).round(4).to_csv(f"{R}/trades_all_signals_{k}.csv.gz", index=False)
json.dump(out, open(f"{R}/results.json", "w"), indent=1, default=float)

# charts
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25, "font.size": 11}); B, G, X = "#2a6fbb", "#d9822b", "#666"
fig, ax = plt.subplots(figsize=(10, 5.2)); Y = pd.DataFrame(yr)
for (s_, lab, c) in (("Binance BTCUSDT|candle", "Candle close rule", B), ("Binance BTCUSDT|60s average", "Market rule (60 s average)", G)):
    q = Y[Y.series == s_]; ax.errorbar(q.year, q.win_rate * 100, yerr=[(q.win_rate - q.ci_low) * 100, (q.ci_high - q.win_rate) * 100], marker="o", capsize=3, lw=2, color=c, label=lab)
ax.axhline(51.28, color=X, ls="--", lw=1.2); ax.text(2018.1, 50.75, "break-even at 0.95 payout: 51.3%", color=X, fontsize=10); ax.set_ylabel("UP win rate, %"); ax.set_title("UP after 4 red 5-minute candles, by year (Binance BTCUSDT)", loc="left"); ax.legend(frameon=False); ax.set_xticks(range(2017, 2027)); ax.axvspan(2025.5, 2026.5, color="#000", alpha=.05); ax.text(2026, ax.get_ylim()[1], "unseen", ha="center", va="top", fontsize=9, color=X); fig.tight_layout(); fig.savefig(f"{R}/yearly.png", dpi=150)
for kind in ("equity", "drawdown"):
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.8))
    for ax, (sname, t) in zip(axs, ST.items()):
        for po, c in zip((.80, .90, .95, 1.0), ("#b33", "#d9822b", "#2a6fbb", "#2b8a57")):
            r, dead = bankroll(t, MAIN, po); e = pd.Series(np.r_[100, r.balance], [t.entry_time.iloc[0], *r.settle_time]); e = e if kind == "equity" else e - e.cummax()
            ax.plot(e.index, e.values, color=c, lw=1.6, label=f"payout {po:.2f}" + (" (depleted)" if dead else ""))
        ax.set_title({"candle": "Candle close rule", "60s average": "Market rule (60 s average)"}[sname], loc="left"); ax.legend(frameon=False, fontsize=9); ax.set_ylabel("balance, $" if kind == "equity" else "below previous peak, $")
        ax.yaxis.set_major_formatter(lambda x, _: f"{x:,.0f}")
    fig.suptitle(f"SIMULATED {kind}: $100 start, 5-10-15-20-25, assumed payouts, 2017-2025", x=.01, ha="left"); fig.tight_layout(); fig.savefig(f"{R}/{kind}.png", dpi=150)
