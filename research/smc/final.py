from smc import *
def s(x,y0=None,y1=None):
    y=x.t.dt.year; m=(y>=(y0 or 0))&(y<=(y1 or 9999)); r=x.R[m]; return f"n{len(r)} win {(r>0).mean()*100:.0f}% avg {r.mean():+.3f}R pf {r[r>0].sum()/-r[r<0].sum():.2f}"
B=("1h",10,1,3,-1.); x=allc(*B)
print("BEST",s(x,None,2024),"| exam",s(x,2025)); print("years R",x.R.groupby(x.t.dt.year).sum().round(0).astype(int).to_dict()); print("coin (all | exam)"); 
for c in D: print("  ",c,s(x[x.coin==c],None,2024),"|",s(x[x.coin==c],2025))
print("side"); [print("  ",k,s(x[x.side==k],None,2024),"|",s(x[x.side==k],2025)) for k in(1,-1)]
for nm,k in(("no fees",dict(fm=0,ft=0,fu=0)),("double fees",dict(fm=.0004,ft=.0016,fu=.0002)),("triple",dict(fm=.0006,ft=.0024,fu=.0003))): z=allc(*B,**k); print(nm,s(z,None,2024),"|",s(z,2025))
r=np.sort(x.R.values)[::-1]; print("sum",r.sum().round(0),"without best 1%",r[len(r)//100:].sum().round(0),"hold days median",((x.xi-x.ei)/96).median(),"trades/week",round(len(x)/(8*52),1),"median stop %",x.rk.median()*100)
print("\nPOPULAR STYLES 1h/4h, RR 2, trend filter: with fees vs no fees vs random entries")
for ty in range(8):
    for tf in("1h","4h"):
        a=allc(tf,5,ty,1,2.); z=allc(tf,5,ty,1,2.,fm=0,ft=0,fu=0); rn=[]
        for c in D:
            q=a[a.coin==c]; o=np.zeros(len(q)); b=D[c]["b"]; E.rnd(len(b[0]),b[0],b[1],b[2],len(q),(q.ei.values+2976).astype(np.int32),q.side.values.astype(np.int32),q.rk.values.copy(),2.,FM,FT,FU,2880,1,o); rn.append(o)
        rn=np.concatenate(rn); print(f"{NAMES[ty]:20}{tf} | {s(a)} | no-fee avg {z.R.mean():+.3f} | random avg {rn.mean():+.3f} win {(rn>0).mean()*100:.0f}% | exam {s(a,2025)}")
# account: risk f% of balance per trade, daily mark-to-market, max 6 open positions
def acct(x,f,start="2019",maxpos=6,lev=3.):
    x=x[x.t>=start].sort_values("t"); days=pd.date_range(max(pd.Timestamp(start),x.t.min().floor("D")),x.x.max().ceil("D")); bal=100.; op=[]; eq=[]; T=list(x.itertuples()); i=0; px={c:pd.Series(D[c]["b"][0],pd.to_datetime(D[c]["ts"],unit="s")) for c in D}; ex={c:px[c][::96] for c in D}; taken=0; wins=0
    for d in days:
        while True:
            nx=T[i].t if i<len(T) else pd.Timestamp.max; cl=min((o[0].x for o in op),default=pd.Timestamp.max)
            if min(nx,cl)>=d: break
            if cl<=nx:
                j=min(range(len(op)),key=lambda q:op[q][0].x); o,rk=op.pop(j); bal+=rk*o.R; wins+=o.R>0
            else:
                o=T[i]; i+=1; used=sum(rk/q.rk for q,rk in op)
                if len(op)<maxpos and used+f*bal/o.rk<=lev*bal: op.append((o,f*bal)); taken+=1
        u=0
        for o,rk in op:
            p=ex[o.coin].get(d); e=px[o.coin].get(o.t)
            if p is not None: u+=rk*max((p/e-1)*o.side/o.rk,-1.1)
        eq.append(bal+u)
    e=pd.Series(eq,days); return e,taken,wins
if __name__=="__main__":
    for f in(.005,.01,.02):
        for st in("2019","2025","2026"):
            e,n,w=acct(x,f,st); y=e.resample("YE").last(); y=pd.concat([pd.Series([100.]),y]).pct_change().dropna().mul(100).round(0).astype(int).tolist(); m=e.resample("ME").last().pct_change().dropna(); d=e.pct_change().dropna()
            print(f"risk {f} from {st}: $100->{e.iloc[-1]:.0f} dd {(e/e.cummax()-1).min()*100:.0f}% trades {n} win {w/n*100:.0f}% yearly {y} | months green {(m>0).mean()*100:.0f}% worst {m.min()*100:.0f}% | days green {(d>0).mean()*100:.0f}% | under water max {(lambda z:max((len(q) for q in ''.join('u' if v<0 else 'o' for v in z).split('o'))))(e/e.cummax()-1)}d")
    z=allc(*B,fm=.0004,ft=.0016,fu=.0002); e,n,w=acct(z,.01,"2025"); print("double fees 1% from 2025",e.iloc[-1].round(0))
    L=x.sort_values("xi").R.values<0; k=mx=0
    for v in L: k=k+1 if v else 0; mx=max(mx,k)
    print("longest losing streak",mx); x.to_csv("best_trades.csv.gz",index=False)
