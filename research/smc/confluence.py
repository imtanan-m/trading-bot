"""Does agreement of many classic tools make the live BOS signal stronger? Every vote uses only candles closed at signal time."""
from smc import *
import sys; sys.path.insert(0,"/home/claude/trading-bot")
from signals.votes import votes, NAMES as VN
def table(tf):
    out=[]
    for c in D:
        X=D[c]; q=X[tf]; M=TF[tf]; x=run(c,tf,10,1,3,-3.); hm={"1h":"4h","4h":"1d"}[tf]
        for r in x.itertuples():
            t=r.ei//M-1; a=max(0,t-1199); k=TF[hm]//M; e=(t+1)//k; h=[v[max(0,e-300):e] for v in X[hm]]
            v=votes(r.side,*[list(z[a:t+1]) for z in q],[list(z) for z in h],r.rk); out.append(dict(coin=c,t=r.t,side=r.side,R=r.R,**v))
    return pd.DataFrame(out)
if __name__=="__main__":
    for tf in("4h","1h"):
        d=table(tf); d["score"]=d[VN].sum(axis=1); d.to_pickle(f"/tmp/conf_{tf}.pkl"); y=d.t.dt.year; T=y<=2024; f=lambda r:f"{r.mean():+.2f}R {100*(r>0).mean():3.0f}% n{len(r):4}"
        print("\n==",tf,"all: train",f(d.R[T]),"| exam",f(d.R[~T]))
        for n in VN: m=d[n]==1; print(f"  {n:22} yes: {f(d.R[T&m])} | {f(d.R[~T&m])}   no: {f(d.R[T&~m])} | {f(d.R[~T&~m])}")
        for s in range(5,len(VN)+1): m=d.score>=s; print(f"  score>={s:2}: train {f(d.R[T&m])} | exam {f(d.R[~T&m])}")
        print("  corr score/R train",d.score[T].corr(d.R[T]).round(3),"exam",d.score[~T].corr(d.R[~T]).round(3))
