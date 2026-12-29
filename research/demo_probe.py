"""Where can a browser read the live trades of a round?"""
import requests, json, time, websocket, threading
O = {"Origin": "https://imtanan-m.github.io", "User-Agent": "Mozilla/5.0"}; s = int(time.time() // 300 * 300); sl = f"btc-updown-5m-{s}"
c = requests.get("https://gamma-api.polymarket.com/markets", params={"slug": sl}, timeout=20).json()[0]["conditionId"]
for u in (f"https://data-api.polymarket.com/trades?market={c}&limit=3", f"https://data-api.polymarket.com/trades?market={c}&limit=3&takerOnly=true&_=5"):
    r = requests.get(u, headers=O, timeout=20); print(r.status_code, {k: v for k, v in r.headers.items() if "access-control" in k.lower() or k.lower() == "cache-control"}, r.text[:500])
for f in (json.dumps({"event_slug": sl}), json.dumps({"market_slug": sl})):
    for ty in ("trades", "orders_matched"):
        got = []
        w = websocket.WebSocketApp("wss://ws-live-data.polymarket.com", on_open=lambda w: w.send(json.dumps({"action": "subscribe", "subscriptions": [{"topic": "activity", "type": ty, "filters": f}]})), on_message=lambda w, x: got.append((round(time.time(), 1), x)), on_error=lambda w, e: print("err", e)); threading.Thread(target=w.run_forever, kwargs={"origin": O["Origin"]}, daemon=True).start(); time.sleep(12); w.close(); print(ty, f, len(got), "bytes", sum(len(x[1]) for x in got)); [print("  ", a, b[:700]) for a, b in got[:3]]
