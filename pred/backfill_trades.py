"""One-off: add the public trades to rounds recorded before trades were saved (for the maker paper test).
Runs in GitHub Actions (workflow predictions-backfill.yml). Reads public data only."""
import glob, gzip, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import requests  # noqa: E402
from pred.recorder import GAMMA, fetch_trades  # noqa: E402

D = "pdata"


def git(*a):
    return subprocess.run(["git", *a], cwd=D, capture_output=True, text=True)


def push(n):
    git("add", "-A", ".")
    git("commit", "-qm", f"backfill trades ({n})")
    for _ in range(6):
        if git("pull", "-q", "--rebase", "origin", "pred-data").returncode == 0 and \
                git("push", "-q", "origin", "HEAD:pred-data").returncode == 0:
            print("pushed", n, flush=True)
            return
        time.sleep(5)
    raise SystemExit("push failed")


files = sorted(glob.glob(f"{D}/rounds*/*/*.json.gz"))
todo, done = 0, 0
for f in files:
    rnd = json.load(gzip.open(f))
    if "trades" in rnd:
        continue
    todo += 1
    try:
        cid = rnd.get("condition_id")
        if not cid:
            m = requests.get(f"{GAMMA}/markets", params={"slug": rnd["id"], "closed": "true"}, timeout=15).json()
            cid = m[0]["conditionId"] if m else None
        if not cid:
            continue
        rnd["condition_id"] = cid
        rnd["trades"] = fetch_trades(cid, rnd["start"], rnd["end"])
        rnd["trades_source"] = "data-api.polymarket.com/v2/trades (public, backfilled)"
        with gzip.open(f, "wt") as fh:
            json.dump(rnd, fh, separators=(",", ":"))
        done += 1
    except Exception as e:
        print("fail", f, e, flush=True)
    if done and done % 150 == 0:
        push(done)
    time.sleep(0.15)
if done % 150:
    push(done)
print(f"rounds needing trades: {todo}, filled: {done}")
