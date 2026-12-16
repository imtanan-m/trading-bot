"""Step 0 probe: can this runner read the live BTC 5-minute Up/Down market (Polymarket public API)?"""
import json, time, requests

G = "https://gamma-api.polymarket.com"
C = "https://clob.polymarket.com"


def show(name, fn):
    try:
        out = fn()
        print(f"== {name}: OK")
        print(json.dumps(out, indent=1)[:3000])
    except Exception as e:
        print(f"== {name}: FAIL {type(e).__name__}: {e}")


now = int(time.time())
start = now // 300 * 300
slug = f"btc-updown-5m-{start}"
prev = f"btc-updown-5m-{start - 900}"


def market(s):
    r = requests.get(f"{G}/markets", params={"slug": s}, timeout=15)
    r.raise_for_status()
    return r.json()


def event(s):
    r = requests.get(f"{G}/events", params={"slug": s}, timeout=15)
    r.raise_for_status()
    return r.json()


show("gamma market now " + slug, lambda: market(slug))
show("gamma event now", lambda: event(slug))
show("gamma market 15 min ago " + prev, lambda: market(prev))
try:
    m = market(slug)[0]
    toks = json.loads(m["clobTokenIds"])
    for t in toks:
        show("clob book " + t[:10], lambda t=t: requests.get(f"{C}/book", params={"token_id": t}, timeout=15).json())
except Exception as e:
    print("no tokens", e)
show("binance bookTicker", lambda: requests.get("https://data-api.binance.vision/api/v3/ticker/bookTicker",
                                               params={"symbol": "BTCUSDT"}, timeout=15).json())
show("crypto-price endpoint", lambda: requests.get("https://polymarket.com/api/crypto/crypto-price",
     params={"symbol": "BTC", "eventStartTime": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(start)),
             "variant": "fiveminute", "endDate": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(start + 300))},
     timeout=15).text[:500])
show("predict.fun testnet", lambda: requests.get("https://api-testnet.predict.fun/v1/markets", params={"limit": 3}, timeout=15).text[:800])
# websocket test
try:
    import websocket  # noqa
    print("websocket-client available")
except Exception:
    print("websocket-client missing")
