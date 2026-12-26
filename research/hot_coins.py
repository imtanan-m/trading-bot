"""History of the coins on the pump.fun 'Trending' screen of 26 Dec 2026 (public GeckoTerminal data)."""
import json, time, calendar, requests
API = "https://api.geckoterminal.com/api/v2"; C = [("TAPP","solana",9e5),("MITNC","solana",1.29e5),("Scanny","solana",1.17e5),("Imagine Game Studio","solana",1.5e6),("PEPE++","eth",2.46e5),("boids","solana",1.86e5),("JELLYT","solana",2.7e5),("RUNES","solana",1.62e5),
 ("SOU","solana",2.2e5),("GOAT Greatest Of All Tech","solana",2e5),("CLARUS","solana",4.7e5),("CATE","solana",1.72e7),("SOLC","solana",1.4e6),("NIO","solana",5.6e5),("OOPS","solana",3.2e5),("SENTRY","solana",6.2e6),("Cheese","solana",1.96e5),("OBLIT","solana",1.24e5),("ZECT","solana",1.34e5),
 ("BROK","solana",1.73e5),("INKAT","solana",3e5),("STONK","solana",4.78e7),("PINO","solana",1.3e6),("OPCAT","solana",5.4e5),("EVE42","solana",2.33e5)]
calls = []
def get(p, **q):
    for i in range(5):
        while len([t for t in calls if t > time.time() - 60]) >= 9: time.sleep(1)
        calls.append(time.time()); r = requests.get(API + p, params=q, headers={"Accept": "application/json;version=20230302"}, timeout=25)
        if r.status_code == 429: time.sleep(15 * (i + 1)); continue
        if r.status_code == 404: return {}
        r.raise_for_status(); return r.json()
    return {}
ts = lambda s: calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ")); f = lambda x: float(x) if x is not None else None
out = []
for q, net, mc in C:
    try:
        d = [x for x in get("/search/pools", query=q.split()[0] if q.startswith("GOAT") else q, network=net).get("data") or [] if x["attributes"].get("fdv_usd")]
        d = sorted(d, key=lambda x: abs(__import__("math").log(max(1, f(x["attributes"]["fdv_usd"])) / mc)))
        if not d or not .25 < f(d[0]["attributes"]["fdv_usd"]) / mc < 4: print("no match", q, [(x["attributes"]["name"], x["attributes"]["fdv_usd"]) for x in d[:3]], flush=True); continue
        tok = d[0]["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]; info = (get(f"/networks/{net}/tokens/{tok}/info").get("data") or {}).get("attributes") or {}
        pools = get(f"/networks/{net}/tokens/{tok}/pools", include="dex").get("data") or []
        P = [dict(address=x["attributes"]["address"], dex=x["relationships"]["dex"]["data"]["id"], created=ts(x["attributes"]["pool_created_at"]), fdv=f(x["attributes"]["fdv_usd"]), res=f(x["attributes"]["reserve_in_usd"]), vol=x["attributes"].get("volume_usd"), tx=(x["attributes"].get("transactions") or {}).get("h24")) for x in pools if x["attributes"].get("pool_created_at")]
        P.sort(key=lambda x: x["created"]); main = max(P, key=lambda x: x["res"] or 0); use = [P[0]] + ([main] if main["address"] != P[0]["address"] else [])
        for x in use:
            m = get(f"/networks/{net}/pools/{x['address']}/ohlcv/minute", aggregate=1, limit=1000, before_timestamp=x["created"] + 60000, currency="usd"); x["minute"] = sorted(((m.get("data") or {}).get("attributes") or {}).get("ohlcv_list") or [])
            h = get(f"/networks/{net}/pools/{x['address']}/ohlcv/hour", aggregate=1, limit=1000, currency="usd"); x["hour"] = sorted(((h.get("data") or {}).get("attributes") or {}).get("ohlcv_list") or [])
        out.append(dict(q=q, net=net, token=tok, name=d[0]["attributes"]["name"], mc=mc, info={k: info.get(k) for k in ("name", "gt_score", "holders", "websites", "twitter_handle", "telegram_handle", "description", "launchpad_details", "mint_authority", "freeze_authority", "developer_holding_percentage", "categories")}, pools=use, n_pools=len(P)))
        print(q, d[0]["attributes"]["name"], len(use), [len(x["minute"]) for x in use], flush=True); json.dump(out, open("research/hot_coins.json", "w"))
    except Exception as e: print("fail", q, repr(e)[:200], flush=True)
