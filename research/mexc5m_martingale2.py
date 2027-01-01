import sys; sys.path.insert(0,"research")
from mexc5m_martingale import *
d=D["eth"];r=d[d.ts==pd.Timestamp("2026-08-06 00:20").timestamp()].iloc[0];print("Aug 6 page shows the END time? 00:20 round ours",r.avg_before,r.avg_end,"MEXC 1911.71 1913.32")
B={}
for f in sorted(glob.glob("/tmp/pd/rounds/*/*.json.gz")):
    r=json.load(gzip.open(f))
    if r.get("market")!="btc5" or r.get("result") not in("UP","DOWN"): continue
    ix={c:i for i,c in enumerate(r["cols"])};o=None
    for q in r.get("snaps") or []:
        if 285<=q[ix["tr"]]<=297 and q[ix["dasks"]] and q[ix["uasks"]]: o=(q[ix["db"]],q[ix["da"]]);break
    B[r["start"]]=(r["result"]=="UP",*(o or(np.nan,np.nan)))
E={c:prep(x) for c,x in D.items()};b=pd.DataFrame([(t,*v) for t,v in B.items()],columns=["ts","bu","db","da"]);m=E["btc"].merge(b,on="ts").sort_values("ts").reset_index(drop=True)
def runs(t,u):
    r=np.zeros(len(u),int)
    for i in range(1,len(u)): r[i]=r[i-1]+1 if u[i-1] and t[i]-t[i-1]==300 else 0
    return r
m["r"]=runs(m.ts.values,m.bu.values)
for k in(0,1,2,3): g=m[(m.r==k) if k<3 else (m.r>=3)].dropna(subset=["da"]);print("ups before",k,"n",len(g),"real Down bid/ask",g.db.astype(float).mean().round(4),g.da.astype(float).mean().round(4),"model fair",g.pd.mean().round(4),"Down won",(~g.bu).mean().round(4))
g=m[m.r>=2].dropna(subset=["da"]);dl=float(g.da.astype(float).mean()-g.pd.mean());print("real ask minus model fair after 2+ Ups:",round(dl,4))
for c,d in E.items():
    t,u=d.ts.values,d.up.values;r=runs(t,u);fee=np.where(t>=FEE,.975,1.);g=r>=2;print("\n##",c,"after 2+ Ups Down won",round((~u[g]).mean(),4),"model ask",round((d.pd[g]+.01).mean(),4),"by month",{k:round(100*(1-v),1) for k,v in pd.Series(u[g],pd.to_datetime(t[g],unit="s").strftime("%m")).groupby(level=0).mean().items()})
    for n,ask in((f"fair+1c",d.pd.values+.01),(f"fair+real gap {dl:.3f}",d.pd.values+dl)):
        pay=fee/np.clip(ask,.02,.99);Z=[play(t[i:],u[i:],pay[i:]) for i in range(0,14*288,12)];life=np.array([(z["t"]-t[i])/86400 if z["t"] else 9e9 for z,i in zip(Z,range(0,14*288,12))]);q=play(t,u,pay,unlimited=True);x=play(t,u,pay)
        print(n,"| start on launch: end",x["end"],"peak",x["peak"],"bust",x["bust"],"| 336 hourly starts in first 14 days, run to 31 Dec: bust",round(100*(life<9e8).mean()),"% within 1 day",round(100*(life<1).mean()),"% 7 days",round(100*(life<7).mean()),"% | median life days",round(float(np.median(life)),2),"| survivors median end",np.median([z["end"] for z in Z if not z["t"]] or [0]),"| bottomless",round(q["end"]-100))
        # each new month started with $100
        mo=pd.to_datetime(t,unit="s").strftime("%Y-%m");print("   every month anew with $100:",{k:(lambda z:(float(z["end"]),z["bust"]))(play(t[mo==k],u[mo==k],pay[mo==k])) for k in sorted(set(mo))})
    L=[a for a,w in play(t,u,np.full(len(t),2.),unlimited=True)["lev"] if a==4 and not w] if 0 else None
    cyc=[];k=0
    for a,w in play(t,u,np.full(len(t),2.),unlimited=True)["lev"]:
        if w: cyc.append(a)
    cyc=np.array(cyc);print("cycles",len(cyc),"lost 5+ in a row (=$100):",(cyc>=5).sum(),"= 1 in",round(len(cyc)/(cyc>=5).sum(),1),"| per day",round((cyc>=5).sum()/((t[-1]-t[0])/86400),2))
