import numpy as np,pandas as pd,sys,os; D="/home/claude/trading-bot/"; sys.path.insert(0,D+"red4_strategy"); from stats import wilson
f=pd.read_pickle(D+"red4_strategy/big_candle/f.pkl"); f=f[f.y!=0]; s=np.sign(f.run); w=f.y==-s
def yr(n,m):
    g=w[m].groupby(f.index[m].year).agg(["mean","size"]); L=w[m]["2026-05-06":]; l,h=wilson(L.sum(),len(L)); print(f"{n:42}",[f"{a*100:.0f}" for a in g["mean"]],"n26",g["size"].iloc[-1],f"| LIVE {L.mean()*100:.1f} ({l*100:.1f}-{h*100:.1f}) n{len(L)}")
mv,m12=f.runmove.abs(),f.m12*s; wk=f.wd>=5
for a in(2,2.5,3,3.5,4,5): 
    for b in(0,1,2): yr(f"weekend move>={a} m12>={b}",(mv>=a)&(m12>=b)&wk)
yr("weekday move>=3 m12>=1",(mv>=3)&(m12>=1)&~wk)
for d in range(7): yr(f"day {d} move>=3 m12>=1",(mv>=3)&(m12>=1)&(f.wd==d))
exec(open(D+"red4_strategy/big_candle/r3.py").read().split('print("rounds"')[0]); b["side"]=-np.sign(b.run)
for nm,m in(("weekend rule",(b.runmove.abs()>=3)&(b.m12*np.sign(b.run)>=1)&(b.wd>=5)),("weekend move>=2",(b.runmove.abs()>=2)&(b.m12*np.sign(b.run)>=1)&(b.wd>=5)),("weekday rule",(b.runmove.abs()>=3)&(b.m12*np.sign(b.run)>=1)&(b.wd<5))):
    x=b[m&(b.res!=0)]; q=x.side; win=x.res==q; o=f"{nm} n{len(x)} win {win.mean()*100:.1f} cost"
    for k in(0,1,2,3,5,10): c=np.where(q>0,x[f"u{k}"],x[f"d{k}"]).astype(float); o+=f" t{k} {np.nanmean(c)*100:.1f}±{np.nanstd(c)/len(c)**.5*196:.1f} ({np.nanmean(np.where(win,1/c-1,-1))*100:+.0f}%)"
    print(o); print(pd.Series(np.where(q>0,x.u2,x.d2).astype(float),x.index).groupby(x.index.date).agg(["mean","size"]).round(3).T.to_string())
