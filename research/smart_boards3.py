"""All public boards -> research/smart/wallets.json {wallet: {src, name, wins, losses, wr, closed, pnl_usd/sol, days}}"""
import requests, json, re, time, os
UA = {"User-Agent": "Mozilla/5.0 (research; public data)"}; W = {}
def flight(t): return "".join(json.loads('"' + x + '"') for x in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', t))
def add(a, src, **k): e = W.setdefault(a, {"src": []}); e["src"].append(src); e.setdefault("rows", []).append({"src": src, **k})
for b in ("fomo", "pumpfun", "axiom", "bloom", "gmgn", "photon", "terminal", "kolscan", "pnl"):
    time.sleep(2); f = flight(requests.get("https://www.solanatracker.io/leaderboard/" + b, headers=UA, timeout=30).text); i = f.find('"initialPage":'); d = json.JSONDecoder().raw_decode(f[i + 14:])[0] if i > 0 else {}
    print(b, len(d.get("traders", [])), {k: v for k, v in d.items() if k != "traders"}, list(d["traders"][0].keys()) if d.get("traders") else "")
    for t in d.get("traders", []):
        P = t.get("period") or {}; pn = t.get("pnl"); rz = P.get("realized", pn.get("realized") if isinstance(pn, dict) else pn); T = t.get("tokens") or {}
        id_ = t.get("identity") or t.get("profile") or {}; add(t["wallet"], "st_" + b, name=id_.get("name") if isinstance(id_, dict) else None, wins=T.get("profitable"), losses=T.get("losing"), closed=T.get("closed"), wr=t.get("winRate"), pnl=rz, days=P.get("tradingDays"), roi=P.get("roi"))
k = json.load(open("research/smart/boards.json"))
for x in k["kolscan"]: n = x["wins"] + x["losses"]; add(x["wallet_address"], f"kolscan{x['timeframe']}d", name=x["name"], wins=x["wins"], losses=x["losses"], closed=n, wr=100 * x["wins"] / n if n else None, pnl_sol=x["profit"])
h = requests.get("https://kolexplorer.com/", headers=UA, timeout=30).text
for r in re.findall(r'<tr class="board-row"([^>]*)>', h):
    g = dict(re.findall(r'data-([a-z0-9-]+)="([^"]*)"', r)); add(g["address"], "kolexplorer", name=g.get("kol-name"), wr=float(g["wr30d"]) if g.get("wr30d") else None, pnl=float(g["pnl30d"]) if g.get("pnl30d") else None, unreal=float(g["unrealized"]) if g.get("unrealized") else None, tx=g.get("txcount"))
for s in ("fomoapi", "bananagun"):
    for a in k[s]: 
        if not a.startswith("0x"): add(a, s)
json.dump(W, open("research/smart/wallets.json", "w")); rows = [(a, r) for a, e in W.items() for r in e["rows"] if r.get("wr") is not None]
print("unique wallets", len(W), "with a win rate", len({a for a, _ in rows}))
for lo in (50, 60, 70, 80, 90): print(f">= {lo}%:", len({a for a, r in rows if r["wr"] >= lo}), " and 10+ closed:", len({a for a, r in rows if r["wr"] >= lo and (r.get("closed") or 0) >= 10}))
for a, r in sorted(rows, key=lambda z: -z[1]["wr"])[:60]: print(a, {x: (round(y, 1) if isinstance(y, float) else y) for x, y in r.items()})
