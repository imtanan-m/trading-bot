"""All angles together, judged only on months the score has not seen."""
import sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore"); sys.path[:0]=["research","."]
from pump_research import logistic_fit, auc
D=pd.read_pickle("/tmp/FA.pkl"); D=D[D.s!="BTCUSDT"]; D["quiet"]=(D.ret7<.2)&(D.ret1<.12)&(D.low30<.4)
A=D[D.quiet&(D.mcap<3e8)].dropna(subset=["oi3","prem3","ret7","oim","ls","topc"]).copy(); A["ret30"]=A.ret30.fillna(A.ret7); A["oi7"]=A.oi7.fillna(A.oi3)
lg=lambda x,a,b:np.log10(x.clip(a,b))
F=dict(mcap=lambda z:lg(z.mcap,1e6,3e8),fut=lambda z:~z.spot,oim=lambda z:lg(z.oim,.005,.4),oi3=lambda z:z.oi3.clip(-.3,1),oi7=lambda z:z.oi7.clip(-.3,1),prem_neg=lambda z:(-z.prem3).clip(0,.005)*200,prem_pos=lambda z:z.prem3.clip(0,.0005)*2000,ls=lambda z:lg(z.ls,.3,5),topc=lambda z:lg(z.topc,.3,5),vsp=lambda z:lg(z.vsp,.1,20),fall7=lambda z:(-z.ret7).clip(0,.6),rise7=lambda z:z.ret7.clip(0,.2),fall30=lambda z:(-z.ret30).clip(0,.8),rng=lambda z:z.rng.clip(0,1.5),prev=lambda z:z.prev,low30=lambda z:z.low30.clip(0,.4),oiq=lambda z:lg(z.oiq,.05,5),tb3=lambda z:z.tb3.clip(.4,.6)*10,mid=lambda z:z.days.between(150,600),below=lambda z:z.below)
X=np.column_stack([np.asarray(f(A),float) for f in F.values()]); A["X"]=range(len(A)); X=np.nan_to_num(X)
Y=A.dropna(subset=["max7","c7","h7"])
def fit(z,th=.5,l2=30):
    x=X[z.X];m,s=x.mean(0),x.std(0)+1e-9;w,b=logistic_fit((x-m)/s,(z.max7>=th).values.astype(float),l2=l2);return m,s,w,b
def sc(M,z): m,s,w,b=M;return (X[z.X]-m)/s@w+b
def sim(q,tp,sl,cost=.003):
    o=q[[f"o{k}" for k in range(1,8)]].values;h=q[[f"h{k}" for k in range(1,8)]].values;l=q[[f"l{k}" for k in range(1,8)]].values;e=o[:,0];R=q.c7.values*q.px.values/e+q.px.values/e-1;done=np.zeros(len(q),bool)
    for k in range(7):
        a=~done&(l[:,k]<=e*(1-sl));R[a]=np.minimum(1-sl,o[a,k]/e[a])-1;done|=a;a=~done&(h[:,k]>=e*(1+tp));R[a]=tp;done|=a
    return R-cost
def rep(n,q): print(f"  {n:16s} n{len(q):5d} s{q.s.nunique():4d} fut {100*(~q.spot).mean():3.0f}% +30 {100*(q.max7>=.3).mean():5.1f} +50 {100*(q.max7>=.5).mean():5.1f} +100 {100*(q.max7>=1).mean():5.1f} c7 {100*q.c7.mean():6.1f} med {100*q.c7.median():6.1f} | 50/15 {100*sim(q,.5,.15).mean():5.1f} 100/25 {100*sim(q,1,.25).mean():5.1f} 30/10 {100*sim(q,.3,.1).mean():5.1f}")
if __name__=="__main__":
    for tr,a,b in ((Y.t<"2026-06-24","2026-07-01","2026-10-01"),(Y.t<"2026-09-24","2026-10-01","2027-01-01")):
        z=Y[tr];te=Y[(Y.t>=a)&(Y.t<b)].copy();M=fit(z);te["p"]=sc(M,te);print("\nTEST",a,"AUC",round(auc(te.p.values,(te.max7>=.5).values.astype(int)),3));print(dict(zip(F,M[2].round(2))));rep("all quiet",te)
        rk=te.groupby("t").p.rank(ascending=False)
        for k in(1,3,5,10): rep(f"top {k}/day",te[rk<=k])
        te=te.sort_values("t");L={};keep=[]
        for i,r in te[rk.reindex(te.index)<=5].iterrows():
            if r.s not in L or (r.t-L[r.s]).days>=7: L[r.s]=r.t;keep.append(i)
        rep("top5, once/7d",te.loc[keep]);rep("dip7<-25%",te[te.ret7<-.25]);rep("dip7 futonly",te[(te.ret7<-.25)&~te.spot]);rep("futonly",te[~te.spot])
        try:
            from sklearn.ensemble import HistGradientBoostingClassifier as G
            g=G(max_iter=120,max_depth=4,learning_rate=.05,min_samples_leaf=200,l2_regularization=10).fit(X[z.X],z.max7>=.5);te["g"]=g.predict_proba(X[te.X])[:,1];print("  GB AUC",round(auc(te.g.values,(te.max7>=.5).values.astype(int)),3));rep("GB top5",te[te.groupby("t").g.rank(ascending=False)<=5])
        except ImportError: print("no sklearn")
    M=fit(Y);n=A[A.t==A.t.max()].copy();n["p"]=sc(M,n);pd.set_option("display.width",250);print("\nNOW",A.t.max(),len(n));print(n.sort_values("p",ascending=False).head(15)[["s","spot","px","p","mcap","ret1","ret7","ret30","oim","oi3","prem3","ls","vsp","prev","below","days"]].assign(prem3=lambda q:q.prem3*100,mcap=lambda q:q.mcap/1e6).round(3).to_string())
