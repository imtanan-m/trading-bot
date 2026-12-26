"""Trend coins. ALERTS + PAPER ONLY (public data, no wallet, no order code).

Themes = calendar events (New Year, Chinese New Year) + what is trending on X now (trends24.in, once an hour).
Every new or searched Solana coin whose name fits a theme goes on the watch list and is checked against ten conditions.
All ten pass -> phone alert and two paper trades of $10, bought 60 s later:
  A sell everything at 2x      B sell half at 2x, let the rest run with a trailing stop 50% below the top (up to 7 days)
State: branch trend-live -> trend.json (docs/trend.html)"""
import calendar, html, json, os, re, subprocess, sys, time, urllib.parse

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pump import bot as B  # noqa: E402

EVENTS = [("New Year 2027", r"2027|newyear|happyny|fireworks|^nye", "2027-01-05"), ("Chinese New Year (Goat/Sheep)", r"sheep|goat|lunarnew|yearofthe", "2027-02-20")]
SEARCH = [("New Year 2027", "2027"), ("New Year 2027", "new year"), ("Chinese New Year (Goat/Sheep)", "sheep"), ("Chinese New Year (Goat/Sheep)", "goat"), ("Chinese New Year (Goat/Sheep)", "lunar new year")]
MAX_AGE, HOLD_A, HOLD_B, PER_DAY, GAP = 14 * 86400, 24 * 3600, 7 * 86400, 6, 1200
CHECKS = ["30 min se purana", "Liquidity $20k+", "Pool banane wale ka nahi", "Asli volume", "50+ alag khareedar", "Bechne wale bhi hain", "200+ holders", "Top 10 ke paas 40% se kam", "Mint/freeze band", "Naam mein sab se bara"]
PAGE = B.PAGE.replace("pump.html", "trend.html")
f = lambda x: None if x in (None, "") else float(x)
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())


def ts(s):
    try: return calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ"))
    except (TypeError, ValueError): return 0


def x_trends():
    """Latin-letter trends, worldwide and US. Empty list when the page can't be read."""
    out = []
    for u in ("https://trends24.in/", "https://trends24.in/united-states/"):
        try: t = requests.get(u, timeout=20, headers={"User-Agent": "Mozilla/5.0 (trend reader, hourly)"}); t = t.text if t.ok else ""
        except requests.RequestException: t = ""
        n = 0
        for m in re.finditer(r'class="?trend-link"?[^>]*>([^<]+)<', t):
            w = html.unescape(m[1]).strip(); k = norm(w)
            if len(k) >= 4 and re.search("[a-z]", k) and len(k) >= .8 * len(re.sub(r"[\W_]", "", w)) and k not in {norm(o) for o in out}: out.append(w[:40])
            n += 1
            if n >= 150: break
    return out


def theme(name, trends, today):
    k = norm(name)
    for t, rx, until in EVENTS:
        if today <= until and re.search(rx, k): return t
    for t in trends:
        q = norm(t)
        if k == q or (len(q) >= 6 and q in k): return "X: " + t
    return None


def view(d, now):
    a = d["attributes"]; tx = (a.get("transactions") or {}).get("h1") or {}; v = a.get("volume_usd") or {}
    return dict(id=d["id"], address=a["address"], name=(a.get("name") or "?").split(" / ")[0][:40], created=ts(a.get("pool_created_at")), price=f(a.get("base_token_price_usd")), res=f(a.get("reserve_in_usd")) or 0, mc=f(a.get("fdv_usd")) or 0,
                v1=f(v.get("h1")) or 0, v24=f(v.get("h24")) or 0, buys=tx.get("buys") or 0, sells=tx.get("sells") or 0, buyers=tx.get("buyers") or 0, chg=f((a.get("price_change_percentage") or {}).get("h24")), seen=int(now))


def frozen(c):
    """Busy trading but the price stands still for 20+ minutes: one operator buying from himself (wash trading)."""
    h = c.get("hist") or []
    return len(h) >= 4 and h[-1][0] - h[0][0] >= 1200 and max(x[1] for x in h) < 1.03 * min(x[1] for x in h)


def remember(c, now):
    h = [x for x in c.get("hist") or [] if x[0] > now - 2700]
    if c["price"] and (not h or now - h[-1][0] >= 240): h.append([int(now), c["price"]])
    c["hist"] = h


def checks(c, peers, now):
    """Ten yes/no answers; None = not looked up yet."""
    i = c.get("info"); h = (i or {}).get("holders") or {}; n = f(h.get("count")); t10 = f((h.get("distribution_percentage") or {}).get("top_10"))
    lead = all(c["res"] >= p["res"] for p in peers if p["id"] != c["id"] and norm(p["name"]) == norm(c["name"]))
    return [now - c["created"] >= 1800, c["res"] >= 20000, max(20000, c["res"]) <= c["mc"] <= 40 * c["res"], c["v1"] >= 10000 and not frozen(c), c["buyers"] >= 50, c["sells"] >= max(10, .25 * c["buys"]),
            None if i is None else (n or 0) >= 200, None if i is None else t10 is not None and t10 <= 40, None if i is None else not B.danger(i) and i.get("mint_authority") == "no", lead]


def step(g, price, res, now):
    """Both paper books on one new price. -> list of events"""
    ev = []
    if not price:
        if now - g.get("ok", g["t"]) < 3 * 3600: return ev
        price, res = g.get("last") or 0, 0
    else: g["ok"] = int(now)
    if g["entry"] is None:
        if now < g["t"] + B.WAIT: return ev
        if res is not None and res < .5 * g["res0"]: g["status"] = "skipped"; return ev
        g.update(entry=price, entry_t=int(now), last=price, peak=1.); return ev
    r = g["res0"] if res is None else res; x = price / g["entry"]; ok = B.real_gain(x, r, g["res0"]); g["last"], g["res"] = price, r; now_v = B.proceeds(x if ok or x <= 1 else 1., r)
    if ok: g["peak"] = max(g["peak"], x)
    rug = r < .25 * g["res0"] or x <= .1; held = now - g["entry_t"]
    if g["a"] is None and (rug or x <= .5 or (x >= 2 and ok) or held > HOLD_A): g["a"] = B.net(B.proceeds(min(x, 2.) if ok else min(x, 1.), r), g["res0"]); g["a_why"] = "RUG" if rug else "2x" if x >= 2 and ok else "stop" if x <= .5 else "24 ghante"; ev.append("a")
    if g["b"] is None:
        if g["half"] is None and x >= 2 and ok and not rug: g["half"] = B.net(B.proceeds(2., r), g["res0"])
        out = rug or (x <= .5 if g["half"] is None else x <= .5 * g["peak"]) or held > HOLD_B
        if out: e = B.net(now_v, g["res0"]); g["b"] = e if g["half"] is None else .5 * g["half"] + .5 * e; g["b_why"] = "RUG" if rug else "stop" if held <= HOLD_B else "7 din"; ev.append("b")
    if g["a"] is not None and g["b"] is not None: g.update(status="closed", closed=int(now))
    return ev


def load():
    if not B.git("ls-remote", "origin", "refs/heads/trend-live"): return dict(picks=[], watch={}, sent=[], trends=[], trends_t=0, stats=dict(a=[0, 0, 0.], b=[0, 0, 0.]), scanned=0)
    B.git("fetch", "-q", "--depth", "1", "origin", "trend-live"); return json.loads(B.git("show", "FETCH_HEAD:trend.json"))


def save(S):
    b = B.git("hash-object", "-w", "--stdin", inp=json.dumps(S, separators=(",", ":"))); t = B.git("mktree", inp=f"100644 blob {b}\ttrend.json\n")
    B.git("push", "-q", "-f", "origin", f"{B.git('commit-tree', t, '-m', 'trend')}:refs/heads/trend-live")


def alert(S, g, c):
    S["sent"] = [v for v in S["sent"] if v > g["t"] - 86400]
    if len(S["sent"]) >= PER_DAY or (S["sent"] and g["t"] - S["sent"][-1] < GAP): return False
    ok = B.push(f"🎯 Trend coin: {B.clean(c['name'])} ({g['theme'][:28]})", f"10/10 shartein poori.\nMarket cap ${c['mc']/1000:.0f}k, liquidity ${c['res']/1000:.0f}k, 1 ghante mein {c['buyers']} khareedar\nToken: {g['token']}\nPlan: 2x pe aadha becho, baqi trailing stop, -50% pe niklo\nSIRF PAPER TEST. Shartein poori hona guarantee nahi, rug phir bhi ho sakta hai.",
                f"https://www.geckoterminal.com/solana/pools/{g['address']}", 4)
    if ok: S["sent"].append(g["t"])
    return ok


def consider(S, d, now):
    """Put a pool on the watch list when its name fits a theme."""
    c = view(d, now); th = theme(c["name"], S["trends"], time.strftime("%Y-%m-%d", time.gmtime(now)))
    if not th or not c["price"] or now - c["created"] > MAX_AGE: return
    old = S["watch"].get(c["id"]) or {}; c.update(theme=old.get("theme", th), token=d["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]); c.update({k: old[k] for k in ("info", "info_t", "first", "hist") if k in old}); c.setdefault("first", int(now)); S["watch"][c["id"]] = c


def main():
    end = time.time() + float(os.environ.get("RUN_MINUTES", "330")) * 60; S = load(); saved = err = turn = 0; had = {g["id"] for g in S["picks"]}; rot = 0
    while time.time() < end:
        t0 = time.time(); ch = False
        try:
            if t0 - S["trends_t"] > 3600: tr = x_trends(); S["trends"] = tr or S["trends"]; S["trends_t"] = int(t0); S["trends_ok"] = bool(tr); B.log("x trends", len(tr), tr[:12])
            for d in B.get("/networks/solana/new_pools", page=1, include="base_token,dex").get("data") or []: consider(S, d, time.time())
            q = [w for _, w in SEARCH] + S["trends"][:12]; w = q[turn % len(q)]; turn += 1; S["scanned"] += 1
            for d in B.get("/search/pools", query=w, network="solana").get("data") or []: consider(S, d, time.time())
            now = time.time(); W = S["watch"]
            for k in [k for k, c in W.items() if now - c["created"] > MAX_AGE or (now - c["created"] > 3600 and c["res"] < 4000) or now - c["seen"] > 7200]: del W[k]
            if len(W) > 240: W = S["watch"] = dict(sorted(W.items(), key=lambda kv: -kv[1]["res"])[:240])
            due = sorted(W.values(), key=lambda c: (c["seen"], -c["res"]))[:30]                         # refresh the 30 oldest entries
            if due:
                got = {x["id"]: x for x in B.get("/networks/solana/pools/multi/" + ",".join(c["address"] for c in due)).get("data") or []}; now = time.time()
                for c in due:
                    if c["id"] in got: v = view(got[c["id"]], now); c.update({k: v[k] for k in ("price", "res", "mc", "v1", "v24", "buys", "sells", "buyers", "chg", "seen")}); remember(c, now)
            now = time.time(); looked = 0
            for c in sorted(W.values(), key=lambda c: -c["res"]):
                k = checks(c, W.values(), now)
                if looked < 2 and all(k[:6]) and len(c.get("hist") or []) >= 4 and k[9] and now - c.get("info_t", 0) > 1800:
                    c["info"] = {x: v for x, v in (B.get(f"/networks/solana/tokens/{c['token']}/info")["data"]["attributes"]).items() if x in ("holders", "mint_authority", "freeze_authority", "is_honeypot", "twitter_handle", "websites", "gt_score")}; c["info_t"] = int(now); looked += 1; k = checks(c, W.values(), now)
                c["ok"] = k; c["n"] = sum(v is True for v in k)
                c["frozen"] = frozen(c)
                if c["n"] == 10 and len(c.get("hist") or []) >= 4 and c["hist"][-1][0] - c["hist"][0][0] >= 1200 and c["id"] not in had and now - c["seen"] < 300:
                    g = dict(id=c["id"], address=c["address"], token=c["token"], name=B.clean(c["name"]), theme=c["theme"], t=int(now), res0=c["res"], mc=c["mc"], price0=c["price"], entry=None, status="open", a=None, b=None, half=None); had.add(c["id"]); g["notified"] = alert(S, g, c); S["picks"].append(g); ch = True; B.log("PICK", g["name"], g["theme"], g["notified"])
            op = [g for g in S["picks"] if g["status"] == "open"][:60]
            for i in range(0, len(op), 30):
                px = {x["id"]: x["attributes"] for x in B.get("/networks/solana/pools/multi/" + ",".join(g["address"] for g in op[i:i+30])).get("data") or []}; now = time.time()
                for g in op[i:i+30]:
                    a = px.get(g["id"]) or {}
                    for e in step(g, f(a.get("base_token_price_usd")), f(a.get("reserve_in_usd")), now):
                        ch = True; s = S["stats"][e]; s[0] += 1; s[1] += g[e] > 0; s[2] += 10 * g[e]
                        if g["notified"]: B.push(f"{'✅' if g[e] > 0 else '❌'} {g['name']}: {'sab becha' if e == 'a' else 'aadha rakha'} ({g[e]*100:+.0f}%)", f"Paper: $10 ka nateeja {'+' if g[e] > 0 else '-'}${abs(10*g[e]):.2f} ({g[e+'_why']}).", PAGE, 3)
            S["updated"] = int(time.time()); err = 0
            if ch or time.time() - saved > 300: S["picks"] = [g for g in S["picks"] if g["status"] != "skipped"][-300:]; save(S); saved = time.time()
        except Exception as e:  # noqa: BLE001
            err += 1; B.log("error", repr(e)[:250]); time.sleep(min(120, 15 * err))
        time.sleep(max(3, 55 - (time.time() - t0)))
    save(S)


if __name__ == "__main__": main()
