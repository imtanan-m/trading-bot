import numpy as np,pandas as pd
F=pd.read_pickle("/tmp/F.pkl"); we=lambda x:x.index.weekday>=5
def pick(k,wk):
    x=F[k]; m=(x.move>=3)&(x.hr>=1)
    if not wk: m=m&we(x)
    return x[m].win.rename("w").to_frame().assign(k=str(k))
def wd(k,mv,hr,d1,rs):
    x=F[k]; return x[~we(x)&(x.move>=mv)&(x.hr>=hr)&(x.d1<d1)&(x.rsi>=rs)].win.rename("w").to_frame().assign(k=str(k))
B,E=("BTC",5),("ETH",5)
plans={"A weekend only BTC":[pick(B,0)],"B weekend only BTC+ETH":[pick(B,0),pick(E,0)],"C every day same rule BTC+ETH":[pick(B,1),pick(E,1)],
"D weekend + best weekday rule (chosen <=2024)":[pick(B,0),pick(E,0),wd(B,2,1,-1,0),wd(E,2,-9,-1,65)]}
days=pd.date_range("2026-05-06","2026-12-22",tz="UTC")
for n,p in plans.items():
    t=pd.concat(p).sort_index()["2026-05-06":"2026-12-22"]; print("\n"+n,"bets",len(t),"per day",round(len(t)/len(days),1),"win",round(t.w.mean()*100,1),"exam25-26 win",round(pd.concat(p).sort_index()["2025":].w.mean()*100,1))
    for c in(.555,.565):
        for st in(.02,):
            b=100.;eq={};pk=100;dd=0
            for d,g in t.groupby(t.index.floor("1D")):
                for w in g.w: b+=b*st*(1/c-1) if w else -b*st; pk=max(pk,b);dd=max(dd,1-b/pk)
                eq[d]=b
            s=pd.Series(eq).reindex(days).ffill().fillna(100); r=s.pct_change().fillna(s.iloc[0]/100-1); a=r[r!=0]
            print(f"  cost {c} stake {st}: $100->{b:.0f} dd {dd*100:.0f}% | days: green {np.mean(r>0)*100:.0f}% red {np.mean(r<0)*100:.0f}% no trade {np.mean(r==0)*100:.0f}% | median {r.median()*100:.2f}% avg {r.mean()*100:.2f}% worst {r.min()*100:.1f}% best {r.max()*100:.1f}% | longest run without a green day {(lambda q:max((len(z) for z in ''.join('g' if v>0 else 'r' for v in q).split('g')),default=0))(r)}")
# "win $2 every day then stop, double after a loss" on the every-day plan
t=pd.concat(plans["C every day same rule BTC+ETH"]).sort_index(); 
def mart(t,start,c=.555,base=2.,bank=100.):
    b=bank; green=n=0
    for d,g in t[start:].groupby(t[start:].index.floor("1D")):
        n+=1; o=b; st=base/(1/c-1)
        for w in g.w:
            if st>b: st=b
            if st<1: return b,green,n,d
            if w: b+=st*(1/c-1); break
            b-=st; st=(o-b+base)/(1/c-1)
        green+=b>o
    return b,green,n,None
res=[mart(t,s) for s in pd.date_range("2026-05-06","2026-11-20",freq="3D",tz="UTC")]; g=sum(r[1] for r in res)/sum(r[2] for r in res); L=[(r[3]-s).days for r,s in zip(res,pd.date_range("2026-05-06","2026-11-20",freq="3D",tz="UTC")) if r[3] is not None]
print("\nMARTINGALE $2/day target: green days",round(g*100,1),"% accounts",len(res),"bust",len(L),"median days to bust",np.median(L),"range",min(L),max(L),"survivor balances",[round(r[0]) for r in res if r[3] is None][:8])
A=pd.read_pickle("/tmp/A.pkl")[("funding-carry (hedged)","BTC+ETH always")]; print("carry 2026: green days",(A["2026":]>0).mean().round(3),"avg day $ on $100",round(A["2026":].mean()*100,4),"on 10000",round(A["2026":].mean()*1e4,2),"365d avg",round(A["2025":].mean()*100,4),"red-day worst",A["2026":].min())
