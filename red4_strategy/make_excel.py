"""Step 7 - Excel report (live formulas; change the yellow cells)."""
import json, pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.drawing.image import Image
from openpyxl.utils import get_column_letter as L
from clean_data import HERE
o = json.load(open(f"{HERE}/results/results.json")); wb = Workbook(); F = "Arial"; HD = PatternFill("solid", fgColor="1F3A5F"); YL = PatternFill("solid", fgColor="FFFF00"); line = Border(bottom=Side(style="thin", color="D5DAE1"))
P, M, I = "0.0%", '$#,##0.00;[Red]-$#,##0.00;-', "#,##0"


def sheet(name, title, note, first=False):
    ws = wb.active if first else wb.create_sheet(); ws.title = name; ws.sheet_view.showGridLines = False
    ws["A1"] = title; ws["A1"].font = Font(name=F, size=14, bold=True); ws["A2"] = note; ws["A2"].font = Font(name=F, size=10, color="555555"); return ws


def table(ws, r, heads, rows, fmts, widths=None):
    for j, h in enumerate(heads, 1):
        c = ws.cell(r, j, h); c.font = Font(name=F, bold=True, color="FFFFFF"); c.fill = HD; c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="left" if j == 1 else "center")
    ws.row_dimensions[r].height = 48
    for i, row in enumerate(rows, r + 1):
        for j, v in enumerate(row, 1):
            c = ws.cell(i, j, v); c.font = Font(name=F, size=10); c.border = line
            if fmts[j - 1]: c.number_format = fmts[j - 1]
            c.alignment = Alignment(horizontal="left" if j == 1 else "right")
    for j in range(1, len(heads) + 1):
        w = widths[j - 1] if widths else 13; ws.column_dimensions[L(j)].width = max(ws.column_dimensions[L(j)].width or 0, w)
    return r + len(rows)


R = o["real"]; m = pd.DataFrame(o["main"]); mm = lambda per, st, k=5, mk="Binance BTCUSDT": m[(m.period == per) & (m.settle == st) & (m.minutes == k) & (m.market == mk)].iloc[0]
ws = sheet("Khulasa", "4 laal candles ke baad UP: nateeja", "Paper backtest. Payout wale saare dollar SIMULATED hain; sirf 'Real rounds' sheet mein asli market ki qeemat aur nateeja hai.", True)
rows = []
for a, b, src in (("Binance 2017-2025, candle rule", mm("to 2025", "candle"), "Asli candles"), ("Binance 2017-2025, market rule (60s average)", mm("to 2025", "60s average"), "Asli candles, market jaisa settlement"), ("Bitstamp 2011-2025, candle rule", mm("to 2025", "candle", 5, "Bitstamp BTC/USD"), "Asli candles, alag market"),
                  ("Binance 2026 (unseen), candle rule", mm("2026 unseen", "candle"), "Asli candles"), ("Binance 2026 (unseen), market rule", mm("2026 unseen", "60s average"), "Asli candles, market jaisa settlement")): rows.append([a, int(b.predictions), int(b.wins), None, b.ci_low, b.ci_high, None, src])
rows.append([f"Asli recorded rounds, {R['first'][:10]} se {R['last'][:10]}", R["n"], R["wins"], None, R["ci_low"], R["ci_high"], None, "Asli market: asli nateeja"])
for i, r in enumerate(rows): n = 7 + i; r[3] = f"=C{n}/B{n}"; r[6] = f'=IF(E{n}>$B$4,"Upar",IF(F{n}<$B$4,"Neeche","Saaf nahi"))'
ws["A3"] = "Farzi payout (har $1 pe munafa)"; ws["B3"] = .95; ws["B3"].fill = YL; ws["B3"].number_format = "0.00"; ws["A4"] = "Break-even win rate"; ws["B4"] = "=1/(1+B3)"; ws["B4"].number_format = "0.00%"
for c in ("A3", "B3", "A4", "B4"): ws[c].font = Font(name=F, size=10, bold=True, color="0000FF" if c == "B3" else "000000")
e = table(ws, 6, ["Test (5-minute)", "Predictions", "Jeet", "Win rate", "95% range neeche", "95% range upar", "Break-even se?", "Data ki qisam"], rows, [None, I, I, "0.00%", "0.00%", "0.00%", None, None], [46, 13, 11, 11, 12, 12, 14, 38])
ws.cell(e + 2, 1, "Peela cell badlein to break-even aur saare hisaab khud badal jayenge.").font = Font(name=F, size=10, italic=True)
ws.add_image(Image(f"{HERE}/results/yearly.png"), f"A{e + 4}"); im = ws._images[0]; im.width, im.height = 820, 426

ws = sheet("Saal", "Saal ba saal", "Win rate formula se. 2026 un dino ka data hai jo backtest mein shamil nahi tha.")
rows = [[y["series"].split("|")[0], y["series"].split("|")[1], str(y["year"]), y["predictions"], y["wins"], f"=E{i}/D{i}", y["ci_low"], y["ci_high"], y["sequences"], y["five_loss_sequences"], f"=J{i}/I{i}", y["longest_losing_streak"], f"=F{i}-Khulasa!$B$4"] for i, y in enumerate(o["yearly"], 5)]
table(ws, 4, ["Market", "Settlement rule", "Saal", "Predictions", "Jeet", "Win rate", "95% neeche", "95% upar", "Sequences", "5-haar sequences", "5-haar %", "Lambi haar", "Break-even se farq"], rows, [None, None, None, I, I, "0.00%", "0.00%", "0.00%", I, I, "0.00%", I, '+0.00%;[Red]-0.00%;0.00%'], [20, 15, 9] + [12] * 10); ws.freeze_panes = "A5"

ws = sheet("Duration", "5, 10 aur 15 minute", "Stakes 5-10-15-20-25, payout 0.95. Dollar SIMULATED hain aur lamehdood paisa maan kar.")
table(ws, 4, ["Market", "Period", "Settlement rule", "Minute", "Predictions", "Win rate", "95% neeche", "95% upar", "EV / prediction", "EV / sequence", "Profit factor", "Max drawdown", "Sequences", "5-haar", "Lambi haar"], [[r["market"], r["period"], r["settle"], r["minutes"], r["predictions"], r["win_rate"], r["ci_low"], r["ci_high"], r["ev_per_prediction"], r["ev_per_sequence"], r["profit_factor"], r["max_drawdown_unlimited"], r["sequences"], r["five_loss_sequences"], r["longest_losing_streak"]] for r in o["main"]], [None, None, None, None, I, "0.00%", "0.00%", "0.00%", M, M, "0.00", M, I, I, I], [20, 14, 15] + [12] * 12); ws.freeze_panes = "A5"
ws = sheet("Variations", "Variations A se H", "Har variation alag chalayi gayi. Binance 2017-2025, candle rule, 5-minute, payout 0.95 (SIMULATED).")
table(ws, 4, ["Variation", "Predictions", "Win rate", "EV / prediction", "Munafa per $1 lagaya", "EV / sequence", "Max drawdown", "5-haar sequences", "Lambi haar"], [[r["name"], r["predictions"], r["win_rate"], r["ev_per_prediction"], r["net_per_dollar_staked"], r["ev_per_sequence"], r["max_drawdown_unlimited"], r["five_loss_sequences"], r["longest_losing_streak"]] for r in o["variations"]], [None, I, "0.00%", M, "0.0%", M, M, I, I], [40] + [13] * 8)
ws = sheet("Bankroll", "$100 ka account (SIMULATED)", "Paisa kam ho to bet nahi lagti aur account ruk jata hai. 'Naye account' = har Monday naya $100, 385 accounts.")
table(ws, 4, ["Settlement rule", "Stakes", "Payout", "Bets", "Paisa khatam?", "Aakhri balance", "Max drawdown", "Aakhri bet", "Naye account: 90 din mein khatam", "365 din mein khatam", "365 din baad munafe mein", "Khatam hone tak bets (median)"], [[r["settle"], r["stakes"], r["payout"], r["bets"], "Haan" if r["depleted"] else "Nahi", r["end_balance"], r["max_drawdown"], r["last_bet"], r["s90_depleted"], r["s365_depleted"], r["s365_in_profit"], r["s365_median_bets_to_depletion"]] for r in o["bankroll"]], [None, None, "0.00", I, None, M, M, None, "0%", "0%", "0%", I], [16, 17, 9, 10, 12, 14, 14, 18, 16, 14, 16, 16]); ws.freeze_panes = "A5"
ws = sheet("Halaat", "Market ke halaat aur waqt", "p < 0.05 ka matlab ausat se mukhtalif, lekin 96 alag tests mein ~5 sirf qismat se bhi aise nikalte hain.")
table(ws, 4, ["Settlement rule", "Group", "Halat", "Predictions", "Jeet", "Win rate", "95% neeche", "95% upar", "p (ausat se farq)"], [[r["settle"], r["group"], r["value"], r["n"], r["wins"], f"=E{i}/D{i}", r["ci_low"], r["ci_high"], r["p_vs_average"]] for i, r in enumerate(o["conditions"], 5)], [None, None, None, I, I, "0.00%", "0.00%", "0.00%", "0.000"], [16, 13, 20] + [12] * 6); ws.freeze_panes = "A5"; ws.auto_filter.ref = f"A4:I{4 + len(o['conditions'])}"
ws = sheet("Walk-forward", "Walk-forward imtihan", "Har saal ki setting sirf pichhle saalon ko dekh kar chuni, phir us saal pe chalayi. Stakes 5-25, payout 0.95 (SIMULATED).")
table(ws, 4, ["Settlement rule", "Saal", "Chuni gayi setting", "Predictions", "Win rate", "95% neeche", "95% upar", "EV / prediction", "Munafa per $1"], [[r["settle"], str(r["year"]), r["chosen"], r["predictions"], r["win_rate"], r["ci_low"], r["ci_high"], r["ev_per_prediction"], r["net_per_dollar_staked"]] for r in o["walkforward"]], [None, None, None, I, "0.00%", "0.00%", "0.00%", M, "0.0%"], [16, 9, 18] + [13] * 6)

t = pd.read_csv(f"{HERE}/results/trades_REAL_recorded_rounds.csv"); ws = sheet("Real rounds", "ASLI market: $100 account", f"Hamare recorder ke Polymarket BTC 5-minute rounds ({R['rounds']:,}). UP ki asli qeemat (~3 second baad), asli nateeja. Fee = 0.05 x p x (1-p) per share. Binance nahi.")
ws["A3"] = "Shuru ka balance"; ws["B3"] = 100; ws["B3"].number_format = M; ws["B3"].font = Font(name=F, color="0000FF"); ws["A3"].font = Font(name=F, bold=True, size=10); rows = []
for i, r in enumerate(t.itertuples(), 6): rows.append([r.round_start[:16], r.attempt, r.stake, r.up_price, f"=C{i}/D{i}", f"=E{i}*0.05*D{i}*(1-D{i})", r.result, f'=IF(G{i}="WIN",E{i},0)', f"=H{i}-C{i}-F{i}", f"={'$B$3' if i == 6 else f'J{i - 1}'}+I{i}"])
e = table(ws, 5, ["Round (UTC)", "Attempt", "Stake", "UP qeemat", "Shares", "Fee", "Nateeja", "Payout", "Net P&L", "Balance"], rows, [None, I, M, "0.0000", "0.00", M, None, M, M, M], [18] + [12] * 9); ws.freeze_panes = "A6"
ws.cell(e + 2, 1, f"Ruka kyunke agli bet ke paise nahi thay. Saare {R['n']} signals (4 ya zyada laal) mein UP {R['wins']} dafa jeeta.").font = Font(name=F, size=10, italic=True)

ws = sheet("Calculator", "Apna hisaab lagayein", "Peele cells badlein. Ye sirf ganit hai, peshgoi nahi. Maan liya gaya hai ke har round alag hai.")
inp = [("UP ki qeemat (0 se 1)", .505, "0.000"), ("Fee factor (Polymarket crypto 0.05)", .05, "0.00"), ("Win rate", R["win_rate"], "0.0%")]
for i, (a, b, f_) in enumerate(inp, 4): ws.cell(i, 1, a); c = ws.cell(i, 2, b); c.fill = YL; c.number_format = f_; c.font = Font(name=F, color="0000FF"); ws.cell(i, 1).font = Font(name=F, size=10)
ws["C6"] = "Asli rounds ka win rate dala hua hai"; ws["C6"].font = Font(name=F, size=10, color="555555")
rows = [[a, a * 5, f"=B{r}/$B$4", f"=C{r}*$B$5*$B$4*(1-$B$4)", f"=C{r}-B{r}-D{r}", f"=-B{r}-D{r}", f"=(1-$B$6)^(A{r}-1)", f"=G{r}*($B$6*E{r}+(1-$B$6)*F{r})", f"=B{r}/100"] for a, r in zip(range(1, 6), range(9, 14))]
table(ws, 8, ["Attempt", "Stake", "Shares", "Fee", "Jeet pe P&L", "Haar pe P&L", "Yahan tak pohanchne ka chance", "EV", "$100 ka % khatre mein"], rows, [None, M, "0.00", M, M, M, "0.0%", M, "0%"], [38] + [14] * 8)
for i, (a, b, f_) in enumerate((("EV per sequence", "=SUM(H9:H13)", M), ("Lagatar 5 haar ka chance", "=(1-B6)^5", "0.0%"), ("5 haar ka kul nuqsan", "=SUM(F9:F13)", M), ("Break-even win rate", "=B4+B5*B4*(1-B4)", "0.0%")), 15): ws.cell(i, 1, a).font = Font(name=F, bold=True, size=10); c = ws.cell(i, 2, b); c.number_format = f_; c.font = Font(name=F, bold=True, size=10)
ws = sheet("Data", "Data ki jaanch", "Missing candles bhari nahi gayin; jahan data nahi tha wahan trade nahi hui. 2010 ka bharose ke qabil 5-minute data nahi mila.")
table(ws, 4, ["Dataset", "Shuru", "Aakhir", "Candles", "Duplicate hataye", "Ghalat OHLC", "Missing", "Missing %", "Baghair trade", "Baghair trade %"], [[r["dataset"], r["first"], r["last"], r["raw_rows"], r["duplicates_removed"], r["invalid_ohlc_removed"], r["missing"], f"=G{i}/(D{i}+G{i})", r["no_trade_candles"], f"=I{i}/D{i}"] for i, r in enumerate(o["data"], 5)], [None, None, None, I, "0", "0", "0", "0.00%", I, "0.0%"], [20, 18, 18] + [14] * 7)
for w in wb: w.page_setup.orientation = "landscape"; w.page_setup.fitToWidth = 1; w.page_setup.fitToHeight = 0; w.sheet_properties.pageSetUpPr.fitToPage = True
wb.save(f"{HERE}/results/Red4_UP_backtest_report.xlsx")
