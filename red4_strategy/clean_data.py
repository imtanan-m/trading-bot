"""Step 2 - load, validate and clean. Returns a complete 5-minute UTC grid; missing candles stay missing (never invented)."""
import glob, os
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
END = pd.Timestamp("2026-01-01", tz="UTC")          # backtest ends 31 Dec 2025; 2026 is kept apart as unseen data


def load(name):
    files = sorted(glob.glob(f"{HERE}/data/{name}_*.csv.gz"))
    raw = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    rep = {"dataset": name, "raw_rows": len(raw), "duplicates_removed": int(raw.ts.duplicated().sum())}
    d = raw.drop_duplicates("ts").sort_values("ts")
    rep["off_grid_removed"] = int((d.ts % 300 != 0).sum()); d = d[d.ts % 300 == 0]
    o = d[["open", "high", "low", "close"]]
    bad = (o <= 0).any(axis=1) | (d.high < o.max(axis=1)) | (d.low > o.min(axis=1)) | o.isna().any(axis=1)
    rep["invalid_ohlc_removed"] = int(bad.sum()); d = d[~bad]
    grid = np.arange(d.ts.iloc[0], d.ts.iloc[-1] + 1, 300); rep["expected"] = len(grid); rep["missing"] = len(grid) - len(d)
    rep["missing_pct"] = rep["missing"] / len(grid); rep["no_trade_candles"] = int((d.volume == 0).sum()); rep["no_trade_pct"] = rep["no_trade_candles"] / len(d)
    d = d.set_index("ts").reindex(grid); d.index = pd.to_datetime(d.index, unit="s", utc=True)
    rep["first"], rep["last"] = str(d.index[0])[:16], str(d.index[-1])[:16]
    return d, rep
