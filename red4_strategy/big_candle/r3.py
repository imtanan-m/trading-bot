import json,glob,numpy as np,pandas as pd,sys
sys.path.insert(0,"red4_strategy")
from stats import wilson
b=pd.concat([pd.DataFrame(json.load(open(x))).drop_duplicates("start") for x in sorted(glob.glob("research/predictfun_books/*.json"))])
b.index=pd.to_datetime(b.start,unit="s",utc=True); b=b[~b.index.duplicated()].sort_index(); b["sp"]=b.sp.astype(float); b["ep"]=b.ep.astype(float); b["res"]=np.sign(b.ep-b.sp)
f=pd.read_pickle("red4_strategy/big_candle/f.pkl").drop(columns="h"); P=pd.read_pickle("red4_strategy/big_candle/p.pkl"); b=b.join(f,how="inner"); b["p"]=P.reindex(b.index)
print("rounds",len(b),"agree",(b.res==b.y).mean(),"spread",(b.ask1-b.bid1).mean())
b["side"]=-np.sign(b.run); b["last"]=(b.m1*np.sign(b.run))
def ev(n,m,side=None):
    x=b[m].copy(); s=b.side[m] if side is None else side[m]; x=x[(s!=0)&(x.res!=0)]; s=s[x.index]; w=(x.res==s); l,h=wilson(w.sum(),len(x)); o=f"{n:26} n{len(x):4} win {w.mean()*100:5.1f} ({l*100:.0f}-{h*100:.0f}) cost"
    for k in(0,1,2,3,5,10,30,60):
        c=np.where(s>0,x[f"u{k}"],x[f"d{k}"]).astype(float); ok=~np.isnan(c); pn=np.where(w,1/c-1,-1)[ok]; o+=f" t{k}:{np.nanmean(c)*100:.1f}/{pn.mean()*100:+.1f}%"
    print(o)
ev("all fade",b.run!=0); 
for q in(2,3,4,6): ev(f"run>={q}",b.run.abs()>=q)
for q in(1,1.5,2,3): ev(f"run>=2 last>={q}",(b.run.abs()>=2)&(b["last"]>=q))
for q in(1,2,3,4): ev(f"move>={q}",b.runmove.abs()>=q)
ms=pd.Series(np.where(b.p>.5,1,-1),b.index); mc=np.maximum(b.p,1-b.p)
for q in(.5,.54,.55,.56,.57): ev(f"model>={q}",mc>=q,ms)
# does the market price already contain the model?
for k in(1,3): 
    mid=(b[f"bid{k}"]+b[f"ask{k}"])/2; z=pd.concat([b.p,mid],axis=1).dropna().astype(float); print("corr model/market mid",k,z.corr().iloc[0,1].round(3),"slope",np.polyfit(z.p-.5,z.iloc[:,1]-.5,1).round(3))
    c1=(ms>0)&(b[f"u{k}"]<b.p-0.0)|((ms<0)&(b[f"d{k}"]<1-b.p))
    ev(f"model edge>0 at t{k}",c1,ms)
    for lim in(.50,.51,.52,.53): 
        c=np.where(ms>0,b[f"u{k}"],b[f"d{k}"]).astype(float); ev(f" m>=.55 & cost<={lim} t{k}",(mc>=.55)&(c<=lim),ms)
        c=np.where(b.side>0,b[f"u{k}"],b[f"d{k}"]).astype(float); ev(f" big&run2 & cost<={lim} t{k}",(b.run.abs()>=2)&(b["last"]>=1.5)&(c<=lim))
# maker: rest a buy at limit L at t=1, fill only if best ask of that side falls to <= L-0.01 by a later snapshot
off=[2,3,5,10,20,30,60]
for nm,m,sd in(("run2 last1.5",(b.run.abs()>=2)&(b["last"]>=1.5),b.side),("model.55",mc>=.55,ms),("run>=6",b.run.abs()>=6,b.side)):
    for L in(.45,.48,.50,.52):
        x=b[m&(b.res!=0)]; s=sd[x.index]; best=pd.concat([np.where(s>0,1,0)*x[f"ask{k}"].astype(float)+np.where(s<0,1,0)*(1-x[f"bid{k}"].astype(float)) for k in off],axis=1).min(axis=1)
        fl=best<=L-.0099; w=(x.res==s)[fl]; print("maker",nm,L,"signals",len(x),"filled",fl.sum(),"win",round(w.mean()*100,1),"P/L per $",round((np.where(w,1/L-1,-1)).mean()*100,1),"% | unfilled win",round((x.res==s)[~fl].mean()*100,1))
