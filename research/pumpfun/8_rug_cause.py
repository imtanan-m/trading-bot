"""Why picks rug: share of the supply that sits in the pool (creator-made pool vs real pump.fun graduate). Honest exits only."""
import json,sys,numpy as np,pandas as pd; sys.path.insert(0,"."); from pump import model as M
def trade(c,t,px,res,tp=2.,hold=21600,trail=None):
    im=10/(max(res,1)/2+10); net=lambda x:x*(1-.015-im)/(1.015+im)-1; prev=px
    for j,k in enumerate(c):
        if k[0]<t-59: continue
        if k[0]>t+hold: break
        o,h,l,cl,v=k[1:6]; fake=h>5*max(prev,min(o,5*prev)) or v<20; nx=c[j+1] if j+1<len(c) else None
        if h>20*prev: return net(0.),"rug"
        if not fake and cl>=tp*px and (nx is None or nx[4]>=.5*cl): return net(tp),"tp"
        if l<=.1*px: return net(max(l/px,0)),"rug"
        if l<=.5*px: return net(min(.5,l/px)),"stop"
        prev=cl
    return net(min(prev/px,tp)),"time"
def table(d,nm,m):
    z=d[m]; 
    if len(z)<5: return
    print(f"  {nm:34} n{len(z):5} rug {(z.why=='rug').mean()*100:3.0f}% 2x {(z.why=='tp').mean()*100:3.0f}% avg per $10 {10*z.r.mean():+.2f} ±{19.6*z.r.std()/len(z)**.5:.2f}")
def show(d):
    table(d,"all",d.r==d.r)
    for a,b in((0,.45),(.45,.6),(.6,1),(1,2),(2,3.5),(3.5,6),(6,1e9)): table(d,f"mcap/liquidity {a}-{b}",(d.q>=a)&(d.q<b))
if __name__=="__main__":
    P=M.load("/tmp/mm4"); mdl,L=None,None; r=[]
    for p in P:
        if p["dex"] not in("pumpswap",) or (p["reserve"] or 0)<5000 or not p["fdv"]: continue
        c=p["candles"] or []; t=p["seen"]+60; k=next((k for k in c if k[0]>=t),None); dn=[x for x in c if x[0]+60<=t]
        px=k[1] if k and k[0]<=t+120 else dn[-1][4] if dn else 0
        if px<=0: continue
        a,w=trade(c,t,px,p["reserve"]); i=p.get("info") or {}; r.append(dict(q=p["fdv"]/p["reserve"],r=a,why=w,seen=p["seen"],buyers=p["buyers_m5"] or 0,sellers=p["sellers_m5"] or 0,vol=p["vol_m5"] or 0,res=p["reserve"],fdv=p["fdv"],gt=M.num(i.get("gt_score")),dev=M.num(i.get("developer_holding_percentage")),mint=i.get("mint_authority"),chg=M.num(p.get("chg_m5")),n=p["name"].split(" / ")[0].lower()))
    d=pd.DataFrame(r); d.to_pickle("/tmp/rug.pkl"); h=d.seen.median(); print("RECORDER pumpswap",len(d)); show(d); print(" first half"); show(d[d.seen<h]); print(" second half"); show(d[d.seen>=h])
    G=[g for g in json.load(open("research/radar_picks.json")) if g["status"]=="closed" and g.get("entry_t")]; C=json.load(open("research/radar_candles.json")); r=[]
    for g in G:
        c=[k for k in C.get(g["id"]) or [] if k[0]>=g["entry_t"]//60*60]
        if not c or not g["fdv"]: continue
        a,w=trade(c,g["entry_t"],g["entry"],g["reserve"]); r.append(dict(q=g["fdv"]/g["reserve"],r=a,why=w,res=g["reserve"],buyers=g["buyers"] or 0,score=g["score"],seen=g["t"],fdv=g["fdv"]))
    e=pd.DataFrame(r); e.to_pickle("/tmp/rug2.pkl"); print("\nRADAR PICKS (26 Dec, never used for training)"); show(e)
    for nm,m in(("graduates (>=1.0) buyers>=30",(e.q>=1)&(e.buyers>=30)),("graduates buyers<30",(e.q>=1)&(e.buyers<30))): table(e,nm,m)
    print("exact ratio peaks",np.round(d.q[d.q<1],2).value_counts().head(6).to_dict())
