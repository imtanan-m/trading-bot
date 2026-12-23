"""15-minute OHLC of 8 majors (Binance public data) -> branch smc-data (kept out of main)."""
import gzip, os, subprocess, sys, time, tempfile
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "red4_strategy")
from download_data import get
T = tempfile.mkdtemp(); end = int(time.time()) // 900 * 900
for s in ("BTC", "ETH", "BNB", "XRP", "SOL", "DOGE", "ADA", "LINK"):
    def one(t): return [(k[0] // 1000, k[1], k[2], k[3], k[4], k[5]) for k in get("https://data-api.binance.vision/api/v3/klines", {"symbol": s + "USDT", "interval": "15m", "startTime": t * 1000, "endTime": (t + 900000) * 1000 - 1, "limit": 1000})]
    with ThreadPoolExecutor(8) as ex: r = sorted({k for c in ex.map(one, range(1546300800, end, 900000)) for k in c if k[0] < end})
    with gzip.open(f"{T}/{s}.csv.gz", "wt") as f: f.write("ts,open,high,low,close,volume\n"); f.writelines(",".join([str(k[0])] + [x.rstrip("0").rstrip(".") for x in k[1:]]) + "\n" for k in r)
    print(s, len(r), time.strftime("%Y-%m-%d", time.gmtime(r[0][0])), flush=True)
url = subprocess.check_output(["git", "remote", "get-url", "origin"], text=True).strip(); hdr = subprocess.run(["git", "config", "--get-all", "http.https://github.com/.extraheader"], capture_output=True, text=True).stdout.strip()
g = lambda *a: subprocess.run(["git", *(["-c", "http.https://github.com/.extraheader=" + hdr] if hdr else []), *a], cwd=T, check=True)
g("init", "-q", "-b", "smc-data"); g("config", "user.name", "trading-bot"); g("config", "user.email", "trading-bot@users.noreply.github.com"); g("add", "."); g("commit", "-qm", "15m data"); g("push", "-qf", url, "smc-data"); print("pushed")
