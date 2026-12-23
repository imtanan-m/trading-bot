import sys; sys.argv=["x"]
src=open("/home/claude/trading-bot/research/bigsearch/search.py").read(); exec(src.split("# 1 trend following")[0].replace("os.path.dirname(os.path.abspath(__file__))",'"/home/claude/trading-bot/research/bigsearch"'))
exec("def xs"+src.split("def xs")[1].split("dv = cl")[0])
def full(W,cost=.001,alt=.0003,delay=0):
    W=np.nan_to_num(W); 
    if delay: W=np.vstack([np.zeros((delay,W.shape[1])),W[:-delay]])
    F=Fn.copy(); known=np.array([c.split('#')[0] in FD.columns for c in cols]); F[:,~known]=.0003
    if alt is not None: F[:,~known]=np.where(W[:,~known]<0,alt,.0003)
    t=np.abs(np.diff(W,axis=0,prepend=np.zeros((1,W.shape[1])))).sum(1); return pd.Series((W*Rn).sum(1)-t*cost-(W*F).sum(1),ix).iloc[:-2]["2019":]
def sm(W,h):
    c=np.cumsum(W,0); c[h:]-=c[:-h].copy(); return c/h
def line(n,r):
    a,b=r[:"2024"],r["2025":]; y=((1+r).groupby(r.index.year).prod()-1)*100; q=lambda d:(d.mean()/d.std()*365**.5,((1+d).prod()**(365/len(d))-1)*100,((1+d).cumprod()/(1+d).cumprod().cummax()-1).min()*100)
    print(f"{n:44} train Sh %.2f cagr %.0f dd %.0f | exam Sh %.2f cagr %.0f dd %.0f |"%(q(a)+q(b)),y.round(0).astype(int).tolist())
for q_ in (15,40): mask[q_]=(rk<=q_).values
nh=lambda k:(cl/cl.rolling(k).max()).values
base=sm(xs(nh(60),20,5,1),7)
if __name__=="__main__":
    line("near-60d-high top20 k5 h7",full(base))
    for k in(20,30,45,90,120,180,365): line(f"  lookback {k}",full(sm(xs(nh(k),20,5,1),7)))
    for n in(10,15,30,40,50): line(f"  universe {n}",full(sm(xs(nh(60),n,min(5,n//3),1),7)))
    for k in(2,3,4,7): line(f"  k {k}",full(sm(xs(nh(60),20,k,1),7)))
    for h in(3,14,21): line(f"  hold {h}",full(sm(xs(nh(60),20,5,1),h)))
    line("  cost x2",full(base,.002)); line("  cost x3",full(base,.003)); line("  1 day late",full(base,delay=1))
    for a in(0,-.0005,-.001,-.002): line(f"  shorts PAY {-a*100:.2f}%%/day",full(base,alt=a))
    line("  long leg only",full(np.clip(base,0,None)*2)); line("  short leg only",full(np.clip(base,None,0)*2))
    r=full(base,.0015,alt=-.0005); line("REALISTIC cost .15%% shorts pay .05%%",r); r.to_pickle("/tmp/nh.pkl")
    cp=(np.nan_to_num(base)*Rn); d=pd.DataFrame(cp,ix,cols)["2025":]; s=d.sum().sort_values(); print("top contributors exam",s.tail(5).round(3).to_dict(),s.head(5).round(3).to_dict(),"total",s.sum().round(2)); dd_=d.sum(axis=1); print("exam without best 10 days",(dd_.sum()-dd_.nlargest(10).sum()).round(2))
    m=(1+r).resample("30D").prod()-1; print("30d windows positive",(m["2025":]>0).mean().round(2),(m>0).mean().round(2),"worst",m.min().round(3),"longest underwater days",(lambda e:((e<e.cummax()).astype(int).groupby((e>=e.cummax()).cumsum()).sum().max()))((1+r).cumprod()))
