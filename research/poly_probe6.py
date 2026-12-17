"""Data API v2 trades for a finished round: fields, paging, count."""
import json, time, requests
G = "https://gamma-api.polymarket.com"; D = "https://data-api.polymarket.com/v2"
st = int(time.time()) // 300 * 300 - 900
m = requests.get(f"{G}/markets", params={"slug": f"btc-updown-5m-{st}", "closed": "true"}, timeout=10).json()[0]
cid = m["conditionId"]; print("round", st, cid, m["clobTokenIds"])
spec = requests.get(f"{D}/openapi.json", timeout=15).json()
tp = spec["paths"]["/v2/trades"]["get"]
print("params:", [(p["name"], p.get("schema", {}).get("maximum"), p.get("schema", {}).get("default")) for p in tp.get("parameters", [])])
rows, cur, pages = [], None, 0
while pages < 30:
    params = {"condition": cid, "limit": 500}
    if cur: params["cursor"] = cur
    r = requests.get(f"{D}/trades", params=params, timeout=15)
    js = r.json()
    if pages == 0:
        print("status", r.status_code, "keys", list(js.keys()), "pagination", js.get("pagination"))
        print("row0", json.dumps((js.get("data") or [None])[0])[:900])
    rows += js.get("data") or []
    pages += 1
    cur = (js.get("pagination") or {}).get("next_cursor") or (js.get("pagination") or {}).get("cursor")
    if not cur or not js.get("data"): break
print("total rows", len(rows), "pages", pages)
if rows:
    k = [x for x in rows[0] if "time" in x.lower()]
    print("time keys", k)
    ts = sorted(int(x.get(k[0]) if str(x.get(k[0])).isdigit() else 0) for x in rows) if k else []
    if ts: print("ts min/max", ts[0], ts[-1], "round", st, st + 300)
    from collections import Counter
    print("sides", Counter(x.get("side") for x in rows), "outcomes", Counter(x.get("outcome") for x in rows))
