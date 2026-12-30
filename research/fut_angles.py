import sys, re, warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
P=pd.read_pickle("research/fut_px.pkl.gz");P.index.names=["s","t"];M=pd.read_pickle("research/fut_metrics.pkl.gz");M["t"]=pd.to_datetime(M.d,utc=True)
SP=set(pd.read_pickle("research/recent_pumps_days.pkl.gz").coin.unique()) if len(sys.argv)<2 else set()
b=P.loc["BTCUSDT"].c;out=[]
for s,d in P.groupby(level=0):
    d=d.droplevel(0);d=d.reindex(pd.date_range(d.index[0],d.index[-1],freq="D"));m=M[M.s==s].drop_duplicates("t").set_index("t").reindex(d.index)
    f=pd.DataFrame(index=d.index);c=d.c;f["px"]=c;f["ret1"]=c/c.shift(1)-1;f["ret3"]=c/c.shift(3)-1;f["ret7"]=c/c.shift(7)-1;f["ret30"]=c/c.shift(30)-1;f["low30"]=c/d.l.rolling(30,min_periods=10).min()-1;f["below"]=c/d.h.cummax()-1
    f["mcap"]=c*d["sup"].iloc[-1];q=d.qv.rolling(30,min_periods=10).mean().shift(1);f["qv30"]=q;f["vsp"]=d.qv/q;f["vt"]=d.qv.rolling(3).mean()/q;f["days"]=np.arange(len(d));f["tb3"]=d.tb.rolling(3).sum()/d.qv.rolling(3).sum();f["rng"]=(c.rolling(30,min_periods=10).max()-c.rolling(30,min_periods=10).min())/c.rolling(30,min_periods=10).mean()
    for k in("oiv","ls","top","topc","tk"): f[k]=m[k]
    for k in(1,3,7): f[f"oi{k}"]=m.oi/m.oi.shift(k)-1
    f["prem"]=m.prem;f["prem3"]=m.prem.rolling(3).mean();f["ls3"]=m.ls/m.ls.shift(3)-1;f["oim"]=m.oiv/f.mcap;f["oiq"]=m.oiv/q;f["btc7"]=(b/b.shift(7)-1).reindex(d.index)
    f["prev"]=((d.h.rolling(7).max()/c.shift(7)-1)>=.5).astype(float).rolling(180,min_periods=1).max()
    f["max7"]=d.h[::-1].rolling(7,min_periods=7).max()[::-1].shift(-1)/c-1;f["c7"]=c.shift(-7)/c-1;f["min7"]=d.l[::-1].rolling(7,min_periods=7).min()[::-1].shift(-1)/c-1
    for k in range(1,8): f[f"o{k}"],f[f"h{k}"],f[f"l{k}"]=d.o.shift(-k),d.h.shift(-k),d.l.shift(-k)
    f["s"]=s;f["spot"]=re.sub(r"^10+(?=\D)","",s[:-4]) in SP;out.append(f[f.index>="2026-03-08"])
D=pd.concat(out);D["t"]=D.index;D=D[(D.qv30>=2e5)&(D.days>=10)].reset_index(drop=True);D.to_pickle("/tmp/FA.pkl")
y=D.dropna(subset=["max7","c7","oi3","prem3"]);y=y[~y.s.isin(["BTCUSDT"])];q=(y.ret7<.2)&(y.ret1<.12)&(y.low30<.4)
per=[("MarJun",y.t<"2026-07-01"),("JulSep",(y.t>="2026-07-01")&(y.t<"2026-10-01")),("OctDec",y.t>="2026-10-01")]
def r(z): return f"n{len(z):6d} s{z.s.nunique():4d} +50 {100*(z.max7>=.5).mean():5.1f} +100 {100*(z.max7>=1).mean():4.1f} c7 {100*z.c7.mean():5.1f} med {100*z.c7.median():5.1f}"
if __name__=="__main__":
    for n,m in per:
        for k,g in(("spot",y.spot),("futonly",~y.spot)):
            print(n,k,"all",r(y[m&g]));print("     quiet<60M",r(y[m&g&q&(y.mcap<6e7)]));print("     RULE     ",r(y[m&g&q&(y.mcap<6e7)&(y.oi3>.15)&(y.prem3<-.001)]))
    z=y[q&(y.mcap<3e8)]
    BK=dict(mcap=[0,1e7,2e7,4e7,8e7,3e8],oim=[0,.03,.06,.1,.2,.4,99],oi1=[-1,-.05,.05,.15,.3,99],oi3=[-1,-.1,0,.1,.2,.4,99],oi7=[-1,-.2,0,.2,.5,99],prem3=[-1,-.003,-.001,-.0005,-.0002,.0001,1],ls=[0,.6,.9,1.3,2,3,99],ls3=[-1,-.3,-.1,.1,.3,99],topc=[0,.8,1.2,2,3,99],top=[0,1,1.5,2.5,4,99],tk=[0,.9,1,1.1,1.3,99],vsp=[0,.5,1,2,4,999],vt=[0,.6,1,1.5,3,99],ret7=[-1,-.25,-.1,0,.1,.2],ret30=[-1,-.5,-.25,0,.3,99],below=[-1,-.98,-.95,-.9,-.7,.1],days=[0,60,150,300,600,9999],rng=[0,.2,.35,.5,.8,99],tb3=[0,.47,.49,.51,.53,1],prev=[-1,.5,2],btc7=[-1,-.07,-.02,.02,.07,1],oiq=[0,.3,.6,1,2,99])
    print("\nquiet, mcap<300M: +50% in 7 days (avg close 7) for each period; all coins",[r(z[m.reindex(z.index)]) for _,m in per])
    for c,e in BK.items():
        g=pd.cut(z[c],e);print(c," || ".join(f"{i}: "+" ".join(f"{100*(z[m.reindex(z.index)&(g==i)].max7>=.5).mean():.1f}({100*z[m.reindex(z.index)&(g==i)].c7.mean():+.0f};{(m.reindex(z.index)&(g==i)).sum()})" for _,m in per) for i in g.cat.categories))
