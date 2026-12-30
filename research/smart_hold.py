"""Reads the Solana chain itself: what every leaderboard wallet holds now, and how the 90%+ wallets really trade."""
import requests, json, time, base64, struct, os, statistics as st
from collections import defaultdict, Counter
RPC = "https://api.mainnet-beta.solana.com"; W = json.load(open("research/smart/wallets.json")); T0 = time.time(); last = [0]
A = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58(b):
    n = int.from_bytes(b, "big"); s = ""
    while n: n, r = divmod(n, 58); s = A[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s
PN = "https://solana-rpc.publicnode.com"; fails = Counter()
def rpc(m, p, gap=.3, url=RPC, tries=5):
    for k in range(tries):
        time.sleep(max(0, last[0] + gap - time.time())); last[0] = time.time()
        try:
            r = requests.post(url, json={"jsonrpc": "2.0", "id": 1, "method": m, "params": p}, timeout=25)
            if r.status_code == 429: fails["429 " + url[8:20]] += 1; time.sleep(min(12, int(r.headers.get("retry-after") or 0) or 2 + 2 * k)); continue
            j = r.json()
            if "result" in j: return j["result"]
            fails[str(j.get("error"))[:80]] += 1; time.sleep(1)
        except Exception as e: fails[type(e).__name__] += 1; time.sleep(1)
    return None
best = {a: max([r["wr"] for r in e["rows"] if r.get("wr") is not None and (r.get("closed") is None or r["closed"] >= 10)] or [-1]) for a, e in W.items()}
order = sorted(W, key=lambda a: -best[a]); H = {}; SOLB = {}
for a in order:
    h = {}
    for prog in ("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"):
        r = rpc("getTokenAccountsByOwner", [a, {"programId": prog}, {"encoding": "base64", "dataSlice": {"offset": 0, "length": 72}}])
        for x in (r or {}).get("value", []):
            d = base64.b64decode(x["account"]["data"][0]); q = struct.unpack("<Q", d[64:72])[0]
            if q: m = b58(d[:32]); h[m] = h.get(m, 0) + q
        if r is None: h["ERR"] = 1
    H[a] = h; b = rpc("getBalance", [a], .1, PN)
    SOLB[a] = (b or {}).get("value", 0) / 1e9
    if len(H) % 40 == 0: print(len(H), round(time.time() - T0), dict(fails), flush=True)
    if time.time() - T0 > 40 * 60: print("holdings time budget"); break
print("holdings read", len(H), "errors", sum("ERR" in h for h in H.values()), "seconds", round(time.time() - T0)); json.dump({"best": best, "H": H, "sol": SOLB, "at": time.time()}, open("research/smart/holdings.json", "w"))
cnt = Counter(m for h in H.values() for m in h if m != "ERR"); hi = {m for a, h in H.items() if best[a] >= 70 for m in h if m != "ERR"}; want = [m for m in cnt if cnt[m] >= 2 or m in hi]; print("distinct tokens", len(cnt), "to price", len(want))
P = {}
for i in range(0, len(want), 30):
    time.sleep(.25)
    try:
        for p in requests.get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(want[i:i + 30]), timeout=30).json():
            m = p["baseToken"]["address"]; l = (p.get("liquidity") or {}).get("usd") or 0
            if m in cnt and p.get("priceUsd") and (m not in P or l > P[m]["liq"]): P[m] = dict(sym=p["baseToken"]["symbol"], name=p["baseToken"]["name"], px=float(p["priceUsd"]), liq=l, mc=p.get("marketCap") or p.get("fdv"), vol=(p.get("volume") or {}).get("h24"), ch=(p.get("priceChange") or {}).get("h24"), tx=(p.get("txns") or {}).get("h24"), born=p.get("pairCreatedAt"), url=p["url"], dex=p["dexId"], soc=len((p.get("info") or {}).get("socials") or []))
    except Exception as e: print("dex", repr(e)[:100])
ms = list(P); D = {}
for i in range(0, len(ms), 100):
    r = rpc("getMultipleAccounts", [ms[i:i + 100], {"encoding": "jsonParsed"}])
    for m, x in zip(ms[i:i + 100], (r or {}).get("value", [])):
        try: f = x["data"]["parsed"]["info"]; D[m] = f["decimals"]; P[m].update(dec=f["decimals"], supply=float(f["supply"]) / 10 ** f["decimals"], mintable=bool(f.get("mintAuthority")), freeze=bool(f.get("freezeAuthority")))
        except Exception: pass
json.dump(P, open("research/smart/prices.json", "w")); print("priced", len(P), "decimals", len(D), "seconds", round(time.time() - T0))
WS = "So11111111111111111111111111111111111111112"
def audit(a, n=60):
    s = rpc("getSignaturesForAddress", [a, {"limit": 1000}], .15, PN) or []; ok = [x for x in s if not x["err"]]; span = (s[0]["blockTime"] - s[-1]["blockTime"]) / 3600 if len(s) > 1 else 0; K = Counter(); size = []; ops = defaultdict(list)
    for x in ok[:n]:
        t = rpc("getTransaction", [x["signature"], {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}], .15, PN, 3)
        if not t: K["missing"] += 1; continue
        M = t["meta"]; ks = [k["pubkey"] for k in t["transaction"]["message"]["accountKeys"]]; d = defaultdict(float)
        for z, sg in ((M.get("preTokenBalances") or [], -1), (M.get("postTokenBalances") or [], 1)):
            for q in z:
                if q.get("owner") == a: d[q["mint"]] += sg * float(q["uiTokenAmount"]["uiAmount"] or 0)
        i = ks.index(a) if a in ks else None; sol = (M["postBalances"][i] - M["preBalances"][i]) / 1e9 + (M["fee"] / 1e9 if i == 0 else 0) if i is not None else 0; sol += d.pop(WS, 0); usd = sum(d.pop(u, 0) for u in ("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB", "CASHx9KJUStyftLFWGvEVf59SGeG9sh5FfcnZMVPCASH")); val = sol + usd / 59; tk = {m: q for m, q in d.items() if abs(q) > 1e-9}
        if not tk: K["no token"] += 1; continue
        for m, q in tk.items():
            c = "buy" if q > 0 and val < -.005 else "received" if q > 0 else "sell" if val > .003 else "sent/burn"; K[c] += 1; ops[m].append((x["blockTime"], c, val)); 
            if c == "buy": size.append(-val)
    hold = [min(t for t, c, _ in o if c == "sell") - min(t for t, c, _ in o if c == "buy") for o in ops.values() if any(c == "buy" for _, c, _ in o) and any(c == "sell" for _, c, _ in o)]; hold = [h for h in hold if h >= 0]; free = sum(1 for o in ops.values() if any(c == "sell" for _, c, _ in o) and any(c == "received" for _, c, _ in o) and not any(c == "buy" for _, c, _ in o))
    return dict(tx_per_hour=round(len(s) / span, 1) if span else None, last_tx_h=round((time.time() - s[0]["blockTime"]) / 3600, 1) if s else None, failed=round(1 - len(ok) / max(1, len(s)), 2), kinds=dict(K), tokens=len(ops), median_buy_sol=round(st.median(size), 3) if size else None, median_hold_s=round(st.median(hold)) if hold else None, n_hold=len(hold), sold_without_buying=free)
AU = {}
for a in [a for a in order if best[a] >= 80]: 
    if time.time() - T0 > 75 * 60: print('time budget reached'); break
    AU[a] = audit(a); r = max(W[a]["rows"], key=lambda r: r.get("wr") or 0); print(a, r.get("name"), round(best[a], 1), "closed", r.get("closed"), "SOL", round(SOLB.get(a, 0), 2), "holds", len(H.get(a, {})), AU[a], flush=True)
json.dump(AU, open("research/smart/audit.json", "w")); print("done", round(time.time() - T0))
