"""Longest hourly BTC/ETH history we can get for free: Bitstamp (BTC from 2011, ETH from 2017) + Binance (from 2017)."""
import gzip, os, time, requests
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hist")
os.makedirs(OUT, exist_ok=True)
S = requests.Session()


def get(url, params):
    for a in range(6):
        try:
            r = S.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
            print("http", r.status_code, r.text[:120], flush=True)
        except Exception as e:
            print("err", e, flush=True)
        time.sleep(3 * (a + 1))
    raise RuntimeError(url)


def save(name, rows):
    rows = [rows[k] for k in sorted(rows)]
    with gzip.open(f"{OUT}/{name}.csv.gz", "wt") as f:
        f.write("ts,open,high,low,close,volume\n")
        for r in rows:
            f.write(",".join(str(x) for x in r) + "\n")
    iso = lambda t: time.strftime("%Y-%m-%d %H:%M", time.gmtime(t))
    gaps = [(rows[i - 1][0], rows[i][0]) for i in range(1, len(rows)) if rows[i][0] - rows[i - 1][0] > 3600]
    zero = sum(1 for r in rows if float(r[5]) == 0)
    print(name, len(rows), iso(rows[0][0]), "->", iso(rows[-1][0]), "gaps", len(gaps),
          "biggest h", max([(b - a) / 3600 for a, b in gaps] or [0]), "zero-volume", zero, flush=True)


now = int(time.time()) // 3600 * 3600
for pair, start in (("btcusd", 1313625600), ("ethusd", 1502841600)):
    rows, t = {}, start
    while t < now:
        js = get(f"https://www.bitstamp.net/api/v2/ohlc/{pair}/", {"step": 3600, "limit": 1000, "start": t})
        for c in js["data"]["ohlc"]:
            k = int(c["timestamp"])
            if k < now:
                rows[k] = (k, float(c["open"]), float(c["high"]), float(c["low"]), float(c["close"]), float(c["volume"]))
        t += 1000 * 3600
        time.sleep(0.12)
    save("bitstamp_" + pair, rows)
for sym in ("BTCUSDT", "ETHUSDT"):
    rows, t = {}, 1502928000000
    while True:
        js = get("https://data-api.binance.vision/api/v3/klines", {"symbol": sym, "interval": "1h", "limit": 1000, "startTime": t})
        if not js:
            break
        for c in js:
            if c[0] // 1000 < now:
                rows[c[0] // 1000] = (c[0] // 1000, float(c[1]), float(c[2]), float(c[3]), float(c[4]), float(c[5]))
        if len(js) < 1000:
            break
        t = js[-1][0] + 1
    save("binance_" + sym.lower(), rows)
