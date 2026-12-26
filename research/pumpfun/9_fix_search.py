import sys,json,importlib.util,numpy as np,pandas as pd; sys.path.insert(0,"."); from pump import model as M
sp=importlib.util.spec_from_file_location("rc","research/pumpfun/8_rug_cause.py"); rc=importlib.util.module_from_spec(sp); sp.loader.exec_module(rc)
from sklearn.ensemble import HistGradientBoostingRegressor as GR
P=[p for p in M.load("/tmp/mm4") if (p["reserve"] or 0)>=5000 and p["fdv"] and p["candles"]]; D=[]
for p in P:
    c=p["candles"]; t=p["seen"]+60; k=next((k for k in c if k[0]>=t),None); dn=[x for x in c if x[0]+60<=t]; px=k[1] if k and k[0]<=t+120 else dn[-1][4] if dn else 0
    if px>0: D.append((p,c,t,px))
G=[g for g in json.load(open("research/radar_picks.json")) if g["status"]=="closed" and g.get("entry_t") and g["fdv"]]; C=json.load(open("research/radar_candles.json")); T=[(g,[k for k in C.get(g["id"]) or [] if k[0]>=g["entry_t"]//60*60]) for g in G]; T=[(g,c) for g,c in T if c]
X=np.array([M.feats(p)+[p["fdv"]/p["reserve"]] for p,_,_,_ in D]); q=X[:,-1]; seen=np.array([p["seen"] for p,_,_,_ in D]); swap=np.array([p["dex"]=="pumpswap" for p,_,_,_ in D]); n=len(D); b=np.array_split(np.arange(n),5); s2=np.full(n,np.nan)
y2=np.array([M.doubled(p) or 0 for p,_,_,_ in D])
for i in range(1,5): tr=np.concatenate(b[:i]); s2[b[i]]=M.new_model().fit(X[tr,:-1],y2[tr]).predict_proba(X[b[i],:-1])[:,1]
sel=s2>=np.nanquantile(s2,.93)
print("recorder n",n,"model top 7% n",sel.sum()); rows=[]
for hold in(2,3,5,10,30,360):
    for tp in(1.15,1.3,1.5,2.,3.,5.):
        a=np.array([rc.trade(c,t,px,p["reserve"],tp,hold*60)[0] for i,(p,c,t,px) in enumerate(D) if sel[i]]); e=np.array([rc.trade(c,g["entry_t"],g["entry"],g["reserve"],tp,hold*60)[0] for g,c in T]); rows.append((hold,tp,10*a.mean(),19.6*a.std()/len(a)**.5,(a>0).mean(),10*e.mean(),19.6*e.std()/len(e)**.5,(e>0).mean()))
r=pd.DataFrame(rows,columns="hold_min tp train se win exam se_e win_e".split()).round(2); print(r.sort_values("train",ascending=False).head(12).to_string()); print("exits profitable in train",(r.train>0).sum(),"exam",(r.exam>0).sum(),"both",((r.train>0)&(r.exam>0)).sum(),"of",len(r))
# learn profit directly, honest walk-forward
for hold,tp in((360,2.),(5,1.5),(30,2.)):
    y=np.array([rc.trade(c,t,px,p["reserve"],tp,hold*60)[0] for p,c,t,px in D]); s=np.full(n,np.nan)
    for i in range(1,5): tr=np.concatenate(b[:i]); s[b[i]]=GR(max_iter=120,learning_rate=.05,max_leaf_nodes=6,min_samples_leaf=40,l2_regularization=20,random_state=0).fit(X[tr],y[tr]).predict(X[b[i]])
    ok=~np.isnan(s); print(f"profit model tp{tp} hold{hold}: all {10*y[ok].mean():+.2f}",*[f"| top {int(100*u)}% n{(s>=np.nanquantile(s,1-u)).sum()} {10*y[s>=np.nanquantile(s,1-u)].mean():+.2f}±{19.6*y[s>=np.nanquantile(s,1-u)].std()/(s>=np.nanquantile(s,1-u)).sum()**.5:.2f} by block {[round(10*y[(s>=np.nanquantile(s,1-u))&np.isin(np.arange(n),b[i])].mean(),1) for i in range(1,5)]}" for u in(.02,.05,.1)])
# when do rugs strike
w=[next(((k[0]-g["entry_t"])/60 for k in c if k[3]<=.1*g["entry"] or k[2]>20*g["entry"]),None) for g,c in T]; w=np.array([x for x in w if x is not None]); print("rug minute after entry quantiles",np.quantile(w,[.1,.25,.5,.75,.9]).round(1))
