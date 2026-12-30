import sys;exec(open("/tmp/m.py").read().split("Y=D.dropna")[0]); sys.path[:0]=["research","."]
from pump_research import logistic_fit,auc
M=pd.read_pickle("research/pump_deriv.pkl.gz");M["t"]=pd.to_datetime(M.d,utc=True);M=M.drop(columns="d").sort_values("t")
g=M.groupby("coin");M["oi3"]=M.oi/g.oi.shift(3)-1;M["oi7"]=M.oi/g.oi.shift(7)-1;M["prem3"]=g.prem.transform(lambda x:x.rolling(3).mean());M["ls3"]=M.ls/g.ls.shift(3)-1
D=D.reset_index(drop=True).merge(M,on=["coin","t"],how="left");D["perp"]=D.oiv.notna();D["oim"]=D.oiv/D.mcap;D["oiq"]=D.oiv/D.qvol30
import json
E=pd.DataFrame(json.load(open("research/recent_pumps_events.json")));E["t"]=pd.to_datetime(E.t,unit="ms" if str(E.t.iloc[0]).isdigit() else None,utc=True);E=E[E.t>="2026-09-04"];K=E[["coin","t","pk"]].merge(D,on=["coin","t"],how="left")
B=D[(D.t>="2026-09-04")];print("events",len(K),"with perp",K.perp.mean(),"all",B.perp.mean())
for c in["oim","oiq","oi3","oi7","prem3","prem","ls","ls3","top","topc","tk","vspike","mcap"]:
    a,b=K[c].dropna(),B[c].dropna();print(f"{c:7s} pumps q25/50/75 {np.round(a.quantile([.25,.5,.75]).values,5)} | all {np.round(b.quantile([.25,.5,.75]).values,5)}")
Y=D[(D.t>="2026-09-04")].dropna(subset=["max7","c7"]);h=pd.Timestamp("2026-11-01",tz="UTC")
Q=dict(oim=[0,.03,.06,.1,.2,.4,99],oi3=[-1,-.1,0,.1,.25,.5,99],oi7=[-1,-.1,.1,.3,.6,99],prem3=[-1,-.002,-.001,-.0005,-.0002,1],ls=[0,.7,1,1.5,2.5,9],topc=[0,1,1.5,2.5,9])
for c,b in Q.items():
    for z,n in((Y[Y.t<h],"SepOct"),(Y[Y.t>=h],"NovDec")): r=z.groupby(pd.cut(z[c],b),observed=True).agg(n=("max7","size"),p=("max7",lambda v:100*(v>=.5).mean()),q=("max7",lambda v:100*(v>=1).mean()),c7=("c7",lambda v:100*v.mean()));print(c,n," | ".join(f"{i}: {x.p:.1f}/{x.q:.1f}% ({x.c7:+.0f}) n{int(x.n)}" for i,x in r.iterrows()))
# quiet, not yet moved, with squeeze fuel
def res(n,q):
    ev=q.sort_values("t");print(f"{n:55s} n {len(q):5d} coins {q.coin.nunique():3d} +50 {100*(q.max7>=.5).mean():5.1f} +100 {100*(q.max7>=1).mean():5.1f} c7 {100*q.c7.mean():6.1f} med {100*q.c7.median():6.1f}")
quiet=(Y.ret7<.2)&(Y.ret1<.12)&(Y.low30<.35)
for z,n in((Y.t<h,"SO"),(Y.t>=h,"ND")):
    res(n+" quiet",Y[z&quiet])
    sm=Y.mcap.between(4e6,6e7)
    res(n+" quiet small",Y[z&quiet&sm]);res(n+" +prev +<900d",Y[z&quiet&sm&(Y.prev>0)&(Y.days<900)])
    for a in(.1,.2): res(n+f" small oim>{a}",Y[z&quiet&sm&(Y.oim>a)])
    res(n+" small prem3<-.001",Y[z&quiet&sm&(Y.prem3<-.001)]);res(n+" small oi3>.15",Y[z&quiet&sm&(Y.oi3>.15)]);res(n+" small oi3>.15 prem<-.0005",Y[z&quiet&sm&(Y.oi3>.15)&(Y.prem3<-.0005)]);res(n+" small oim>.15 prem<-.001",Y[z&quiet&sm&(Y.oim>.15)&(Y.prem3<-.001)]);res(n+" small oi7>.3",Y[z&quiet&sm&(Y.oi7>.3)])
D.to_pickle("/tmp/DM.pkl")
