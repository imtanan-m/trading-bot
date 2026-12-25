import pandas as pd,numpy as np,warnings; warnings.filterwarnings("ignore")
P=pd.read_pickle("/tmp/mm/P.pkl"); H=6*3600; S=10; CST=.015
f=lambda x: np.nan if x is None else float(x)
def trade(c,i,px,t,imp,tp,sl):
    buy=px*(1+CST+imp); prev=px; ex=px; why="time"
    for k in c[i:]:
        if k[0]>t+H: break
        o,h,l,cl,v=k[1:6]; real=v>=2*S and h<=100*max(min(o,100*prev),prev)
        if l<=px*sl: ex=l if l<px*.2 else min(px*sl,o); why="stop"; break
        if h>=px*tp and real: ex=px*tp; why="tp"; break
        if real or cl<ex: ex=min(cl,px*tp)
        prev=cl
    return ex*(1-CST-imp)/buy-1
rows=[]
for p in P:
    c=p["candles"]; i0=p.get("info") or {}; t0=p["seen"]; names=0
    for m in (1,3,5,10,20,30,60,120,240):
        t=t0+m*60; done=[k for k in c if k[0]+60<=t]
        if not done or done[-1][0]<t-240: continue            # must still be trading
        i=len(done); px=done[-1][4]
        if i<len(c) and c[i][0]<t: i+=1                        # skip the running minute
        if px<=0: continue
        fut=[k for k in c[i:] if k[0]<=t+H]; pk=1.; prev=px
        for k in fut:
            if k[5]>=2*S and k[2]<=100*max(min(k[1],100*prev),prev): pk=max(pk,k[2]/px)
            prev=k[4]
        v=np.array([k[5] for k in done]); tm=np.array([k[0] for k in done]); cl=np.array([k[4] for k in done]); hi=max(k[2] for k in done)
        w=lambda n:v[tm>=t-60*n].sum(); q=lambda n:px/cl[tm<=t-60*n][-1] if (tm<=t-60*n).any() else px/done[0][1] if done[0][1]>0 else 1
        res=p["reserve"] or 0; imp=min(.25,S/(res/2+S)) if res>0 else .25
        rows.append(dict(id=p["id"],seen=t0,m=m,pump=p["dex"]=="pump-fun",swap=p["dex"]=="pumpswap",res=res,fdv=f(p["fdv"]),buys=f(p["buys_m5"]),sells=f(p["sells_m5"]),buyers=f(p["buyers_m5"]),sellers=f(p["sellers_m5"]),vol0=f(p["vol_m5"]),
          dev=pd.to_numeric(i0.get("developer_holding_percentage"),errors="coerce"),gt=pd.to_numeric(i0.get("gt_score"),errors="coerce"),mint=i0.get("mint_authority")=="no",v1=w(2),v5=w(5),v15=w(15),vall=v.sum(),r3=q(3),r10=q(10),rall=px/done[0][1] if done[0][1]>0 else 1,dd=px/hi,act=len(done)/max(1,(t-tm[0])/60),
          peak=pk,x2=trade(c,i,px,t,imp,2,.5),x3=trade(c,i,px,t,imp,3,.5),x5=trade(c,i,px,t,imp,5,.4),x10=trade(c,i,px,t,imp,10,.3)))
d=pd.DataFrame(rows); d.to_pickle("/tmp/mm/d.pkl")
g=d.groupby("m"); print("alive coins per checkpoint, share reaching nX later, avg trade result"); print(pd.concat([g.size(),g.peak.agg(p2=lambda x:(x>=2).mean(),p3=lambda x:(x>=3).mean(),p5=lambda x:(x>=5).mean(),p10=lambda x:(x>=10).mean()),g[["x2","x3","x5","x10"]].mean()],axis=1).round(3).to_string())
allp=d.sort_values("m").groupby("id").first(); print("coins",len(allp),"ever >=5x after 1st checkpoint",(allp.peak>=5).sum(),">=10x",(allp.peak>=10).sum())
from sklearn.ensemble import HistGradientBoostingClassifier as G; from sklearn.metrics import roc_auc_score as A
X=[c for c in d if c not in("id","seen","peak","x2","x3","x5","x10")]; cut=d.seen.quantile(.6); a=d[d.seen<cut-H]; b=d[d.seen>=cut]
for tgt in(2,3,5):
    M=G(max_iter=120,learning_rate=.05,max_leaf_nodes=8,min_samples_leaf=60,l2_regularization=20,random_state=0).fit(a[X],a.peak>=tgt); b[f"s{tgt}"]=M.predict_proba(b[X])[:,1]; print(f"\ntarget {tgt}x base {(b.peak>=tgt).mean():.3f} AUC {A(b.peak>=tgt,b[f's{tgt}']):.2f} train n{len(a)} test n{len(b)} coins {b.id.nunique()}")
    for q in(.9,.95,.98,.99):
        z=b[b[f"s{tgt}"]>=b[f"s{tgt}"].quantile(q)].sort_values("m").drop_duplicates("id"); print(f"  top {100*(1-q):.0f}%: coins {len(z)} hit2x {(z.peak>=2).mean():.2f} hit5x {(z.peak>=5).mean():.2f} | avg result 2x {z.x2.mean():+.2f} 3x {z.x3.mean():+.2f} 5x {z.x5.mean():+.2f} 10x {z.x10.mean():+.2f} win3x {(z.x3>0).mean():.2f} se {z.x3.std()/len(z)**.5:.2f}")
print("\nsimple cuts (first half | second half), first signal per coin")
def cut_(n,m):
    o=n.ljust(46)
    for y in(d[d.seen<cut],d[d.seen>=cut]): z=y[m(y)].sort_values("m").drop_duplicates("id"); o+=f"| n{len(z):4} 2x {(z.peak>=2).mean():.2f} 5x {(z.peak>=5).mean():.2f} res2 {z.x2.mean():+.2f} res3 {z.x3.mean():+.2f} res5 {z.x5.mean():+.2f} "
    print(o)
cut_("all alive",lambda y:y.m>0)
for v in(500,2000,5000,20000): cut_(f"v5>={v}",lambda y:y.v5>=v)
for r in(5000,15000,40000): cut_(f"reserve>={r}",lambda y:y.res>=r)
cut_("alive at 30+ min",lambda y:y.m>=30); cut_("alive 30m+ v5>1000",lambda y:(y.m>=30)&(y.v5>1000)); cut_("alive 60m+ near high v5>1000",lambda y:(y.m>=60)&(y.v5>1000)&(y.dd>.8)); cut_("volume accel + near high",lambda y:(y.v5>1000)&(y.v5>.5*y.v15)&(y.dd>.85)&(y.m>=10)); cut_("pullback 30-60% v5>1000",lambda y:(y.v5>1000)&(y.dd<.7)&(y.dd>.4)&(y.m>=10))
cut_("pumpswap",lambda y:y.swap); cut_("buyers>=30 & buy>1.5 sell",lambda y:(y.buyers>=30)&(y.buys>1.5*y.sells))
