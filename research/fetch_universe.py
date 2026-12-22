"""Daily candles of EVERY Binance USDT pair incl. delisted ones (no survivorship bias) + real funding rates of major perps."""
import gzip, io, os, re, time, zipfile, requests
from concurrent.futures import ThreadPoolExecutor
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hist"); os.makedirs(OUT, exist_ok=True)
S = requests.Session(); B = "https://data-api.binance.vision"


def get(url, params=None, js=True):
    for a in range(6):
        try:
            r = S.get(url, params=params, timeout=30)
            if r.status_code == 200: return r.json() if js else r.content
            if r.status_code in (400, 404): return None
        except Exception: pass
        time.sleep(2 * (a + 1))
    return None


info = get(B + "/api/v3/exchangeInfo")
syms = [(s["symbol"], s["status"]) for s in info["symbols"] if s["quoteAsset"] == "USDT"]
print("USDT symbols", len(syms), "not trading", sum(1 for s in syms if s[1] != "TRADING"), flush=True)


def daily(sym):
    rows, t = [], 1502928000000
    while True:
        js = get(B + "/api/v3/klines", {"symbol": sym, "interval": "1d", "limit": 1000, "startTime": t})
        if not js: break
        rows += [(sym, c[0] // 86400000, c[1], c[2], c[3], c[4], c[7]) for c in js if c[6] < time.time() * 1000]
        if len(js) < 1000: break
        t = js[-1][0] + 1
    return rows


with ThreadPoolExecutor(6) as ex: R = list(ex.map(daily, [s for s, _ in syms]))
with gzip.open(f"{OUT}/universe_1d.csv.gz", "wt") as f:
    f.write("sym,day,open,high,low,close,qvol\n")
    for rows in R:
        for r in rows: f.write(",".join(map(str, r)) + "\n")
print("symbols with data", sum(1 for r in R if r), "rows", sum(map(len, R)), flush=True)

PERP = ["BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "ADA", "LINK", "AVAX", "LTC"]
now = time.gmtime(); months = [f"{y}-{m:02d}" for y in range(2020, 2027) for m in range(1, 13) if (y, m) < (now.tm_year, now.tm_mon)]


def fund(a):
    c, m = a
    z = get(f"https://data.binance.vision/data/futures/um/monthly/fundingRate/{c}USDT/{c}USDT-fundingRate-{m}.zip", js=False)
    if not z: return []
    zf = zipfile.ZipFile(io.BytesIO(z)); out = []
    for ln in zf.read(zf.namelist()[0]).decode().splitlines():
        p = ln.split(",")
        if p[0].isdigit(): out.append((c, int(p[0]) // 1000, p[2]))
    return out


with ThreadPoolExecutor(8) as ex: F = list(ex.map(fund, [(c, m) for c in PERP for m in months]))
with gzip.open(f"{OUT}/funding.csv.gz", "wt") as f:
    f.write("coin,ts,rate\n")
    for rows in F:
        for r in rows: f.write(",".join(map(str, r)) + "\n")
n = {c: sum(len(r) for r in F if r and r[0][0] == c) for c in PERP}; print("funding rows", n)
