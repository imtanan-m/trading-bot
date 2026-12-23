"""ETH and BNB 5-minute opens from Binance public data (2021 -> now)."""
import gzip, sys, os, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "red4_strategy")
from download_data import get
for s in ("ETHUSDT", "BNBUSDT"):
    a, b = 1609459200, int(time.time()) // 300 * 300
    def one(t): return [(k[0] // 1000, float(k[1])) for k in get("https://data-api.binance.vision/api/v3/klines", {"symbol": s, "interval": "5m", "startTime": t * 1000, "endTime": (t + 300000) * 1000 - 1, "limit": 1000})]
    with ThreadPoolExecutor(6) as ex: r = sorted({k for c in ex.map(one, range(a, b, 300000)) for k in c})
    with gzip.open(f"research/hist/{s.lower()}_5m_open.csv.gz", "wt") as f: f.write("ts,open\n"); f.writelines(f"{t},{v!r}\n" if v < 1e5 else f"{t},{v}\n" for t, v in r)
    print(s, len(r), "of", (b - a) // 300, flush=True)
