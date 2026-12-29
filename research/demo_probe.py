"""Where can a browser read the live trades of a round? (data API v2)"""
import requests, json, time
O = {"Origin": "https://imtanan-m.github.io", "User-Agent": "Mozilla/5.0"}; s = int(time.time() // 300 * 300); sl = f"btc-updown-5m-{s}"
m = requests.get("https://gamma-api.polymarket.com/markets", params={"slug": sl}, timeout=20).json()[0]; c = m["conditionId"]
for q in (f"market={c}&limit=3", f"condition_id={c}&limit=3", f"conditionId={c}&limit=3", f"markets={c}&limit=3", f"condition_ids={c}&limit=3", "limit=2"):
    r = requests.get("https://data-api.polymarket.com/v2/trades?" + q, headers=O, timeout=20); print(q[:22], r.status_code, {k: v for k, v in r.headers.items() if "access-control" in k.lower() or k.lower() == "cache-control"}, r.text[:700], "| now", int(time.time()))
