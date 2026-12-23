import gzip,json,pandas as pd
B="/tmp/ot/bundle/predict-fun-data-samples/data/predict-fun/"
m={}
for l in gzip.open(B+"markets/predict-markets-2026-12-13.jsonl.gz"):
    r=json.loads(l)
    if r["asset"]=="btc" and r["interval_label"]=="5m": m[r["market_id"]]=r
off=[0,1,3,5,10]; out={k:{} for k in m}
def cost(levels,usd):   # effective cost per share net of fee (2% * min(p,1-p) per share, taken in shares)
    need,sh,g=usd,0.,0.
    for p,s in levels:
        x=min(need,p*s); q=x/p; g+=q; sh+=q*(1-.02*min(p,1-p)/p); need-=x
        if need<1e-9: return usd/g,usd/sh
    return None
for l in gzip.open(B+"orderbook/BTC-5M/BTC-5M-predict-orderbook-2026-12-13.jsonl.gz"):
    i=l.index(b'"market_id":')+12; mid=int(l[i:l.index(b',',i)])
    if mid not in m: continue
    j=l.index(b'"update_ts_ms":')+15; t=int(l[j:l.index(b',',j)])/1000-m[mid]["start_sec"]
    if t>11 or t<-20: continue
    for o in off:
        if t<=o: out[mid][o]=l
rows=[]
for k,r in m.items():
    d=dict(start=r["start_sec"],sp=float(r["start_price"] or 'nan'),ep=float(r["end_price"] or 'nan'))
    for o in off:
        l=out[k].get(o)
        if not l: continue
        p=json.loads(l)["payload"]; a=sorted(p["asks"]); b=sorted(p["bids"],reverse=True)
        for usd in(5,10):
            u=cost(a,usd); dn=cost([(round(1-x,4),s) for x,s in b],usd)
            if u: d[f"up{o}_{usd}"],d[f"upn{o}_{usd}"]=u
            if dn: d[f"dn{o}_{usd}"],d[f"dnn{o}_{usd}"]=dn
    rows.append(d)
pd.DataFrame(rows).sort_values("start").to_csv("/tmp/ot/w/book.csv",index=False)
