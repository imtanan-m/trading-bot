import requests
H="https://data-api.binance.vision/api/v3/"
for s in ("JSTUSDT","币安人生USDT","HOMEUSDT","BANANAUSDT","DIAUSDT","BANKUSDT","CETUSUSDT","BTCUSDT"):
    k=requests.get(H+"klines",params=dict(symbol=s,interval="1d",limit=62),timeout=20).json()
    try: c=[float(x[4]) for x in k];h=[float(x[2]) for x in k];l=[float(x[3]) for x in k];print(s,"now",c[-1],"prev closes",c[-5:-1],"high/low today",h[-1],l[-1],"60d high before 29 Dec",max(h[:-2]),"14d low",min(l[-14:]),"vol M",[round(float(x[7])/1e6,2) for x in k[-4:]])
    except Exception as e: print(s,e,str(k)[:100])
