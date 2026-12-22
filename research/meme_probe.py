"""Can we read new Solana DEX pools + minute candles from GitHub runners? (GeckoTerminal / DexScreener public APIs)"""
import json, time, requests
H = {"Accept": "application/json;version=20230302"}
G = "https://api.geckoterminal.com/api/v2"
r = requests.get(f"{G}/networks/solana/new_pools", params={"page": 1, "include": "base_token,dex"}, headers=H, timeout=20)
print("new_pools", r.status_code, r.headers.get("x-ratelimit-remaining"))
js = r.json(); d = js.get("data") or []
print("count", len(d))
if d:
    print(json.dumps(d[0])[:1800])
    print("created:", [x["attributes"]["pool_created_at"] for x in d][:20])
    print("dexes:", [x["relationships"]["dex"]["data"]["id"] for x in d])
    old = d[-1]; addr = old["attributes"]["address"]
    o = requests.get(f"{G}/networks/solana/pools/{addr}/ohlcv/minute", params={"aggregate": 1, "limit": 10, "currency": "usd"}, headers=H, timeout=20)
    print("ohlcv", o.status_code, o.text[:600])
    tok = old["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
    i = requests.get(f"{G}/networks/solana/tokens/{tok}/info", headers=H, timeout=20)
    print("info", i.status_code, i.text[:1500])
# an older pool from ~7h ago: trending pools page to test historic candles
t = requests.get(f"{G}/networks/solana/trending_pools", params={"page": 1}, headers=H, timeout=20).json()
p = t["data"][0]["attributes"]
o = requests.get(f"{G}/networks/solana/pools/{p['address']}/ohlcv/minute", params={"aggregate": 1, "limit": 1000, "currency": "usd"}, headers=H, timeout=20)
ol = o.json()["data"]["attributes"]["ohlcv_list"]
print("trending", p["name"], p["pool_created_at"], "candles", len(ol), ol[0], ol[-1])
ds = requests.get("https://api.dexscreener.com/token-profiles/latest/v1", timeout=20)
print("dexscreener", ds.status_code, ds.text[:300])
