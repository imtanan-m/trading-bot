"""BTC/ETH 5-minute rounds since the MEXC Up/Down launch, from Binance 1-second candles: price at the start, average of the last minute (MEXC: 20 prices)."""
import io, os, zipfile, requests, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
R=os.path.dirname(os.path.abspath(__file__))
def day(a):
    s,d=a; u=f"https://data.binance.vision/data/spot/daily/klines/{s}/1s/{s}-1s-{d}.zip"
    for k in range(4):
        try:
            r=requests.get(u,timeout=90)
            if r.status_code==404: return a,None
            r.raise_for_status(); z=zipfile.ZipFile(io.BytesIO(r.content)); x=pd.read_csv(z.open(z.namelist()[0]),header=None,usecols=[0,1,4]); break
        except Exception as e: time.sleep(3)
    else: return a,None
    t=x[0].values; t=t//(10**6 if t[0]>1e14 else 1000); return a,(t,x[1].values,x[4].values)
for s in("BTCUSDT","ETHUSDT"):
    D=[str(d.date()) for d in pd.date_range("2026-07-23",pd.Timestamp.utcnow().date())]
    with ThreadPoolExecutor(6) as ex: X=dict(ex.map(day,[(s,d) for d in D]))
    bad=[k[1] for k,v in X.items() if v is None]; V=[v for v in X.values() if v]; t=np.concatenate([v[0] for v in V]);o=np.concatenate([v[1] for v in V]);c=np.concatenate([v[2] for v in V]); i=np.argsort(t);t,o,c=t[i],o[i],c[i]
    f=pd.Series(c,t); f=f[~f.index.duplicated()].reindex(range(t[0],t[-1]+1)).ffill(limit=30); a=f.values; op=pd.Series(o,t); op=op[~op.index.duplicated()].reindex(f.index).fillna(f).values; t0=int(t[0]); rows=[]
    for g in range(t0//300*300+600,int(t[-1])+1-300+1,300):
        k=g-t0; w=lambda e:a[e-60:e][2::3].mean()
        rows.append((g,op[k],w(k),w(k+300),a[k+299],a[k+10],a[k+30]))
    q=pd.DataFrame(rows,columns=["ts","open","avg_before","avg_end","close","p10","p30"]).round(4); q.to_csv(f"{R}/hist/mexc5m_{s[:3].lower()}.csv.gz",index=False); print(s,len(q),"missing",bad,pd.to_datetime(q.ts.iloc[[0,-1]],unit="s").tolist(),"nan",int(q.isna().any(axis=1).sum()))
