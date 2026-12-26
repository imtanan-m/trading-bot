"""Do coins named after a trend pump? Search Christmas / New Year / evergreen words on Solana (public GeckoTerminal data)."""
import json, time, requests
API = "https://api.geckoterminal.com/api/v2"; calls = []; out = {}
def get(p, **q):
    for i in range(4):
        while len([t for t in calls if t > time.time() - 60]) >= 9: time.sleep(1)
        calls.append(time.time()); r = requests.get(API + p, params=q, headers={"Accept": "application/json;version=20230302"}, timeout=25)
        if r.status_code == 429: time.sleep(15 * (i + 1)); continue
        return r.json() if r.ok else {}
    return {}
for w in ("christmas", "xmas", "santa", "rudolph", "grinch", "elf", "snowman", "2027", "new year", "newyear", "happy new year", "nye", "fireworks", "midnight", "horse", "goat 2027", "sheep"):
    L = []
    for pg in (1, 2, 3):
        d = get("/search/pools", query=w, network="solana", page=pg).get("data") or []
        for x in d:
            a = x["attributes"]; L.append(dict(id=x["id"], name=a["name"], created=a["pool_created_at"], fdv=a["fdv_usd"], res=a["reserve_in_usd"], vol=(a.get("volume_usd") or {}).get("h24"), chg=(a.get("price_change_percentage") or {}).get("h24"), dex=x["relationships"]["dex"]["data"]["id"]))
        if len(d) < 20: break
    out[w] = L; print(w, len(L), flush=True)
t = []
for pg in (1, 2, 3):
    for x in get("/networks/solana/trending_pools", page=pg).get("data") or []:
        a = x["attributes"]; t.append(dict(name=a["name"], created=a["pool_created_at"], fdv=a["fdv_usd"], res=a["reserve_in_usd"], vol=(a.get("volume_usd") or {}).get("h24"), chg=(a.get("price_change_percentage") or {}).get("h24")))
out["_trending"] = t; json.dump(out, open("research/trend_coins.json", "w")); print("trending", len(t))
