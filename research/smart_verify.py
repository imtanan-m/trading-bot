"""Did the wallets BUY these coins (when, at what price) or were they sent? Plus safety of each coin and how the 90% wallets trade."""
import requests, json, time, statistics as st
from collections import defaultdict, Counter
RPC = "https://api.mainnet-beta.solana.com"; X = json.load(open("research/smart/holdings.json")); P = json.load(open("research/smart/prices.json")); W = json.load(open("research/smart/wallets.json")); last = [0]; T0 = time.time(); F = Counter()
def rpc(m, p, gap=.6):
    for k in range(8):
        time.sleep(max(0, last[0] + gap - time.time())); last[0] = time.time()
        try:
            r = requests.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": m, "params": p}, timeout=30)
            if r.status_code == 429: F["429"] += 1; time.sleep(int(r.headers.get("retry-after") or 0) or 5); continue
            j = r.json()
            if "result" in j: return j["result"]
            F[str(j["error"])[:60]] += 1; return None
        except Exception as e: F[type(e).__name__] += 1; time.sleep(2)
WS = "So11111111111111111111111111111111111111112"; US = ("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB", "CASHx9KJUStyftLFWGvEVf59SGeG9sh5FfcnZMVPCASH")
def delta(sig, a):
    t = rpc("getTransaction", [sig, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}])
    if not t: return None
    M = t["meta"]; ks = [k["pubkey"] for k in t["transaction"]["message"]["accountKeys"]]; d = defaultdict(float)
    for z, s in ((M.get("preTokenBalances") or [], -1), (M.get("postTokenBalances") or [], 1)):
        for q in z:
            if q.get("owner") == a: d[q["mint"]] += s * float(q["uiTokenAmount"]["uiAmount"] or 0)
    i = ks.index(a) if a in ks else None; sol = (M["postBalances"][i] - M["preBalances"][i]) / 1e9 if i is not None else 0
    return t["blockTime"], sol + d.pop(WS, 0) + sum(d.pop(u, 0) for u in US) / 59, dict(d), ks[0] == a, len({q.get("owner") for q in (M.get("postTokenBalances") or [])})
nm = lambda a: next((r["name"] for r in W[a]["rows"] if r.get("name")), None) or a[:6]
print("== 90% wallets")
for a in ("9s4ji7MRh6xx9PVx7D4by8YjpHMfPVtHfYuMUy8VaTTp", "862TYSvRYoiHAK3F3WwTRYAfuGiQaGdxedN9AGvRGWo2", "2F6p8TXy3DXDx8zygmMJXXvpCJVBPznq9jaqbNVQpT18", "Fvg7nexyiy9PtXrEfdrfHX55gzUxnXZC8UbhgtT9sB6e", "7ncGa8Y9pBeMzCcMSPdw7KGVTnSb3SCmngArpuPkuf6M", "25Fd3sGNqgwJ1uAmhvS64bKnxHdjRGkiQK877cARnjpn", "FcSCwPNo9jEi6T2hpJyS6Qyf7gnbCQBMRp9j4EQq4G58", "2MpbvBtL8duQcuK653pq1piUj2KEoTzokpYdpDE7Fuzv", "GeUnv1jmtviRbR7Gu1JnXSGkUMUgFVBHuEVQVpTaUX1W", "CekgnQ8uXndjwpM2RpSitgr46USTieTNJ3Zs6VkEm3qN"):
    s = [x for x in rpc("getSignaturesForAddress", [a, {"limit": 1000}]) or []]; ok = [x["signature"] for x in s if not x["err"]]; K = Counter(); ops = defaultdict(list); step = 1
    for sg in ok[:45]:
        d = delta(sg, a)
        if not d: K["missing"] += 1; continue
        if not any(abs(q) > 1e-9 for q in d[2].values()): K["none"] += 1; continue
        for m, q in d[2].items():
            c = "buy" if q > 0 and d[1] < -.002 else "received" if q > 0 else "sell" if d[1] > .002 else "sent"; K[c] += 1; ops[m].append((d[0], c, round(d[1], 3)))
    h = [min(t for t, c, _ in o if c == "sell") - min(t for t, c, _ in o if c == "buy") for o in ops.values() if {"buy", "sell"} <= {c for _, c, _ in o}]
    print(a[:6], nm(a), "sigs", len(s), "span_h", round((s[0]["blockTime"] - s[-1]["blockTime"]) / 3600, 1) if s else None, "last", round((time.time() - s[0]["blockTime"]) / 3600, 1) if s else None, dict(K), "tokens", len(ops), "hold_s", sorted(h), "sold only", sum({c for _, c, _ in o} == {"sell"} for o in ops.values()), "got+sold", sum("received" in {c for _, c, _ in o} and "sell" in {c for _, c, _ in o} for o in ops.values()), flush=True)
C = ["EpFTb2XcGiMyGLykZ9VYmyPWz2AHEwAggqSbwJpypump", "6d9fD5SxvN4DAG4SHQD8pebm8TM6XeSbYezPDjdapump", "5b5prUum7FHfEhbsAkv2Y5SLxNu8xsg9p6PNhJ2kpump", "5kMez1eEsZ8FVTaukwrn2vyuGLEXGBCpfK5SRkqPpump", "B2HU7PEkoKmhkMhfZa5tFN3YJdwLeLq6Fg85saoo111", "BEQpYhrErmd7DkJ6mpQM3bqiqFk6bAinVDQvwZqVYBqR", "8CkvUyhuGPnJj8pdMMhDEc7UkEbajSjLUTytvWMhpump", "7yV9JzdVQoE5NA6A9fpU82kHoZhYJ5YV7ejuND6Kpump", "MsGDybWRSNdNXkdDZhEksgzugT5CbVWUG2wkhwgpump", "DYxYsFH17cSfyNyxmQjo8hgZiLrYmrkeEzC1mX6Mpump", "D2EHj2NzKguGZFt8MKqoct46WQtFiM2gb68RbfamZHtH", "FBSJiVPQp6wL2cbninrT9R7MGAHb6gbQnBRfaZwrgge4", "Go57tMWSc8Qaw1T3WCJQnF8B89HSNAuca74ygiTcA2Zf"]
out = {}
for m in C:
    p = P[m]; dx = requests.get("https://api.dexscreener.com/tokens/v1/solana/" + m, timeout=20).json(); q = max(dx, key=lambda z: (z.get("liquidity") or {}).get("usd") or 0); L = rpc("getTokenLargestAccounts", [m]) or {"value": []}; top = [float(x["uiAmount"] or 0) / p["supply"] * 100 for x in L["value"]]
    try: rc = requests.get(f"https://api.rugcheck.xyz/v1/tokens/{m}/report/summary", timeout=25).json(); rk = (rc.get("score_normalised"), [(x["name"], x.get("level")) for x in rc.get("risks") or []], rc.get("lpLockedPct"))
    except Exception as e: rk = repr(e)[:80]
    print("\n##", p["sym"], m, "mc", q.get("marketCap"), "liq", (q.get("liquidity") or {}).get("usd"), "vol24", (q.get("volume") or {}).get("h24"), "chg", q.get("priceChange"), "txns", (q.get("txns") or {}).get("h24"), "pools", len(dx), "top accounts %", [round(x, 1) for x in top[:8]], "sum10", round(sum(top[:10]), 1), "RUG", rk, flush=True); px = float(q["priceUsd"]); rows = []
    hs = sorted([(h[m] / 10 ** p["dec"] * px, a) for a, h in X["H"].items() if h.get(m)], reverse=True); hs = [z for z in hs if z[0] >= 90][:8]
    for v, a in hs:
        ac = rpc("getTokenAccountsByOwner", [a, {"mint": m}, {"encoding": "jsonParsed"}]) or {"value": []}
        if not ac["value"]: print("   ", nm(a), "NO LONGER HOLDS"); rows.append((a, None)); continue
        z = max(ac["value"], key=lambda t: float(t["account"]["data"]["parsed"]["info"]["tokenAmount"]["uiAmount"] or 0)); bal = float(z["account"]["data"]["parsed"]["info"]["tokenAmount"]["uiAmount"] or 0); sg = [x for x in rpc("getSignaturesForAddress", [z["pubkey"], {"limit": 1000}]) or [] if not x["err"]]; bq = bs = sq = ss = gq = 0; miss = 0
        for x in (sg[-8:] + sg[:6] if len(sg) > 14 else sg):
            d = delta(x["signature"], a)
            if not d: miss += 1; continue
            t = d[2].get(m, 0)
            if t > 0 and d[1] < -.002: bq += t; bs -= d[1]
            elif t > 0: gq += t
            elif t < 0 and d[1] > .002: sq -= t; ss += d[1]
        avg = bs * 59 / bq if bq else None; r = dict(name=nm(a), wr=round(X["best"][a]), usd=round(bal * px), txs=len(sg), first_days=round((time.time() - sg[-1]["blockTime"]) / 86400, 1) if sg else None, last_days=round((time.time() - sg[0]["blockTime"]) / 86400, 2) if sg else None, bought_usd=round(bs * 59), sold_usd=round(ss * 59), entry_vs_now=round(px / avg, 2) if avg else None, received_pct=round(100 * gq / max(1e-9, gq + bq)), miss=miss); rows.append((a, r)); print("   ", r, flush=True)
    out[m] = dict(sym=p["sym"], mc=q.get("marketCap"), liq=(q.get("liquidity") or {}).get("usd"), rows=rows)
json.dump(out, open("research/smart/verify.json", "w")); print("done", round(time.time() - T0), dict(F))
