"""Maker (limit-order) paper strategies. PAPER ONLY: nothing here sends orders.

A maker strategy RESTS a buy order (a bid) in the book instead of buying from sellers. It pays no fee, but it only
gets filled when someone else trades into it, and that often happens just when the market moves against it.

Fill model, from the real public trades of the round (Polymarket Data API, 1-second timestamps):
  our bid for outcome X at price b is filled by a later trade that
    - SELLS X at a price below b ("strict") / at or below b ("loose"), or
    - BUYS the other outcome at a price above 1-b ("strict") / at or above 1-b ("loose")
      (Polymarket matches a buyer of Up with a buyer of Down when their prices add up to 1).
  "strict" only counts trades that went THROUGH our price, so the whole level (and our order) was surely taken.
  "loose" also counts trades exactly at our price, as if we were first in the queue (best case).
We assume the full order fills when the condition is met; it is held to the end of the round.
"""

STRICT, LOOSE = "strict", "loose"
EPS = 1e-9


def dur(rnd):
    return rnd["end"] - rnd["start"]


def trades_of(rnd):
    """[[ts, outcome_index(0=Up,1=Down), side(+1 buy / -1 sell), price, size], ...]"""
    return rnd.get("trades") or []


def fill_time(trades, outcome, price, t_from, t_to, mode):
    """First second at which a resting bid (outcome, price) would be filled, or None."""
    other = 1 - outcome
    for ts, oi, side, p, _sz in trades:
        if ts < t_from or ts > t_to:
            continue
        if oi == outcome and side < 0 and (p < price - EPS if mode == STRICT else p <= price + EPS):
            return ts
        if oi == other and side > 0 and (p > 1 - price + EPS if mode == STRICT else p >= 1 - price - EPS):
            return ts
    return None


def _trade(rnd, legs, won_side):
    """legs: [(side, price, shares)] that got filled -> one trade dict in the common format."""
    spent = sum(p * n for _s, p, n in legs)
    sides = {s for s, _p, _n in legs}
    if sides == {"UP", "DOWN"}:
        # both legs: exactly one wins, payout = shares of the winning leg
        n = sum(n for s, _p, n in legs if s == won_side)
        return {"start": rnd["start"], "side": "BOTH", "sig_tr": None, "fill": "full", "spent": spent,
                "shares": n, "feeb": 0.0, "won": True}
    side = legs[0][0]
    n = sum(n for _s, _p, n in legs)
    return {"start": rnd["start"], "side": side, "sig_tr": None, "fill": "full", "spent": spent, "shares": n,
            "feeb": 0.0, "won": won_side == side}


class MakerFavJoin:
    """Last `seconds`: when the favourite's best BID is in [lo, hi), rest a bid at that price and wait."""
    kind = "maker"

    def __init__(self, sid, seconds, lo, hi, mode, label):
        self.id, self.seconds, self.lo, self.hi, self.mode, self.label = sid, seconds, lo, hi, mode, label

    def simulate(self, rnd, snaps, stake, latency):
        trades = trades_of(rnd)
        if not trades:
            return None
        for s in snaps:
            if s["tr"] > self.seconds:
                continue
            for side, oi, b in (("UP", 0, s.get("ub")), ("DOWN", 1, s.get("db"))):
                if b is not None and self.lo <= b < self.hi:
                    t = fill_time(trades, oi, b, int(s["t"] + latency) + 1, rnd["end"], self.mode)
                    if t is None:
                        return {"start": rnd["start"], "side": side, "sig_tr": round(s["tr"], 1), "fill": "none",
                                "spent": 0.0, "shares": 0.0, "feeb": 0.0, "won": rnd["result"] == side,
                                "why": "bid nahi bhara"}
                    tr = _trade(rnd, [(side, b, stake / b)], rnd["result"])
                    tr["sig_tr"] = round(s["tr"], 1)
                    return tr
        return None


class MakerBothSides:
    """At `at` seconds into the round ("mid" = half way), rest bids on BOTH Up and Down at their best bids (sum < 1).
    Both filled = locked profit (1 - bid_up - bid_down per share). One filled = a normal up/down bet.
    Unfilled bids are cancelled `cancel_tr` seconds before the end."""
    kind = "maker"

    def __init__(self, sid, at, cancel_tr, mode, label):
        self.id, self.at, self.cancel_tr, self.mode, self.label = sid, at, cancel_tr, mode, label

    def simulate(self, rnd, snaps, stake, latency):
        trades = trades_of(rnd)
        if not trades:
            return None
        want_tr = dur(rnd) / 2 if self.at == "mid" else dur(rnd) - self.at
        s = next((x for x in snaps if x["tr"] <= want_tr), None)
        if s is None or s.get("ub") is None or s.get("db") is None:
            return None
        bu, bd = s["ub"], s["db"]
        if bu + bd >= 1 - EPS or bu < 0.02 or bd < 0.02:
            return None
        n = stake / (bu + bd)
        t0, t1 = int(s["t"] + latency) + 1, rnd["end"] - self.cancel_tr
        legs = [(side, b, n) for side, oi, b in (("UP", 0, bu), ("DOWN", 1, bd))
                if fill_time(trades, oi, b, t0, t1, self.mode) is not None]
        if not legs:
            return {"start": rnd["start"], "side": "BOTH", "sig_tr": round(s["tr"], 1), "fill": "none", "spent": 0.0,
                    "shares": 0.0, "feeb": 0.0, "won": False, "why": "dono bid nahi bhare"}
        tr = _trade(rnd, legs, rnd["result"])
        tr["sig_tr"] = round(s["tr"], 1)
        if len(legs) == 1:
            tr["fill"] = "partial"   # only one leg: a directional bet
        return tr


MAKER_STRATEGIES = [
    MakerFavJoin("MAKER_FAV_85_95_STRICT", 60, 0.85, 0.95, STRICT,
                 "Maker: aakhri 60s, favourite ki best bid (0.85-0.95) pe order rakho. Sakht fill model"),
    MakerFavJoin("MAKER_FAV_85_95_LOOSE", 60, 0.85, 0.95, LOOSE,
                 "Maker: wohi, lekin narm fill model (queue mein pehle maan kar, best case)"),
    MakerBothSides("MAKER_BOTH_OPEN_STRICT", 5, 30, STRICT,
                   "Maker: round khulte hi Up aur Down dono ki best bid pe order. Sakht fill model"),
    MakerBothSides("MAKER_BOTH_OPEN_LOOSE", 5, 30, LOOSE,
                   "Maker: wohi, narm fill model (best case)"),
    MakerBothSides("MAKER_BOTH_MID_STRICT", "mid", 30, STRICT,
                   "Maker: round ke beech mein dono side ki best bid pe order. Sakht fill model"),
]
