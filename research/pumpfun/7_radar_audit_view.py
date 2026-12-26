import json,numpy as np
P={g["id"]:g for g in json.load(open("research/radar_picks.json")) if g["status"]=="closed" and g.get("entry_t")}; C=json.load(open("research/radar_candles.json")); R=[];why={};old=[];chg={}
for i,g in P.items():
    c=[k for k in C.get(i) or [] if k[0]>=g["entry_t"]//60*60]
    if not c: why["no data"]=why.get("no data",0)+1; continue
    px=g["entry"]; prev=px; r=None; im=min(.25,10/(g["reserve"]/2+10)); net=lambda x:x*(1-.015-im)/(1.015+im)-1
    for j,k in enumerate(c):
        if k[0]>g["entry_t"]+21600: break
        o,h,l,cl,v=k[1:6]; fake=h>5*max(prev,min(o,5*prev)) or v<20
        nx=c[j+1] if j+1<len(c) else None
        if not fake and cl>=2*px and (nx is None or nx[4]>=.5*cl): r,w=net(2.),"2x"; break
        if l<=.1*px or (h>20*prev): r,w=net(min(.1,max(l/px,0))) if l<=.1*px else net(.0),"rug"; break
        if l<=.5*px: r,w=net(max(.1,min(.5,l/px))),"stop"; break
        prev=cl
    if r is None: r,w=net(min(prev/px,2.)),("time" if c[-1][0]>g["entry_t"]+3600 else "trading band")
    R.append(r); old.append(g["ret"]); why[w]=why.get(w,0)+1; chg[(g["why"],w)]=chg.get((g["why"],w),0)+1
R=np.array(R); print("n",len(R),why); print("old record sum $",round(10*sum(old),1),"re-checked sum $",round(10*R.sum(),1),"avg per $10",round(10*R.mean(),2),"+-",round(19.6*R.std()/len(R)**.5,2),"win",(R>0).mean().round(2),"lose>50%",(R<-.5).mean().round(2)); print(chg)
big=[(P[i]["reserve"]>=12000) for i in P if [k for k in C.get(i) or [] if k[0]>=P[i]["entry_t"]//60*60]]; b=np.array(big); print("liq>=12k",b.sum(),round(10*R[b].mean(),2),"below",(~b).sum(),round(10*R[~b].mean(),2))
