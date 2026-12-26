import json,sys,numpy as np,pandas as pd; sys.path.insert(0,"/home/claude/trading-bot"); from pump import model as M
pd.set_option("display.width",250); H=json.load(open("/home/claude/trading-bot/research/hot_coins.json")); rows=[]
for x in H:
    p=x["pools"]; last=p[-1]; bars=[]
    for q in p:                                   # stitch launch pool then main pool; minute first, hourly later
        m=q["minute"]; e=m[-1][0] if m else 0; b=m+[k for k in q["hour"] if k[0]>e]; bars+=[k for k in b if not bars or k[0]>bars[-1][0]]
    if not bars: continue
    sup=last["fdv"]/((last["hour"] or last["minute"])[-1][4]); t0=p[0]["created"]; T=np.array([(k[0]-t0)/60 for k in bars]); C=np.array([k[4] for k in bars])*sup; L=np.array([k[3] for k in bars])*sup; V=np.array([k[5] for k in bars])
    at=lambda m: C[T<=m][-1] if (T<=m).any() else np.nan
    first=next((t for t,c in zip(T,C) if c>=1e5),np.nan); ip=int(np.argmax(C)); pk=C[ip]; i60=(T<=60).sum(); 
    run=np.maximum.accumulate(C[:ip+1]); s=np.searchsorted(T,30); dd=(1-C[s:ip+1]/np.maximum.accumulate(C[s:ip+1])).max() if ip>s else 0
    i=x["info"]; g=(p[1]["created"]-p[0]["created"])/60 if len(p)>1 else np.nan; hd=(i.get("holders") or {})
    rows.append(dict(coin=x["q"][:10],ageh=(bars[-1][0]-t0)/3600,m0=C[0]/1e3,m5=at(5)/1e3,m30=at(30)/1e3,h1=at(60)/1e3,h6=at(360)/1e3,h24=at(1440)/1e3 if T[-1]>1440 else np.nan,now=C[-1]/1e3,peak=pk/1e3,peakh=T[ip]/60,to100k=first/60,grad=g,v1h=V[T<=60].sum()/1e3,min1h=(T<=60).sum(),ddway=dd,offpk=1-C[-1]/pk,res=(last["res"] or 0)/1e3,tw=bool(i.get("twitter_handle")),web=bool(i.get("websites")),tg=bool(i.get("telegram_handle")),hold=hd.get("count"),top10=(hd.get("distribution_percentage") or {}).get("top_10"),dev=i.get("developer_holding_percentage"),gt=i.get("gt_score"),dex=p[0]["dex"]))
d=pd.DataFrame(rows).round(2); print(d.to_string()); n=d.select_dtypes("number"); print(n.median().round(2).to_dict())
for k in("m5","m30","h1","h6"): z=(d.now/d[k]); print("bought at",k,"-> now x median",z.median().round(1),"| lost money",(z<1).mean().round(2),"| >=10x",(z>=10).mean().round(2),"| >=100x",(z>=100).mean().round(2))
print("social tw/web/tg",d.tw.mean().round(2),d.web.mean().round(2),d.tg.mean().round(2),"dd on way>=50%",(d.ddway>=.5).mean().round(2),"peak off>=50%",(d.offpk>=.5).mean().round(2))
# same view on the random sample
P=M.load("/tmp/mm2"); r=[]
for p in P:
    c=p["candles"] or []; t0=p["seen"]-60; w=[k for k in c if k[0]<=t0+3600]
    if not w or not p["price"] or not p["fdv"]: continue
    sup=p["fdv"]/p["price"]; m1=w[-1][4]*sup; alive=w[-1][0]>t0+3000; px=w[-1][4]; aft=[k for k in c if k[0]>t0+3600]; pk=1.;prev=px;lo=1.
    for k in aft:
        if k[5]>=20 and k[2]<=100*max(min(k[1],100*prev),prev): pk=max(pk,k[4]/px)
        prev=k[4]; lo=min(lo,k[3]/px)
    r.append(dict(m1=m1/1e3,alive=alive,n=len(w),v=sum(k[5] for k in w)/1e3,pk=pk,last=aft[-1][4]/px if aft else 1,lo=lo,dex=p["dex"]))
s=pd.DataFrame(r); print("\nrandom sample",len(s),"alive at 1h",s.alive.mean().round(4)); 
for nm,m in(("all",s.m1>0),("alive1h",s.alive),("alive & v>=20k",s.alive&(s.v>=20)),("alive & 30+ min traded & v>=20k",s.alive&(s.n>=30)&(s.v>=20)),("+ mcap>=30k",s.alive&(s.n>=30)&(s.v>=20)&(s.m1>=30)),("+ mcap>=60k",s.alive&(s.n>=30)&(s.v>=20)&(s.m1>=60)),("+45min, v>=100k,mcap>=60k",s.alive&(s.n>=45)&(s.v>=100)&(s.m1>=60))):
    z=s[m]; print(f"{nm:34} n{len(z):5} ({len(z)/len(s)*100:.2f}%) later 2x {(z.pk>=2).mean():.2f} 5x {(z.pk>=5).mean():.2f} fell>80% {(z.lo<=.2).mean():.2f} end median x{z['last'].median():.2f} mean x{z['last'].clip(upper=50).mean():.2f}")
w=d; print("hot coins passing: traded30+",(w.min1h>=30).mean(),"v1h>=20k",(w.v1h>=20).mean(),"mcap1h>=30k",(w.h1>=30).mean(),"all",((w.min1h>=30)&(w.v1h>=20)&(w.h1>=30)).mean())
