"""Smart wallets: low-cap coins that several known traders BOUGHT THEMSELVES. PAPER ONLY (public chain data, no wallet, no order code).

Every ~3 min the new transactions of the wallets in wallets.json are read. A buy counts only when the wallet paid $100+; coins that were sent to it are ignored.
Main book: 3+ separate groups of traders bought in the last 48 h and still hold, plus the safety checks. Control book: same checks, exactly ONE group. The control shows whether "together" adds anything.
Both: $10 on paper 60 s later, half sold at 2x, rest with a trailing stop (50% below the top), stop -50%, out when half the traders have left, 7 days at most.
State: branch smart-live -> smart.json (docs/smart.html)"""
import json, os, statistics, sys, time
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pump import bot as B  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__)); WALLETS = json.load(open(os.path.join(HERE, "wallets.json"))); NAME = {w["a"]: w["n"] for w in WALLETS}; GROUP = {w["a"]: w["g"] for w in WALLETS}
RPCS = ("https://solana-rpc.publicnode.com", "https://api.mainnet-beta.solana.com")
MIN_USD, WINDOW, NEED, HOLD, CONTROL_DAY = 100, 48 * 3600, 3, 7 * 86400, 12
CHECKS = ["3+ alag traders ne khud khareeda", "Zyada tar abhi hold kar rahe hain", "Price un ki entry ke qareeb", "Market cap $30k se $3M", "Liquidity $15k+", "Pool banane wale ka nahi", "1 ghante se purana", "Asli volume", "Mint/freeze band"]
WSOL = "So11111111111111111111111111111111111111112"; STABLE = {"EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB", "CASHx9KJUStyftLFWGvEVf59SGeG9sh5FfcnZMVPCASH"}
PAGE = B.PAGE.replace("pump.html", "smart.html"); T = [0.] * len(RPCS)


def rpc(method, params, order=(0, 1)):
    for u in order:
        for k in range(2):
            time.sleep(max(0, T[u] + (.13, .6)[u] - time.time())); T[u] = time.time()
            try:
                r = requests.post(RPCS[u], json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, timeout=20)
                if r.status_code == 429: time.sleep(3); continue
                j = r.json()
                if j.get("result") is not None: return j["result"]
                break
            except (requests.RequestException, ValueError): time.sleep(1)
    return None


def moves(tx, a, sol):
    """One transaction seen from wallet a -> [(mint, coins, usd paid(+) or got(-))]. Coins that merely arrive have usd 0."""
    M = tx["meta"]
    if M.get("err"): return []
    d = {}
    for z, s in ((M.get("preTokenBalances") or [], -1), (M.get("postTokenBalances") or [], 1)):
        for q in z:
            if q.get("owner") == a: d[q["mint"]] = d.get(q["mint"], 0) + s * float(q["uiTokenAmount"]["uiAmount"] or 0)
    ks = [k["pubkey"] if isinstance(k, dict) else k for k in tx["transaction"]["message"]["accountKeys"]]; i = ks.index(a) if a in ks else None
    n = (M["postBalances"][i] - M["preBalances"][i]) / 1e9 if i is not None else 0
    usd = (n + d.pop(WSOL, 0)) * sol + sum(d.pop(u, 0) for u in STABLE); tk = [(m, q) for m, q in d.items() if abs(q) > 1e-9]
    if len(tk) != 1: return [(m, q, 0.) for m, q in tk]                        # coin-for-coin swaps: no clear dollar price
    m, q = tk[0]; return [(m, q, -usd if q * usd < 0 and abs(usd) >= 1 else 0.)]


def book(S, a, m, q, usd, t):
    """Keep each trader's own position (only what was seen since the bot started)."""
    c = S["coins"].setdefault(m, {"w": {}}); p = c["w"].get(a)
    if q > 0:
        if usd <= 0: return False
        p = c["w"].setdefault(a, dict(q=0., usd=0., left=0., t=int(t))); p["q"] += q; p["usd"] += usd; p["left"] += q; p["t"] = int(t); return usd >= MIN_USD
    if p: p["left"] = max(0., p["left"] + q); p["out"] = int(t)
    return False


def crowd(c, now):
    """-> (groups that bought $100+ in the window, groups that still hold at least half, their median entry price)"""
    b, h, e = set(), set(), {}
    for a, p in c["w"].items():
        if p["usd"] < MIN_USD or now - p["t"] > WINDOW or a not in GROUP: continue
        g = GROUP[a]; b.add(g)
        if p["left"] >= .5 * p["q"]: h.add(g); e.setdefault(g, []).append(p["usd"] / p["q"])
    return b, h, statistics.median([statistics.mean(v) for v in e.values()]) if e else None


def checks(c, now, need=NEED):
    b, h, e = crowd(c, now); m = c.get("m") or {}; px, liq, mc = m.get("px"), m.get("liq") or 0, m.get("mc") or 0
    return [len(h) >= need, len(h) >= .66 * max(1, len(b)), bool(px and e and px <= 1.3 * e), 3e4 <= mc <= 3e6, liq >= 15000, 1.2 * liq <= mc <= 40 * liq, bool(m.get("born")) and now - m["born"] >= 3600, (m.get("vol") or 0) >= 10000 and (m.get("tx") or 0) >= 100, None if c.get("safe") is None else c["safe"]]


def market(mints):
    out = {}
    for i in range(0, len(mints), 30):
        r = requests.get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(mints[i:i + 30]), timeout=25); r.raise_for_status()
        for p in r.json():
            m = p["baseToken"]["address"]; liq = (p.get("liquidity") or {}).get("usd") or 0
            if not p.get("priceUsd") or (m in out and out[m]["liq"] >= liq): continue
            x = (p.get("txns") or {}).get("h24") or {}
            out[m] = dict(px=float(p["priceUsd"]), liq=liq, mc=p.get("marketCap") or p.get("fdv") or 0, vol=(p.get("volume") or {}).get("h24") or 0, tx=(x.get("buys") or 0) + (x.get("sells") or 0), born=(p.get("pairCreatedAt") or 0) // 1000, sym=B.clean(p["baseToken"].get("symbol") or "?"), pair=p["pairAddress"], ch=(p.get("priceChange") or {}).get("h24"))
        time.sleep(.3)
    return out


def safe(mint):
    r = rpc("getAccountInfo", [mint, {"encoding": "jsonParsed"}], (1, 0))
    try: i = r["value"]["data"]["parsed"]["info"]; return not i.get("mintAuthority") and not i.get("freezeAuthority")
    except (TypeError, KeyError): return None


def step(g, px, liq, left, now):
    """One new price for a paper trade. left = share of the original traders still holding. -> True when finished"""
    if not px:
        if now - g.get("ok", g["t"]) < 3 * 3600: return False
        px, liq = g.get("last") or 0, 0
    else: g["ok"] = int(now)
    if g["entry"] is None:
        if now < g["t"] + B.WAIT: return False
        if liq < .5 * g["res0"]: g["status"] = "skipped"; return False
        g.update(entry=px, entry_t=int(now), last=px, peak=1.); return False
    x = px / g["entry"]; ok = B.real_gain(x, liq, g["res0"]); g["last"] = px; val = B.proceeds(x if ok or x <= 1 else 1., liq)
    if ok: g["peak"] = max(g["peak"], x)
    rug = liq < .25 * g["res0"] or x <= .1
    if g["half"] is None and x >= 2 and ok and not rug: g["half"] = B.net(B.proceeds(2., liq), g["res0"])
    why = "RUG" if rug else "stop" if x <= (.5 if g["half"] is None else .5 * g["peak"]) else "traders nikal gaye" if left < .5 else "7 din" if now - g["entry_t"] > HOLD else None
    if not why: return False
    e = B.net(val, g["res0"]); g.update(status="closed", closed=int(now), why=why, ret=e if g["half"] is None else .5 * g["half"] + .5 * e); return True


def proven(st):
    """Phone alerts only when 50+ finished coins are clearly profitable (95%) AND better than the one-trader control."""
    a, c = st["main"], st["control"]
    if a["n"] < 50 or c["n"] < 30: return False
    m = a["sum"] / a["n"]; return m - 1.96 * (max(a["sq"] / a["n"] - m * m, 0) / a["n"]) ** .5 > 0 and m > c["sum"] / c["n"]


def fresh(): z = lambda: dict(n=0, w=0, sum=0., sq=0.); return dict(start=int(time.time()), seen={}, coins={}, picks=[], feed=[], stats=dict(main=z(), control=z()), scanned=0, sol=0.)


def load():
    if not B.git("ls-remote", "origin", "refs/heads/smart-live"): return fresh()
    B.git("fetch", "-q", "--depth", "1", "origin", "smart-live"); return json.loads(B.git("show", "FETCH_HEAD:smart.json"))


def save(S):
    b = B.git("hash-object", "-w", "--stdin", inp=json.dumps(S, separators=(",", ":"))); t = B.git("mktree", inp=f"100644 blob {b}\tsmart.json\n")
    B.git("push", "-q", "-f", "origin", f"{B.git('commit-tree', t, '-m', 'smart')}:refs/heads/smart-live")


def note(S, n, m, buy, usd, t):
    """Feed line; the pieces of one order (same trader, coin and side within 10 minutes) become one line."""
    f = next((x for x in S["feed"][:30] if x["n"] == n and x["m"] == m and x["buy"] == buy and abs(t - x["t"]) < 600), None)
    if f: f["usd"] = round(f["usd"] + usd); f["t"] = max(t, f["t"])
    else: S["feed"].insert(0, dict(t=t, n=n, m=m, buy=buy, usd=round(usd)))


def scan(S, a):
    """New transactions of one wallet -> how many could not be read."""
    last = S["seen"].get(a); q = {"limit": 1000}
    if last: q["until"] = last
    r = rpc("getSignaturesForAddress", [a, q])
    if r is None: S["bad"] = S.get("bad", 0) + 1; return
    if r or last is None: S["seen"][a] = r[0]["signature"] if r else ""         # "" = visited, no transactions yet
    if last is None: return                                                       # first visit: start from now, no look back
    r = [x for x in r if not x.get("err")]; S["full"][a] = max(0, len(r) - 250)  # more than one visit can hold: the newest 250 are read
    for x in reversed(r[:250]):
        g = x["signature"]
        if g not in S["tx"]: S["tx"][g] = rpc("getTransaction", [g, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 1}]); S["read"][0] += 1
        t = S["tx"][g]
        if not t: S["read"][1] += 1; continue
        for m, n, usd in moves(t, a, S["sol"]):
            big = book(S, a, m, n, usd, t.get("blockTime") or time.time())
            if big or (n < 0 and usd < -MIN_USD and a in S["coins"].get(m, {"w": {}})["w"]): note(S, NAME[a], m, n > 0, abs(usd), int(t.get("blockTime") or time.time()))


def pick(S, m, kind, now):
    c = S["coins"][m]; k = c["m"]; b, h, e = crowd(c, now); ws = [a for a, p in c["w"].items() if a in GROUP and GROUP[a] in h and p["usd"] >= MIN_USD]
    g = dict(kind=kind, m=m, name=k["sym"], pair=k["pair"], t=int(now), res0=k["liq"], mc=k["mc"], price0=k["px"], near=round(k["px"] / e, 2), who=[NAME[a] for a in ws][:8], wa=ws, groups=len(h), entry=None, half=None, status="open"); g["notified"] = False
    if kind == "main" and proven(S["stats"]):
        g["notified"] = bool(B.push(f"👥 {len(h)} traders ne khareeda: {g['name']}", f"Market cap ${k['mc']/1000:.0f}k, liquidity ${k['liq']/1000:.0f}k\nTraders: {', '.join(g['who'][:5])}\nToken: {m}\nSIRF PAPER TEST, guarantee nahi.", f"https://dexscreener.com/solana/{k['pair']}", 4))
    S["picks"].append(g); B.log("PICK", kind, g["name"], g["groups"], g["who"])


def left(S, g):
    w = S["coins"].get(g["m"], {}).get("w", {}); h = [a for a in g["wa"] if a in w and w[a]["left"] >= .5 * w[a]["q"]]; return len({GROUP.get(a) for a in h}) / max(1, len({GROUP.get(a) for a in g["wa"]}))


def main():
    end = time.time() + float(os.environ.get("RUN_MINUTES", "330")) * 60; S = load(); err = 0
    while time.time() < end:
        t0 = time.time(); S["read"] = [0, 0]; S["full"] = {}; S["bad"] = 0; S["tx"] = {}
        try:
            S["sol"] = float(requests.get("https://data-api.binance.vision/api/v3/ticker/price?symbol=SOLUSDT", timeout=15).json()["price"])
            for w in WALLETS: scan(S, w["a"])
            S.pop("tx")
            now = time.time(); op = {g["m"] for g in S["picks"] if g["status"] == "open"}
            for m in list(S["coins"]):
                w = S["coins"][m]["w"]
                if m not in op and (not w or max(max(p["t"], p.get("out", 0)) for p in w.values()) < now - WINDOW): del S["coins"][m]
            live = [m for m, c in S["coins"].items() if m in op or any(p["usd"] >= MIN_USD for p in c["w"].values())]; mk = market(live); now = time.time(); had = {(g["m"], g["kind"]) for g in S["picks"]}
            for m in live:
                c = S["coins"][m]; c["m"] = mk.get(m) or c.get("m")
                if not c["m"]: continue
                b, h, _ = crowd(c, now); c["n"] = [len(b), len(h)]
                for kind, need in (("main", NEED), ("control", 1)):
                    if (m, kind) in had or m not in mk or (kind == "control" and (len(b) != 1 or sum(g["kind"] == "control" and g["t"] > now - 86400 for g in S["picks"]) >= CONTROL_DAY)): continue
                    k = checks(c, now, need)
                    if all(k[:8]) and k[8] is None: c["safe"] = safe(m); k = checks(c, now, need)
                    if all(v is True for v in k): pick(S, m, kind, now); had.add((m, kind))
                c["ok"] = checks(c, now)
            for g in S["picks"]:
                if g["status"] != "open": continue
                v = mk.get(g["m"]) or {}
                if step(g, v.get("px"), v.get("liq") or 0, left(S, g), now):
                    s = S["stats"][g["kind"]]; s["n"] += 1; s["w"] += g["ret"] > 0; s["sum"] += g["ret"]; s["sq"] += g["ret"] ** 2
                    if g["notified"]: B.push(f"{'✅' if g['ret'] > 0 else '❌'} {g['name']} khatam ({g['ret']*100:+.0f}%)", f"Paper $10: {'+' if g['ret'] > 0 else '-'}${abs(10*g['ret']):.2f} ({g['why']})", PAGE, 3)
            sy = {m: (c.get("m") or {}).get("sym") for m, c in S["coins"].items()}
            for x in S["feed"]: x["s"] = x.get("s") or sy.get(x["m"])
            S["feed"] = sorted(S["feed"], key=lambda x: -x["t"])[:60]; done = [g for g in S["picks"] if g["status"] == "closed"][-300:]; S["picks"] = done + [g for g in S["picks"] if g["status"] == "open"]
            S["scanned"] += 1; S["proven"] = proven(S["stats"]); S["updated"] = int(time.time()); S["wallets"] = len(WALLETS); S["groups"] = len(set(GROUP.values())); S["cycle"] = round(time.time() - t0); save(S); err = 0
            B.log("cycle", S["cycle"], "s | tx", S["read"], "bad wallets", S["bad"], "overfull", {NAME[a]: v for a, v in S["full"].items() if v}, "| coins", len(S["coins"]), "live", len(live), "picks", len(S["picks"]))
        except Exception as e:  # noqa: BLE001
            err += 1; B.log("error", repr(e)[:250]); time.sleep(min(120, 15 * err))
        time.sleep(max(3, 120 - (time.time() - t0)))
    S.pop("tx", None); save(S)


if __name__ == "__main__": main()
