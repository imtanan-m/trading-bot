"use strict";
const $ = i => document.getElementById(i), KEY = "pd_demo_v1", GAMMA = "https://gamma-api.polymarket.com", CLOB = "https://clob.polymarket.com", RAW = "https://raw.githubusercontent.com/imtanan-m/trading-bot/pred-live/";
let A; const load = () => { try { const x = JSON.parse(localStorage.getItem(KEY)); if (x && x.v === 1) return x } catch (e) { } return Demo.fresh() }, save = () => { try { localStorage.setItem(KEY, JSON.stringify(A)) } catch (e) { toast("Phone ne record save nahi hone diya") } };
A = load(); window.addEventListener("storage", e => { if (e.key === KEY) { A = load(); paint() } });
const U = { coin: "btc", tf: "5", side: "UP", bs: "buy", ot: "quick", tab: "Trade", rng: "live", q: [5, 25, 100], conf: true }; try { Object.assign(U, JSON.parse(localStorage.getItem("pd_demo_ui") || "{}"), { tab: "Trade", bs: "buy" }) } catch (e) { }
const saveUI = () => { try { localStorage.setItem("pd_demo_ui", JSON.stringify(U)) } catch (e) { } };
let off = 0; const now = () => Date.now() / 1000 + off, mkt = () => U.coin + U.tf, sec = m => m.endsWith("15") ? 900 : 300, startOf = (m, t = now()) => Math.floor(t / sec(m)) * sec(m), slug = (m, s) => `${m.replace(/\d+$/, "")}-updown-${m.match(/\d+$/)[0]}m-${s}`;
const usd = (x, n = 2) => x == null ? "—" : x.toLocaleString("en-US", { minimumFractionDigits: n, maximumFractionDigits: n }), sg = x => (x > 0 ? "+" : x < 0 ? "−" : "") + usd(Math.abs(x)), ct = p => p == null ? "—" : Math.round(p * 1000) / 10 + "¢", hm = (t, x) => new Date(t * 1000).toLocaleTimeString("en-GB", { timeZone: "Asia/Karachi", hour: "2-digit", minute: "2-digit", ...(x ? { second: "2-digit" } : {}) }), pct = p => p == null ? "—" : (p < .01 || p > .99 ? Math.round(p * 1000) / 10 : Math.round(p * 100)) + "%", nm = m => `${m.slice(0, 3).toUpperCase()} ${m.match(/\d+$/)[0]} min`;
const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e };
let tt; function toast(x) { $("toast").textContent = x; $("toast").classList.add("on"); clearTimeout(tt); tt = setTimeout(() => $("toast").classList.remove("on"), 4200) }
async function get(u, o = {}) { const c = new AbortController(), k = setTimeout(() => c.abort(), o.ms || 6000); try { const r = await fetch(u, { cache: "no-store", ...o, signal: c.signal }); if (!r.ok) throw Error(r.status); return await r.json() } finally { clearTimeout(k) } }

/* ---- live data ---- */
const CID = {}, T = {}, B = {}, META = {}, SPOT = { btc: [], eth: [] }, busy = {};            // tokens, books, baseline per round, price points
async function tokens(m, s) {
  const k = m + s; if (T[k] || busy[k] > Date.now()) return T[k]; busy[k] = Date.now() + 2500;
  try { const x = (await get(`${GAMMA}/markets?slug=${slug(m, s)}`))[0]; if (x) { const o = JSON.parse(x.outcomes), t = JSON.parse(x.clobTokenIds), u = o.indexOf("Up"); if (u >= 0) { T[k] = [t[u], t[1 - u]]; CID[k] = x.conditionId } } } catch (e) { }
  if (!T[k]) try { const l = await get(`${RAW}live${m === "btc5" ? "" : "_" + m}.json?t=${Date.now()}`), z = [l.round, ...(l.next || [])].find(q => q && q.start === s && q.tokens); if (z) T[k] = z.tokens; if (z && z.ptb) META[k] = { ...META[k], base: z.ptb } } catch (e) { }
  return T[k];
}
const lv = a => (a || []).map(x => [+x.price, +x.size]).filter(x => x[0] > 0 && x[0] < 1 && x[1] > 0);
let bookErr = 0;
async function books(list) {                                                       // [[mkt,start]] -> fresh books, one request
  const w = list.filter(([m, s]) => T[m + s]); if (!w.length) return false;
  const t0 = Date.now();
  const js = await get(`${CLOB}/books`, { method: "POST", ms: 4000, headers: { "Content-Type": "application/json" }, body: JSON.stringify(w.flatMap(([m, s]) => T[m + s].map(t => ({ token_id: t })))) });
  const by = Object.fromEntries(js.map(b => [b.asset_id, b]));
  for (const [m, s] of w) { const [u, d] = T[m + s]; if (!by[u] || !by[d] || (B[m + s] && B[m + s].t0 > t0)) continue; B[m + s] = { t0, at: Date.now(), UP: { asks: lv(by[u].asks), bids: lv(by[u].bids) }, DOWN: { asks: lv(by[d].asks), bids: lv(by[d].bids) } }; const ts = +by[u].timestamp; if (ts > 1e12 && m === mkt() && s === startOf(m)) clock(ts) }
  return true;
}
const LAG = []; function clock(ts) { LAG.push((ts - Date.now()) / 1000); if (LAG.length > 12) LAG.shift(); const x = Math.max(...LAG); if (LAG.length >= 6 || x > 1.5) off = Math.abs(x) > 1.5 ? x : 0 }   // phone clock wrong? follow the exchange's
const best = (m, s, side) => { const b = B[m + s]; if (!b) return {}; const a = b[side].asks.map(x => x[0]), d = b[side].bids.map(x => x[0]); return { ask: a.length ? Math.min(...a) : null, bid: d.length ? Math.max(...d) : null } };
const live = () => { const b = B[mkt() + startOf(mkt())]; return !!b && Date.now() - b.at < 5000 };
let polling = false;
async function poll() {
  if (polling || document.hidden) return; polling = true;
  try {
    const want = new Map([[mkt() + startOf(mkt()), [mkt(), startOf(mkt())]]]);
    for (const o of [...A.orders, ...A.pos]) if (now() < o.end) want.set(o.mkt + o.start, [o.mkt, o.start]);
    await Promise.all([...want.values()].map(([m, s]) => tokens(m, s)));
    if (await books([...want.values()])) bookErr = 0; else bookErr++;
    let hit = 0; for (const [m, s] of want.values()) if (B[m + s]) for (const sd of ["UP", "DOWN"]) for (const f of Demo.onBook(A, m, s, sd, B[m + s][sd], now())) { hit++; toast(`Limit order bhar gaya: ${usd(f.shares, 1)} ${sd === "UP" ? "Up" : "Down"} @ ${ct(f.order.price)}`) }
    if (hit) { save(); lists() }
  } catch (e) { bookErr++ } finally { polling = false }
}
async function rounds(m, ss) { const q = ss.map(s => "slug=" + slug(m, s)).join("&"), js = await get(`${GAMMA}/events?${q}&_=${Date.now()}`); return Object.fromEntries(js.map(e => [+e.slug.split("-").pop(), e])) }
function result(e) { const k = e && e.markets && e.markets[0]; if (!k || !k.closed) return null; const o = JSON.parse(k.outcomes), p = JSON.parse(k.outcomePrices).map(Number), u = p[o.indexOf("Up")]; return u > .99 ? { win: "UP" } : u < .01 ? { win: "DOWN" } : Math.abs(u - .5) < .001 ? { void: true } : null }
const PAST = {};
async function meta() {                                                            // baseline of this round + last results
  const m = mkt(), P = sec(m), s = startOf(m), k = m + s; const h = PAST[m] || (PAST[m] = {});
  const need = Array.from({ length: 8 }, (_, i) => s - (i + 1) * P).filter(x => !h[x]); const have = META[k] && META[k].base;
  if (have && !need.length) return;
  try { const r = await rounds(m, [s, ...need]);
    for (const x of need) { const z = result(r[x]); if (z) h[x] = z.win || "V" }
    const a = r[s] && r[s].eventMetadata, b = r[s - P] && r[s - P].eventMetadata, v = (a && a.priceToBeat) ?? (b && b.finalPrice); if (v != null) META[k] = { ...META[k], base: +v } } catch (e) { }
  if (!(META[k] && META[k].base) && now() - s > 45) try { const l = await get(`${RAW}live${m === "btc5" ? "" : "_" + m}.json?t=${Date.now()}`); if (l.round && l.round.start === s && l.round.ptb) META[k] = { ...META[k], base: l.round.ptb } } catch (e) { }
  past();
}
async function settle() {
  const due = {}; for (const p of A.pos) if (now() > p.end + 4) (due[p.mkt] ||= new Set()).add(p.start);
  if (Demo.expire(A, now())) { save(); lists() }
  for (const m in due) { const ss = [...due[m]].slice(0, 20); let r = {}; try { r = await rounds(m, ss) } catch (e) { }
    for (const s of ss) { let z = result(r[s]);
      if (!z && now() > s + sec(m) + 240) try { const q = (await get(`${RAW}results${m === "btc5" ? "" : "_" + m}.json?t=${Date.now()}`, { ms: 15000 })).recent.find(x => x.start === s && x.result); if (q) z = { win: q.result } } catch (e) { }
      if (!z) continue; const e = r[s] && r[s].eventMetadata || {};
      const d = Demo.settle(A, m, s, z, now(), { base: e.priceToBeat != null ? +e.priceToBeat : undefined, final: e.finalPrice != null ? +e.finalPrice : undefined });
      if (d.length) { const p = d.reduce((a, x) => a + x.pnl, 0); save(); lists(); toast(`${nm(m)} round: ${z.void ? "cancel hua" : z.win === "UP" ? "Up jeeta" : "Down jeeta"}. Aap: ${sg(p)} USDT`) } } }
}
/* USD price: Coinbase stream, Binance if it is silent */
function add(c, p, t = now()) { const a = SPOT[c], l = a[a.length - 1]; if (l && t - l[0] < .9) l[1] = p; else a.push([t, p]); while (a.length && a[0][0] < t - 3700) a.shift() }
let cbAt = 0; (function feed() { let w; try { w = new WebSocket("wss://ws-feed.exchange.coinbase.com") } catch (e) { return }
  w.onopen = () => w.send(JSON.stringify({ type: "subscribe", product_ids: ["BTC-USD", "ETH-USD"], channels: ["ticker"] }));
  w.onmessage = e => { const d = JSON.parse(e.data); if (d.type === "ticker" && d.best_bid) { cbAt = Date.now(); add(d.product_id.slice(0, 3).toLowerCase(), (+d.best_bid + +d.best_ask) / 2) } }; w.onclose = () => setTimeout(feed, 3000) })();
setInterval(async () => { if (Date.now() - cbAt < 6000 || document.hidden) return; try { for (const x of await get('https://data-api.binance.vision/api/v3/ticker/price?symbols=["BTCUSDT","ETHUSDT"]')) add(x.symbol.slice(0, 3).toLowerCase(), +x.price) } catch (e) { } }, 3000);
async function backfill(c) { try { const js = await get(`https://api.exchange.coinbase.com/products/${c.toUpperCase()}-USD/candles?granularity=60&_=${Date.now()}`), f = SPOT[c].length ? SPOT[c][0][0] : 1e12; SPOT[c] = [...js.reverse().map(x => [x[0] + 60, x[4]]).filter(x => x[0] < f && x[0] > now() - 3700 && x[0] <= now()), ...SPOT[c]] } catch (e) { } }

/* ---- drawing ---- */
function spot() { const a = SPOT[U.coin], l = a[a.length - 1]; return l && now() - l[0] < 15 ? l[1] : null }
function baseline() { const m = mkt(), s = startOf(m), k = META[m + s]; if (k && k.base) return [k.base, true]; const w = SPOT[U.coin].filter(x => x[0] >= s - 61 && x[0] <= s + 1); return w.length ? [w.reduce((a, x) => a + x[1], 0) / w.length, false] : [null, false] }
/* real trades of this round, shown as they come in */
const SEEN = new Set(); let tapeK = "", tapeN = 0, tapeBusy = false;
async function tape() {
  const k = mkt() + startOf(mkt()); if (tapeBusy || document.hidden || U.tab !== "Trade" || !CID[k]) return; tapeBusy = true;
  try { const js = (await get(`https://data-api.polymarket.com/v2/trades?condition=${CID[k]}&limit=30&_=${Date.now()}`, { ms: 4000 })).data, first = tapeK !== k; if (first) { tapeK = k; SEEN.clear(); $("tape").replaceChildren() }
    const fresh = js.filter(x => { const id = x.transaction_hash + x.token_id + x.size + x.price; if (SEEN.has(id)) return false; SEEN.add(id); return true }).slice(0, 8).reverse();
    for (const x of fresh) { const up = (x.outcome === "Up") === (x.side === "BUY"), v = x.size * x.price; if (v < 1) continue; tapeN++; $("tape").append(el("div", up ? "up" : "down", "$+" + Math.round(v).toLocaleString("en-US"))) } while ($("tape").children.length > 8) $("tape").firstChild.remove() } catch (e) { } finally { tapeBusy = false }
}
const VIEW = {};
function chart() {
  const c = $("cv"), r = devicePixelRatio || 1, W = c.clientWidth, H = c.clientHeight; if (!W) return; if (c.width !== Math.round(W * r)) { c.width = Math.round(W * r); c.height = Math.round(H * r) }
  const g = c.getContext("2d"), css = getComputedStyle(document.documentElement), v = n => css.getPropertyValue(n).trim(), R = W - 74, bot = H - 24, span = { live: 30, "5m": 300, "15m": 900, "1h": 3600 }[U.rng], t1 = now(), t0 = t1 - span; g.setTransform(r, 0, 0, r, 0, 0); g.clearRect(0, 0, W, H);
  const all = SPOT[U.coin]; let i0 = all.findIndex(x => x[0] >= t0); if (i0 < 0) return; i0 = Math.max(0, i0 - 1); const pts = all.slice(i0); if (!pts.length) return; const cur = pts[pts.length - 1][1], [b] = baseline();
  let lo = Math.min(...pts.map(x => x[1])), hi = Math.max(...pts.map(x => x[1])); const pd = Math.max((hi - lo) * .35, cur * .00003); lo -= pd; hi += pd; const key = U.coin + U.rng, q = VIEW[key]; if (q && U.rng === "live" && t1 - q.t < 2) { lo = q.lo + (lo - q.lo) * .12; hi = q.hi + (hi - q.hi) * .12 } VIEW[key] = { lo, hi, t: t1 };
  const X = t => (t - t0) / span * R, Y = p => bot - 12 - (p - lo) / (hi - lo) * (bot - 34); g.font = "11px Archivo, sans-serif"; g.textBaseline = "middle"; const pf = p => "$" + usd(p);
  for (const f of [.1, .5, .9]) { const p = lo + (hi - lo) * f, y = Y(p); g.strokeStyle = v("--line"); g.lineWidth = 1; g.setLineDash([4, 5]); g.beginPath(); g.moveTo(0, y); g.lineTo(R, y); g.stroke(); if (Math.abs(y - Y(cur)) > 13) { g.fillStyle = v("--mute"); g.textAlign = "right"; g.fillText(pf(p), W, y) } }
  const step = { live: 10, "5m": 100, "15m": 300, "1h": 1200 }[U.rng]; g.setLineDash([]); g.strokeStyle = v("--line"); g.beginPath(); g.moveTo(0, bot); g.lineTo(R, bot); g.stroke(); g.fillStyle = v("--mute"); g.textAlign = "center"; for (let t = Math.ceil(t0 / step) * step; t < t1; t += step) { const x = X(t); if (x > 26 && x < R - 10) g.fillText(hm(t, U.rng === "live" || U.rng === "5m"), x, H - 9) }
  const yc = Y(cur), cc = b == null || cur > b ? v("--up") : v("--down"); if (b) { g.strokeStyle = cc; g.setLineDash([7, 5]); g.beginPath(); g.moveTo(0, yc); g.lineTo(R, yc); g.stroke(); g.setLineDash([]); g.fillStyle = cc; g.textAlign = "right"; g.fillText(`${cur >= b ? "+" : "−"}${(Math.abs(cur / b - 1) * 100).toFixed(3)}%`, W, yc) }
  const L = pts.map(p => [X(p[0]), Y(p[1])]); L.push([R, yc]); g.save(); g.beginPath(); g.rect(0, 0, R + 16, bot); g.clip(); g.strokeStyle = v("--amber"); g.lineWidth = 2; g.lineJoin = "round"; g.beginPath(); g.moveTo(...L[0]); for (let i = 1; i < L.length - 1; i++) g.quadraticCurveTo(L[i][0], L[i][1], (L[i][0] + L[i + 1][0]) / 2, (L[i][1] + L[i + 1][1]) / 2); g.lineTo(...L[L.length - 1]); g.stroke(); g.restore();
  g.fillStyle = v("--amber"); g.beginPath(); g.arc(R, yc, 4.5, 0, 7); g.fill(); g.strokeStyle = v("--amber"); g.globalAlpha = .55; g.lineWidth = 1.2; g.beginPath(); g.arc(R, yc, 8, 0, 7); g.stroke(); g.globalAlpha = 1;
  if (b) { const y0 = Y(b), y = Math.max(9, Math.min(bot - 9, y0)), tx = `${pf(b)} target${y0 > bot - 9 ? "  ↓" : y0 < 9 ? "  ↑" : ""}`; g.font = "600 12.5px Archivo, sans-serif"; const w = g.measureText(tx).width, m = R / 2; g.strokeStyle = v("--ink"); g.lineWidth = 1; g.beginPath(); g.moveTo(0, y); g.lineTo(m - w / 2 - 8, y); g.moveTo(m + w / 2 + 8, y); g.lineTo(R, y); g.stroke(); g.fillStyle = v("--bg"); g.fillRect(m - w / 2 - 6, y - 8, w + 12, 16); g.fillStyle = v("--ink"); g.textAlign = "center"; g.fillText(tx, m, y) }
}
const pastOf = n => { const h = PAST[mkt()] || {}; return Object.keys(h).map(Number).sort((a, b) => a - b).slice(-n).map(s => [s, h[s]]) };
function past() { $("past").replaceChildren(...pastOf(3).map(([, r]) => el("i", r === "UP" ? "U" : r === "DOWN" ? "D" : "V")), el("span", "", "Past Market")) }
const num = i => { const x = parseFloat($(i).value.replace(/,/g, "")); return isFinite(x) ? x : 0 }, info = () => { const m = mkt(), s = startOf(m), [b, sure] = baseline(); return { mkt: m, start: s, end: s + sec(m), side: U.side, base: sure ? b : null, now: now() } };
function quick() {
  const b = B[mkt() + startOf(mkt())], ok = live(), f = 1 + A.fee / 100;
  if ($("q").children.length !== 3) $("q").replaceChildren(...[0, 1, 2].map(i => { const x = el("button"); x.type = "button"; x.append(el("b"), el("span")); x.lastChild.append("Est Payout ", el("em")); x.onclick = () => ask(U.q[i]); return x }));
  U.q.forEach((a, i) => { const x = $("q").children[i], w = ok ? Demo.walk(b[U.side].asks, { value: a / f }, null, true) : null, e = x.querySelector("em"); x.firstChild.textContent = "$" + a.toLocaleString("en-US"); e.textContent = w && w.shares ? usd(w.shares) : "—"; e.className = w && w.shares && w.shares < a ? "down" : ""; x.disabled = !ok || a > A.cash || sending });
}
function summary() {
  const m = mkt(), s = startOf(m), b = B[m + s], ok = live(), buy = U.bs === "buy", L = [], x = num("iA"), f = A.fee / 100, own = Demo.held(A, info()) - Demo.reserved(A, info());
  if (ok) { const bk = b[U.side];
    if (U.ot !== "limit") { const w = Demo.walk(buy ? bk.asks : bk.bids, buy ? { value: x / (1 + f) } : { shares: x }, null, buy), fee = w.value * f;
      L.push(["Ausat price", ct(w.avg)], [buy ? "Shares" : "Milenge (fee se pehle)", buy ? usd(w.shares) : usd(w.value) + " USDT"], [`Fee (${A.fee}%)`, usd(fee) + " USDT"]);
      if (buy) L.push(["Est Payout", usd(w.shares) + " USDT"], ["Faida / Nuqsan", `${sg(w.shares - w.value - fee)} / ${sg(-(w.value + fee))}`]); else L.push(["Haath mein aayega", usd(w.value - fee) + " USDT"]) }
    else { const p = num("iP") / 100, w = Demo.walk(buy ? bk.asks : bk.bids, { shares: x }, p, buy), rest = Math.max(0, x - w.shares), fee = w.value * f, cost = w.value + rest * p;
      L.push(["Foran bharega", usd(w.shares) + " shares"], ["Intezar karega", usd(rest) + " shares"], ["Fee", usd(fee) + " USDT"]); if (buy) L.push(["Kul lagega", usd(cost + fee) + " USDT"], ["Jeetne par faida", sg(x - cost - fee)]); else L.push(["Haath mein aayega", usd(cost - fee) + " USDT"]) } }
  let w0 = ""; if (ok && buy && x > 0 && U.ot !== "limit") { const w = Demo.walk(b[U.side].asks, { value: x / (1 + f) }, null, true); if (w.avg && w.shares <= w.value * (1 + f)) w0 = "Is price pe jeet kar bhi nuqsan hoga: fee faide se zyada hai." }
  $("bad").hidden = !w0; $("bad").textContent = w0;
  if (!buy) L.unshift(["Aap ke paas", usd(own) + " shares"]);
  $("sum").replaceChildren(...L.flatMap(([a, c]) => [el("dt", "", a), el("dd", "", c)]));
  $("go").disabled = !ok || !(x > 0) || (!buy && !(own > 0)) || sending; $("go").style.setProperty("--c", `var(--${U.side === "UP" ? "up" : "down"})`);
  $("goT").textContent = sending ? "Bhej raha hoon…" : `Slide: ${buy ? "Buy" : "Sell"} ${U.side === "UP" ? "Up" : "Down"}`;
}
function lists() {
  $("cash").textContent = usd(A.cash); $("rs").textContent = "Reset"; const act = A.pos.map(p => { const run = now() < p.end, q = best(p.mkt, p.start, p.side), v = run && q.bid != null ? p.shares * q.bid : null, d = el("div", "row"), t = el("div", "t"); t.append(el("span", p.side === "UP" ? "up" : "down", `${nm(p.mkt)} · ${p.side === "UP" ? "Up" : "Down"}`), el("span", v == null ? "mute" : v - p.cost >= 0 ? "up" : "down", v == null ? (run ? "—" : "Nateeje ka intezar") : sg(v - p.cost)));
    const a = el("div", "d"), b = el("div", "d"); a.append(el("span", "", `${usd(p.shares)} shares, lagat ${usd(p.cost)}`), el("span", "", run ? `ab ${ct(q.bid)}` : "")); const lf = Math.max(0, Math.floor(p.end - now())); b.append(el("span", "", `${hm(p.start)} – ${hm(p.end)}`), el("span", "", run ? `${Math.floor(lf / 60)}:${String(lf % 60).padStart(2, "0")} baqi` : `jeet par ${usd(p.shares)}`)); d.append(t, a, b);
    if (run) { const c = el("button", "", "Abhi bech dein"); c.type = "button"; c.onclick = () => sellSheet(p); d.append(c) } return d });
  $("open").replaceChildren(...(act.length ? act : [el("p", "empty", "Koi khuli position nahi.")]));
  $("ords").replaceChildren(...(A.orders.length ? [el("h3", "", "Limit orders intezar mein")] : []), ...A.orders.map(o => { const d = el("div", "row"), t = el("div", "t"); t.append(el("span", o.side === "UP" ? "up" : "down", `${o.buy ? "Buy" : "Sell"} ${o.side === "UP" ? "Up" : "Down"} @ ${ct(o.price)}`), el("span", "", `${usd(o.left)} baqi`)); const a = el("div", "d"); a.append(el("span", "", `${nm(o.mkt)}, ${hm(o.start)}`)); const c = el("button", "", "Cancel"); c.type = "button"; c.onclick = () => { Demo.cancel(A, o.id); save(); paint() }; d.append(t, a, c); return d }));
  if (U.tab !== "Port") return; const s = Demo.stats(A), eq = Demo.equity(A, p => now() < p.end ? best(p.mkt, p.start, p.side).bid : null);
  $("st").replaceChildren(...[[usd(eq), "Kul raqam (USDT)", ""], [sg(s.pnl), "Mukammal trades ka nateeja", s.pnl > 0 ? "up" : s.pnl < 0 ? "down" : ""], [s.n ? Math.round(100 * s.rate) + "%" : "—", `Jeet (${s.w} / ${s.n})`, ""], [usd(s.fees), "Fee mein gaya", ""]].map(([b, t, c]) => { const d = el("div"); d.append(el("b", c, b), el("span", "", t)); return d }));
  $("hist").replaceChildren(...(A.hist.length ? A.hist.slice(0, 100).map(h => { const d = el("div", "row"), t = el("div", "t"), a = el("div", "d"), b = el("div", "d"); t.append(el("span", h.side === "UP" ? "up" : "down", `${nm(h.mkt)} · ${h.side === "UP" ? "Up" : "Down"}`), el("span", h.pnl >= 0 ? "up" : "down", sg(h.pnl))); a.append(el("span", "", `${usd(h.shares)} shares, lagat ${usd(h.spent)}`), el("span", "", h.res === "SOLD" ? "Pehle bech diya" : h.res === "VOID" ? "Cancel" : `${h.res === "UP" ? "Up" : "Down"} jeeta`)); b.append(el("span", "", new Date(h.start * 1000).toLocaleDateString("en-GB", { timeZone: "Asia/Karachi", day: "numeric", month: "short" }) + ", " + hm(h.start)), el("span", "", h.base && h.final ? `${usd(h.base)} → ${usd(h.final)}` : "")); d.append(t, a, b); return d }) : [el("p", "empty", "Pehla trade lagayein, nateeja yahan aayega.")]));
}
function controls() {
  for (const k of ["coin", "tf", "bs", "rng"]) for (const b of $(k).children) b.setAttribute("aria-pressed", b.dataset.v === U[k]); $("bU").setAttribute("aria-pressed", U.side === "UP"); $("bD").setAttribute("aria-pressed", U.side === "DOWN");
  const qk = U.ot === "quick", sh = U.ot === "limit" || U.bs === "sell"; $("quick").hidden = !qk; $("tick").hidden = qk; $("cfl").hidden = !qk; $("cf").setAttribute("aria-checked", U.conf); $("modeT").textContent = { quick: "Quick Order", market: "Market order", limit: "Limit order" }[U.ot]; $("fP").hidden = U.ot !== "limit"; $("lA").textContent = sh ? "Shares" : "Amount"; $("uA").textContent = sh ? "" : "USDT"; $("tape").hidden = U.rng !== "live";
  const c = U.bs === "sell" ? [["25%", .25], ["50%", .5], ["75%", .75], ["100%", 1]] : sh ? [["10", 10], ["50", 50], ["100", 100], ["Max", "max"]] : [["10", 10], ["50", 50], ["100", 100], ["Max", "max"]];
  $("chips").replaceChildren(...c.map(([t, v]) => { const b = el("button", "", t); b.type = "button"; b.onclick = () => { const f = 1 + A.fee / 100, fl = x => String(Math.max(0, Math.floor(x * 100) / 100)); $("iA").value = U.bs === "sell" ? fl((Demo.held(A, info()) - Demo.reserved(A, info())) * v) : v === "max" ? (sh ? fl(Math.min(10000, A.cash / f / Math.max(.001, num("iP") / 100))) : fl(A.cash)) : String(v); summary() }; return b })); saveUI();
}
function setLimit() { const q = best(mkt(), startOf(mkt()), U.side), p = U.bs === "buy" ? q.bid : q.ask; if (p) $("iP").value = String(Math.round(p * 1000) / 10) }
let lastS = 0, SH = null;
/* bottom sheet: body nodes, live(): called on every repaint while open */
function sheet(title, body, live, round) { const d = $("dlg"); if (d.open) d.close(); $("dT").textContent = title; $("dB").replaceChildren(...body); if (round) d.dataset.round = 1; else delete d.dataset.round; SH = live || null; if (SH) SH(); d.showModal() }
const btn = (t, f, c) => { const b = el("button", "btn" + (c ? " go" : ""), t); b.type = "button"; if (c && c !== true) b.style.setProperty("--c", `var(--${c})`); b.onclick = f; return b }, shut = () => $("dlg").close(), dlist = L => L.flatMap(([a, c]) => [el("dt", "", a), el("dd", "", c)]);
$("dlg").addEventListener("close", () => SH = null); $("dlg").addEventListener("click", e => { if (e.target === $("dlg")) shut() });
function ask(a) {
  const M = info(), side = U.side, go = () => { shut(); submit({ M, side, buy: true, ot: "market", x: a }) }; if (!U.conf) return go();
  const dl = el("dl"), w0 = el("div", "warn", "Is price pe jeet kar bhi nuqsan hoga: fee faide se zyada hai."), ok = btn(`$${a} ka ${side === "UP" ? "Up" : "Down"} khareedein`, go, side === "UP" ? "up" : "down");
  sheet(`${nm(M.mkt)} · ${side === "UP" ? "Up" : "Down"}`, [dl, w0, ok, btn("Cancel", shut)], () => { const b = B[M.mkt + M.start], lv = live() && b, f = A.fee / 100, w = lv ? Demo.walk(b[side].asks, { value: a / (1 + f) }, null, true) : {}; ok.disabled = !lv; w0.hidden = !(w.shares && w.shares <= a); dl.replaceChildren(...dlist([["Amount", usd(a) + " USDT"], ["Ausat price", ct(w.avg)], [`Fee (${A.fee}%), amount mein shamil`, usd(lv ? w.value * f : null)], ["Shares", usd(w.shares)], ["Est Payout", usd(w.shares) + " USDT"]])) }, true);
}
function sellSheet(p) {
  let part = 1; const dl = el("dl"), ch = el("div", "chips"), name = p.side === "UP" ? "Up" : "Down", amt = () => Math.floor((Demo.held(A, p) - Demo.reserved(A, p)) * part * 1e6) / 1e6, ok = btn("Abhi bech dein", () => { const x = amt(); shut(); submit({ M: { mkt: p.mkt, start: p.start, end: p.end, base: p.base }, side: p.side, buy: false, ot: "market", x }) }, true);
  for (const [t, v] of [["25%", .25], ["50%", .5], ["75%", .75], ["100%", 1]]) { const b = el("button", "", t); b.type = "button"; b.onclick = () => { part = v; SH() }; b.dataset.v = v; ch.append(b) }
  sheet(`${nm(p.mkt)} · ${name} bechein`, [ch, dl, ok, btn("Cancel", shut)], () => { if (now() >= p.end || !A.pos.includes(p)) return shut(); for (const b of ch.children) b.setAttribute("aria-pressed", +b.dataset.v === part); const b = B[p.mkt + p.start], lv = b && Date.now() - b.at < 5000, w = lv ? Demo.walk(b[p.side].bids, { shares: amt() }, null, false) : {}, net = lv ? w.value * (1 - A.fee / 100) : null, c = p.cost * amt() / p.shares; ok.disabled = !lv || !w.shares; dl.replaceChildren(...dlist([["Shares", usd(amt())], ["Ausat price", ct(w.avg)], [`Fee (${A.fee}%)`, usd(lv ? w.value * A.fee / 100 : null)], ["Haath mein aayega", usd(net) + " USDT"], ["Faida / Nuqsan", net == null ? "—" : sg(net - c)]])) });
}
function resetSheet() {
  const f = el("div", "fld"), l = el("label", "", "Naya balance"), i = el("input"); i.id = "nb"; l.htmlFor = "nb"; i.inputMode = "decimal"; i.value = A.start; f.append(l, i, el("em", "", "USDT")); const val = () => { const x = parseFloat(i.value.replace(/,/g, "")); if (x >= 1 && x <= 1e6) return x; toast("Balance 1 se 1,000,000 ke darmiyan rakhein"); return null }, fin = t => { save(); shut(); paint(); toast(t) };
  sheet("Balance reset", [el("p", "", (A.pos.length || A.orders.length ? "Khuli positions aur orders bhi khatam ho jayenge. " : "") + "Kitne USDT se shuru karna hai?"), f, btn("Balance reset karein", () => { const x = val(); if (x) { Demo.resetBalance(A, x); fin("Balance reset ho gaya") } }, true), btn("Balance aur purana record, dono mitayein", () => { const x = val(); if (x) { A = Demo.fresh(x, A.fee); fin("Naya demo account shuru") } }), btn("Cancel", shut)]);
}
function paint() {
  const m = mkt(), P = sec(m), s = startOf(m), l = Math.max(0, s + P - now()); if (lastS && lastS !== m + s && lastS.startsWith(m)) { if ($("dlg").open && $("dlg").dataset.round) { $("dlg").close(); toast("Round khatam ho gaya, order nahi laga") } if (U.bs === "sell") { U.bs = "buy"; controls() } meta() } lastS = m + s;
  const p = spot(), [b, sure] = baseline(), ok = live(); $("ttl").textContent = `${U.coin.toUpperCase()} ${U.tf}min · ${b ? (sure ? "" : "~") + "$" + usd(b) : "…"} target`; $("when").textContent = sure || !b ? hm(s) : "andaza, official aa raha hai"; $("clkT").textContent = `${String(Math.floor(l / 60)).padStart(2, "0")}:${String(Math.floor(l % 60)).padStart(2, "0")}`; $("clk").classList.toggle("hot", l <= 30); $("lv").textContent = ok ? "Live" : "Connect ho raha hai"; $("lv").classList.toggle("off", !ok);
  $("base").textContent = b ? "$" + usd(b) : "—"; $("now").textContent = p ? "$" + usd(p) : "—"; $("gap").textContent = p && b ? `${p >= b ? "+" : "−"}$${usd(Math.abs(p - b))} (${p >= b ? "+" : "−"}${(Math.abs(p / b - 1) * 100).toFixed(3)}%)` : "\u00a0";
  const u = ok ? best(m, s, "UP") : {}, d = ok ? best(m, s, "DOWN") : {}; for (const [i, n, q] of [["bU", "Up", u], ["bD", "Down", d]]) { $(i).firstChild.textContent = `${n} ${pct(q.ask)}`; $(i).lastChild.textContent = q.ask ? `${1 / q.ask >= 100 ? Math.round(1 / q.ask) : usd(1 / q.ask)}x` : "" }
  const bad = !ok && bookErr > 3; $("net").hidden = !bad; if (bad) $("net").textContent = "Live order book nahi mil rahi, is liye trading ruki hui hai. Internet check karein. Agar ye rahe to mujhe chat mein batayein.";
  if ($("obd").open) { const k = B[m + s], t = el("tr"); ["Up: price", "shares", "Down: price", "shares"].forEach(x => t.append(el("th", "", x))); const R = [t]; if (ok) { const top = (sd, buy) => [...k[sd][buy ? "bids" : "asks"]].sort((x, y) => buy ? y[0] - x[0] : x[0] - y[0]).slice(0, 5); for (const z of [false, true]) { const a = top("UP", z), c = top("DOWN", z); if (!z) { a.reverse(); c.reverse() } for (let i = 0; i < Math.max(a.length, c.length); i++) { const r = el("tr"); for (const q of [a[i], c[i]]) r.append(el("td", z ? "up" : "down", q ? ct(q[0]) : ""), el("td", "", q ? usd(q[1], 0) : "")); R.push(r) } } } $("ob").replaceChildren(...R) }
  quick(); if (U.ot !== "quick") summary(); lists(); if (SH) SH(); if (U.rng !== "live") chart();
}
/* ---- order ---- */
let sending = false;
async function submit(o) {
  if (sending) return; sending = true; const own = o; o = o || { buy: U.bs === "buy", M: info(), side: U.side, ot: U.ot, x: num("iA"), pr: num("iP") / 100 }; const { buy, M, side, ot, x, pr } = o; quick(); if (U.ot !== "quick") summary();
  try { await tokens(M.mkt, M.start); if (!await books([[M.mkt, M.start]])) throw 0; const b = B[M.mkt + M.start]; if (Date.now() - b.at > 3000) throw 0;                    // price is read again AFTER the slide, like a real order
    const z = { ...M, side, now: now() }, r = ot === "market" ? Demo.market(A, z, buy, x, b[side]) : Demo.limit(A, z, buy, pr, x, b[side]); if (!r.ok) toast(r.why); else { save(); const n = side === "UP" ? "Up" : "Down"; toast(ot === "limit" && r.rest ? (r.shares ? `${usd(r.shares, 1)} foran bhare, ${usd(r.rest, 1)} intezar mein` : "Limit order lag gaya, intezar mein hai") : `${buy ? "Khareeda" : "Becha"}: ${usd(r.shares, 1)} ${n} @ ${ct(r.avg)}${r.partial ? " (poora nahi bhara)" : ""}`); if (!buy && !own) { U.bs = "buy"; $("iA").value = "10"; controls() } }
  } catch (e) { toast("Order nahi laga: live book nahi mili. Dobara koshish karein.") } finally { sending = false; paint() }
}
(function () { const g = $("go"), k = g.querySelector("i"); let x0 = null, dx = 0, done = false; const mv = v => { dx = Math.max(0, Math.min(g.clientWidth - 52, v)); k.style.transform = `translateX(${dx}px)` };
  g.addEventListener("pointerdown", e => { if (g.disabled) return; x0 = e.clientX; done = false; try { g.setPointerCapture(e.pointerId) } catch (z) { } }); g.addEventListener("pointermove", e => { if (x0 != null) mv(e.clientX - x0) });
  const end = c => () => { if (x0 == null) return; const y = dx > (g.clientWidth - 52) * .8; x0 = null; mv(0); if (y && c) { done = true; submit() } }; g.addEventListener("pointerup", end(true)); g.addEventListener("pointercancel", end(false));
  g.addEventListener("click", e => { if (e.detail === 0) submit(); else if (!done) toast("Order lagane ke liye button ko daayein taraf slide karein") }) })();
for (const [i, k] of [["coin", "coin"], ["tf", "tf"], ["bs", "bs"], ["rng", "rng"]]) $(i).addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; const o = U[k]; U[k] = b.dataset.v; if (o !== U[k]) { if (k === "bs") $("iA").value = U.bs === "buy" ? "10" : String(Math.floor(Math.max(0, Demo.held(A, info()) - Demo.reserved(A, info())) * 100) / 100); if (k === "rng") chart(); else if (k === "bs") setLimit(); else { bookErr = 0; past(); meta(); poll().then(() => { setLimit(); paint() }) } } controls(); paint() });
for (const [i, s] of [["bU", "UP"], ["bD", "DOWN"]]) $(i).onclick = () => { U.side = s; if (U.bs === "sell") $("iA").value = String(Math.floor(Math.max(0, Demo.held(A, info()) - Demo.reserved(A, info())) * 100) / 100); setLimit(); controls(); paint() };
$("iA").oninput = $("iP").oninput = summary; $("iA").onfocus = $("iP").onfocus = e => e.target.select();
document.querySelector("nav.foot").addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; U.tab = b.dataset.t; for (const x of e.currentTarget.children) x === b ? x.setAttribute("aria-current", "page") : x.removeAttribute("aria-current"); for (const t of ["Trade", "Port", "Help"]) $("v" + t).hidden = t !== U.tab; scrollTo(0, 0); paint() });
$("sF").value = A.fee;
$("saveF").onclick = () => { const f = num("sF"); if (f < 0 || f > 20) return toast("Fee 0 se 20% ke darmiyan rakhein"); A.fee = f; save(); paint(); toast("Fee save ho gayi") };
$("rs").onclick = $("rs2").onclick = resetSheet;
$("cf").onclick = () => { U.conf = !U.conf; controls(); toast(U.conf ? "Order se pehle poocha jayega" : "Ab ek hi tap mein order lagega") };
$("mode").onclick = () => sheet("Order ki qisam", [["quick", "Quick Order"], ["market", "Market order"], ["limit", "Limit order"]].map(([k, t]) => btn(t, () => { U.ot = k; U.bs = "buy"; $("iA").value = "10"; shut(); setLimit(); controls(); paint() }, U.ot === k)));
$("qe").onclick = () => { const F = U.q.map((v, i) => { const f = el("div", "fld"), l = el("label", "", `Raqam ${i + 1}`), n = el("input"); n.id = "qa" + i; l.htmlFor = n.id; n.inputMode = "decimal"; n.value = v; f.append(l, n, el("em", "", "USDT")); return f }); sheet("Quick Order ki raqam", [...F, btn("Save karein", () => { const v = [0, 1, 2].map(i => num("qa" + i)); if (v.some(x => !(x >= 1 && x <= 1e5))) return toast("Har raqam 1 se 100,000 ke darmiyan ho"); U.q = v; saveUI(); shut(); paint() }, true), btn("Cancel", shut)]) };
$("past").onclick = () => sheet("Pichle nateeje", [...pastOf(8).reverse().map(([s, r]) => { const d = el("div", "ln"); d.append(el("span", "", `${hm(s)} – ${hm(s + sec(mkt()))}`), el("b", r === "UP" ? "up" : r === "DOWN" ? "down" : "mute", r === "UP" ? "Up" : r === "DOWN" ? "Down" : "Cancel")); return d }), btn("Band karein", shut)]);
$("copy").onclick = async () => { const x = ["round,market,side,shares,avg_with_fee,spent,fees,got,pnl,result", ...A.hist.map(h => [new Date(h.start * 1000).toISOString(), h.mkt, h.side, h.shares, h.avg, h.spent, h.fees, h.got, h.pnl, h.res].join())].join("\n"); try { await navigator.clipboard.writeText(x); toast("Copy ho gaya, chat mein paste kar dein") } catch (e) { toast("Copy nahi ho saka") } };
$("iA").value = "10"; controls(); paint();
for (const c of ["btc", "eth"]) backfill(c); poll().then(() => { setLimit(); paint() }); meta(); settle();
setInterval(() => { if (!document.hidden) paint() }, 500); setInterval(poll, 1000); setInterval(tape, 2500); setInterval(() => { if (!document.hidden && U.tab === "Trade" && U.rng === "live") chart() }, 80); setInterval(meta, 7000); setInterval(settle, 5000);
setInterval(() => { if (!document.hidden) { const m = mkt(), n = startOf(m) + sec(m); if (n - now() < 40) tokens(m, n) } }, 5000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) { SPOT.btc = []; SPOT.eth = []; backfill("btc"); backfill("eth"); poll(); meta(); settle() } });
