"""Public trades for a finished 5m round (for a maker / limit-order paper test)."""
import json, time, requests
G = "https://gamma-api.polymarket.com"
st = int(time.time()) // 300 * 300 - 600
m = requests.get(f"{G}/markets", params={"slug": f"btc-updown-5m-{st}", "closed": "true"}, timeout=10).json()[0]
cid = m["conditionId"]; print("condition", cid, m["clobTokenIds"], m["outcomes"])
for url, params in (("https://data-api.polymarket.com/trades", {"market": cid, "limit": 500, "offset": 0, "takerOnly": "false"}),
                    ("https://data-api.polymarket.com/trades", {"market": cid, "limit": 500, "offset": 500, "takerOnly": "false"}),
                    ("https://data-api.polymarket.com/trades", {"market": cid, "limit": 500, "offset": 0}),
                    ("https://clob.polymarket.com/trades", {"market": cid})):
    try:
        r = requests.get(url, params=params, timeout=15)
        js = r.json()
        print("==", url, params, r.status_code, type(js).__name__, len(js) if isinstance(js, list) else str(js)[:200])
        if isinstance(js, list) and js:
            print(json.dumps(js[0])[:700])
            ts = [x.get("timestamp") for x in js]
            print("ts range", min(ts), max(ts), "round", st, st + 300)
    except Exception as e:
        print("err", url, e)
