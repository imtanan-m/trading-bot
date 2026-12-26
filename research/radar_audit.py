"""Candles for every closed radar pick, to re-check the paper record."""
import json, time, requests
P = [g for g in json.load(open("research/radar_picks.json")) if g["status"] == "closed" and g.get("entry_t")]; calls = []; out = {}
def get(u, **q):
    for i in range(4):
        while len([t for t in calls if t > time.time() - 60]) >= 9: time.sleep(1)
        calls.append(time.time()); r = requests.get("https://api.geckoterminal.com/api/v2" + u, params=q, headers={"Accept": "application/json;version=20230302"}, timeout=25)
        if r.status_code == 429: time.sleep(15 * (i + 1)); continue
        return r.json() if r.ok else {}
    return {}
for i, g in enumerate(P):
    d = get(f"/networks/solana/pools/{g['address']}/ohlcv/minute", aggregate=1, limit=500, before_timestamp=g["t"] + 7 * 3600, currency="usd")
    out[g["id"]] = sorted(((d.get("data") or {}).get("attributes") or {}).get("ohlcv_list") or [])
    if i % 20 == 0: print(i, len(out[g["id"]]), flush=True); json.dump(out, open("research/radar_candles.json", "w"))
json.dump(out, open("research/radar_candles.json", "w")); print("done", len(out))
