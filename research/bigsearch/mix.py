import pandas as pd,numpy as np
r=pd.read_pickle("/tmp/nh.pkl"); A=pd.read_pickle("/tmp/A.pkl")
def go(r,s0,L=1):
    x=(1+L*r[s0:]).cumprod(); y=(len(x)/365); return round(100*x.iloc[-1]),round(((x/x.cummax()-1).min())*100)
for s0 in("2025","2026","2026-05-06"): print(s0,"near-high realistic $100->",go(r,s0))
t=A[("trend","all top1 longshort")]; m=.5*r+.5*t.reindex(r.index); y=lambda q:((1+q).groupby(q.index.year).prod()-1).mul(100).round(1).tolist()
print("near-high",y(r)); print("trend BTC LS",y(t)); print("50/50",y(m),"dd",((1+m).cumprod()/(1+m).cumprod().cummax()-1).min().round(3)); print("carry",y(A[("funding-carry (hedged)","BTC+ETH always")]))
mo=r.groupby([r.index.year,r.index.month]).apply(lambda q:(1+q).prod()-1); print("months green",(mo>0).mean().round(2),"worst",mo.min().round(3),"2025+",(mo.loc[2025:]>0).mean().round(2)); print("corr BTC",r.corr(A[("trend","all top1 long")]).round(2))
