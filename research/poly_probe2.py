"""Step 0 probe 2: resolution of a finished round, batch books, live websockets."""
import json, time, threading, requests, websocket

G = "https://gamma-api.polymarket.com"
now = int(time.time()); start = now // 300 * 300
for back in (600, 1800, 3600):
    s = f"btc-updown-5m-{start - back}"
    for params in ({"slug": s}, {"slug": s, "closed": "true"}):
        try:
            r = requests.get(f"{G}/markets", params=params, timeout=15).json()
            print("==", params, "n=", len(r))
            if r:
                m = r[0]
                print({k: m.get(k) for k in ("closed", "active", "outcomePrices", "umaResolutionStatus", "acceptingOrders",
                                             "endDate", "closedTime", "automaticallyResolved", "eventStartTime")})
        except Exception as e:
            print("fail", params, e)
    try:
        t0 = time.gmtime(start - back); t1 = time.gmtime(start - back + 300)
        f = "%Y-%m-%dT%H:%M:%SZ"
        print("crypto-price", requests.get("https://polymarket.com/api/crypto/crypto-price", params={
            "symbol": "BTC", "eventStartTime": time.strftime(f, t0), "variant": "fiveminute",
            "endDate": time.strftime(f, t1)}, timeout=15).text[:300])
    except Exception as e:
        print("cp fail", e)
m = requests.get(f"{G}/markets", params={"slug": f"btc-updown-5m-{start}"}, timeout=15).json()[0]
toks = json.loads(m["clobTokenIds"])
t = time.time()
r = requests.post("https://clob.polymarket.com/books", json=[{"token_id": x} for x in toks], timeout=15)
print("== POST /books", r.status_code, round(time.time() - t, 3), "s", r.text[:300])
t = time.time()
for i in range(5):
    requests.post("https://clob.polymarket.com/books", json=[{"token_id": x} for x in toks], timeout=15)
print("5 calls", round(time.time() - t, 3))
print("market keys", sorted(m.keys()))
print({k: m.get(k) for k in ("eventStartTime", "startDate", "endDate", "feeSchedule", "fee", "makerBaseFee", "takerBaseFee", "feesEnabled")})

msgs = {"rtds": [], "bin": []}
def run(name, url, sub):
    def on_open(ws):
        if sub: ws.send(json.dumps(sub))
    def on_msg(ws, m):
        msgs[name].append(m)
    ws = websocket.WebSocketApp(url, on_open=on_open, on_message=on_msg,
                                on_error=lambda w, e: print(name, "err", e))
    threading.Thread(target=ws.run_forever, kwargs={"ping_interval": 5}, daemon=True).start()
run("rtds", "wss://ws-live-data.polymarket.com", {"action": "subscribe", "subscriptions": [
    {"topic": "crypto_prices_chainlink", "type": "*", "filters": json.dumps({"symbol": "btc/usd"})}]})
run("bin", "wss://data-stream.binance.vision/ws/btcusdt@bookTicker", None)
time.sleep(15)
for k, v in msgs.items():
    print("==", k, len(v), "msgs")
    for x in v[:4]: print(x[:400])
