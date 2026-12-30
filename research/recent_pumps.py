"""What did recent Binance spot pumps (+100% within 7 days) have in common the day BEFORE they started? Compared with all other coins. Then: can that be used forward?"""
import io, os, sys, time, zipfile, json
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pump_research as P
from engine.pump import features
H = "https://data-api.binance.vision/api/v3/klines"; s = requests.Session(); pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 500)
def kl(c, i, n=1000):
    for k in range(4):
        try:
            r = s.get(H, params=dict(symbol=c.replace("/", ""), interval=i, limit=n), timeout=25)
            if r.status_code == 200:
                z = pd.DataFrame([[float(v) for v in x[:11]] for x in r.json()]).iloc[:, [0, 1, 2, 3, 4, 5, 7, 10]]; z.columns = ["ts", "open", "high", "low", "close", "volume", "qv", "tb"]; z.index = pd.to_datetime(z.ts, unit="ms", utc=True); return z.drop(columns="ts")
        except Exception: pass
        time.sleep(2)
meta = {}
try:
    for x in s.get("https://www.binance.com/bapi/asset/v2/public/asset-service/product/get-products?includeEtf=false", timeout=30, headers={"User-Agent": "Mozilla/5.0"}).json()["data"]:
        if x["q"] == "USDT": meta[x["b"]] = (x.get("cs"), x.get("tags") or [])
except Exception as e: print("products failed", repr(e)[:100])
print("meta", len(meta), list(meta.items())[:3])
if len(meta) < 100:
    for p in range(1, 9):
        r = s.get("https://api.coingecko.com/api/v3/coins/markets", params=dict(vs_currency="usd", per_page=250, page=p), timeout=30)
        if r.status_code != 200: time.sleep(30); continue
        for x in r.json(): meta.setdefault(x["symbol"].upper(), (x["circulating_supply"], []))
        time.sleep(7)
    print("coingecko meta", len(meta))
C = P.all_usdt_coins(); btc = kl("BTC/USDT", "1d")
def one(c):
    d, w = kl(c, "1d"), kl(c, "1w")
    if d is None or w is None or len(d) < 90: return None
    f = features(d, btc); b = c.split("/")[0]; wa = w["high"].cummax().shift(1).reindex(d.index, method="ffill"); ath = pd.concat([d["high"].cummax(), wa], axis=1).max(axis=1)
    f["below"] = d.close / ath - 1; f["low1y"] = d.close / d.low.rolling(365, min_periods=60).min() - 1; f["low30"] = d.close / d.low.rolling(30).min() - 1
    f["mcap"] = d.close * (meta.get(b, (None, []))[0] or np.nan); f["turn"] = f.qvol30 / f.mcap; f["days"] = [(t - w.index[0]).days for t in d.index]
    m7p = d.high.rolling(7).max() / d.close.shift(7) - 1; f["prev"] = (m7p >= .5).astype(float).rolling(180, min_periods=30).max(); f["since"] = (~(m7p >= .5)).astype(int).groupby((m7p >= .5).cumsum()).cumsum()
    f["taker3"] = d.tb.rolling(3).sum() / d.qv.rolling(3).sum(); f["btc30"] = (btc.close / btc.close.shift(30) - 1).reindex(d.index)
    f["max7"] = d.high[::-1].rolling(7, min_periods=7).max()[::-1].shift(-1) / d.close - 1; f["min7"] = d.low[::-1].rolling(7, min_periods=7).min()[::-1].shift(-1) / d.close - 1
    for n in (3, 7, 14): f[f"c{n}"] = d.close.shift(-n) / d.close - 1
    f["px"] = d.close; f["o"], f["h"], f["l"] = d.open, d.high, d.low; f["coin"] = b; f["mon"] = "Monitoring" in meta.get(b, (0, []))[1]; f["seed"] = "Seed" in meta.get(b, (0, []))[1]; return f
with ThreadPoolExecutor(6) as ex: X = [x for x in ex.map(one, C) if x is not None]
D = pd.concat(X); D = D[D.qvol30 >= 5e4]; print("coins", len(X), "last", D.index.max()); D.to_pickle("/tmp/D.pkl")
last = D.index.max(); ev = []
for f in X:
    f = f[f.index >= last - pd.Timedelta(days=400)]; i = 0
    while i < len(f) - 1:
        n = min(7, len(f) - 1 - i); w = f.h.values[i + 1:i + 1 + n]
        if f.qvol30.iloc[i] >= 5e4 and w.max() / f.px.iloc[i] >= 2:
            j = i
            while j < i + n - 1 and f.h.iloc[j + 1] / f.px.iloc[j] < 1.2: j += 1        # last calm close before the first +20% day
            k = j + 1 + int(np.argmax(f.h.values[j + 1:min(len(f), j + 15)])); r = f.iloc[j]; e = r.to_dict(); e.update(t=f.index[j], pk=f.h.iloc[k] / r.px - 1, dpk=k - j, aft7=f.px.iloc[k + 7] / f.h.iloc[k] - 1 if k + 7 < len(f) else np.nan, net14=f.px.iloc[k + 14] / r.px - 1 if k + 14 < len(f) else np.nan, d1=f.px.iloc[j + 1] / r.px - 1); ev.append(e); i = k + 10
        else: i += 1
E = pd.DataFrame(ev).sort_values("t"); R = E[E.t >= last - pd.Timedelta(days=90)]
cols = ["coin", "t", "pk", "dpk", "aft7", "mcap", "qvol30", "below", "low1y", "low30", "range30", "vspike", "vtrend", "ret1", "ret7", "ret30", "taker3", "prev", "since", "days", "mon", "seed"]
print("\nEVENTS last 90d:", len(R), " last 400d:", len(E)); print(R[cols].assign(t=R.t.dt.date, mcap=(R.mcap / 1e6).round(1), qvol30=(R.qvol30 / 1e6).round(2)).round(2).to_string())
FE = ["mcap", "qvol30", "turn", "below", "low1y", "low30", "range30", "vspike", "vtrend", "ret1", "ret7", "ret30", "taker3", "prev", "days", "mon", "seed", "px"]
B = D[D.index >= last - pd.Timedelta(days=90)]; print("\nMEDIAN pumps vs all (90d) | (400d)"); BA = D[D.index >= last - pd.Timedelta(days=400)]
for c in FE: g = (lambda z: z[c].astype(float).mean() if c in ("prev", "mon", "seed") else z[c].median()); print(f"{c:9s} {g(R):14.4g} {g(B):14.4g} | {g(E):14.4g} {g(BA):14.4g}")
print("peak day med", R.dpk.median(), "7d after peak med", R.aft7.median(), "net 14d after peak med", R.net14.median(), "first day close med", R.d1.median()); print("events by month", E.groupby(E.t.dt.strftime("%Y-%m")).size().to_dict())
# forward test: the chance of +50% within 7 days by bucket
print("\nBUCKETS chance of +50% in 7d, lift, avg close7 | 90d then 400d..90d")
Y = D.dropna(subset=["max7", "c7"]); new = Y[Y.index >= last - pd.Timedelta(days=90)]; old = Y[(Y.index < last - pd.Timedelta(days=90)) & (Y.index >= last - pd.Timedelta(days=400))]
BK = dict(mcap=[0, 5e6, 1e7, 2e7, 5e7, 2e8, 1e13], qvol30=[0, 2e5, 5e5, 2e6, 1e7, 1e13], turn=[0, .02, .05, .1, .3, 99], below=[-1, -.98, -.95, -.9, -.8, -.5, .1], low1y=[-1, .1, .25, .5, 1, 3, 1e9], range30=[0, .15, .25, .4, .7, 99], vspike=[0, .5, 1, 2, 4, 1e9], ret7=[-1, -.15, -.05, .05, .15, .4, 99], prev=[-1, .5, 2], days=[0, 200, 400, 800, 1500, 9999], taker3=[0, .46, .48, .5, .52, 1])
for c, b in BK.items():
    for z, n in ((new, "90d"), (old, "old")): g = z.groupby(pd.cut(z[c], b), observed=True).agg(n=("max7", "size"), p=("max7", lambda v: 100 * (v >= .5).mean()), c7=("c7", lambda v: 100 * v.mean())); print(c, n, " | ".join(f"{str(i)}: {r.p:.1f}% ({r.c7:+.1f}) n{int(r.n)}" for i, r in g.iterrows()))
for z, n in ((new, "90d"), (old, "old")): print("BASE", n, 100 * (z.max7 >= .5).mean(), 100 * (z.max7 >= 1).mean(), "c7", 100 * z.c7.mean())
E.to_json("research/recent_pumps_events.json", orient="records", date_format="iso"); D[D.index >= last - pd.Timedelta(days=430)].reset_index().to_parquet("research/recent_pumps_days.parquet") if len(sys.argv) > 9 else None
try: D[D.index >= last - pd.Timedelta(days=430)].astype({c: "float32" for c in D.select_dtypes("float64").columns}).to_pickle("research/recent_pumps_days.pkl.gz")
except Exception as e: print(e)
