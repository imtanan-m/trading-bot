import sys; sys.path.insert(0,"red4_strategy")
import numpy as np,pandas as pd; from stats import wilson
exec(open("red4_strategy/big_candle/r3.py").read().split("def ev(")[0])
f=pd.read_pickle("red4_strategy/big_candle/f.pkl"); f["last"]=f.m1*np.sign(f.run); L=f.loc["2026-05-06 05:30":].dropna(subset=["y"])
side=-np.sign(L.run); y=L.y
def single(m): x=L[m]; return pd.DataFrame(dict(att=1,res=np.where(x.y==side[m],1.,np.where(x.y==0,.5,0.)),side=side[m]))
def two(m):
    o=[];i=0;Y=y.values;S=side.values;M=m.values;T=L.index
    while i<len(L):
        if not M[i]: i+=1; continue
        sd=S[i]
        for a in(1,2):
            if i>=len(L): break
            r=1. if Y[i]==sd else(.5 if Y[i]==0 else 0.); o.append((T[i],a,r,sd)); i+=1
            if r==1: break
    return pd.DataFrame(o,columns=["t","att","res","side"]).set_index("t")
def eq(t,cost,pct,fixed):
    bal=pk=100.;dd=0;lowest=100
    for a,r in zip(t.att,t.res):
        st=(100 if fixed else bal)*pct[a-1]
        if st>bal: return bal,1.,0
        bal+=st*(1/cost-1) if r==1 else(0 if r==.5 else -st); pk=max(pk,bal); dd=max(dd,1-bal/pk)
    return bal,dd,1
def rep(n,t,costs,pct):
    x=t[t.res!=.5]; w=x.res.sum(); l,h=wilson(w,len(x)); s=mx=0
    for r in x.res: s=0 if r else s+1; mx=max(mx,s)
    print(f"{n:34} bets {len(x)} win {w/len(x)*100:.1f} ({l*100:.1f}-{h*100:.1f}) streak {mx} months",x.res.groupby(x.index.strftime('%m')).mean().mul(100).round(1).tolist())
    for c in costs:
        b1,d1,_=eq(t,c,pct,False); b2,d2,a2=eq(t,c,pct,True); E=[]
        for s0 in pd.date_range("2026-05-11","2026-11-23",freq="7D",tz="UTC"):
            q=t[(t.index>=s0)&(t.index<s0+pd.Timedelta(days=30))]; E.append(eq(q,c,pct,False)[0])
        E=np.array(E); st=np.where(x.att==1,pct[0],pct[-1])*100; pn=np.where(x.res==1,st*(1/c-1),-st)
        print(f"    cost {c}: % stake {b1:.0f} dd {d1*100:.0f}% | fixed {b2:.0f} dd {d2*100:.0f}% | per $ {pn.sum()/st.sum()*100:+.1f}% | 30d profit share {np.mean(E>100):.2f} med {np.median(E):.0f} min {E.min():.0f}")
six=pd.Series(False,L.index); ar=L.run.abs()
new=(ar>=2)&(L["last"]>=2)
rep("OLD 6 candles 5/10",two(ar>=6),(.54,.55,.56),(.05,.10))
rep("OLD 6 candles single 5",single(ar>=6),(.54,.55,.56),(.05,))
for p in(.02,.03,.05): rep(f"NEW big candle single {p}",single(new),(.54,.55,.56,.57),(p,))
rep("NEW 5/10",two(new),(.54,.55,.56),(.05,.10))
print("side split",single(new).groupby("side").res.mean(), "after a lost bet, next round same side win:"); t=two(new); print(t[t.att==2].res.mean(),len(t[t.att==2]))
m=b.loc[(b.run.abs()>=2)&(b.m1*np.sign(b.run)>=2)]; print("abs size of last candle %, median live",(np.exp((L.m1*L.vol).abs())-1)[new].median()*100, "signals/day",new.sum()/231.5)
for nm,z in(("new",b[(b.run.abs()>=2)&(b["m1"]*np.sign(b.run)>=2)]),("six",b[b.run.abs()>=6])):
    s=-np.sign(z.run); 
    for k in(1,2,3): c=np.where(s>0,z[f"u{k}"],z[f"d{k}"]).astype(float); print(nm,k,len(c),"cost mean",np.nanmean(c).round(4),"se",(np.nanstd(c)/len(c)**.5).round(4),"share<=.52",np.mean(c<=.52).round(2),"win cheap",(z.res==s)[c<=.52].mean(),(c<=.52).sum(),"win dear",(z.res==s)[c>.52].mean())
