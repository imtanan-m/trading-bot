"""BTC 5-minute UP/DOWN: every 1-, 2- and 3-condition rule on closed candles. Chosen on 2020-2024, exam 2025 -> now."""
import numpy as np,pandas as pd,itertools,os
D=os.path.dirname(os.path.abspath(__file__)); f=pd.read_pickle(D+"/../../red4_strategy/big_candle/f.pkl")["2020":]; f=f[f.run.abs()>=1].dropna(); f=f[f.y!=0]
s=np.sign(f.run); fade=(f.y==-s).values; E={}
def b(n,x,c,ge=True):
    for q in c: E[f"{n}{'>=' if ge else '<'}{q}"]=(n,(x>=q).values if ge else (x<q).values)
b("run",f.run.abs(),(2,3,4,5,6,7)); b("move",f.runmove.abs(),(1,2,3,4,6)); b("last",f.m1*s,(1,1.5,2,2.5,3)); b("last",f.m1*s,(.3,.5),False); b("vol",f.vr,(1.5,2,3,5)); b("vol",f.vr,(.5,1),False)
b("volat",f.volrel,(1,1.5,2)); b("volat",f.volrel,(.7,1),False); up=f.run>0
b("m12",f.m12*s,(1,2,3)); b("m12",f.m12*s,(-1,0),False); b("m24h",f.m288*s,(0,1)); b("m24h",f.m288*s,(-1,0),False); b("rsi",pd.Series(np.where(up,f.rsi,100-f.rsi),f.index),(60,70,75,80)); b("clpos",pd.Series(np.where(up,f.clpos,1-f.clpos),f.index),(.8,.95)); b("clpos",pd.Series(np.where(up,f.clpos,1-f.clpos),f.index),(.5,.7),False)
b("range",f.rng,(2,3,5))
for n,a in (("asia",range(0,8)),("eu",range(8,14)),("us",range(14,21)),("late",range(21,24))): E[n]=("h",np.isin(f.h,list(a)))
E["weekend"]=("wd",(f.wd>=5).values);E["weekday"]=("wd",(f.wd<5).values);E["after-red"]=("dir",(~up).values);E["after-green"]=("dir",up.values)
Y=f.index.year.values; tr=Y<=2024; te=~tr; live=(f.index>="2026-05-06"); ks=list(E); M=np.array([E[k][1] for k in ks]); R=[]
def ev(name,m):
    a=m&tr; n=a.sum()
    if n<1500: return
    w=fade[a].mean(); t=m&te; l=m&live; yy=[fade[m&(Y==k)].mean() for k in range(2020,2025)]
    R.append((name,n,w,min(yy+[1]),max(yy+[0]),t.sum(),fade[t].mean() if t.any() else np.nan,l.sum(),fade[l].mean() if l.any() else np.nan))
for r in(1,2,3):
    for c in itertools.combinations(range(len(ks)),r):
        if len({E[ks[i]][0] for i in c})<r: continue
        m=M[c[0]]
        for i in c[1:]: m=m&M[i]
        ev(" & ".join(ks[i] for i in c),m)
T=pd.DataFrame(R,columns="rule n win minY maxY n_te win_te n_live win_live".split()); print("rules",len(T))
print("fade side: train win>=56%",(T.win>=.56).sum(),"of these exam >=56%:",((T.win>=.56)&(T.win_te>=.56)).sum()," >=55%:",((T.win>=.56)&(T.win_te>=.55)).sum()); print("best follow side train",(1-T.win.min()).round(4),"its exam",(1-T.win_te[T.win.idxmin()]).round(4))
z=(T.win-.5)/np.sqrt(.25/T.n); T["lcb"]=T.win-1.96*np.sqrt(T.win*(1-T.win)/T.n)
print(T.sort_values("lcb",ascending=False).head(25).round(3).to_string()); print("top100 mean train",T.nlargest(100,"lcb").win.mean().round(4),"exam",T.nlargest(100,"lcb").win_te.mean().round(4),"live",T.nlargest(100,"lcb").win_live.mean().round(4))
