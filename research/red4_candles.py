"""After N red 5-minute BTC candles in a row, how often is the next one up? (Binance BTCUSDT 5m, 2017-08 -> now)"""
import gzip, os, time, requests
from concurrent.futures import ThreadPoolExecutor
S = requests.Session(); step = 300000 * 1000; t0 = 1502942400000; now = int(time.time() * 1000) // 300000 * 300000
def get(t):
    for a in range(6):
        try:
            r = S.get("https://data-api.binance.vision/api/v3/klines", params={"symbol": "BTCUSDT", "interval": "5m", "startTime": t, "endTime": t + step - 1, "limit": 1000}, timeout=30)
            if r.status_code == 200: return [(k[0] // 1000, float(k[1]), float(k[4])) for k in r.json() if k[0] < now - 300000 + 1]
        except Exception: pass
        time.sleep(2 * (a + 1))
    raise RuntimeError(t)
with ThreadPoolExecutor(6) as ex: K = [k for c in ex.map(get, range(t0, now, step)) for k in c]
print("candles", len(K), time.strftime("%Y-%m-%d", time.gmtime(K[0][0])), time.strftime("%Y-%m-%d", time.gmtime(K[-1][0])))
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hist")
with gzip.open(f"{D}/btc5m_dir.txt.gz", "wt") as f:   # start ts + U/D/= per candle, gaps as '.'
    f.write(str(K[0][0]) + "\n"); m = {k[0]: ("U" if k[2] > k[1] else "D" if k[2] < k[1] else "=") for k in K}
    f.write("".join(m.get(t, ".") for t in range(K[0][0], K[-1][0] + 1, 300)))
