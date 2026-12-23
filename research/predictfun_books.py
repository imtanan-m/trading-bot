"""Public CC BY 4.0 sample days of Predict.fun (Ligengxin96/polymarket-predict-fun-tick-data on Hugging Face), every published revision:
reduce each day's BTC-5M order book to the cost of buying UP / DOWN shortly after each round opens. Read-only, public data."""
import gzip, json, os, re, tempfile, requests
R = "Ligengxin96/polymarket-predict-fun-tick-data"; H = "https://huggingface.co"; O = "research/predictfun_books"; os.makedirs(O, exist_ok=True)
OFF = [0, 1, 2, 3, 5, 10, 20, 30, 60]


def cost(levels, usd):
    need, sh = usd, 0.
    for p, s in levels:
        x = min(need, p * s); sh += x / p * (1 - .02 * min(p, 1 - p) / p); need -= x
        if need < 1e-9: return round(usd / sh, 5)


def reduce_day(day, book, mk):
    m = {}
    for l in gzip.open(mk):
        r = json.loads(l)
        if "btc-updown-5m" in r["category_slug"]: m[r["market_id"]] = r
    snaps = {k: {} for k in m}
    for l in gzip.open(book):
        a = re.search(rb'"market_id":\s*(\d+)', l); b = re.search(rb'"update_ts_ms":\s*(\d+)', l)
        if not a or not b or int(a[1]) not in m: continue
        k = int(a[1]); t = int(b[1]) / 1000 - m[k]["start_sec"]
        if -30 < t <= OFF[-1]:
            for o in OFF:
                if t <= o: snaps[k][o] = l
    rows = []
    for k, r in m.items():
        d = dict(start=r["start_sec"], sp=r["start_price"], ep=r["end_price"])
        for o, l in snaps[k].items():
            p = json.loads(l)["payload"]; asks = sorted(map(tuple, p["asks"])); bids = sorted(map(tuple, p["bids"]), reverse=True)
            d[f"bid{o}"] = bids[0][0] if bids else None; d[f"ask{o}"] = asks[0][0] if asks else None
            d[f"u{o}"] = cost(asks, 10); d[f"d{o}"] = cost([(round(1 - x, 4), s) for x, s in bids], 10)
        rows.append(d)
    json.dump(rows, open(f"{O}/{day}.json", "w")); print(day, "rounds", len(rows), flush=True)


def get(url, path):
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for c in r.iter_content(1 << 20): f.write(c)


revs = [c["id"] for c in requests.get(f"{H}/api/datasets/{R}/commits/main", timeout=60).json()]; print("revisions", len(revs))
done = set()
for rev in revs:
    t = requests.get(f"{H}/api/datasets/{R}/tree/{rev}", params={"recursive": "true"}, timeout=60).json()
    if not isinstance(t, list): print(rev[:8], str(t)[:150]); continue
    f = [x["path"] for x in t if x.get("type") == "file"]; bk = [p for p in f if "BTC-5M" in p and "predict" in p and "book" in p]; print(rev[:8], len(f), bk)
    for b in bk:
        day = re.search(r"\d{4}-\d\d-\d\d", b)[0]; mk = [p for p in f if "predict-markets" in p and day in p]
        if day in done or not mk: continue
        try:
            with tempfile.TemporaryDirectory() as T:
                get(f"{H}/datasets/{R}/resolve/{rev}/{b}", T + "/b"); get(f"{H}/datasets/{R}/resolve/{rev}/{mk[0]}", T + "/m"); reduce_day(day, T + "/b", T + "/m"); done.add(day)
        except Exception as e: print("fail", day, repr(e)[:200])
print("days", sorted(done))
