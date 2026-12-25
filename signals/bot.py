"""Live signals (1H and 4H) for 8 coins. SIGNALS ONLY: reads public Binance prices, sends a notification, keeps a paper record.
There is no order code and no exchange key here.

Rule: BOS breakout + volume 1.5x + 800 EMA side (research/smc). Half is closed at 3R, the rest follows a trailing stop.
State/output: branch `sig-live` -> signals.json (read by docs/signals.html)
Notifications: ntfy (secret NTFY_TOPIC) and Telegram if configured; a GitHub issue only when ntfy is missing or fails."""
import json, os, subprocess, sys, time

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine import notify  # noqa: E402
from signals.rules import scan, valid  # noqa: E402
from signals.votes import NAMES, votes  # noqa: E402

COINS = ["BTC", "ETH", "BNB", "SOL", "XRP", "DOGE", "ADA", "LINK"]
TFS = {"1h": 3600, "4h": 14400}; SEC = {**TFS, "1d": 86400}
API = "https://data-api.binance.vision/api/v3/"
BARS, LATE = 3000, 900                       # history per chart; a signal older than 15 min is not sent
FEE_M, FEE_T, FUND = .0002, .0008, .0001     # same costs as the backtest
TP1_R, RISK = 3., .005
STRONG = 9                                   # notify only when 9+ of the 10 tools agree; weaker signals are recorded silently
BIGGER = {"1h": "4h", "4h": "1d"}
OWNER, REPO = (os.environ.get("GITHUB_REPOSITORY", "imtanan-m/trading-bot").split("/") + [""])[:2]
PAGE = f"https://{OWNER}.github.io/{REPO}/signals.html"


def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)


def get(path, **q):
    for i in range(4):
        try:
            r = requests.get(API + path, params=q, timeout=15)
            if r.ok: return r.json()
            err = f"{r.status_code} {r.text[:120]}"
        except requests.RequestException as e: err = repr(e)[:160]
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"{path}: {err}")


def candles(coin, tf, now, bars=None):
    """Closed candles only: lists ts,O,H,L,C,V."""
    sec, out = SEC[tf], {}; bars = bars or BARS
    for a in range(int(now) // sec * sec - bars * sec, int(now), 1000 * sec):
        for k in get("klines", symbol=coin + "USDT", interval=tf, startTime=a * 1000, limit=1000):
            if k[0] // 1000 + sec <= now: out[k[0] // 1000] = [float(x) for x in k[1:6]]
    ts = sorted(out); return [ts] + [[out[t][i] for t in ts] for i in range(5)]


def px(v): return f"{v:,.0f}" if v >= 10000 else f"{v:,.2f}" if v >= 10 else f"{v:.4f}"


# ---------------------------------------------------------------- paper record
def open_signal(coin, tf, bar_end, s, price, now):
    r = valid(s["side"], price, s["stop"])
    if r is None: return None
    return dict(id=f"{coin}-{tf}-{bar_end}", coin=coin, tf=tf, side=s["side"], opened=int(now), bar_end=bar_end, entry=price, stop0=s["stop"], stop=s["stop"], r=r,
                tp1=price * (1 + s["side"] * TP1_R * r), level=s["level"], half=False, half_R=0., checked=int(now) // 60 * 60 + 60, last=price, status="open", log=[])


def net_R(g, price, fee_out, now):
    d = g["side"]; hold = max(0, now - g["opened"]) / 28800
    return ((price - g["entry"]) * d / g["entry"] - FEE_T - fee_out - (FUND * hold if d > 0 else 0)) / g["r"]


def walk(g, bars):
    """Work a signal through 1-minute candles [ts,o,h,l,c]; the stop is checked before the target. -> events"""
    ev, d = [], g["side"]
    for t, o, h, l, c in bars:
        if t < g["checked"] or g["status"] != "open": continue
        g["checked"] = t + 60; g["last"] = c
        if (l <= g["stop"]) if d > 0 else (h >= g["stop"]):
            x = min(o, g["stop"]) if d > 0 else max(o, g["stop"]); R = net_R(g, x, FEE_T, t)
            g.update(status="closed", closed=t, exit=x, R=.5 * g["half_R"] + .5 * R if g["half"] else R); ev.append("closed")
        elif not g["half"] and ((h > g["tp1"]) if d > 0 else (l < g["tp1"])): g["half"], g["half_R"] = True, net_R(g, g["tp1"], FEE_M, t); ev.append("tp1")
    return ev


def move_stop(g, tr):
    n = tr[0] if g["side"] > 0 else tr[1]
    if n is None or (n - g["stop"]) * g["side"] <= 0: return False
    g["stop"] = n; return True


# ---------------------------------------------------------------- messages
def text(g, kind):
    w, d = ("LONG (buy)", "🟢") if g["side"] > 0 else ("SHORT (sell)", "🔴"); h = f"{g['coin']} {w} · {g['tf'].upper()}"
    if kind == "new":
        pos = 100 * RISK / g["r"]
        return f"{d} {h} · {len(g.get('yes', []))}/10 · Entry {px(g['entry'])} · SL {px(g['stop'])} · TP1 {px(g['tp1'])}", (
            f"{len(g.get('yes', []))}/10 tools raazi: {', '.join(g.get('yes', []))}\n" + (f"Raazi nahi: {', '.join(g['no'])}\n" if g.get("no") else "") + f"\nEntry: {px(g['entry'])} (abhi, market)\nSL: {px(g['stop'])} ({g['r']*100:.1f}% door)\nTP1: {px(g['tp1'])} pe aadhi position band\n"
            f"Baqi aadhi: SL aage barhate jao, main har dafa bataunga\n\n$100 account pe position ~${pos:.0f}, SL lage to nuqsan ~$0.50\n"
            f"Agar qeemat entry se {px(abs(g['entry'] - g['stop0']) * .25)} se zyada aage nikal chuki ho to chhor dein.\n\n"
            f"Backtest mein aise 100 signals mein se taqreeban {'44' if g['tf'] == '4h' else '36'} jeete (2025-26). Pehle farzi paise se dekhein.")
    if kind == "stop": return f"🔧 {h}: SL ab {px(g['stop'])}", f"SL {px(g['stop'])} pe le jayein. Entry {px(g['entry'])}, abhi qeemat {px(g['last'])}."
    if kind == "tp1": return f"🎯 {h}: TP1 mil gaya {px(g['tp1'])}", f"Aadhi position band karein. Baqi ka SL {px(g['stop'])}."
    return f"{'✅' if g['R'] > 0 else '❌'} {h}: band {px(g['exit'])} ({g['R']:+.2f}R)", f"Trade khatam. Entry {px(g['entry'])}, nikle {px(g['exit'])}. $100 pe 0.5% risk se {'+' if g['R'] > 0 else '-'}${abs(g['R']) * .5:.2f}."


def gh(method, path, **body):
    r = requests.request(method, f"https://api.github.com/repos/{OWNER}/{REPO}/{path}", headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"], "Accept": "application/vnd.github+json"}, json=body, timeout=20)
    if not r.ok: raise RuntimeError(f"github {r.status_code} {r.text[:150]}")
    return r.json()


def tell(g, kind, title=None, body=None):
    """Every channel on its own, so one failing channel never blocks the others."""
    if title is None: title, body = text(g, kind)
    log("NOTIFY", title); ok = []
    if os.environ.get("NTFY_TOPIC"):
        try:
            r = requests.post("https://ntfy.sh/", json=dict(topic=os.environ["NTFY_TOPIC"], title=title, message=body, priority=5 if kind == "new" else 3, click=PAGE), timeout=15); r.raise_for_status(); ok.append("ntfy")
        except requests.RequestException as e: log("ntfy failed", type(e).__name__)      # never log the topic
    if notify.enabled() and notify.send(f"<b>{title}</b>\n{body}"): ok.append("telegram")
    if os.environ.get("GH_TOKEN") and "ntfy" not in ok:                              # backup only, so GitHub sends no extra e-mails
        try:
            full = f"@{OWNER}\n\n{body}\n\n[Signals page]({PAGE})"
            if g is None or not g.get("issue"):
                n = gh("POST", "issues", title=title, body=full, assignees=[OWNER])["number"]
                if g is not None: g["issue"] = n
                else: gh("PATCH", f"issues/{n}", state="closed")
            else:
                gh("POST", f"issues/{g['issue']}/comments", body=f"**{title}**\n\n{full}")
                if kind == "closed": gh("PATCH", f"issues/{g['issue']}", state="closed")
            ok.append("github")
        except (requests.RequestException, RuntimeError) as e: log("github issue failed", str(e)[:200])
    return ok


# ---------------------------------------------------------------- storage (branch sig-live, one commit, replaced each time)
def git(*a, inp=None):
    r = subprocess.run(["git", "-c", "user.name=trading-bot", "-c", "user.email=trading-bot@users.noreply.github.com", *a], capture_output=True, text=True, input=inp)
    if r.returncode: raise RuntimeError(f"git {a[0]}: {r.stderr.strip()[:200]}")
    return r.stdout.strip()


def load():
    """No branch yet -> fresh start. Any other failure must stop the run: starting empty would wipe the record."""
    if not git("ls-remote", "origin", "refs/heads/sig-live"): return dict(signals=[], done={})
    git("fetch", "-q", "--depth", "1", "origin", "sig-live"); return json.loads(git("show", "FETCH_HEAD:signals.json"))


def save(S):
    b = git("hash-object", "-w", "--stdin", inp=json.dumps(S, separators=(",", ":"))); t = git("mktree", inp=f"100644 blob {b}\tsignals.json\n")
    git("push", "-q", "-f", "origin", f"{git('commit-tree', t, '-m', 'signals')}:refs/heads/sig-live")


# ---------------------------------------------------------------- one step
def on_close(S, coin, tf, k, now, price, big=None):
    """A new candle closed on this chart: move stops, look for a setup, refresh the watch levels. -> [(signal, kind)]"""
    ts, ev = k[0], []; end = ts[-1] + TFS[tf]; setups, trail, st = scan(*k[1:]); S["watch"][f"{coin}-{tf}"] = dict(st, bar_end=end, vol=k[5][-1])
    g = next((g for g in S["signals"] if g["status"] == "open" and g["coin"] == coin and g["tf"] == tf), None)
    if g:
        if end > g["bar_end"] and move_stop(g, trail[-1]): ev.append((g, "stop"))
    elif setups[-1] and now - end <= LATE:
        g = open_signal(coin, tf, end, setups[-1], price, now)
        if g:
            b = big or candles(coin, BIGGER[tf], now, 300); v = votes(g["side"], *[x[-1200:] for x in k[1:]], [x[-300:] for x in b[1:]], g["r"])
            g["yes"] = [n for n in NAMES if v[n]]; g["no"] = [n for n in NAMES if not v[n]]; g["strong"] = len(g["yes"]) >= STRONG
            S["signals"].append(g); ev.append((g, "new"))
    elif setups[-1]: log("late setup skipped", coin, tf, int(now - end), "s")
    S["done"][f"{coin}-{tf}"] = end; return ev


def main():
    end = time.time() + float(os.environ.get("RUN_MINUTES", "330")) * 60; S = load(); S.setdefault("watch", {}); S.setdefault("done", {}); saved = 0
    if os.environ.get("SEND_TEST") == "true" or S.get("tested") != 2: S["tested"] = 2; S["channels"] = tell(None, "test", "🔔 Test 2: mazboot signals chalu hain", "Ye sirf test hai, koi trade nahi. Asli signal isi tarah app pe aayega.")
    while time.time() < end:
        ev = []
        try:
            now = time.time(); P = {x["symbol"][:-4]: float(x["price"]) for x in get("ticker/price", symbols=json.dumps([c + "USDT" for c in COINS], separators=(",", ":")))}
            for g in [g for g in S["signals"] if g["status"] == "open"]:                       # stops and targets, minute by minute
                while g["status"] == "open" and g["checked"] + 60 <= now:
                    b = [[x[0] // 1000] + [float(v) for v in x[1:5]] for x in get("klines", symbol=g["coin"] + "USDT", interval="1m", startTime=g["checked"] * 1000, limit=1000) if x[0] // 1000 + 60 <= now]
                    if not b: break
                    ev += [(g, e) for e in walk(g, b)]
            for coin in COINS:
                for tf, sec in TFS.items():
                    if (int(now) - 3) // sec * sec > S["done"].get(f"{coin}-{tf}", 0):
                        k = candles(coin, tf, now)
                        if k[0][-1] + sec > S["done"].get(f"{coin}-{tf}", 0): ev += on_close(S, coin, tf, k, now, P[coin])
            S.update(updated=int(now), prices=P)
            for g, kind in ev: g["log"].append([int(now), kind, g["stop"]])
            if ev or now - saved > 300:
                closed = [g for g in S["signals"] if g["status"] != "open"][-300:]; S["signals"] = closed + [g for g in S["signals"] if g["status"] == "open"]
                save(S); saved = now                                                          # saved first: a crash can't send the same signal twice
            for g, kind in ev:
                if not g.get("strong"): continue
                if kind == "stop":                                                            # tiny stop moves stay on the page, no phone alert
                    if abs(g["stop"] - g.get("told", g["stop0"])) < .25 * abs(g["entry"] - g["stop0"]): continue
                    g["told"] = g["stop"]
                tell(g, kind)
            if any(k == "new" for _, k in ev): save(S)                                         # keeps the issue number
        except Exception as e:  # noqa: BLE001
            log("error", repr(e)[:300]); time.sleep(20)
        time.sleep(20)
    save(S)


if __name__ == "__main__": main()
