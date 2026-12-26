import sys,re,json,glob,time,numpy as np,pandas as pd; sys.path.insert(0,"/home/claude/trading-bot"); from pump import model as M, bot as B
S=json.load(open("/tmp/pump.json")); print("radar",int(time.time()-S["updated"]),S["stats"])
P=M.load("/tmp/mm3"); print(len(P),time.strftime("%m-%d %H:%M",time.gmtime(P[0]["seen"])),time.strftime("%m-%d %H:%M",time.gmtime(P[-1]["seen"])))
pend={}
for f in glob.glob("/tmp/mm3/pending/*.json"):
    for p in json.load(open(f)): pend[p["id"]]=p
print("pending",len(pend))
X=re.compile(r"christ|xmas|x-mas|santa|rudol|reindeer|snowm|grinch|\belf|jingle|noel|gingerb|sleigh|mistle|krampus|claus|holiday|merry|gift|present",re.I); Y=re.compile(r"new ?year|2027|nye\b|firework|midnight|resolution|countdown",re.I)
r=[]
for p in P:
    c=[k for k in p["candles"] or [] if k[0]>=p["seen"]-60]; a=c[0][1] if c else 0; prev=a; pk=1.
    for k in c:
        if a>0 and k[5]>=20 and k[2]<=100*max(min(k[1],100*prev),prev) and k[4]>=k[2]*.1: pk=max(pk,k[2]/a)
        prev=k[4]
    lo=min((k[3] for k in c),default=0)/a if a>0 else 1
    n=p["name"].split(" / ")[0]; r.append(dict(n=n,t=p["seen"],day=time.strftime("%m-%d",time.gmtime(p["seen"])),x=bool(X.search(n)),y=bool(Y.search(n)),dex=p["dex"],swap=p["dex"]=="pumpswap",pk=pk,vol=sum(k[5] for k in c),alive=len(c)>=30,y2=M.doubled(p),rug=lo<.1))
d=pd.DataFrame(r); d["g"]=np.where(d.x,"xmas",np.where(d.y,"newyear","other")); f=dict(n=("pk","size"),swap=("swap","mean"),x2=("pk",lambda v:(v>=2).mean()),x5=("pk",lambda v:(v>=5).mean()),x10=("pk",lambda v:(v>=10).mean()),best=("pk","max"),alive=("alive","mean"),v10k=("vol",lambda v:(v>1e4).mean()),dbl60=("y2","mean"),rug=("rug","mean"))
print(d.groupby("g").agg(**f).round(4).to_string()); print(d.groupby(["day","g"]).size().unstack().fillna(0).astype(int)); print(d[d.g!="other"].sort_values("pk",ascending=False).head(12)[["n","day","dex","pk","vol","rug"]].to_string())
print("pump-swap only"); print(d[d.swap].groupby("g").agg(**f).round(3).to_string())
allp=[(p["name"],p["seen"]) for p in list(P)+list(pend.values())]; u={}
for n,t in allp: k=time.strftime("%m-%d",time.gmtime(t)); v=u.setdefault(k,[0,0,0]); v[0]+=1; v[1]+=bool(X.search(n)); v[2]+=bool(Y.search(n))
print("share by day (all seen, incl pending)",{k:(v[0],round(v[1]/v[0]*100,1),round(v[2]/v[0]*100,1)) for k,v in sorted(u.items())})
w=pd.Series([z.lower() for n,_ in allp for z in set(re.findall(r"[A-Za-z]{3,}",n.split(" / ")[0]))]).value_counts(); print(w.head(45).to_dict())
top=d.sort_values("pk",ascending=False).head(25); print(top[["n","day","dex","pk","vol"]].to_string())
