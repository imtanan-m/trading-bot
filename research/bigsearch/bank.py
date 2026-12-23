import numpy as np,pandas as pd,sys; D="/home/claude/trading-bot/"; sys.path.insert(0,D+"red4_strategy"); from stats import wilson
f=pd.read_pickle(D+"red4_strategy/big_candle/f.pkl").dropna(subset=["y"]); s=np.sign(f.run); m=(f.runmove.abs()>=3)&(f.m12*s>=1)&(f.wd>=5); x=pd.DataFrame(dict(w=np.where(f.y==0,.5,(f.y==-s).astype(float))),f.index)[m.values]
def run(t,c,p,cap=None):
    b=pk=100;dd=0
    for r in t: 
        st=b*p; b+=st*(1/c-1) if r==1 else(0 if r==.5 else -st); pk=max(pk,b); dd=max(dd,1-b/pk)
    return b,dd
L=x["2026-05-06":].w; k=mx=0
for r in L: k=k+1 if r==0 else 0; mx=max(mx,k)
print("live bets",len(L),"win",(L==1).sum(),"streak",mx,"ties",(L==.5).sum()); wkd=L.groupby(pd.to_datetime(L.index.date)-pd.to_timedelta(L.index.weekday-5,unit="D"))
print("months",L[L!=.5].groupby(L[L!=.5].index.month).agg(["mean","size"]).round(3).T.to_string())
for p in(.01,.02,.03,.05):
    for c in(.54,.555,.57,.58,.60):
        b,d=run(L,c,p); mo=[run(L[(L.index>=a)&(L.index<a+pd.Timedelta(days=28))],c,p)[0] for a in pd.date_range("2026-05-09","2026-11-22",freq="7D",tz="UTC")]; we=np.array([run(g,c,p)[0] for _,g in wkd]); print(f"stake {p} cost {c}: $100->{b:.0f} dd {d*100:.0f}% | 4wk profitable {np.mean(np.array(mo)>100):.2f} worst {min(mo):.0f} med {np.median(mo):.0f} | weekends green {np.mean(we>100):.2f}")
z=(f.index.weekday>=5); hist=x.w[x.w!=.5]; tr=hist[:"2024"]; te=hist["2025":]; 
for n,g in(("2017-24",tr),("2025->now",te),("live",L[L!=.5])): print(n,len(g),round(g.mean()*100,1),[round(v*100,1) for v in wilson(g.sum(),len(g))])
e=.595/.555-1; print("bets to confirm vs cost .555 (95%,80% power)",(2.8*np.sqrt(.595*.405)/(.595-.555))**2)
