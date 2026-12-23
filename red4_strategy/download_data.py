"""Step 1 - download real 5-minute candles in chunks and store them locally (re-runs only fetch what is missing).
  binance_btcusdt  : Binance spot BTCUSDT, from its listing (Aug 2017)
  bitstamp_btcusd  : Bitstamp BTC/USD, from Aug 2011 (a DIFFERENT market, always reported separately)
No trustworthy 5-minute exchange data exists for 2010 (we found none), so 2010 is reported as missing."""
import gzip, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import requests
D = os.environ.get("RED4_DATA") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"); S = requests.Session()


def get(url, params):
    for a in range(8):
        try:
            r = S.get(url, params=params, timeout=30)
            if r.status_code == 200: return r.json()
        except requests.RequestException: pass
        time.sleep(2 * (a + 1))
    raise RuntimeError(f"download failed: {url} {params}")


def binance(t):
    return [(k[0] // 1000, k[1], k[2], k[3], k[4], k[5]) for k in get("https://data-api.binance.vision/api/v3/klines",
            {"symbol": "BTCUSDT", "interval": "5m", "startTime": t * 1000, "endTime": (t + 300000) * 1000 - 1, "limit": 1000})]


def bitstamp(t):
    return [(int(k["timestamp"]), k["open"], k["high"], k["low"], k["close"], k["volume"]) for k in
            get("https://www.bitstamp.net/api/v2/ohlc/btcusd/", {"step": 300, "limit": 1000, "start": t})["data"]["ohlc"] if t <= int(k["timestamp"]) < t + 300000]


def run(name, fn, start, workers):
    end = int(time.time()) // 300 * 300
    for y in range(time.gmtime(start).tm_year, time.gmtime(end).tm_year + 1):
        path = f"{D}/{name}_{y}.csv.gz"
        a = max(start, int(time.mktime((y, 1, 1, 0, 0, 0, 0, 0, 0)) - time.timezone)); b = min(end, int(time.mktime((y + 1, 1, 1, 0, 0, 0, 0, 0, 0)) - time.timezone))
        if os.path.exists(path) and b < end: continue
        with ThreadPoolExecutor(workers) as ex: chunks = list(ex.map(fn, range(a, b, 300000)))
        rows = sorted({k[0]: k for c in chunks for k in c if a <= k[0] < b}.values())
        with gzip.open(path, "wt") as f:
            f.write("ts,open,high,low,close,volume\n"); f.writelines(",".join(map(str, r)) + "\n" for r in rows)
        print(name, y, len(rows), "candles of", (b - a) // 300, flush=True)


if __name__ == "__main__":
    os.environ["TZ"] = "UTC"; time.tzset() if hasattr(time, "tzset") else None
    os.makedirs(D, exist_ok=True)
    run("binance_btcusdt", binance, 1502942400, 6)
    run("bitstamp_btcusd", bitstamp, 1313625600, 4)
