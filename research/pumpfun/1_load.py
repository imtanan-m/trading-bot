import gzip,json,glob,numpy as np,pandas as pd,datetime as D
P={}
for f in sorted(glob.glob("/tmp/mm/pools/*/*.jsonl.gz")):
    for l in gzip.open(f,"rt"): p=json.loads(l); p["f"]=f; P[p["id"]]=p
P=sorted(P.values(),key=lambda p:p["seen"]); print(len(P),D.datetime.utcfromtimestamp(P[0]["seen"]),D.datetime.utcfromtimestamp(P[-1]["seen"]))
r=[]
for p in P:
    c=p.get("candles") or []; age=None
    if p.get("created"): age=p["seen"]-D.datetime.fromisoformat(p["created"].replace("Z","+00:00")).timestamp()
    after=[k for k in c if k[0]>=p["seen"]]
    r.append(dict(seen=p["seen"],dex=p["dex"],n=len(c),first=(c[0][0]-p["seen"])/60 if c else None,age=age,res=p["reserve"],last=(c[-1][0]-p["seen"])/60 if c else None))
d=pd.DataFrame(r); d["day"]=pd.to_datetime(d.seen,unit="s").dt.strftime("%m-%d"); d["late"]=d["first"]>5; d["nc"]=d.n==0
print(d.groupby("day").agg(n=("n","size"),late=("late","mean"),nocandles=("nc","mean"),med=("n","median"),n100=("n",lambda x:(x>100).mean()))); print(d.dex.value_counts().head(8)); print(d.age.describe()); print(d[d.late].n.describe())
pd.to_pickle(P,"/tmp/mm/P.pkl")
