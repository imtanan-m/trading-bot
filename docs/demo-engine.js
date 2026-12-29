/* Paper prediction account: pure money logic, no network and no real orders. Used by demo.html and tests/test_demo.js */
(function (root) {
  const r = (x, n = 6) => Math.round((x + Number.EPSILON) * 10 ** n) / 10 ** n, E = 1e-9;
  const MAX = 10000, MIN = 1;                                   // shares per order and per outcome
  const fresh = (start = 1000, fee = 2.5) => ({ v: 1, start, fee, cash: start, pos: [], orders: [], hist: [], n: 1 });
  const asks = b => [...b].sort((x, y) => x[0] - y[0]), bids = b => [...b].sort((x, y) => y[0] - x[0]);

  // walk the levels best price first. want: {value} in USDT or {shares}; lim: worst price accepted
  function walk(levels, want, lim, buy) {
    let val = 0, sh = 0;
    for (const [p, s] of buy ? asks(levels) : bids(levels)) {
      if (!(p > 0 && p < 1 && s > 0)) continue;
      if (lim != null && (buy ? p > lim + E : p < lim - E)) break;
      const left = want.value != null ? (want.value - val) / p : want.shares - sh, q = Math.min(s, left, MAX - sh);
      if (q <= E) break;
      sh += q; val += q * p;
    }
    return { shares: r(sh), value: r(val), avg: sh > E ? val / sh : null };
  }
  const key = o => `${o.mkt}|${o.start}|${o.side}`;
  const held = (A, o) => (A.pos.find(p => key(p) === key(o)) || { shares: 0 }).shares;
  const reserved = (A, o) => A.orders.filter(x => !x.buy && key(x) === key(o)).reduce((s, x) => s + x.left, 0);
  const resting = (A, o) => A.orders.filter(x => x.buy && key(x) === key(o)).reduce((s, x) => s + x.left, 0);

  function addPos(A, m, shares, value, fee, how) {
    let p = A.pos.find(q => key(q) === key(m));
    if (!p) A.pos.push(p = { mkt: m.mkt, start: m.start, end: m.end, side: m.side, shares: 0, cost: 0, fees: 0, bought: 0, spent: 0, got: 0, base: m.base ?? null, at: m.now, sold: 0 });
    p.shares = r(p.shares + shares); p.cost = r(p.cost + value + fee); p.fees = r(p.fees + fee); p.bought = r(p.bought + shares); p.spent = r(p.spent + value + fee); p.how = how;
    return p;
  }
  function takePos(A, m, shares, net, fee) {
    const p = A.pos.find(q => key(q) === key(m)), part = shares / p.shares;
    p.cost = r(p.cost * (1 - part)); p.shares = r(p.shares - shares); p.got = r(p.got + net); p.fees = r(p.fees + fee); p.sold = r(p.sold + shares);
    if (p.shares < .000002) close(A, p, null, m.now);
  }
  function close(A, p, res, now, extra) {
    const pay = res ? r(p.shares * (res.void ? .5 : res.win === p.side ? 1 : 0)) : 0;
    A.cash = r(A.cash + pay); p.got = r(p.got + pay);
    A.hist.unshift({ mkt: p.mkt, start: p.start, end: p.end, side: p.side, shares: p.bought, avg: r((p.spent) / p.bought), spent: p.spent, fees: p.fees, got: p.got, pnl: r(p.got - p.spent), res: res ? (res.void ? "VOID" : res.win) : "SOLD", base: extra?.base ?? p.base, final: extra?.final ?? null, at: p.at, done: now });
    A.pos = A.pos.filter(q => q !== p);
  }
  const no = why => ({ ok: false, why });

  // m: {mkt,start,end,side,base,now}; book: {asks:[[p,size]],bids:[...],at}
  function market(A, m, buy, amt, book) {
    if (m.now >= m.end) return no("Round khatam ho gaya");
    const f = A.fee / 100;
    if (buy) {
      if (!(amt > 0)) return no("Amount likhein");
      if (amt > A.cash + 1e-6) return no("Balance kam hai");
      const v = amt / (1 + f), w = walk(book.asks, { value: v }, null, true);                 // the amount is all-in: the fee comes out of it, as on the exchange's ticket
      if (w.shares < MIN) return no("Kam se kam 1 share banna chahiye, ya bechne wala koi nahi");
      if (held(A, m) + resting(A, m) + w.shares > MAX + E) return no("Ek taraf zyada se zyada 10,000 shares");
      const fee = r(w.value * f); A.cash = r(A.cash - w.value - fee); addPos(A, m, w.shares, w.value, fee, "taker");
      return { ok: true, ...w, fee, partial: w.value < v - .01 };
    }
    const free = r(held(A, m) - reserved(A, m));
    if (!(amt > 0) || amt > free + 1e-6) return no("Itne shares nahi hain");
    const w = walk(book.bids, { shares: Math.min(amt, free) }, null, false);
    if (!(w.shares > 0)) return no("Abhi koi khareedar nahi");
    const fee = r(w.value * f), net = r(w.value - fee); A.cash = r(A.cash + net); takePos(A, m, w.shares, net, fee);
    return { ok: true, ...w, fee, net, partial: w.shares < amt - .01 };
  }
  // Crossing part fills now as taker, the rest waits in the book (maker, 0% fee). Money for a waiting buy is set aside.
  function limit(A, m, buy, price, shares, book) {
    if (m.now >= m.end) return no("Round khatam ho gaya");
    price = r(price, 3); shares = r(shares, 2);
    if (!(price >= .001 && price <= .999)) return no("Price 0.1¢ se 99.9¢ ke darmiyan rakhein");
    if (!(shares >= MIN && shares <= MAX)) return no("Shares 1 se 10,000 ke darmiyan rakhein");
    const f = A.fee / 100;
    if (buy) {
      if (shares * price * (1 + f) > A.cash + 1e-6) return no("Balance kam hai (fee samet)");
      if (held(A, m) + resting(A, m) + shares > MAX + E) return no("Ek taraf zyada se zyada 10,000 shares");
    } else if (shares > held(A, m) - reserved(A, m) + 1e-6) return no("Itne shares nahi hain");
    const w = walk(buy ? book.asks : book.bids, { shares }, price, buy), fee = r(w.value * f), left = r(shares - w.shares);
    if (w.shares > 0) { if (buy) { A.cash = r(A.cash - w.value - fee); addPos(A, m, w.shares, w.value, fee, "taker") } else { const net = r(w.value - fee); A.cash = r(A.cash + net); takePos(A, m, w.shares, net, fee) } }
    let id = null;
    if (left >= .01) { id = A.n++; const hold = buy ? r(left * price) : 0; A.cash = r(A.cash - hold); A.orders.push({ id, mkt: m.mkt, start: m.start, end: m.end, side: m.side, base: m.base ?? null, buy, price, shares, left, hold, at: m.now }) }
    return { ok: true, ...w, fee, rest: left >= .01 ? left : 0, id };
  }
  // A waiting order fills only when the real book trades through to its price: no imaginary queue position.
  function onBook(A, mkt, start, side, book, now) {
    const done = [];
    for (const o of [...A.orders]) {
      if (o.mkt !== mkt || o.start !== start || o.side !== side || now >= o.end) continue;
      const w = walk(o.buy ? book.asks : book.bids, { shares: o.left }, o.price, o.buy);
      if (w.shares < .01) continue;
      const q = w.shares, val = r(q * o.price), m = { ...o, now };
      o.left = r(o.left - q);
      if (o.buy) { o.hold = r(o.hold - val); addPos(A, m, q, val, 0, "maker") } else { A.cash = r(A.cash + val); takePos(A, m, q, val, 0) }
      if (o.left < .01) { A.cash = r(A.cash + (o.buy ? o.hold : 0)); A.orders = A.orders.filter(x => x !== o) }
      done.push({ order: o, shares: q });
    }
    return done;
  }
  function cancel(A, id) { const o = A.orders.find(x => x.id === id); if (!o) return false; if (o.buy) A.cash = r(A.cash + o.hold); A.orders = A.orders.filter(x => x !== o); return true }
  function expire(A, now) { const x = A.orders.filter(o => now >= o.end); x.forEach(o => cancel(A, o.id)); return x.length }
  function settle(A, mkt, start, res, now, extra) { const p = A.pos.filter(q => q.mkt === mkt && q.start === start); p.forEach(q => close(A, q, res, now, extra)); return p.length ? A.hist.slice(0, p.length) : [] }
  function resetBalance(A, start) { A.start = start; A.cash = start; A.pos = []; A.orders = [] }   // finished trades stay
  function equity(A, bidOf) { return r(A.cash + A.orders.reduce((s, o) => s + (o.buy ? o.hold : 0), 0) + A.pos.reduce((s, p) => { const b = bidOf(p); return s + p.shares * (b == null ? p.cost / p.shares : b) }, 0)) }
  function stats(A) { const h = A.hist.filter(x => x.res !== "VOID"), w = h.filter(x => x.pnl > 0).length; return { n: h.length, w, rate: h.length ? w / h.length : null, pnl: r(A.hist.reduce((s, x) => s + x.pnl, 0)), fees: r([...A.hist, ...A.pos].reduce((s, x) => s + x.fees, 0)) } }
  const api = { fresh, walk, market, limit, onBook, cancel, expire, settle, equity, resetBalance, stats, held, reserved, r, MAX, MIN };
  if (typeof module !== "undefined") module.exports = api; else root.Demo = api;
})(this);
