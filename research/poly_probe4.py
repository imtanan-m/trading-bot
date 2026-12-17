"""Price-to-beat source for 15m / ETH rounds."""
import json, time, requests
F = "%Y-%m-%dT%H:%M:%SZ"
now = int(time.time())
for coin, sec in (("ETH", 300), ("BTC", 900), ("ETH", 900)):
    st = now // sec * sec - sec  # previous (finished) round
    for variant in ("fiveminute", "fifteenminute", "fifteen", "fifteen_minute", "15m", "quarterhour"):
        try:
            r = requests.get("https://polymarket.com/api/crypto/crypto-price", params={"symbol": coin, "variant": variant,
                "eventStartTime": time.strftime(F, time.gmtime(st)), "endDate": time.strftime(F, time.gmtime(st + sec))}, timeout=10)
            print(coin, sec, variant, r.status_code, r.text[:200])
        except Exception as e:
            print(coin, sec, variant, "err", e)
        time.sleep(1.2)
    m = requests.get("https://gamma-api.polymarket.com/markets", params={"slug": f"{coin.lower()}-updown-{sec//60}m-{st}", "closed": "true"}, timeout=10).json()
    if m:
        m = m[0]
        print("keys", sorted(m.keys()))
        print({k: m.get(k) for k in ("eventStartTime", "endDate", "outcomePrices", "closed", "resolutionSource", "description")})
    e = requests.get("https://gamma-api.polymarket.com/events", params={"slug": f"{coin.lower()}-updown-{sec//60}m-{st}"}, timeout=10).json()
    if e:
        print("event meta", e[0].get("eventMetadata"), [k for k in e[0].keys()][:60])
