"""Which other short up/down markets exist on Polymarket right now, and how liquid are their books?"""
import json, time, requests
G = "https://gamma-api.polymarket.com"; C = "https://clob.polymarket.com"
now = int(time.time())
def book_depth(tok):
    b = requests.get(f"{C}/book", params={"token_id": tok}, timeout=10).json()
    asks = sorted((float(x["price"]), float(x["size"])) for x in b.get("asks") or [])
    bids = sorted(((float(x["price"]), float(x["size"])) for x in b.get("bids") or []), reverse=True)
    return (asks[0] if asks else None, bids[0] if bids else None, round(sum(p * s for p, s in asks[:5]), 0))
for coin in ("btc", "eth", "sol", "xrp", "doge", "bnb", "hype"):
    for tf, sec in (("5m", 300), ("15m", 900), ("4h", 14400)):
        st = now // sec * sec
        slug = f"{coin}-updown-{tf}-{st}"
        try:
            js = requests.get(f"{G}/markets", params={"slug": slug}, timeout=10).json()
            if not js:
                print(f"{slug:32s} -- none"); continue
            m = js[0]; toks = json.loads(m["clobTokenIds"])
            print(f"{slug:32s} vol24h={m.get('volume24hr')} liq={m.get('liquidity')} fee={m.get('feeSchedule')} up={book_depth(toks[0])} down={book_depth(toks[1])}")
        except Exception as e:
            print(slug, "err", e)
# hourly + stock style events: search active up/down events
try:
    ev = requests.get(f"{G}/events", params={"active": "true", "closed": "false", "limit": 200, "order": "volume24hr", "ascending": "false", "tag_slug": "up-or-down"}, timeout=15).json()
    for e in ev[:60]:
        print("EVENT", e.get("slug"), e.get("volume24hr"))
except Exception as e:
    print("events err", e)
