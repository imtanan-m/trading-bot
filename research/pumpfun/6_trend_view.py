import json,time,calendar
D=json.load(open("research/trend_coins.json")); now=time.time(); f=lambda v:float(v or 0)
def age(s): return (now-calendar.timegm(time.strptime(s,"%Y-%m-%dT%H:%M:%SZ")))/86400
for w,L in D.items():
    if w=="_trending": continue
    A=[x for x in L if x["created"]]; big=sorted(A,key=lambda x:-f(x["vol"]))[:4]
    print(f"\n{w}: found {len(A)}, <30d {sum(age(x['created'])<30 for x in A)}, liquidity>10k {sum(f(x['res'])>1e4 for x in A)}")
    for x in big: print(f"   {x['name'][:28]:28} age {age(x['created']):6.1f}d fdv {f(x['fdv'])/1e3:9.0f}k liq {f(x['res'])/1e3:7.0f}k vol24 {f(x['vol'])/1e3:8.0f}k chg24 {x['chg']}%")
print("\nTRENDING NOW")
for x in D["_trending"][:45]: print(f"   {x['name'][:28]:28} age {age(x['created']):6.1f}d fdv {f(x['fdv'])/1e3:9.0f}k liq {f(x['res'])/1e3:7.0f}k chg24 {x['chg']}%")
