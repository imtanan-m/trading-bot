"""Prediction Paper-Test strategies (PAPER ONLY - nothing here can place an order).

Each strategy is a small plugin: should_enter(snap, rnd) -> "UP" | "DOWN" | None.
The simulator calls it on every 1-second snapshot of a round, in time order, and stops
at the first signal: one entry per strategy per round, no adding, no martingale.

snap: dict with t (unix s), tr (seconds remaining), spot (Binance BTCUSDT mid), usd (Coinbase BTC-USD mid),
      cl (Chainlink, None: not public),
      ua/ub (Up best ask/bid), da/db (Down best ask/bid), uasks/dasks ([[price, size], ...] best first)
rnd:  dict with id, start, end, ptb (price to beat), ...
"""
import random

BTC_REF = 45000.0   # dollar gaps are written for BTC; other coins use the same % move


def dur(rnd):
    return rnd["end"] - rnd["start"]


def gap_scale(rnd, open_px):
    return 1.0 if rnd.get("coin", "BTC") == "BTC" else open_px / BTC_REF


def _fav(snap, thr):
    """Side whose best ask is >= thr (the favourite), else None."""
    ua, da = snap.get("ua"), snap.get("da")
    if ua is not None and ua >= thr and (da is None or ua >= da):
        return "UP"
    if da is not None and da >= thr:
        return "DOWN"
    return None


class LastSecondsFav:
    def __init__(self, sid, seconds, thr, label):
        self.id, self.seconds, self.thr, self.label = sid, seconds, thr, label
        self.kind = "real"

    def should_enter(self, snap, rnd):
        if snap["tr"] > self.seconds:
            return None
        return _fav(snap, self.thr)


class LastSecondsBand:
    """Favourite whose ask sits inside [lo, hi) in the last `seconds`: avoids paying 0.99 for 1 cent of profit."""
    kind = "real"

    def __init__(self, sid, seconds, lo, hi, label):
        self.id, self.seconds, self.lo, self.hi, self.label = sid, seconds, lo, hi, label

    def should_enter(self, snap, rnd):
        if snap["tr"] > self.seconds:
            return None
        for side, a in (("UP", snap.get("ua")), ("DOWN", snap.get("da"))):
            if a is not None and self.lo <= a < self.hi:
                return side
        return None


class FavSafeZ:
    """Favourite in a price band in the last `seconds`, but only when BTC/ETH is far from the line compared with how
    much it still can move: z = distance since the round opened / (1-second volatility x sqrt(seconds left)).
    Learned from the losses (21 Dec): most losing favourites were bought with z < 1, i.e. the coin was close enough
    to the line that a normal wiggle could flip it; with z >= 2 the favourites won clearly more often than their price."""
    kind = "real"

    def __init__(self, sid, seconds, lo, hi, zmin, label):
        self.id, self.seconds, self.lo, self.hi, self.zmin, self.label = sid, seconds, lo, hi, zmin, label
        self._rid, self._open, self._u = None, [], []

    def should_enter(self, snap, rnd):
        rid = (rnd["id"], rnd["start"], rnd["end"], id(rnd))
        if rid != self._rid:
            self._rid, self._open, self._u = rid, [], []
        u = snap.get("usd")
        if u is None:
            return None
        self._u.append(u)
        if snap["tr"] >= dur(rnd) - 10:
            self._open.append(u)
        if snap["tr"] > self.seconds or not self._open or len(self._u) < 30:
            return None
        side = None
        for sd, a in (("UP", snap.get("ua")), ("DOWN", snap.get("da"))):
            if a is not None and self.lo <= a < self.hi:
                side = sd
        if side is None:
            return None
        w = self._u[-61:]
        ch = [y - x for x, y in zip(w, w[1:])]
        m = sum(ch) / len(ch)
        vol = (sum((c - m) ** 2 for c in ch) / len(ch)) ** 0.5
        if vol <= 0:
            return None
        o = sum(self._open) / len(self._open)
        dist = (u - o) * (1 if side == "UP" else -1)
        z = dist / (vol * max(snap["tr"], 1) ** 0.5)
        return side if z >= self.zmin else None


class FavWithGap:
    """Favourite at >= thr in the last `seconds`, AND BTC has moved >= `gap` dollars since the round opened,
    in that same direction. The move is measured on Coinbase BTC-USD against Coinbase's own price in the
    first seconds of the round, so the $20-80 gap between Coinbase and Chainlink cancels out."""
    kind = "real"

    def __init__(self, sid, seconds, thr, gap, label):
        self.id, self.seconds, self.thr, self.gap, self.label = sid, seconds, thr, gap, label
        self._rid, self._open = None, []

    def should_enter(self, snap, rnd):
        rid = (rnd["id"], rnd["start"], rnd["end"], id(rnd))
        if rid != self._rid:
            self._rid, self._open = rid, []
        u = snap.get("usd")
        if u is not None and snap["tr"] >= dur(rnd) - 10:
            self._open.append(u)
        if snap["tr"] > self.seconds or not self._open or u is None:
            return None
        side = _fav(snap, self.thr)
        if side is None:
            return None
        o = sum(self._open) / len(self._open)
        d, g = u - o, self.gap * gap_scale(rnd, o)
        if (side == "UP" and d >= g) or (side == "DOWN" and -d >= g):
            return side
        return None


class GapFilter:
    """Last `seconds`: buy the side BTC is on when it has moved more than `gap` dollars since the round opened.
    Measured on Coinbase BTC-USD vs its own price in the first seconds (Coinbase vs Chainlink can differ $20-80,
    so comparing Coinbase directly with the price to beat picked the wrong side)."""
    kind = "real"

    def __init__(self, sid, gap, seconds=15):
        self.id, self.gap, self.seconds = sid, gap, seconds
        self.label = f"Aakhri {seconds}s, BTC round ke open se ${gap}+ chala: us taraf (koi price limit nahi)"
        self._rid, self._open = None, []

    def should_enter(self, snap, rnd):
        rid = (rnd["id"], rnd["start"], rnd["end"], id(rnd))
        if rid != self._rid:
            self._rid, self._open = rid, []
        u = snap.get("usd")
        if u is not None and snap["tr"] >= dur(rnd) - 10:
            self._open.append(u)
        if snap["tr"] > self.seconds or not self._open or u is None:
            return None
        o = sum(self._open) / len(self._open)
        d = u - o
        if abs(d) <= self.gap * gap_scale(rnd, o):
            return None
        return "UP" if d > 0 else "DOWN"


class RandomBaseline:
    id, kind = "RANDOM_BASELINE", "baseline"
    label = "Control: round ke beech mein random side (sikka uchhalna)"

    def should_enter(self, snap, rnd):
        if snap["tr"] > dur(rnd) / 2:
            return None
        # seeded by the round, so re-running on the same data gives the same picks
        return random.Random(f"rb-{rnd['start']}").choice(["UP", "DOWN"])


class AlwaysSide:
    kind = "baseline"

    def __init__(self, side):
        self.side = side
        self.id = f"ALWAYS_{side}"
        self.label = f"Baseline: round khulte hi hamesha {side}"

    def should_enter(self, snap, rnd):
        return self.side if snap["tr"] <= dur(rnd) else None


STRATEGIES = [
    LastSecondsFav("LAST10_FAV_97", 10, 0.97, "Aakhri 10s, jis side ka ask >= 0.97 (aap ka idea)"),
    LastSecondsFav("LAST10_FAV_90", 10, 0.90, "Aakhri 10s, ask >= 0.90"),
    LastSecondsFav("LAST30_FAV_95", 30, 0.95, "Aakhri 30s, ask >= 0.95"),
    LastSecondsBand("LAST60_FAV_90_95", 60, 0.90, 0.95, "Aakhri 60s, favourite 0.90-0.95 pe (naya, 17 Dec)"),
    LastSecondsBand("LAST60_FAV_85_95", 60, 0.85, 0.95, "Aakhri 60s, favourite 0.85-0.95 pe (naya, 17 Dec)"),
    LastSecondsBand("LAST60_FAV_95_98", 60, 0.95, 0.98, "Aakhri 60s, favourite 0.95-0.98 pe (naya, 17 Dec)"),
    LastSecondsBand("LAST30_FAV_80_90", 30, 0.80, 0.90, "Aakhri 30s, favourite 0.80-0.90 pe (naya, 17 Dec)"),
    FavSafeZ("SAFE_Z2_FAV_85_95", 60, 0.85, 0.95, 2.0, "Aakhri 60s, favourite 0.85-0.95, sirf jab coin line se kaafi door ho (z>=2) (naya, 21 Dec)"),
    FavSafeZ("SAFE_Z2_FAV_90_95", 60, 0.90, 0.95, 2.0, "Aakhri 60s, favourite 0.90-0.95, sirf jab z>=2 (naya, 21 Dec)"),
    FavSafeZ("SAFE_Z2_FAV_95_98", 60, 0.95, 0.98, 2.0, "Aakhri 60s, favourite 0.95-0.98, sirf jab z>=2 (naya, 21 Dec)"),
    FavWithGap("LAST30_FAV_95_GAP50", 30, 0.95, 50, "Aakhri 30s, ask >= 0.95 aur BTC round ke open se $50+ door"),
    FavWithGap("LAST60_FAV_95_GAP100", 60, 0.95, 100, "Aakhri 60s, ask >= 0.95 aur BTC round ke open se $100+ door"),
    GapFilter("GAP_FILTER_20", 20),
    GapFilter("GAP_FILTER_50", 50),
    GapFilter("GAP_FILTER_100", 100),
    RandomBaseline(),
    AlwaysSide("UP"),
    AlwaysSide("DOWN"),
]

from pred.maker import MAKER_STRATEGIES  # noqa: E402

ALL_STRATEGIES = STRATEGIES + MAKER_STRATEGIES   # everything ever tested (kept for re-runs and tests)

# Shown in the app (22 Dec): the ones that failed on new data were removed to keep the page clear.
ACTIVE = ["LAST60_FAV_95_98", "LAST60_FAV_90_95", "LAST60_FAV_85_95", "LAST30_FAV_95",
          "SAFE_Z2_FAV_95_98", "SAFE_Z2_FAV_90_95", "SAFE_Z2_FAV_85_95", "RANDOM_BASELINE"]
STRATEGIES = [x for x in ALL_STRATEGIES if x.id in ACTIVE]
