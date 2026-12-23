import sys; sys.path.insert(0,"red4_strategy")
import numpy as np,pandas as pd,warnings; warnings.filterwarnings("ignore")
from clean_data import load; from stats import wilson
d,_=load("binance_btcusdt"); d=d.ffill(limit=3)
o=d.open; r=np.log(o.shift(-1)/o); y=np.sign(r)             # y = this round's result, known at its end
f=pd.DataFrame(index=d.index); R=r.shift(1)                 # last COMPLETED round
vol=R.rolling(288).std(); f["vol"]=vol; f["volrel"]=vol/vol.rolling(288*30).median()
for k in (1,2,3,6,12,24,48,144,288): f[f"m{k}"]=R.rolling(k).sum()/(vol*np.sqrt(k))
s=np.sign(R).fillna(0).values; run=np.zeros(len(s))
for i in range(1,len(s)): run[i]=0 if s[i]==0 else (run[i-1]+s[i] if run[i-1]*s[i]>0 else s[i])
f["run"]=run
a=np.abs(run).astype(int); cs=np.r_[0,np.nancumsum(R.values)]; ix=np.arange(len(s)); f["runmove"]=(cs[ix+1]-cs[ix+1-a])/vol.values
v=d.volume.shift(1); f["vr"]=v/v.rolling(288).median(); f["vr6"]=v.rolling(6).mean()/v.rolling(288).median()
hi,lo,cl,op=(d[x].shift(1) for x in("high","low","close","open")); rng=(hi-lo).replace(0,np.nan); f["clpos"]=(cl-lo)/rng; f["body"]=(cl-op)/rng; f["rng"]=rng/op/vol
f["h"]=d.index.hour; f["wd"]=d.index.weekday
for k in(24,288): 
    mx,mn=hi.rolling(k).max(),lo.rolling(k).min(); f[f"pos{k}"]=(o-mn)/(mx-mn)
up=R.clip(lower=0).ewm(alpha=1/14).mean(); dn=(-R.clip(upper=0)).ewm(alpha=1/14).mean(); f["rsi"]=100*up/(up+dn)
f["y"]=y; f=f.replace([np.inf,-np.inf],np.nan); f.to_pickle("red4_strategy/big_candle/f.pkl")
f=f[f.run.abs()>=1].dropna()
side=-np.sign(f.run); f["win"]=(f.y*side>0); f=f[f.y!=0]
f["arun"]=f.run.abs(); f["amove"]=(f.runmove.abs()); f["last"]=(f.m1*np.sign(f.run)); f["trend"]=f.m288*np.sign(f.run); f["clx"]=np.where(f.run>0,f.clpos,1-f.clpos); f["rsix"]=np.where(f.run>0,f.rsi,100-f.rsi); f["posx"]=np.where(f.run>0,f.pos288,1-f.pos288)
per={"17-21":(None,"2021"),"22-24":("2022","2024"),"25-Apr26":("2025","2026-05-05"),"LIVE":("2026-05-06",None)}
def show(n,m):
    out=[]
    for k,(a_,b_) in per.items():
        x=f.loc[a_:b_].win[m.loc[a_:b_]]; l,h=wilson(x.sum(),len(x)); out.append(f"{x.mean()*100:5.1f}±{(h-l)*50:3.1f} n{len(x):6}")
    print(f"{n:34}"," | ".join(out))
print(per.keys())
b=f.arun>=3
for q in(1,2,3,4,6,8): show(f"run>={q}",f.arun>=q)
for nm,c,cuts in(("total move/sd","amove",(1,2,3,4,6,8,12)),("last candle/sd","last",(.5,1,2,3,4,6)),("vol ratio","vr",(1,2,4,8)),("trend 24h same side","trend",(-1,0,1)),("close at extreme","clx",(.5,.8,.95)),("rsi","rsix",(60,70,80,85,90)),("24h range pos","posx",(.5,.9,1.0)),("volrel","volrel",(.5,1,2,3))):
    for q in cuts: show(f"run>=1 {nm}>={q}",f[c]>=q)
for q in(2,3,4,6): 
    for g in(2,4): show(f"run>={q} & last>={g}",(f.arun>=q)&(f["last"]>=g))
    for g in(4,8): show(f"run>={q} & move>={g}",(f.arun>=q)&(f.amove>=g))
    show(f"run>={q} & last<0.5",(f.arun>=q)&(f["last"]<.5))
