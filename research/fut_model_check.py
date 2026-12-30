import sys; sys.argv=["x"]; sys.path.insert(0,"research")
from fut_model import *
P=[];C=[]
for tr,a,b in ((Y.t<"2026-06-24","2026-07-01","2026-10-01"),(Y.t<"2026-09-24","2026-10-01","2027-01-01")):
    te=Y[(Y.t>=a)&(Y.t<b)].copy();te["p"]=sc(fit(Y[tr]),te);rk=te.groupby("t").p.rank(ascending=False);L={};k=[]
    for i,r in te[rk<=5].sort_values("t").iterrows():
        if r.s not in L or (r.t-L[r.s]).days>=7: L[r.s]=r.t;k.append(i)
    P.append(te.loc[k]);C.append(te[rk>5])
q=pd.concat(P);c=pd.concat(C);print("picks",len(q),q.s.nunique());rep("picks",q);rep("rest",c)
print(q.sort_values("c7",ascending=False)[["s","t","px","mcap","ret7","max7","c7","min7"]].head(12).to_string())
rng=np.random.default_rng(1);S=q.s.unique();g={s:x for s,x in q.groupby("s")};bs=[];bh=[]
for _ in range(3000): z=pd.concat([g[s][["c7","max7"]] for s in rng.choice(S,len(S))]);bs.append(z.c7.mean());bh.append((z.max7>=.5).mean())
print("avg c7 95%",np.percentile(bs,[2.5,97.5]),"hit50 95%",np.percentile(bh,[2.5,97.5]),"without top3 c7",q.c7.sort_values().iloc[:-3].mean(),"win",(q.c7>0).mean(),"fell30 low",(q.min7<=-.3).mean(),"rest",(c.min7<=-.3).mean(),"fell50",(q.min7<=-.5).mean())
for ex in(True,False): z=q[(q.ret1<-.3)==ex];print("crash day" if ex else "no crash",len(z),(z.max7>=.5).mean() if len(z) else 0,z.c7.mean())
z=q[q.spot];print("spot picks",len(z));
# rule 1 over the ten months
o=Y[(Y.mcap<6e7)&(Y.oi3>.15)&(Y.prem3<-.001)];rep("rule1 10m",o);rep("all 10m",Y)
import json
M=fit(Y);json.dump(dict(names=list(F),m=M[0].tolist(),s=M[1].tolist(),w=M[2].tolist(),b=float(M[3]),trained=str(Y.t.max().date()),rows=len(Y)),open("nextpump/model.json","w"))
w=dict(zip(F,M[2].round(2)));print(sorted(w.items(),key=lambda x:-abs(x[1])))
