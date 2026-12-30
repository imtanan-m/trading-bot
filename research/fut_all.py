"""Every Binance USDT perpetual (also the ones without a spot pair, also delisted ones), last 300 days: daily candles + open interest + long/short ratios + futures-spot gap."""
import io, os, re, threading, time, zipfile
from concurrent.futures import ThreadPoolExecutor
import pandas as pd, requests
R = os.path.dirname(os.path.abspath(__file__)); B = "https://data.binance.vision/data/futures/um/"; L = threading.local(); T0 = time.time(); END = T0 + 140 * 60; UA = {"User-Agent": "Mozilla/5.0"}
def get(u, hdr=None):
    if not hasattr(L, "s"): L.s = requests.Session()
    for k in range(3):
        try:
            r = L.s.get(u, timeout=20)
            if r.status_code == 404: return None
            if r.ok:
                z = zipfile.ZipFile(io.BytesIO(r.content)); d = pd.read_csv(z.open(z.namelist()[0]), header=None, low_memory=False)
                if isinstance(d.iloc[0, 0], str) and not d.iloc[0, 0][:1].isdigit(): d.columns = d.iloc[0]; d = d.iloc[1:]
                return d
        except Exception: time.sleep(1)
def ls(pre):
    S, m = [], ""
    while True:
        x = requests.get(f"https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?delimiter=/&prefix={pre}&marker={m}", timeout=30).text; p = re.findall(r"<Prefix>" + re.escape(pre) + r"([^<]+)/</Prefix>", x); S += p
        if "<IsTruncated>true" not in x or not p: return S
        m = pre + p[-1] + "/"
U = [s for s in ls("data/futures/um/daily/metrics/") if s.endswith("USDT")]
# supply + "is it a crypto coin": spot product list, Binance Alpha list, CoinGecko
sup = {}
for x in requests.get("https://www.binance.com/bapi/asset/v2/public/asset-service/product/get-products?includeEtf=false", timeout=30, headers=UA).json()["data"]:
    if x["q"] == "USDT" and x.get("cs"): sup.setdefault(x["b"], []).append(("spot", float(x["c"]), float(x["cs"])))
for x in requests.get("https://www.binance.com/bapi/defi/v1/public/wallet-direct/buw/wallet/cex/alpha/all/token/list", timeout=30, headers=UA).json()["data"]:
    if x.get("circulatingSupply") and not x.get("stockState"): sup.setdefault(x["symbol"].upper(), []).append(("alpha", float(x["price"] or 0), float(x["circulatingSupply"])))
for p in range(1, 11):
    for k in range(4):
        r = requests.get("https://api.coingecko.com/api/v3/coins/markets", params=dict(vs_currency="usd", per_page=250, page=p), timeout=30)
        if r.status_code == 200: break
        time.sleep(35)
    if r.status_code == 200:
        for x in r.json(): sup.setdefault(x["symbol"].upper(), []).append(("cg", float(x["current_price"] or 0), float(x["circulating_supply"] or 0)))
    time.sleep(8)
print("supply names", len(sup), "symbols", len(U), round(time.time() - T0), flush=True)
months = [str(m) for m in pd.period_range("2021-01", "2026-11", freq="M")]; days = [str(d.date()) for d in pd.date_range("2026-12-01", "2026-12-30")]
def candles(s):
    o = []
    for m in reversed(months):
        d = get(f"{B}monthly/klines/{s}/1d/{s}-1d-{m}.zip")
        if d is None:
            if o: break
            if m < "2026-02": return s, None
            continue
        o.append(d.iloc[:, [0, 1, 2, 3, 4, 7, 10]].set_axis(["ts", "o", "h", "l", "c", "qv", "tb"], axis=1))
    for m in days:
        d = get(f"{B}daily/klines/{s}/1d/{s}-1d-{m}.zip")
        if d is not None: o.append(d.iloc[:, [0, 1, 2, 3, 4, 7, 10]].set_axis(["ts", "o", "h", "l", "c", "qv", "tb"], axis=1))
    if not o: return s, None
    x = pd.concat(o).astype(float).drop_duplicates("ts").sort_values("ts"); x.index = pd.to_datetime(x.ts, unit="ms", utc=True); return s, x.drop(columns="ts")
with ThreadPoolExecutor(48) as ex: K = {s: x for s, x in ex.map(candles, U) if x is not None and x.index[-1] >= pd.Timestamp("2026-03-15", tz="UTC")}
print("candles", len(K), round(time.time() - T0), flush=True); keep = {}
for s, x in K.items():
    b = re.sub(r"USDT$", "", s); m = re.match(r"^(10+)(?=\D)", b); f = float(m.group(1)) if m else 1.; n = b[len(m.group(1)):] if m else b; px = x.c.iloc[-1] / f; best = None
    alive = x.index[-1] >= pd.Timestamp("2026-12-28", tz="UTC")
    for src, p, q in sup.get(n, []) + (sup.get(b, []) if m else []):
        gap = abs(p / px - 1) if p > 0 else 9
        if q > 0 and (not alive or gap < .3 or (src == "spot" and not m)) and (best is None or gap < best[2]): best = (src, q / f, gap)
    if best: keep[s] = (best[0], best[1], alive)
print("crypto with known supply", len(keep), "no match:", [s for s in K if s not in keep and K[s].index[-1] >= pd.Timestamp("2026-12-28", tz="UTC")], flush=True)
pd.concat({s: K[s].assign(sup=keep[s][1], src=keep[s][0]) for s in keep}).to_pickle(R + "/fut_px.pkl.gz")
def day(a):
    s, d = a
    if time.time() > END: return None
    m = get(f"{B}daily/metrics/{s}/{s}-metrics-{d}.zip")
    if m is None or not len(m): return None
    m = m.sort_values("create_time"); g = lambda k: float(pd.to_numeric(m[k], errors="coerce").tail(12).mean()); p = get(f"{B}daily/premiumIndexKlines/{s}/1h/{s}-1h-{d}.zip")
    return (s, d, g("sum_open_interest"), g("sum_open_interest_value"), g("count_long_short_ratio"), g("sum_toptrader_long_short_ratio"), g("count_toptrader_long_short_ratio"), float(pd.to_numeric(m["sum_taker_long_short_vol_ratio"], errors="coerce").median()), float(pd.to_numeric(p.iloc[:, 4], errors="coerce").mean()) if p is not None else None)
J = [(s, str(d.date())) for d in pd.date_range("2026-03-01", "2026-12-30", tz="UTC")[::-1] for s in keep if K[s].index[0] <= d <= K[s].index[-1]]; print("jobs", len(J), flush=True)
with ThreadPoolExecutor(64) as ex: X = [x for x in ex.map(day, J) if x]
M = pd.DataFrame(X, columns=["s", "d", "oi", "oiv", "ls", "top", "topc", "tk", "prem"]); M.astype({c: "float32" for c in M.columns[4:]}).to_pickle(R + "/fut_metrics.pkl.gz"); print("metrics", len(M), M.d.min(), M.d.max(), round(time.time() - T0))
