"""Builds the event table: forecast vs actual (Forex Factory calendar) + BTC/ETH price path around each release.
Usage: prep.py <dir with ff.csv, cm.csv, bitstamp 1m files> -> events.csv, m1.npy"""
import sys, re, numpy as np, pandas as pd, os
D = sys.argv[1]
EV = {"CPI m/m": ("CPI", -1), "Core CPI m/m": ("CoreCPI", -1), "CPI y/y": ("CPIyy", -1), "Core CPI y/y": ("CoreCPIyy", -1), "Non-Farm Employment Change": ("NFP", -1), "Unemployment Rate": ("Unemp", 1),
      "Average Hourly Earnings m/m": ("AHE", -1), "Federal Funds Rate": ("FOMC", -1), "Core PCE Price Index m/m": ("PCE", -1), "PPI m/m": ("PPI", -1), "Core PPI m/m": ("CorePPI", -1),
      "Retail Sales m/m": ("Retail", -1), "ISM Manufacturing PMI": ("ISMm", -1), "ISM Services PMI": ("ISMs", -1), "ADP Non-Farm Employment Change": ("ADP", -1), "JOLTS Job Openings": ("JOLTS", -1),
      "Unemployment Claims": ("Claims", 1), "Advance GDP q/q": ("GDP", -1)}
def num(s):
    if not isinstance(s, str): return np.nan
    m = re.search(r"(-?[\d.]+)\s*([KMB%]?)\s*$", s.replace(",", "").replace("<", ""))
    return float(m[1]) * {"K": 1e3, "M": 1e6, "B": 1e9}.get(m[2], 1) if m else np.nan
d = pd.read_csv(f"{D}/ff.csv", encoding="utf-8-sig"); d = d[(d.currency == "USD") & d.event.isin(EV)].copy()
d["day"] = pd.to_datetime(d.date.str[4:], format="%b %d %Y"); d = d[d.day >= "2010-01-01"]
ok = d.time.str.match(r"^\d+:\d+$", na=False); print("rows without a clock time dropped:", d[~ok][["date", "event", "time"]].values.tolist()); d = d[ok]
d["t"] = pd.to_datetime(d.day.dt.strftime("%Y-%m-%d ") + d.time).dt.tz_localize("UTC")
d["ny"] = d.t.dt.tz_convert("America/New_York").dt.strftime("%H:%M")
for c in ("actual", "forecast", "previous"): d[c + "_raw"] = d[c]; d[c] = d[c].map(num)
# December 2026 prints were still blank in the calendar file: filled from news reports (CNBC 4 Dec, CoinDesk/BeInCrypto 10 Dec, Fed 9 Dec)
FILL = {("2026-12-04", "Non-Farm Employment Change"): (-6000, None), ("2026-12-04", "Unemployment Rate"): (4.0, None), ("2026-12-09", "Federal Funds Rate"): (4.25, None), ("2026-12-10", "CPI m/m"): (-.1, -.1), ("2026-12-10", "Core CPI m/m"): (.2, .2), ("2026-12-10", "CPI y/y"): (3.7, 3.7), ("2026-12-10", "Core CPI y/y"): (2.9, 2.9)}
for (dd, ev), (ac, fc) in FILL.items():
    m = (d.day == dd) & (d.event == ev) & d.actual.isna(); assert m.sum() == 1, (dd, ev); d.loc[m, "actual"] = ac
    if fc is not None: d.loc[m, "forecast"] = fc
d["k"] = d.event.map(lambda e: EV[e][0]); d["sg"] = d.event.map(lambda e: EV[e][1]); d["ts"] = d.t.astype("int64") // 10**9 if str(d.t.dtype).startswith("datetime64[ns") else d.t.astype("datetime64[ns, UTC]").astype("int64") // 10**9
print(d.groupby("k").ny.value_counts().groupby(level=0).head(4).to_string())
d[["k", "sg", "ts", "t", "ny", "actual", "forecast", "previous", "actual_raw", "forecast_raw", "previous_raw"]].to_csv(f"{D}/events.csv", index=False)
if not os.path.exists(f"{D}/m1.npy"):
    a = pd.concat([pd.read_csv(f"{D}/btcusd_bitstamp_1min_2012-2025.csv.gz", usecols=["timestamp", "open", "close", "volume"]), pd.read_csv(f"{D}/btcusd_bitstamp_1min_latest.csv", usecols=["timestamp", "open", "close", "volume"])]).drop_duplicates("timestamp").sort_values("timestamp")
    t0 = int(a.timestamp.iloc[0]); n = int((a.timestamp.iloc[-1] - t0) // 60 + 1); c = np.full(n, np.nan); v = np.zeros(n); i = ((a.timestamp - t0) // 60).astype(int).values
    c[i] = a.close.values; v[i] = a.volume.values; print("minutes", n, "missing", int(np.isnan(c).sum()), "t0", t0)
    c = pd.Series(c).ffill().values; np.save(f"{D}/m1.npy", c); np.save(f"{D}/v1.npy", v.astype("f4")); open(f"{D}/t0", "w").write(str(t0))
