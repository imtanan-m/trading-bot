"""Can a browser page read the live prediction data directly? (CORS headers + public websockets)"""
import requests, json, time, websocket, threading
O = {"Origin": "https://imtanan-m.github.io", "User-Agent": "Mozilla/5.0"}
s = int(time.time() // 300 * 300); G = "https://gamma-api.polymarket.com"
def show(n, r): print(n, r.status_code, {k: v for k, v in r.headers.items() if "access-control" in k.lower() or k.lower() in ("cache-control", "age")}, r.text[:200].replace("\n", " "))
m = requests.get(f"{G}/markets", params={"slug": f"btc-updown-5m-{s}"}, headers=O, timeout=20); show("gamma markets", m); k = m.json()[0]
print({x: k.get(x) for x in ("outcomes", "clobTokenIds", "orderMinSize", "orderPriceMinTickSize", "feeSchedule", "resolutionSource", "description", "acceptingOrders")})
show("gamma events", e := requests.get(f"{G}/events", params={"slug": f"btc-updown-5m-{s-900}"}, headers=O, timeout=20)); j = e.json()[0]; print("event meta", j.get("eventMetadata"), j["markets"][0].get("outcomePrices"), j["markets"][0].get("closed"), j["markets"][0].get("umaResolutionStatus"))
for back in (0, 300, 600): 
    j = requests.get(f"{G}/events", params={"slug": f"btc-updown-5m-{s-back}"}, timeout=20).json()[0]; print(back, round(time.time() - s), j.get("eventMetadata"), j["markets"][0].get("outcomePrices"), j["markets"][0].get("closed"))
T = json.loads(k["clobTokenIds"]); show("clob books", requests.post("https://clob.polymarket.com/books", json=[{"token_id": T[0]}], headers=O, timeout=20))
show("clob preflight", requests.options("https://clob.polymarket.com/books", headers={**O, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}, timeout=20))
show("clob GET book", requests.get("https://clob.polymarket.com/book", params={"token_id": T[0]}, headers=O, timeout=20))
show("coinbase candles", requests.get("https://api.exchange.coinbase.com/products/BTC-USD/candles", params={"granularity": 60}, headers=O, timeout=20))
show("crypto-price", requests.get("https://polymarket.com/api/crypto/crypto-price", params={"symbol": "BTC", "variant": "fiveminute", "eventStartTime": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(s)), "endDate": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(s + 300))}, headers=O, timeout=20))
def ws(name, url, subs, secs=12, n=5):
    got = []
    def msg(w, x): got.append((round(time.time(), 2), x))
    def op(w): [w.send(json.dumps(z)) for z in subs]; print(name, "open")
    w = websocket.WebSocketApp(url, on_message=msg, on_open=op, on_error=lambda w, e: print(name, "err", e)); threading.Thread(target=w.run_forever, kwargs={"origin": O["Origin"], "ping_interval": 5}, daemon=True).start(); time.sleep(secs); w.close(); print(name, "messages", len(got)); [print("  ", a, b[:420]) for a, b in got[:n]]; print("  last", got[-1:] and got[-1][1][:300])
ws("clob ws", "wss://ws-subscriptions-clob.polymarket.com/ws/market", [{"type": "market", "assets_ids": T, "custom_feature_enabled": True}])
ws("rtds chainlink", "wss://ws-live-data.polymarket.com", [{"action": "subscribe", "subscriptions": [{"topic": "crypto_prices_chainlink", "type": "*", "filters": "{\"symbol\":\"btc/usd\"}"}]}])
ws("rtds chainlink all", "wss://ws-live-data.polymarket.com", [{"action": "subscribe", "subscriptions": [{"topic": "crypto_prices_chainlink", "type": "*", "filters": ""}]}], n=3)
for u in ("https://api.mexc.com/api/v3/ticker/price?symbol=BTCUSDT", "https://contract.mexc.com/api/v1/contract/index_price/BTC_USDT"): show(u, requests.get(u, headers=O, timeout=20))
