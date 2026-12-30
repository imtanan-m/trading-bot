import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from smart import bot as M
n = 0
def ok(c, m):
    global n; assert c, m; n += 1
A = "me"; tb = lambda m, q, o=A: {"mint": m, "owner": o, "uiTokenAmount": {"uiAmount": q}}
def tx(pre, post, sol): return {"meta": {"err": None, "preTokenBalances": pre, "postTokenBalances": post, "preBalances": [10**10], "postBalances": [int(10**10 + sol * 1e9)]}, "transaction": {"message": {"accountKeys": [{"pubkey": A}]}}}
ok(M.moves(tx([], [tb("C", 100)], -2), A, 50) == [("C", 100, 100.)], "buy with SOL"); ok(M.moves(tx([], [tb("C", 100)], -.0000), A, 50) == [("C", 100, 0.)], "airdrop costs nothing"); ok(M.moves(tx([tb("C", 100)], [tb("C", 40)], 1), A, 50)[0][1:] == (-60, -50.), "sell")
usdc = next(iter(M.STABLE)); ok(M.moves(tx([tb(usdc, 500)], [tb("C", 9), tb(usdc, 300)], -.00001), A, 50)[0][2] > 199, "buy with USDC"); ok(M.moves(tx([], [tb("C", 5, "other")], -1), A, 50) == [], "someone else's coins")
gs = {}
for w in M.WALLETS: gs.setdefault(w["g"], []).append(w["a"])
one = [v[0] for v in gs.values()]; twin = next(v for v in gs.values() if len(v) > 1); now = 1_000_000; S = M.fresh()
ok(not M.book(S, one[0], "C", 100, 0, now), "airdrop never booked"); ok("w" in S["coins"]["C"] and not S["coins"]["C"]["w"], "nothing stored")
for a in twin[:2]: M.book(S, a, "C", 100, 200, now)
ok(len(M.crowd(S["coins"]["C"], now)[1]) == 1, "linked wallets count once")
others = [a for a in one if a not in twin][:2]
for a in others: M.book(S, a, "C", 100, 220, now)
c = S["coins"]["C"]; b, h, e = M.crowd(c, now); ok(len(h) == 3 and 2 <= e <= 2.2, "three groups"); c["m"] = dict(px=2.3, liq=30000, mc=200000, vol=50000, tx=900, born=now - 9000); c["safe"] = True; ok(all(M.checks(c, now)), "all pass")
c["m"]["px"] = 3.5; ok(M.checks(c, now)[2] is False, "too far above their entry"); c["m"]["px"] = 2.3; c["m"]["mc"] = 30000; ok(M.checks(c, now)[5] is False, "creator-owned pool"); c["m"]["mc"] = 200000
M.book(S, others[0], "C", -80, -100, now); ok(M.checks(c, now)[0] is False, "a seller no longer counts"); ok(not M.crowd(c, now + M.WINDOW + 9)[1], "old buys expire")
M.note(S, "x", "C", True, 100, 1000); M.note(S, "x", "C", True, 50, 1100); M.note(S, "x", "C", False, 50, 1100); ok([f["usd"] for f in S["feed"]] == [50, 150], "one order, one line")
R = {"getSignaturesForAddress": [], "getTransaction": dict(tx([], [tb("C", 100, one[5])], -4), blockTime=5)}; R["getTransaction"]["transaction"]["message"]["accountKeys"][0]["pubkey"] = one[5]
M.rpc = lambda me, p, order=0: R[me]
Z = M.fresh(); Z.update(sol=50., read=[0, 0], full={}, tx={}, bad=0); M.scan(Z, one[5]); R["getSignaturesForAddress"] = [{"signature": "s1", "err": None}]; M.scan(Z, one[5]); ok(Z["coins"]["C"]["w"][one[5]]["usd"] == 200 and Z["feed"][0]["usd"] == 200, "first trade of a quiet wallet is not missed")
def g(): return dict(t=0, res0=30000, entry=None, half=None, status="open")
x = g(); M.step(x, 1, 30000, 1, 30); ok(x["entry"] is None, "waits"); M.step(x, 1, 30000, 1, 70); ok(x["entry"] == 1, "enters"); ok(M.step(x, .45, 20000, 1, 90) and x["ret"] < -.5 and x["why"] == "stop", "stop")
x = g(); M.step(x, 1, 30000, 1, 70); M.step(x, 2.1, 45000, 1, 90); ok(x["half"] > .9, "half at 2x"); M.step(x, 4, 60000, 1, 95); ok(M.step(x, 1.9, 40000, 1, 99) and .8 < x["ret"] < 1.0, "trail")
x = g(); M.step(x, 1, 30000, 1, 70); M.step(x, 9, 9000, 1, 80); ok(x["half"] is None, "spike in an emptied pool is not a win"); x = g(); M.step(x, 1, 30000, 1, 70); ok(M.step(x, 1.1, 30000, .3, 99) and x["why"].startswith("traders"), "leaves with the traders"); x = g(); M.step(x, 1, 30000, 1, 70); ok(M.step(x, .02, 100, 1, 99) and x["ret"] < -.9 and x["why"] == "RUG", "rug")
z = dict(main=dict(n=60, w=40, sum=30., sq=30.), control=dict(n=40, w=9, sum=-4., sq=9.)); ok(M.proven(z), "proven"); z["control"]["sum"] = 30.; ok(not M.proven(z), "control as good -> no alerts"); z["main"]["n"] = 49; ok(not M.proven(z), "too few")
src = open(M.__file__).read(); ok("sendTransaction" not in src and "sign" not in src.lower().replace("signature", "").replace("signaturesforaddress", ""), "no order code"); print("ok -", n, "checks")
