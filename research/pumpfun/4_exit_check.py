import sys,numpy as np,pandas as pd; sys.path.insert(0,"/home/claude/trading-bot"); from pump import model as M
P=M.load("/tmp/mm"); ok=[p for p in P if M.doubled(p) is not None]; X=np.array([M.feats(p) for p in ok]); y=np.array([M.doubled(p) for p in ok]); q=np.array_split(np.arange(len(y)),6); S=10
def sim(p,mode,delay=60,tp=2.,sl=.5):
    c=p["candles"]; t=p["seen"]+delay; done=[k for k in c if k[0]+60<=t]; i=next((j for j,k in enumerate(c) if k[0]>=t),len(c)); px=c[i][1] if i<len(c) and c[i][0]<=t+120 else (done[-1][4] if done else c[0][4])
    res=p["reserve"] or 0; im=min(.25,S/(res/2+S)) if res>0 else .25; f=lambda x:x*(1-.015-im)/(1.015+im)-1; prev=px; L=px
    for j in range(i,len(c)):
        k=c[j]; o,h,l,cl,v=k[1:6]
        if k[0]>t+21600: break
        if l<=px*sl: return f(min(l if l<px*.2 else px*sl,px*sl)/px),"rug" if l<px*.2 else "stop"
        real=v>=20 and h<=100*max(min(o,100*prev),prev)
        if mode=="touch" and h>=tp*px and real: return f(tp),"2x"
        if mode=="close" and cl>=tp*px and real:            # sell at the next traded price after a minute that CLOSED above 2x
            n=c[j+1][1] if j+1<len(c) else cl; 
            if j+1<len(c) and c[j+1][3]<px*.2: n=c[j+1][3]
            return f(min(n,cl)/px),"2x"
        prev=cl; L=cl if real or cl<L else L
    return f(min(L,tp*px)/px),"time"
R=[]
for b in range(2,6):
    tr=np.concatenate(q[:b]); m,L=M.train([ok[i] for i in tr]); s=m.predict_proba(X[q[b]])[:,1]
    for i,v in zip(q[b],s):
        if v>=L["limit"]:
            a,w=sim(ok[i],"touch"); z,w2=sim(ok[i],"close"); 
            R.append(dict(i=i,b=b,touch=a,wt=w,close=z,wc=w2,res=ok[i]["reserve"]))
d=pd.DataFrame(R); print(len(d)); 
for k in("touch","close"): x=d[k]; print(k,"avg",round(x.mean(),3),"±",round(1.96*x.std()/len(x)**.5,2),"win",round((x>0).mean(),2),"lose>90%",round((x<-.9).mean(),2),"lose>50%",round((x<-.5).mean(),2),d["wt" if k=="touch" else "wc"].value_counts().to_dict())
print("touched 2x but the honest exit lost money:",((d.wt=="2x")&(d.close<0)).sum(),"of",(d.wt=="2x").sum()); print(d.groupby("b")[["touch","close"]].mean().round(2).T)
