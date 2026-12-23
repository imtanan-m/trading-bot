import numpy as np,pandas as pd,sys,itertools; D="/home/claude/trading-bot/"; sys.path.insert(0,D+"red4_strategy")
from clean_data import load; from stats import wilson
def feat(o,mult):
    o=o.iloc[::mult] if mult>1 else o; day=288//mult; r=np.log(o.shift(-1)/o); R=r.shift(1); vol=R.rolling(day).std(); s=np.sign(R).fillna(0).values; run=np.zeros(len(s))
    for i in range(1,len(s)): run[i]=0 if s[i]==0 else(run[i-1]+s[i] if run[i-1]*s[i]>0 else s[i])
    a=np.abs(run).astype(int); cs=np.r_[0,np.nancumsum(R.values)]; ix=np.arange(len(s)); g=np.sign(run); up=R.clip(lower=0).ewm(alpha=1/14).mean(); dn=(-R.clip(upper=0)).ewm(alpha=1/14).mean(); rs=(100*up/(up+dn)).values
    f=pd.DataFrame(dict(run=a,move=np.abs(cs[ix+1]-cs[ix+1-a])/vol.values,last=(R/vol).values*g,hr=(R.rolling(12).sum()/(vol*12**.5)).values*g,d1=(R.rolling(day).sum()/(vol*day**.5)).values*g,rsi=np.where(g>0,rs,100-rs),side=-g,y=np.sign(r.values)),o.index)
    return f[(f.run>0)&(f.y!=0)].dropna()
btc=load("binance_btcusdt")[0].open.ffill(limit=3)["2021":]; O={"BTC":btc}
for c in("eth","bnb"):
    q=pd.read_csv(D+f"research/hist/{c}usdt_5m_open.csv.gz"); O[c.upper()]=pd.Series(q.open.values,pd.to_datetime(q.ts,unit="s",utc=True)).reindex(btc.index).ffill(limit=3)
F={(c,t):feat(O[c],t//5).assign(win=lambda x:x.y==x.side) for c in O for t in(5,15)}
def show(n,x):
    o=f"{n:42}"; 
    for a,b in((None,"2024"),("2025","2026-05-05"),("2026-05-06",None)): w=x.win[a:b]; l,h=wilson(w.sum(),len(w)); o+=f" | {w.mean()*100:.1f} ({l*100:.0f}-{h*100:.0f}) n{len(w)}"
    print(o)
we=lambda x:x.index.weekday>=5
print("REPLICATION weekend rule / weekday same rule")
for k,x in F.items(): m=(x.move>=3)&(x.hr>=1); show(f"{k} weekend",x[m&we(x)]); show(f"{k} weekday",x[m&~we(x)])
print("WEEKDAY search: choose on <=2024 pooled per market")
for k,x in F.items():
    x=x[~we(x)]; best=[]
    for mv,ls,hr,d1,rs in itertools.product((0,2,3,4,6),(-9,1,2,3),(-9,1,2),(None,-1,0,1),(0,65,75)):
        m=(x.move>=mv)&(x["last"]>=ls)&(x.hr>=hr)&(x.rsi>=rs); m=m if d1 is None else (m&(x.d1<d1) if d1<=0 else m&(x.d1>=d1)); t=x.win[m][:"2024"]; 
        if len(t)<(800 if k[1]==5 else 400): continue
        best.append((t.mean()-1.96*(t.mean()*(1-t.mean())/len(t))**.5,mv,ls,hr,d1,rs,m))
    best.sort(key=lambda z:-z[0])
    for b in best[:3]: show(f"{k} mv{b[1]} last{b[2]} hr{b[3]} d1{b[4]} rsi{b[5]}",x[b[-1]])
pd.to_pickle(F,"/tmp/F.pkl")
