import sys;sys.path[:0]=["research","."]
import pandas as pd,numpy as np
from pump_research import logistic_fit,auc
D=pd.read_pickle("/tmp/DM.pkl").sort_values(["coin","t"]);g=D.groupby("coin")
for c in["oim","oi3","oi7","prem3"]: D[c]=D[c].fillna(g[c].shift(1))      # futures files come a day late
for c,d in(("oim",.05),("oi3",0),("oi7",0),("prem3",-.0003)): D[c]=D[c].fillna(d)
for k in range(1,8):
    for a in"ohl": D[f"{a}{k}"]=g[a].shift(-k)
def ft(z): return np.column_stack([np.log10(z.mcap),np.log10(z.turn+1e-4),z.below<-.9,np.log10(z.days+10),z.range30.clip(upper=1.5),z.ret7,z.ret7.abs(),np.log10(z.vspike+.05),z.prev,z.mon,z.seed,z.low30.clip(upper=1),np.log10(z.oim.clip(.005,2)),z.oi3.clip(-.5,1),z.oi7.clip(-.5,1),z.prem3.clip(-.005,.001)*100]).astype(float)
D["quiet"]=(D.ret7<.2)&(D.ret1<.12)&(D.low30<.4)
U=D[D.quiet].dropna(subset=["mcap","turn","range30","prev","ret7","vspike","below"])
A=U[(U.t>="2026-09-04")];Y=A.dropna(subset=["max7","c7","h7"])
def sim(q,tp,sl):
    out=[]
    for _,r in q.iterrows():
        e=r.o1;x=None
        for k in range(1,8):
            if r[f"l{k}"]<=e*(1-sl): x=min(1-sl,r[f"o{k}"]/e);break
            if r[f"h{k}"]>=e*(1+tp): x=1+tp;break
        out.append((x if x else r.c7*r.px/e+r.px/e)-1.004)
    return np.array(out)
for a,b,n in(("2026-09-04","2026-11-01","ND"),("2026-11-08","2027-01-01","SO")):
    tr=Y[(Y.t>=a)&(Y.t<pd.Timestamp(b,tz="UTC")-pd.Timedelta(days=0 if n=="SO" else 7))]; te=Y[Y.t>=b] if n=="ND" else Y[Y.t<"2026-11-01"]
    X=ft(tr);m,s=X.mean(0),X.std(0)+1e-9;w,c=logistic_fit((X-m)/s,(tr.max7>=.5).values.astype(float),l2=20);te=te.assign(p=(ft(te)-m)/s@w+c)
    print(n,"AUC",round(auc(te.p.values,(te.max7>=.5).values.astype(int)),3),"base",round(100*(te.max7>=.5).mean(),1),round(100*(te.max7>=1).mean(),1),np.round(w,2))
    for k in(3,5,10):
        q=te[te.groupby("t").p.rank(ascending=False)<=k];print("  top",k,"n",len(q),"coins",q.coin.nunique(),"+30",round(100*(q.max7>=.3).mean(),1),"+50",round(100*(q.max7>=.5).mean(),1),"+100",round(100*(q.max7>=1).mean(),1),"c7",round(100*q.c7.mean(),1),"| TP50/SL15",round(100*sim(q,.5,.15).mean(),2),"TP100/SL15",round(100*sim(q,1,.15).mean(),2),"TP30/SL10",round(100*sim(q,.3,.1).mean(),2))
X=ft(Y);m,s=X.mean(0),X.std(0)+1e-9;w,c=logistic_fit((X-m)/s,(Y.max7>=.5).values.astype(float),l2=20);N=U[U.t==U.t.max()];N=N.assign(p=(ft(N)-m)/s@w+c).sort_values("p",ascending=False);print("NOW",U.t.max(),len(N));pd.set_option("display.width",250)
print(N[["coin","px","p","mcap","qvol30","days","below","low1y","ret1","ret7","ret30","vspike","oim","oi3","oi7","prem3","ls","prev","since","mon","seed"]].assign(mcap=N.mcap/1e6,qvol30=N.qvol30/1e6,prem3=N.prem3*1e4).head(25).round(2).to_string())
