import sys; sys.argv=["x"]; src=open("/tmp/mm/b.py").read().split("rows=[]")[0]; exec(src)
from sklearn.ensemble import HistGradientBoostingClassifier as G; from sklearn.linear_model import LogisticRegression as LR; from sklearn.metrics import roc_auc_score as A; from sklearn.inspection import permutation_importance as PI
rows=[]
for p in P:
    c=p["candles"]; i0=p.get("info") or {}; t0=p["seen"]; res=p["reserve"] or 0; imp=min(.25,S/(res/2+S)) if res>0 else .25
    age=t0-pd.Timestamp(p["created"]).timestamp() if p.get("created") else np.nan
    r=dict(id=p["id"],name=p["name"],seen=t0,dex=p["dex"],res=res,fdv=f(p["fdv"]),buys=f(p["buys_m5"]),sells=f(p["sells_m5"]),buyers=f(p["buyers_m5"]),sellers=f(p["sellers_m5"]),vol0=f(p["vol_m5"]),chg=f(p["chg_m5"]),age=age,
       pump=int(p["dex"]=="pump-fun"),swap=int(p["dex"]=="pumpswap"),dev=pd.to_numeric(i0.get("developer_holding_percentage"),errors="coerce"),gt=pd.to_numeric(i0.get("gt_score"),errors="coerce"))
    for dl in(30,60,120,180,300):
        t=t0+dl; done=[k for k in c if k[0]+60<=t]; i=len(done)
        nx=next((k for k in c if k[0]>=t),None); px=nx[1] if nx and nx[0]<=t+120 else (done[-1][4] if done else (c[0][4] if c else 0))
        i=next((j for j,k in enumerate(c) if k[0]>=t),len(c))
        if px<=0: r[f"pk{dl}"]=np.nan; r[f"x{dl}"]=np.nan; r[f"y{dl}"]=np.nan; continue
        pk=1.;prev=px
        for k in c[i:]:
            if k[0]>t+H: break
            if k[5]>=2*S and k[2]<=100*max(min(k[1],100*prev),prev): pk=max(pk,k[2]/px)
            prev=k[4]
        r[f"pk{dl}"]=pk; r[f"x{dl}"]=trade(c,i,px,t,imp,2,.5); r[f"y{dl}"]=trade(c,i,px,t,imp,5,.4)
    rows.append(r)
d=pd.DataFrame(rows).dropna(subset=["pk30"]); d.to_pickle("/tmp/mm/e.pkl")
X=["res","fdv","buys","sells","buyers","sellers","vol0","chg","age","pump","swap"]; XI=X+["dev","gt"]
for nm,xs in(("listing only",X),("listing+info",XI)):
    # walk forward in 5 time blocks, threshold fixed on the training part
    q=pd.qcut(d.seen,6,labels=False); out=[]
    for b in range(2,6):
        a=d[(q<b)&(d.seen<d.seen[q==b].min()-H)]; t=d[q==b].copy(); ya=a.pk60>=2
        M=G(max_iter=120,learning_rate=.05,max_leaf_nodes=6,min_samples_leaf=50,l2_regularization=20,random_state=0); 
        oof=np.zeros(len(a)); h=np.array_split(np.arange(len(a)),4)
        for k in range(4): tr=np.concatenate([h[j] for j in range(4) if j!=k]); oof[h[k]]=M.fit(a[xs].iloc[tr],ya.iloc[tr]).predict_proba(a[xs].iloc[h[k]])[:,1]
        M.fit(a[xs],ya); t["s"]=M.predict_proba(t[xs])[:,1]; t["b"]=b
        for u in(.95,.98,.99): t[f"in{u}"]=t.s>=np.quantile(oof,u)
        out.append(t)
    t=pd.concat(out); print("\n##",nm,"AUC",round(A(t.pk60>=2,t.s),3),"n",len(t),"base2x",round((t.pk60>=2).mean(),3),"hours",round((t.seen.max()-t.seen.min())/3600))
    for u in(.95,.98,.99):
        z=t[t[f"in{u}"]]; print(f"top{100*(1-u):.0f}% n{len(z)} ({len(z)/((t.seen.max()-t.seen.min())/86400):.0f}/day of sample)"," blocks 2x:",z.groupby("b").apply(lambda g:round((g.pk60>=2).mean(),2)).tolist())
        for dl in(30,60,120,180,300): x=z[f"x{dl}"].dropna(); y=z[f"y{dl}"].dropna(); print(f"    delay {dl:3}s reach2x {(z[f'pk{dl}']>=2).mean():.2f} 5x {(z[f'pk{dl}']>=5).mean():.2f} | sell2x/-50% avg {x.mean():+.3f} ±{1.96*x.std()/len(x)**.5:.2f} win {(x>0).mean():.2f} | 5x/-60% avg {y.mean():+.3f} ±{1.96*y.std()/len(y)**.5:.2f} | loss>50% {(x<-.5).mean():.2f}")
z=t[t["in0.98"]]; print(z[["dex","res","fdv","buys","sells","buyers","vol0","chg","age","pk60","x60","x120"]].describe().loc[["25%","50%","75%"]].round(1).to_string()); print(z.dex.value_counts().to_dict())
im=PI(M,t[xs][t.b==5],t[t.b==5].pk60>=2,scoring="roc_auc",n_repeats=5,random_state=0); print(dict(sorted(zip(xs,im.importances_mean.round(3)),key=lambda v:-v[1])))
