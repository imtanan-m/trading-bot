"""pump.fun radar. ALERTS + PAPER ONLY: reads GeckoTerminal public data, no wallet, no order code.

Every minute: newest Solana pools -> pump-chance score (pump/model.py, retrained at each start) -> the best 3% become paper trades,
bought at the first price at least 60 s after the alert (the time a person needs), sold at 2x / -50% / after 30 min.
No phone alerts until the record itself proves a profit (proven()); then at most one per hour and 10 per day.   State: branch pump-live -> pump.json (docs/pump.html)"""
import json, os, re, subprocess, sys, tempfile, time

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pump import model as M  # noqa: E402

API, HDR = "https://api.geckoterminal.com/api/v2", {"Accept": "application/json;version=20230302"}
STAKE, COST, TP, SL, HOLD, WAIT = 10., .015, 2., .5, 1800, 60
NOTIFY_RES = 12000                             # thinner pools are recorded but not sent to the phone
MIN_RES, GAP, PER_DAY, MAX_OPEN = 5000, 3600, 10, 60
PAGE = "https://{}.github.io/{}/pump.html".format(*os.environ.get("GITHUB_REPOSITORY", "imtanan-m/trading-bot").split("/"))


def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)


calls = []


def get(path, **q):
    """At most 9 calls a minute: the free limit is per IP address and low."""
    for i in range(3):
        while len([t for t in calls if t > time.time() - 60]) >= 9: time.sleep(1)
        calls.append(time.time()); del calls[:-20]
        r = requests.get(API + path, params=q, headers=HDR, timeout=20)
        if r.status_code != 429: r.raise_for_status(); return r.json()
        time.sleep(12 * (i + 1))
    raise RuntimeError("429")


def parse(d, now):
    a = d["attributes"]; tx = (a.get("transactions") or {}).get("m5") or {}; f = lambda x: None if x is None else float(x)
    return dict(id=d["id"], address=a["address"], name=a.get("name") or "?", seen=now, created=a.get("pool_created_at"), dex=d["relationships"]["dex"]["data"]["id"],
                token=d["relationships"]["base_token"]["data"]["id"].split("_", 1)[1], price=f(a.get("base_token_price_usd")), reserve=f(a.get("reserve_in_usd")), fdv=f(a.get("fdv_usd")),
                vol_m5=f((a.get("volume_usd") or {}).get("m5")), buys_m5=tx.get("buys"), sells_m5=tx.get("sells"), buyers_m5=tx.get("buyers"), sellers_m5=tx.get("sellers"), chg_m5=f((a.get("price_change_percentage") or {}).get("m5")))


def danger(i): return i.get("is_honeypot") == "yes" or i.get("mint_authority") == "yes" or i.get("freeze_authority") == "yes"


def impact(res): return min(.25, STAKE / ((res or 0) / 2 + STAKE))


def proceeds(x, res):
    """What $STAKE of coins, now worth x times as much on paper, really brings when sold into this pool (as a multiple of STAKE)."""
    v, side = STAKE * x, max(res or 0, 0) / 2
    return side * v / (side + v) / STAKE if side + v > 0 else 0.


def real_gain(x, res, res0):
    """A true rise also lifts the pool's own dollars (about with the square root). A price spike in an emptied pool does not."""
    return res is not None and res >= .5 * res0 * x ** .5


def net(m, res0): return m * (1 - COST) / (1 + COST + impact(res0)) - 1


def step(g, price, res, now):
    """One new price for a paper trade -> 'closed' or None."""
    if not price or price <= 0:
        if now <= g["t"] + HOLD: return None
        price, res = g.get("last") or 0, 0
    if g["entry"] is None:
        if now < g["t"] + WAIT: return None
        if now > g["t"] + 600 or (res is not None and res < .5 * g["reserve"]): g.update(status="skipped"); return None
        g.update(entry=price, entry_t=int(now), last=price, peak=1.); return None
    x = price / g["entry"]; g["last"] = price; ok = real_gain(x, res, g["reserve"])
    if ok: g["peak"] = max(g["peak"], x)
    r = g["reserve"] if res is None else res
    why = "RUG, liquidity nikal gayi" if r < .25 * g["reserve"] or x <= .1 else "2x" if x >= TP and ok else "stop" if x <= SL else "30 minute" if now > g["entry_t"] + HOLD else None
    if not why: return None
    g.update(status="closed", why=why, closed=int(now), exit=price, res_exit=r, ret=net(proceeds(min(x, TP) if why == "2x" else x if ok else min(x, 1.), r), g["reserve"])); return "closed"


def proven(st):
    """Phone alerts only after 100+ finished coins whose average profit is clearly above zero (95%)."""
    n = st["n"]
    if n < 100: return False
    m = st["sum"] / n; return m - 1.96 * (max(st.get("sq", 0) / n - m * m, 0) / n) ** .5 > 0


def clean(s): return re.sub(r"[^\w $.\-/]", "", s.split(" / ")[0])[:24].strip() or "?"


def push(title, body, click, prio):
    if not os.environ.get("NTFY_TOPIC"): return False
    try: r = requests.post("https://ntfy.sh/", json=dict(topic=os.environ["NTFY_TOPIC"], title=title, message=body, priority=prio, click=click), timeout=15); r.raise_for_status(); return True
    except requests.RequestException as e: log("ntfy failed", type(e).__name__); return False


def git(*a, inp=None, cwd=None):
    r = subprocess.run(["git", "-c", "user.name=trading-bot", "-c", "user.email=trading-bot@users.noreply.github.com", *a], capture_output=True, text=True, input=inp, cwd=cwd)
    if r.returncode: raise RuntimeError(f"git {a[0]}: {r.stderr.strip()[:200]}")
    return r.stdout.strip()


def load():
    if not git("ls-remote", "origin", "refs/heads/pump-live"): return dict(picks=[], sent=[], stats=dict(n=0, wins=0, sum=0., big=0, days={}), scanned=0)
    git("fetch", "-q", "--depth", "1", "origin", "pump-live"); return json.loads(git("show", "FETCH_HEAD:pump.json"))


def save(S):
    b = git("hash-object", "-w", "--stdin", inp=json.dumps(S, separators=(",", ":"))); t = git("mktree", inp=f"100644 blob {b}\tpump.json\n")
    git("push", "-q", "-f", "origin", f"{git('commit-tree', t, '-m', 'pump')}:refs/heads/pump-live")


def main():
    end = time.time() + float(os.environ.get("RUN_MINUTES", "330")) * 60; S = load()
    if S.get("rules") != 3:                                                      # 26 Dec: fake spikes in emptied pools had been booked as wins; start a clean record
        S.update(rules=3, old=S["stats"], since=int(time.time()), stats=dict(n=0, wins=0, sum=0., big=0, days={}), picks=[])
    d = tempfile.mkdtemp(); git("fetch", "-q", "--depth", "1", "origin", "meme-data"); subprocess.run("git archive FETCH_HEAD pools | tar -x -C " + d, shell=True, check=True)
    mdl, S["model"] = M.train(M.load(d)); L = S["model"]; log("model", L); score = lambda p: float(mdl.predict([M.feats(p)])[0])
    seen, saved, err = {g["id"] for g in S["picks"]}, 0, 0
    while time.time() < end:
        t0 = time.time(); ch = False
        try:
            js = get("/networks/solana/new_pools", page=1, include="base_token,dex"); now = time.time()
            for x in js.get("data") or []:
                p = parse(x, now)
                if p["id"] in seen: continue
                S["scanned"] += 1 if not p["id"] in S.setdefault("_ids", {}) else 0; S["_ids"][p["id"]] = int(now)
                if (p["reserve"] or 0) < MIN_RES or not p["price"] or score(p) < L["pre"]: continue
                p["info"] = get(f"/networks/solana/tokens/{p['token']}/info")["data"]["attributes"]; s = score(p)
                if s < L["limit"]: continue
                seen.add(p["id"])
                if danger(p["info"]) or sum(g["status"] == "open" for g in S["picks"]) >= MAX_OPEN: continue
                g = dict(id=p["id"], address=p["address"], token=p["token"], name=clean(p["name"]), dex=p["dex"], t=int(time.time()), score=s, price0=p["price"], reserve=p["reserve"], fdv=p["fdv"], buyers=p["buyers_m5"], entry=None, status="open", notified=False)
                S["sent"] = [v for v in S["sent"] if v > g["t"] - 86400]
                if proven(S["stats"]) and g["reserve"] >= NOTIFY_RES and len(S["sent"]) < PER_DAY and (not S["sent"] or g["t"] - S["sent"][-1] >= GAP):
                    g["notified"] = push(f"🚀 {g['name']}: pump ka chance", f"Live record: {S['stats']['n']} coins, ausat {S['stats']['sum']/S['stats']['n']:+.2f} har $10 pe.\nMarket cap ${(p['fdv'] or 0)/1000:.0f}k, liquidity ${p['reserve']/1000:.0f}k, 5 min mein {p['buyers_m5']} khareedar\nPlan: 2x pe becho, -50% pe niklo, 30 minute max\nToken: {g['token']}\nHar 4 mein se ~1 rug hota hai (poora paisa gaya). Chart pe achanak lakhon % ka spike aksar rug ki nishani hai, profit nahi.\nSIRF PAPER TEST. 3 minute se purana ho to chhor dein.",
                                         f"https://www.geckoterminal.com/solana/pools/{p['address']}", 4)
                    if g["notified"]: S["sent"].append(g["t"])
                S["picks"].append(g); ch = True; log("PICK", g["name"], round(s, 3), "notified" if g["notified"] else "")
            op = [g for g in S["picks"] if g["status"] == "open"]
            for i in range(0, len(op), 30):
                px = {x["id"]: x["attributes"] for x in get("/networks/solana/pools/multi/" + ",".join(g["address"] for g in op[i:i+30])).get("data") or []}; now = time.time()
                for g in op[i:i+30]:
                    a = px.get(g["id"]) or {}; f = lambda v: None if v is None else float(v)
                    if step(g, f(a.get("base_token_price_usd")), f(a.get("reserve_in_usd")), now) == "closed":
                        ch = True; st = S["stats"]; st["n"] += 1; st["wins"] += g["ret"] > 0; st["sum"] += STAKE * g["ret"]; st["sq"] = st.get("sq", 0) + (STAKE * g["ret"]) ** 2; st["big"] += g["why"] == "2x"; k = time.strftime("%Y-%m-%d", time.gmtime(now)); v = st["days"].setdefault(k, [0, 0.]); v[0] += 1; v[1] += STAKE * g["ret"]
                        if g["notified"]: push(f"{'✅' if g['ret'] > 0 else '❌'} {g['name']}: {g['why']} ({g['ret']*100:+.0f}%)", f"Paper trade khatam. $10 ka nateeja {'+' if g['ret'] > 0 else '-'}${abs(STAKE*g['ret']):.2f}.", PAGE, 3)
            S["updated"] = int(time.time()); S["_ids"] = {k: v for k, v in S.get("_ids", {}).items() if v > t0 - 3600}; err = 0
            if ch or time.time() - saved > 300: S["picks"] = [g for g in S["picks"] if g["status"] == "open"] + [g for g in S["picks"] if g["status"] == "closed"][-300:]; S["picks"].sort(key=lambda g: g["t"]); save(S); saved = time.time()
        except Exception as e:  # noqa: BLE001
            err += 1; log("error", repr(e)[:250]); time.sleep(min(120, 15 * err))
        time.sleep(max(3, 55 - (time.time() - t0)))
    save(S)


if __name__ == "__main__": main()
