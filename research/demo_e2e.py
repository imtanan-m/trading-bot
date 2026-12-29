"""Runs docs/demo.html in a real phone-size browser on LIVE data: places paper orders, waits for the round, checks the money and the result."""
import subprocess, sys, json, time, threading, http.server, functools, os, requests
subprocess.run([sys.executable, "-m", "pip", "-q", "install", "playwright"], check=True); subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
from playwright.sync_api import sync_playwright
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", 8124), functools.partial(Q, directory="docs")).serve_forever, daemon=True).start()
T = lambda g, q: g.inner_text(q).replace("\n", " | ")
acc = lambda g: json.loads(g.evaluate("localStorage.getItem('pd_demo_v1')") or "null")
def slide(g):
    g.locator("#go").scroll_into_view_if_needed(); b = g.locator("#go").bounding_box(); y = b["y"] + 26; g.mouse.move(b["x"] + 25, y); g.mouse.down(); g.mouse.move(b["x"] + 160, y, steps=5); g.mouse.move(b["x"] + b["width"] - 5, y, steps=5); g.mouse.up(); g.wait_for_timeout(1800); return g.inner_text("#toast")
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context(viewport={"width": 390, "height": 844}, color_scheme="dark", device_scale_factor=2, is_mobile=True, has_touch=True); g = c.new_page(); er = []; bad = {}
    g.on("pageerror", lambda e: er.append(str(e))); g.on("response", lambda r: bad.__setitem__(r.url.split("?")[0], r.status) if r.status >= 400 else None); g.on("requestfailed", lambda r: bad.__setitem__(r.url.split("?")[0], r.failure))
    left = 300 - time.time() % 300
    if left < 150: time.sleep(left + 15)
    g.goto("http://127.0.0.1:8124/demo.html"); g.wait_for_timeout(32000); print(T(g, "h1"), T(g, "#lv"), T(g, ".nums"), "||", T(g, ".ud"), "||", T(g, "#q"), "|| past", g.evaluate("JSON.stringify(PAST)")[:200])
    print("live trades seen", g.evaluate("tapeN"), T(g, "#tape")); g.screenshot(path="research/demo_trade.png")
    g.tap("#q button:nth-child(1)"); g.wait_for_timeout(500); print("confirm:", T(g, "#dlg")); g.tap("#dlg .go"); g.wait_for_timeout(1800); print(T(g, "#toast"), T(g, "#cash"), T(g, "#open"))
    g.tap("#cf"); g.tap("#bD"); g.tap("#q button:nth-child(2)"); g.wait_for_timeout(1800); print("one tap:", T(g, "#toast"), T(g, "#cash")); g.tap("#open .row button"); g.tap("#dlg .chips button:nth-child(2)"); g.wait_for_timeout(300); print("sell:", T(g, "#dlg")); g.tap("#dlg .go"); g.wait_for_timeout(1800); print(T(g, "#toast"), T(g, "#cash"))
    g.tap("#mode"); g.tap("#dlg .btn:nth-of-type(3)"); g.fill("#iP", "0.1"); g.fill("#iA", "40"); print("limit:", slide(g), acc(g)["orders"]); g.tap("#mode"); g.tap("#dlg .btn:nth-of-type(1)")
    for k in (2, 3, 4): g.tap(f"#rng button:nth-child({k})"); g.wait_for_timeout(800); g.locator(".cw").screenshot(path=f"research/demo_r{k}.png")
    g.tap("#rng button:nth-child(1)"); g.tap("#coin button[data-v=eth]"); g.tap("#tf button[data-v='15']"); g.wait_for_timeout(6000); print(T(g, "h1"), T(g, ".nums"), T(g, ".ud"), T(g, "#q")); s = acc(g)["pos"][0]["start"]; t = time.time()
    while time.time() - t < 500 and (acc(g)["pos"] or acc(g)["orders"]): g.wait_for_timeout(3000)
    a = acc(g); print("settled", round(time.time() - s - 300), "s after the end", [(h["side"], h["res"], h["base"], h["final"], h["pnl"]) for h in a["hist"]], "cash", a["cash"], "check", round(a["cash"] - 1000 - sum(h["pnl"] for h in a["hist"]), 5))
    g.tap("#rs"); g.tap("#dlg .go"); g.wait_for_timeout(400); print("reset", T(g, "#cash"), "history kept", len(acc(g)["hist"])); print("page errors", er, "| failed requests", bad); b.close()
