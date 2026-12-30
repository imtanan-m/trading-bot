"""Daily futures positioning of every Binance coin for the last 125 days (open interest, long/short ratios, perp premium) from data.binance.vision."""
import io, os, threading, time, zipfile
from concurrent.futures import ThreadPoolExecutor
import pandas as pd, requests
R = os.path.dirname(os.path.abspath(__file__)); D = pd.read_pickle(R + "/recent_pumps_days.pkl.gz"); coins = sorted(D.coin.unique()); B = "https://data.binance.vision/data/futures/um/daily/"; L = threading.local(); end = time.time() + 100 * 60
def get(u):
    if not hasattr(L, "s"): L.s = requests.Session()
    for k in range(3):
        try:
            r = L.s.get(u, timeout=20)
            if r.status_code == 404: return None
            if r.ok: z = zipfile.ZipFile(io.BytesIO(r.content)); return pd.read_csv(z.open(z.namelist()[0]))
        except Exception: time.sleep(1)
def sym(c):
    for d in ("2026-12-28", "2026-12-15", "2026-10-15"):
        for s in (c + "USDT", "1000" + c + "USDT"):
            if get(f"{B}metrics/{s}/{s}-metrics-{d}.zip") is not None: return c, s
    return c, None
with ThreadPoolExecutor(40) as ex: S = {c: s for c, s in ex.map(sym, coins) if s}
print(len(coins), "coins,", len(S), "with futures; none:", [c for c in coins if c not in S], flush=True)
def day(a):
    c, d = a; s = S[c]
    if time.time() > end: return None
    m = get(f"{B}metrics/{s}/{s}-metrics-{d}.zip")
    if m is None or not len(m): return None
    p = get(f"{B}premiumIndexKlines/{s}/1h/{s}-1h-{d}.zip"); m = m.sort_values("create_time"); z = m.iloc[-1]; g = lambda k: float(pd.to_numeric(m[k], errors="coerce").tail(12).mean())
    pr = float(pd.to_numeric(p.iloc[:, 4], errors="coerce").mean()) if p is not None and p.shape[1] > 4 else None
    return dict(coin=c, d=d, oi=g("sum_open_interest"), oiv=g("sum_open_interest_value"), ls=g("count_long_short_ratio"), top=g("sum_toptrader_long_short_ratio"), topc=g("count_toptrader_long_short_ratio"), tk=float(pd.to_numeric(m["sum_taker_long_short_vol_ratio"], errors="coerce").mean()), prem=pr)
days = [str(x.date()) for x in pd.date_range("2026-08-27", "2026-12-30")]; J = [(c, d) for d in days for c in S]
with ThreadPoolExecutor(48) as ex: X = [x for x in ex.map(day, J, chunksize=1) if x]
M = pd.DataFrame(X); M.to_pickle(R + "/pump_deriv.pkl.gz"); print(len(J), "asked", len(M), "got; last", M.d.max()); print(M.describe().to_string())
