import sys; sys.path.insert(0,__import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))
import numpy as np,pandas as pd
from clean_data import load; from stats import wilson,pval
d,_=load("binance_btcusdt"); o=d.open.values; nx=np.r_[o[1:],np.nan]
# outcome: next round's open vs this open = venue's rule (start tick vs end tick)
S=np.sign(nx-o); S[np.isnan(o)|np.isnan(nx)]=np.nan
T=d.index
def seqs(side,need,maxa,a,b):
    """side=+1: need reds then UP. reds judged on completed rounds. returns list of (seq,attempt,idx,res) res 1 win 0 loss .5 push"""
    out=[];run=0;i=a;q=0
    while i<b:
        run=run+1 if S[i]==-side else 0; i+=1
        if run<need: continue
        run=0
        for k in range(maxa):
            if i>=b or np.isnan(S[i]): break
            r=S[i]*side; out.append((q,k+1,i,1. if r>0 else (.5 if r==0 else 0.),side)); i+=1
            if r>0: break
        q+=1
    return pd.DataFrame(out,columns=["seq","att","i","res","side"])
def money(t,cost,pct=(.05,.10),start=100.,fixed=False):
    bal=start;pk=start;dd=0;eq=[]
    for a,r in zip(t.att.values,t.res.values):
        st=(start if fixed else bal)*pct[min(a,len(pct))-1]
        if st>bal: break
        bal+= st*(1/cost-1) if r==1 else (0 if r==.5 else -st)
        pk=max(pk,bal);dd=max(dd,1-bal/pk);eq.append(bal)
    return bal,dd,eq
def rep(n,t):
    x=t[t.res!=.5];w=int((x.res==1).sum());N=len(x);lo,hi=wilson(w,N)
    f=x[x.att==1];g=x[x.att==2];last=t.groupby("seq").res.max();
    two=int((t.groupby("seq").res.max()<1).sum())
    print(f"{n:32} bets {N:5} push {int((t.res==.5).sum()):3} win {w/N*100:5.2f}% ({lo*100:.1f}-{hi*100:.1f}) | 1st {f.res.mean()*100:.1f}% n{len(f)} 2nd {g.res.mean()*100 if len(g) else 0:.1f}% n{len(g)} | seq {t.seq.nunique()} notwon {two}")
    for c in (.50,.51,.52,.53,.54): 
        b,dd,_=money(t,c); bf,_,_=money(t,c,fixed=True); print(f"    cost {c:.2f}: $100-> {b:9.2f} maxDD {dd*100:4.0f}% | fixed 5/10: {bf:8.2f}",end="")
    print()
if __name__=="__main__":
    idx=lambda s:int(np.searchsorted(T,pd.Timestamp(s,tz="UTC")))
    A,B=idx("2026-05-06 05:30"),len(T)-1; print(T[A],T[B],"rounds",B-A,"UP share",np.nanmean(S[A:B]>0),"ties",np.nanmean(S[A:B]==0), "missing",np.isnan(S[A:B]).sum())
    def both(need,maxa,a,b):
        u,g=seqs(1,need,maxa,a,b),seqs(-1,need,maxa,a,b); g=g.assign(seq=g.seq+10**6); return u,g,pd.concat([u,g]).sort_values("i")
    for nm,a,b in (("SINCE LAUNCH",A,B),("2026 Jan->launch",idx("2026-01-01"),A),("2025",idx("2025-01-01"),idx("2026-01-01"))):
        print("==",nm); u,g,c=both(6,2,a,b); rep("6 red->UP",u);rep("6 green->DOWN",g);rep("both",c)
        if a==A:
            c["m"]=T[c.i].strftime("%Y-%m"); x=c[c.res!=.5]; print(x.groupby(["m","side"]).res.agg(["mean","count"]).unstack().round(3).to_string())
            ls=mx=0
            for r in c.res: ls=ls+1 if r==0 else (0 if r==1 else ls); mx=max(mx,ls)
            print("longest losing streak",mx, "signals/day",c.seq.nunique()/((B-A)/288)); c.to_pickle("c.pkl")
    for need in(4,5,7,8): print("need",need); rep("both",both(need,2,A,B)[2])
    # real book on the sample day: every reversal opportunity and actual strategy trades
    bk=pd.read_csv("book.csv"); bk.index=pd.to_datetime(bk.start,unit="s",utc=True)
    run=np.zeros(len(S));
    for i in range(1,len(S)): run[i]=0 if not (abs(S[i])==1) else (run[i-1]+S[i] if run[i-1]*S[i]>0 else S[i])
    bk["run"]=pd.Series(np.r_[0,run[:-1]],T).reindex(bk.index)
    for lo in(1,3,4,6):
        x=bk[bk.run.abs()>=lo]
        for off in(0,1,3):
            z=np.where(x.run<0,x[f"upn{off}_5"],x[f"dnn{off}_5"]); print("run>=",lo,"t+",off,"n",len(x),"mean net cost of reversal side",np.nanmean(z).round(4),end=" | ")
        print()
    c=pd.read_pickle("c.pkl"); c["t"]=T[c.i]; c=c[c.t.isin(bk.index)]; bal=100;
    for r in c.itertuples():
        q=bk.loc[r.t]; p=("upn" if r.side>0 else "dnn")+"1_"+("5" if r.att==1 else "10"); k=q[p]; st=bal*(.05 if r.att==1 else .1); res=np.sign(q.ep-q.sp)*r.side
        bal+=st*(1/k-1) if res>0 else -st; print(r.t,"UP" if r.side>0 else "DOWN",r.att,round(st,2),round(k,3),"WIN" if res>0 else "LOSS",round(bal,2))
    print("\n--- final"); c=pd.read_pickle("c.pkl")
    for nm,t in (("UP",c[c.side==1]),("DOWN",c[c.side==-1]),("both",c)):
        for k in(.50,.52,.55):
            b,dd,eq=money(t,k); st=np.where(t.att==1,5,10); p=np.where(t.res==1,st*(1/k-1),np.where(t.res==.5,0,-st)); q=pd.Series(p,t.index).groupby(t.seq).sum()
            print(nm,k,"$100->",round(b,2),"low",round(min(eq),2),"high",round(max(eq),2),"per signal $",round(q.mean(),3),"signals",len(q),"won",(q>0).mean().round(3),"both lost",int((q<=-14.9).sum()))
        fw=t[t.att==1]; print("first",(fw.res==1).sum(),len(fw),"second",(t[t.att==2].res==1).sum(),(t.att==2).sum())
    ends={k:[] for k in(.50,.52,.55)}
    for s in pd.date_range("2026-05-11","2026-11-23",freq="7D",tz="UTC"):
        i=np.searchsorted(T,s); w=c[(c.i>=i)&(c.i<i+30*288)]
        if w.att.iloc[0]==2: w=w.iloc[1:]
        for k in ends: ends[k].append(money(w,k)[0])
    for k,v in ends.items(): v=np.array(v); print("30-day fresh $100, cost",k,"n",len(v),"profit",(v>100).mean().round(2),"median",np.median(v).round(1),"min",v.min().round(1),"max",v.max().round(1))
