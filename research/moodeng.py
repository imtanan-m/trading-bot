import io, zipfile, requests, pandas as pd
B="https://data.binance.vision/data/futures/um/"; S="MOODENGUSDT"
def z(u):
    r=requests.get(u,timeout=25)
    if r.status_code!=200: return None
    f=zipfile.ZipFile(io.BytesIO(r.content)); return pd.read_csv(f.open(f.namelist()[0]))
m=requests.get("https://api.dexscreener.com/tokens/v1/solana/ED5nyyWEzpPPiWimP8vYm7sD7TD3LAt3Q3gRTWHzPJBY",timeout=25).json()
for p in m[:4]: print("dex",p["dexId"],p["baseToken"]["symbol"],p["priceUsd"],p.get("marketCap"),(p.get("liquidity")or{}).get("usd"),p.get("volume"),p.get("priceChange"))
print("spot",requests.get("https://data-api.binance.vision/api/v3/ticker/24hr?symbol="+S,timeout=20).text[:200])
k=[z(f"{B}monthly/klines/{S}/1d/{S}-1d-{t}.zip") for t in pd.period_range("2024-10","2026-11",freq="M")]
k+=[z(f"{B}daily/klines/{S}/1d/{S}-1d-{d.date()}.zip") for d in pd.date_range("2026-12-01","2026-12-30")]
k=pd.concat([x for x in k if x is not None]); k.index=pd.to_datetime(k.open_time,unit="ms"); k=k[["open","high","low","close","quote_volume"]].astype(float)
print(len(k),"ATH",k.high.max(),k.high.idxmax(),"low",k.low.min(),k.low.idxmin()); print(k.close.resample("ME").last().to_string()); print(k.tail(14).to_string())
for d in pd.date_range("2026-12-23","2026-12-30"):
    a=z(f"{B}daily/metrics/{S}/{S}-metrics-{d.date()}.zip"); p=z(f"{B}daily/premiumIndexKlines/{S}/1h/{S}-1h-{d.date()}.zip")
    if a is not None: a=a.sort_values("create_time"); print(d.date(),a[["sum_open_interest","sum_open_interest_value","count_long_short_ratio"]].tail(1).values,"prem",None if p is None else p.close.astype(float).mean())
u=k.high.rolling(7).max()/k.close.shift(7)-1; print("50%+ weeks", [str(x.date()) for x in u[(u>=.5)&(u.shift(1)<.5)].index])
