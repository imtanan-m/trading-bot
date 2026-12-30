"""Which public sources list good memecoin wallets and their holdings? (plain requests, no logins, no bypassing)"""
import requests, json, re
H = {"User-Agent": "Mozilla/5.0 (research; public data)"}
def show(n, u, **k):
    try:
        r = requests.request(k.pop("m", "GET"), u, headers=H, timeout=25, **k); print("##", n, r.status_code, r.headers.get("content-type"), len(r.content), "|", re.sub(r"\s+", " ", r.text[:500])); return r
    except Exception as e: print("##", n, repr(e)[:200])
for n, u in {"kolscan robots": "https://kolscan.io/robots.txt", "fomo robots": "https://fomo.family/robots.txt", "gmgn robots": "https://gmgn.ai/robots.txt", "pump robots": "https://pump.fun/robots.txt"}.items(): show(n, u)
r = show("kolscan leaderboard", "https://kolscan.io/leaderboard")
if r is not None and r.ok:
    t = r.text; i = t.find("wallet_address"); print("embedded", i, t[max(0, i - 300):i + 1500])
show("fomo leaderboard", "https://fomo.family/leaderboard"); show("fomo home", "https://fomo.family/")
show("gmgn rank", "https://gmgn.ai/defi/quotation/v1/rank/sol/walletNew/7d?orderby=winrate_7d&direction=desc&limit=20")
show("pump coins", "https://frontend-api-v3.pump.fun/coins?offset=0&limit=2&sort=market_cap&order=DESC&includeNsfw=false")
show("dexscreener", "https://api.dexscreener.com/latest/dex/tokens/So11111111111111111111111111111111111111112")
W = "CyaE1VxvBrahnPWkqm5VsdCvyS2QmNht2UFrKJHga54o"
for u in ("https://api.mainnet-beta.solana.com", "https://solana-rpc.publicnode.com", "https://solana.drpc.org"):
    show("rpc holdings " + u, u, m="POST", json={"jsonrpc": "2.0", "id": 1, "method": "getTokenAccountsByOwner", "params": [W, {"programId": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"}, {"encoding": "jsonParsed"}]})
    show("rpc sigs " + u, u, m="POST", json={"jsonrpc": "2.0", "id": 1, "method": "getSignaturesForAddress", "params": [W, {"limit": 3}]})
for u in (f"https://swap-api.pump.fun/v1/wallets/{W}/pnl", f"https://profile-api.pump.fun/pnl/{W}", f"https://frontend-api-v3.pump.fun/users/{W}", f"https://frontend-api-v3.pump.fun/balances/{W}?limit=5&offset=0", f"https://api.kolscan.io/v1/leaderboard"): show(u, u)
