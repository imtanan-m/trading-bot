"""The score: every angle of one futures coin -> chance score. Same formulas as research/fut_angles.py + fut_model.py (checked by tests/test_next.py)."""
import json, os
import numpy as np, pandas as pd

M = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "model.json")))
GROUPS = [("Size", ["mcap"]), ("Futures ka wazan", ["oim", "oiq"]), ("Naye sauday", ["oi3", "oi7"]), ("Futures aur spot ka farq", ["prem_neg", "prem_pos"]), ("Traders ka rukh", ["ls", "topc"]), ("Harkat", ["rng", "low30", "fall7", "rise7", "fall30"]), ("Purani history", ["prev", "below", "mid"]), ("Volume", ["vsp", "tb3"])]


def table(h):
    """h = one coin's stored history -> all angles for every stored day."""
    t = pd.date_range(h["d0"], periods=len(h["c"]), tz="UTC"); g = lambda k: pd.Series(np.array(h[k], float), t); c, hi, lo, q = g("c"), g("h"), g("l"), g("q"); f = pd.DataFrame(index=t)
    f["px"], f["h"] = c, hi; f["ret1"], f["ret7"], f["ret30"] = c / c.shift(1) - 1, c / c.shift(7) - 1, c / c.shift(30) - 1; f["low30"] = c / lo.rolling(30, min_periods=10).min() - 1
    f["below"] = c / np.maximum(hi.cummax(), h.get("ath") or 0) - 1; f["mcap"] = c * (h["sup"] or np.nan); a = q.rolling(30, min_periods=10).mean().shift(1); f["qv30"], f["vsp"] = a, q / a
    f["days"] = np.arange(len(t)) + h["age"]; f["tb3"] = g("b").rolling(3).sum() / q.rolling(3).sum(); r = c.rolling(30, min_periods=10); f["rng"] = (r.max() - r.min()) / r.mean()
    m = pd.DataFrame({k: h["m"].get(str(d.date())) or [np.nan] * 5 for k, d in zip(t, t)}, index=["oi", "oiv", "ls", "topc", "prem"]).T.astype(float); f["oi"], f["oiv"], f["ls"], f["topc"] = m.oi, m.oiv, m.ls, m.topc
    f["oi3"], f["oi7"] = m.oi / m.oi.shift(3) - 1, m.oi / m.oi.shift(7) - 1; f["prem"], f["prem3"] = m.prem, m.prem.rolling(3).mean(); f["oim"], f["oiq"] = m.oiv / f.mcap, m.oiv / a
    f["prev"] = ((hi.rolling(7).max() / c.shift(7) - 1) >= .5).astype(float).rolling(180, min_periods=1).max(); return f


def ready(r):
    """Has not run yet, big enough to trade, small enough to move, and every angle is known."""
    return bool(r["ret7"] < .2 and r["ret1"] < .12 and r["low30"] < .4 and r["mcap"] < 3e8 and r["qv30"] >= 2e5 and r["days"] >= 10 and all(r[k] == r[k] for k in ("oi3", "prem3", "ret7", "oim", "ls", "topc")))


def parts(r, spot):
    """-> {angle: how much it lifts (+) or lowers (-) the score}"""
    v = lambda k, a, b: min(b, max(a, r[k])); lg = lambda k, a, b: float(np.log10(v(k, a, b))); r = dict(r); r["ret30"] = r["ret30"] if r["ret30"] == r["ret30"] else r["ret7"]; r["oi7"] = r["oi7"] if r["oi7"] == r["oi7"] else r["oi3"]; p = r["prem3"]
    x = dict(mcap=lg("mcap", 1e6, 3e8), fut=float(not spot), oim=lg("oim", .005, .4), oi3=v("oi3", -.3, 1), oi7=v("oi7", -.3, 1), prem_neg=min(.005, max(0, -p)) * 200, prem_pos=min(.0005, max(0, p)) * 2000, ls=lg("ls", .3, 5), topc=lg("topc", .3, 5), vsp=lg("vsp", .1, 20),
             fall7=min(.6, max(0, -r["ret7"])), rise7=v("ret7", 0, .2), fall30=min(.8, max(0, -r["ret30"])), rng=v("rng", 0, 1.5), prev=r["prev"], low30=v("low30", 0, .4), oiq=lg("oiq", .05, 5), tb3=v("tb3", .4, .6) * 10, mid=float(150 <= r["days"] <= 600), below=r["below"])
    return {n: ((x[n] if x[n] == x[n] else 0.) - m) / s * w for n, m, s, w in zip(M["names"], M["m"], M["s"], M["w"])}


def score(r, spot): return sum(parts(r, spot).values()) + M["b"]


def money(x): return f"${x/1e6:.1f}M" if x < 1e7 else f"${x/1e6:.0f}M"


def angles(r, spot):
    """[(angle, plain fact, +1 helps / 0 neutral / -1 hurts)]"""
    p = parts(r, spot); P = lambda x: f"{x*100:+.0f}%".replace("-", "−"); g = r["prem3"]
    T = {"Size": f"Market cap {money(r['mcap'])}", "Futures ka wazan": f"Open interest market cap ka {r['oim']*100:.0f}%", "Naye sauday": f"Open interest 3 din mein {P(r['oi3'])}",
         "Futures aur spot ka farq": f"Futures spot se {abs(g)*100:.2f}% {'upar, long wale zor laga rahe hain' if g > 0 else 'neeche, short wale zor laga rahe hain'}", "Traders ka rukh": f"Har 1 short pe {r['ls']:.1f} long accounts",
         "Harkat": f"7 din mein {P(r['ret7'])}, 30 din ki range {r['rng']*100:.0f}%", "Purani history": f"{'6 mahine mein pehle bhi pump hua' if r['prev'] > 0 else '6 mahine mein koi pump nahi'}, all time high se {min(99.9, -r['below']*100):.0f}% neeche", "Volume": f"Aam din ka {r['vsp']:.1f} guna"}
    return [[n, T[n], (lambda z: 1 if z > .15 else -1 if z < -.15 else 0)(sum(p[k] for k in ks))] for n, ks in GROUPS]
