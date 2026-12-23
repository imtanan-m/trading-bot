import ctypes,numpy as np,pandas as pd,glob,os,itertools
E=ctypes.CDLL("/tmp/eng.so"); dp=np.ctypeslib.ndpointer(np.float64); ip=np.ctypeslib.ndpointer(np.int32); I=ctypes.c_int; F=ctypes.c_double
E.run.argtypes=[I,dp,dp,dp,dp,I,dp,dp,dp,dp,dp,I,I,I,I,F,F,F,F,ip,ip,ip,dp,dp]; E.rnd.argtypes=[I,dp,dp,dp,I,ip,ip,dp,F,F,F,F,I,ctypes.c_uint,dp]
FM,FT,FU=.0002,.0008,.0001   # limit fee; market fee .05%+slippage .03%; funding per 8h (longs pay)
NAMES=["S/R bounce","BOS breakout","BOS retest","Demand/supply zone","FVG","Liquidity sweep","Fib 0.618","Double-touch S/R"]; TF={"15m":1,"1h":4,"4h":16,"1d":96}
D={}
for p in sorted(glob.glob("/tmp/smc/*.csv.gz")):
    d=pd.read_csv(p).set_index("ts"); a=(d.index[0]//86400+1)*86400; g=np.arange(a,d.index[-1]//86400*86400,900); d=d.reindex(g); d["close"]=d.close.ffill(); d["volume"]=d.volume.fillna(0)
    for c in("open","high","low"): d[c]=d[c].fillna(d.close)
    B=[np.ascontiguousarray(d[c].values,float) for c in("open","high","low","close","volume")]; X=dict(ts=g,b=B)
    for t,M in TF.items(): q=[b.reshape(-1,M) for b in B]; X[t]=[np.ascontiguousarray(v,float) for v in(q[0][:,0],q[1].max(1),q[2].min(1),q[3][:,-1],q[4].sum(1))]
    D[os.path.basename(p)[:-7]]=X
def run(coin,tf,n,ty,fl,tp,fm=FM,ft=FT,fu=FU):
    X=D[coin];b=X["b"];q=X[tf];K=400000;ei,xi,sd=(np.zeros(K,np.int32) for _ in range(3));R,rk=np.zeros(K),np.zeros(K)
    k=E.run(len(b[0]),*b[:4],TF[tf],*q,len(q[0]),n,ty,fl,tp,fm,ft,fu,ei,xi,sd,R,rk); return pd.DataFrame(dict(coin=coin,ei=ei[:k],xi=xi[:k],t=pd.to_datetime(X["ts"][ei[:k]],unit="s"),x=pd.to_datetime(X["ts"][xi[:k]],unit="s"),side=sd[:k],R=R[:k],rk=rk[:k]))
TPS=(1.,1.5,2.,3.,5.,0.,-1.)
def allc(*a,**k): return pd.concat([run(c,*a,**k) for c in D],ignore_index=True)
if __name__=="__main__":
    rows=[]
    for tf,n,ty,fl,tp in itertools.product(TF,(3,5,10),range(8),range(4),TPS):
        x=allc(tf,n,ty,fl,tp); y=x.t.dt.year.values; R=x.R.values; T=y<=2024; 
        if T.sum()<100: continue
        w=x.xi.values; pf=lambda r:r[r>0].sum()/max(1e-9,-r[r<0].sum()); py=[R[y==k].sum() for k in range(2019,2027)]; g=R+0
        rows.append(dict(tf=tf,n=n,type=NAMES[ty],filt=fl,tp=tp,N=T.sum(),win=(R[T]>0).mean(),avgR=R[T].mean(),pf=pf(R[T]),t=R[T].mean()/R[T].std()*T.sum()**.5,good=sum(v>0 for v in py[:6]),N2=(~T).sum(),win2=(R[~T]>0).mean() if (~T).any() else np.nan,avgR2=R[~T].mean() if (~T).any() else np.nan,pf2=pf(R[~T]),y25=py[6],y26=py[7],gross=0))
    S=pd.DataFrame(rows); S.to_pickle("/tmp/smc.pkl"); pd.set_option("display.width",220)
    print("configs",len(S),"| profitable <=2024:",(S.avgR>0).sum(),"| and 2025-26:",((S.avgR>0)&(S.avgR2>0)).sum(),"| all 8 years +ve",((S.good==6)&(S.y25>0)&(S.y26>0)).sum())
    print(S.groupby("type").agg(n=("avgR","size"),pos=("avgR",lambda v:(v>0).mean()),pos2=("avgR2",lambda v:(v>0).mean()),avgR=("avgR","median"),avgR2=("avgR2","median"),best=("avgR","max")).round(3)); print(S.groupby("tf").agg(pos=("avgR",lambda v:(v>0).mean()),pos2=("avgR2",lambda v:(v>0).mean()),avgR=("avgR","median"),avgR2=("avgR2","median")).round(3)); print(S.groupby("tp").agg(pos=("avgR",lambda v:(v>0).mean()),pos2=("avgR2",lambda v:(v>0).mean()),avgR=("avgR","median"),avgR2=("avgR2","median")).round(3)); print(S.groupby("filt").agg(avgR=("avgR","median"),avgR2=("avgR2","median")).round(3))
    print(S.sort_values("t",ascending=False).head(30).round(3).drop(columns="gross").to_string()); print("top50 by t: train avgR",S.nlargest(50,"t").avgR.mean().round(3),"exam",S.nlargest(50,"t").avgR2.mean().round(3),"exam +ve",(S.nlargest(50,"t").avgR2>0).mean())
