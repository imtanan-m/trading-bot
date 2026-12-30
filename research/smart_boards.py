"""Collect public trader leaderboards (robots.txt respected) -> research/smart/boards.json"""
import requests, json, re, time, os
from urllib.robotparser import RobotFileParser
from collections import Counter
UA = "Mozilla/5.0 (research; public data)"; out = {}; os.makedirs("research/smart", exist_ok=True)
def allowed(u):
    b = "/".join(u.split("/")[:3]); r = requests.get(b + "/robots.txt", headers={"User-Agent": UA}, timeout=20); p = RobotFileParser(); p.parse(r.text.splitlines() if r.ok and "text/plain" in r.headers.get("content-type", "") else []); return p.can_fetch("*", u)
def get(u):
    try:
        if not allowed(u): print("ROBOTS says no", u); return ""
        time.sleep(1.5); r = requests.get(u, headers={"User-Agent": UA}, timeout=30); print(r.status_code, len(r.text), u); return r.text if r.ok else ""
    except Exception as e: print("ERR", u, repr(e)[:120]); return ""
def flight(t): return "".join(json.loads('"' + x + '"') for x in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', t))
t = flight(get("https://kolscan.io/leaderboard")); i = t.find('"initLeaderboard":'); k = json.JSONDecoder().raw_decode(t[i + 18:])[0] if i > 0 else []
print("kolscan rows", len(k), Counter(x["timeframe"] for x in k)); out["kolscan"] = k
for tf in (7, 30): 
    z = flight(get(f"https://kolscan.io/leaderboard?timeframe={tf}")); j = z.find('"initLeaderboard":'); q = json.JSONDecoder().raw_decode(z[j + 18:])[0] if j > 0 else []; print(tf, Counter(x["timeframe"] for x in q), q[:1])
B58 = r"[1-9A-HJ-NP-Za-km-z]{32,44}"
for n, u in {"st_fomo": "https://www.solanatracker.io/leaderboard/fomo", "st_board": "https://www.solanatracker.io/leaderboard", "st_pump": "https://www.solanatracker.io/leaderboard/pumpfun", "kolexplorer": "https://kolexplorer.com/", "fomoradar": "https://fomoradar.io/", "fomoradar30": "https://fomoradar.io/leaderboard/30d", "fomoapi": "https://fomoapi.io/blog/top-fomo-traders-real-wallets-by-pnl", "provadata": "https://provadata.com/", "alphaalert": "https://app.alphaalert.app/kol-wallets", "madeonsol": "https://madeonsol.com/", "bananagun": "https://blog.bananagun.io/blog/fomo-copy-trading-top-wallets"}.items():
    h = get(u); f = flight(h); s = f if len(f) > 2000 else h; w = Counter(re.findall(rf"(?<![1-9A-Za-z]){B58}(?![1-9A-Za-z])", s)); keys = [x for x in ("winRate", "win_rate", "winrate", "winPercentage") if x in s]
    print("  ", n, "flight", len(f), "addresses", len(w), keys); i = min([s.find(x) for x in keys] or [-1]); print("     ", re.sub(r"\s+", " ", s[max(0, i - 700):i + 500]) if i > 0 else ""); links = sorted(set(re.findall(r'href="(/[^"]*(?:leader|win|wallet|trader)[^"]*)"', h)))[:25]; print("     links", links)
    open(f"/tmp/{n}.txt", "w").write(s); out[n] = dict(w.most_common(400))
json.dump(out, open("research/smart/boards.json", "w"))
