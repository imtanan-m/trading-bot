"""Runs docs/demo.html in a real phone-size browser on LIVE data: places paper orders, waits for the round, checks the money and the result."""
import subprocess, sys, json, time, threading, http.server, functools, os, requests
subprocess.run([sys.executable, "-m", "pip", "-q", "install", "playwright"], check=True); subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
from playwright.sync_api import sync_playwright
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", 8124), functools.partial(Q, directory="docs")).serve_forever, daemon=True).start()
acc = lambda g: json.loads(g.evaluate("localStorage.getItem('pd_demo_v1')") or "null")
def slide(g):
    g.locator("#go").scroll_into_view_if_needed(); b = g.locator("#go").bounding_box(); y = b["y"] + 26; g.mouse.move(b["x"] + 25, y); g.mouse.down(); g.mouse.move(b["x"] + 160, y, steps=5); g.mouse.move(b["x"] + b["width"] - 5, y, steps=5); g.mouse.up(); g.wait_for_timeout(1800); return g.inner_text("#toast")
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context(viewport={"width": 390, "height": 844}, color_scheme="dark", device_scale_factor=2, is_mobile=True, has_touch=True); g = c.new_page(); er = []; bad = {}
    g.on("pageerror", lambda e: er.append(str(e))); g.on("response", lambda r: bad.__setitem__(r.url.split("?")[0], r.status) if r.status >= 400 else None); g.on("requestfailed", lambda r: bad.__setitem__(r.url.split("?")[0], r.failure))
    left = 300 - time.time() % 300
    if left < 150: time.sleep(left + 20)
    g.goto("http://127.0.0.1:8124/demo.html"); g.wait_for_timeout(9000); print("width", g.evaluate("document.documentElement.scrollWidth")); print("TOP:", g.inner_text(".title").replace("\n", " | "), "||", g.inner_text(".px").replace("\n", " | "), "||", g.inner_text(".side").replace("\n", " | "), "||", g.inner_text("#past")); print("SUM:", g.inner_text("#sum").replace("\n", " "))
    g.screenshot(path="research/demo_trade.png", full_page=True)
    print("tap only:", (g.locator("#go").tap(), g.wait_for_timeout(300), g.inner_text("#toast"))[2], len(acc(g)["pos"]) if acc(g) else 0)
    print("buy up:", slide(g)); g.tap("#bD"); g.fill("#iA", "25"); print("buy down:", slide(g)); a = acc(g); print("cash", a["cash"], a["pos"])
    g.tap("#bU"); g.tap("#ot button[data-v=limit]"); g.fill("#iP", "0.1"); g.fill("#iA", "40"); print("limit low:", slide(g)); a = acc(g); print("orders", a["orders"], "cash", a["cash"])
    g.tap("#ot button[data-v=market]"); g.tap("#open .row button"); g.fill("#iA", "3"); print("sell 3:", slide(g)); a = acc(g); print("cash", a["cash"], [(x["side"], x["shares"], x["cost"]) for x in a["pos"]])
    g.tap("#obd summary"); g.wait_for_timeout(700); print("BOOK", g.inner_text("#ob").replace("\n", " / ")); g.screenshot(path="research/demo_open.png", full_page=True)
    for m, sel in (("eth", "#coin button[data-v=eth]"), ("15", "#tf button[data-v='15']")): g.tap(sel); g.wait_for_timeout(5000); print(m, g.inner_text(".title").replace("\n", " | "), g.inner_text(".px").replace("\n", " | "), g.inner_text(".side").replace("\n", " | "), g.inner_text("#past").replace("\n", " "))
    g.tap("#coin button[data-v=btc]"); g.tap("#tf button[data-v='5']"); g.fill("#iA", "15"); s = a["pos"][0]["start"]
    g.evaluate("window.__bl=[]; setInterval(()=>{const v=document.querySelector('#base').textContent+' '+document.querySelector('#bnote').textContent; if(__bl[__bl.length-1]?.[1]!==v)__bl.push([Math.round(Date.now()/1000%300),v])},1000)")
    t = time.time()
    while time.time() - t < 620 and (acc(g)["pos"] or acc(g)["orders"]): g.wait_for_timeout(3000)
    a = acc(g); print("settled", round(time.time() - s - 300), "s after the end; hist", json.dumps(a["hist"])); e = requests.get("https://gamma-api.polymarket.com/events", params={"slug": f"btc-updown-5m-{s}"}, timeout=20).json()[0]; print("OFFICIAL", e["markets"][0]["outcomes"], e["markets"][0]["outcomePrices"], e.get("eventMetadata")); print("cash", a["cash"], "start+pnl", 1000 + sum(h["pnl"] for h in a["hist"]))
    print("baseline changes (second of round, text)", g.evaluate("__bl")); g.tap("nav.foot button[data-t=Port]"); g.wait_for_timeout(500); g.screenshot(path="research/demo_port.png", full_page=True)
    # page closed during settlement: buy, close, come back after the round
    g.tap("nav.foot button[data-t=Trade]"); left = 300 - time.time() % 300
    if left < 40: g.wait_for_timeout(int(left + 12) * 1000)
    g.tap("#bU"); g.fill("#iA", "20"); print("buy before closing:", slide(g)); s2 = acc(g)["pos"][0]["start"]; g.close(); time.sleep(max(0, s2 + 300 + 130 - time.time())); g = c.new_page(); g.on("pageerror", lambda e: er.append(str(e))); g.goto("http://127.0.0.1:8124/demo.html"); g.wait_for_timeout(15000); a = acc(g); print("after reopening:", a["pos"], a["hist"][0], "cash check", round(a["cash"] - 1000 - sum(h["pnl"] for h in a["hist"]), 4))
    print("page errors", er, "| failed requests", bad); b.close()
