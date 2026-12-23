"""Step 1b - 1-minute Binance BTCUSDT, stored as the average price of each minute ((O+H+L+C)/4).
Used to imitate the prediction market's real settlement: 60-second average price at the start vs at the end of the round."""
import gzip, os, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from download_data import D, get


def one(t):
    return [(k[0] // 1000, round(sum(map(float, k[1:5])) / 4, 3)) for k in get("https://data-api.binance.vision/api/v3/klines",
            {"symbol": "BTCUSDT", "interval": "1m", "startTime": t * 1000, "endTime": (t + 60000) * 1000 - 1, "limit": 1000})]


if __name__ == "__main__":
    import calendar
    os.makedirs(D, exist_ok=True); end = int(time.time()) // 60 * 60 - 60
    for y in range(2017, time.gmtime(end).tm_year + 1):
        p = f"{D}/binance_1m_avg_{y}.csv.gz"; a = max(1502942400, calendar.timegm((y, 1, 1, 0, 0, 0))); b = min(end, calendar.timegm((y + 1, 1, 1, 0, 0, 0)))
        if os.path.exists(p) and b < end: continue
        with ThreadPoolExecutor(8) as ex: rows = sorted({k for c in ex.map(one, range(a, b, 60000)) for k in c if a <= k[0] < b})
        with gzip.open(p, "wt") as f: f.write("ts,avg\n"); f.writelines(f"{t},{v}\n" for t, v in rows)
        print("1m", y, len(rows), "of", (b - a) // 60, flush=True)
