"""How do the public leaderboard pages sort and page? (HTML pages only)"""
import requests, json, re, time
UA = {"User-Agent": "Mozilla/5.0 (research; public data)"}
def flight(t): return "".join(json.loads('"' + x + '"') for x in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', t))
def page(u):
    time.sleep(1.5); r = requests.get(u, headers=UA, timeout=30); f = flight(r.text); i = f.find('"initialPage":'); d = json.JSONDecoder().raw_decode(f[i + 14:])[0] if i > 0 else {}; return r, f, d
B = "https://www.solanatracker.io/leaderboard/"
r, f, d = page(B + "fomo"); print({k: v for k, v in d.items() if k != "traders"}, len(d["traders"])); i = f.find('"initialPage":'); x = json.JSONDecoder().raw_decode(f[i + 14:]); print("props after", f[i + 14 + x[1]:i + 14 + x[1] + 900]); print("robots", requests.get("https://www.solanatracker.io/robots.txt", headers=UA).text[:600])
print("query hrefs", sorted(set(re.findall(r'href="(/leaderboard[^"]*\?[^"]*)"', r.text)))[:40])
sm = lambda d: [(t["wallet"][:5], t.get("winRate"), t["tokens"]["closed"], round(t["period"]["realized"])) for t in d.get("traders", [])][:6]
print("base", sm(d))
for q in ("?sort=winRate", "?sortBy=winRate", "?sort=win_rate", "?sortBy=win_rate", "?sort=winPercentage", "?page=2", "?period=7d", "?sort=winRate&minTrades=20"):
    r, f, d = page(B + "fomo" + q); print(q, r.status_code, sm(d))
for n in ("smart-wallets-month", "smart-wallets-week", "top-wallets", "leaderboard"):
    r = requests.get("https://app.alphaalert.app/" + n, headers=UA, timeout=30); t = re.sub(r"\s+", " ", r.text); print("##", n, r.status_code, len(t), re.findall(r"fetch\(['\"`]([^'\"`]+)", t)[:8]); i = t.find("<tbody"); print(t[i:i + 1200])
h = requests.get("https://kolexplorer.com/", headers=UA, timeout=30).text; i = h.find("WR 60"); j = h.find("<tbody"); print("kolexplorer", re.sub(r"\s+", " ", h[j:j + 2500]))
