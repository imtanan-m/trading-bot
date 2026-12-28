"use strict";
const $ = i => document.getElementById(i), KEY = "pd_demo_v1", GAMMA = "https://gamma-api.polymarket.com", CLOB = "https://clob.polymarket.com", RAW = "https://raw.githubusercontent.com/imtanan-m/trading-bot/pred-live/";
let A; const load = () => { try { const x = JSON.parse(localStorage.getItem(KEY)); if (x && x.v === 1) return x } catch (e) { } return Demo.fresh() }, save = () => { try { localStorage.setItem(KEY, JSON.stringify(A)) } catch (e) { toast("Phone ne record save nahi hone diya") } };
A = load(); window.addEventListener("storage", e => { if (e.key === KEY) { A = load(); paint() } });
const U = { coin: "btc", tf: "5", side: "UP", bs: "buy", ot: "market", tab: "Trade" }; try { Object.assign(U, JSON.parse(localStorage.getItem("pd_demo_ui") || "{}"), { tab: "Trade", bs: "buy" }) } catch (e) { }
const saveUI = () => { try { localStorage.setItem("pd_demo_ui", JSON.stringify(U)) } catch (e) { } };
let off = 0; const now = () => Date.now() / 1000 + off, mkt = () => U.coin + U.tf, sec = m => m.endsWith("15") ? 900 : 300, startOf = (m, t = now()) => Math.floor(t / sec(m)) * sec(m), slug = (m, s) => `${m.replace(/\d+$/, "")}-updown-${m.match(/\d+$/)[0]}m-${s}`;
const usd = (x, n = 2) => x == null ? "—" : x.toLocaleString("en-US", { minimumFractionDigits: n, maximumFractionDigits: n }), sg = x => (x > 0 ? "+" : x < 0 ? "−" : "") + usd(Math.abs(x)), ct = p => p == null ? "—" : Math.round(p * 1000) / 10 + "¢", hm = t => new Date(t * 1000).toLocaleTimeString("en-US", { timeZone: "Asia/Karachi", hour: "numeric", minute: "2-digit" }), nm = m => `${m.slice(0, 3).toUpperCase()} ${m.match(/\d+$/)[0]} min`;
const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e };
let tt; function toast(x) { $("toast").textContent = x; $("toast").classList.add("on"); clearTimeout(tt); tt = setTimeout(() => $("toast").classList.remove("on"), 4200) }
async function get(u, o = {}) { const c = new AbortController(), k = setTimeout(() => c.abort(), o.ms || 6000); try { const r = await fetch(u, { cache: "no-store", ...o, signal: c.signal }); if (!r.ok) throw Error(r.status); return await r.json() } finally { clearTimeout(k) } }

/* ---- live data ---- */
const T = {}, B = {}, META = {}, SPOT = { btc: [], eth: [] }, busy = {};            // tokens, books, baseline per round, price points
async function tokens(m, s) {
  const k = m + s; if (T[k] || busy[k] > Date.now()) return T[k]; busy[k] = Date.now() + 2500;
  try { const x = (await get(`${GAMMA}/markets?slug=${slug(m, s)}`))[0]; if (x) { const o = JSON.parse(x.outcomes), t = JSON.parse(x.clobTokenIds), u = o.indexOf("Up"); if (u >= 0) T[k] = [t[u], t[1 - u]] } } catch (e) { }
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
function add(c, p, t = now()) { const a = SPOT[c], l = a[a.length - 1]; if (l && t - l[0] < .9) l[1] = p; else a.push([t, p]); while (a.length && a[0][0] < t - 1900) a.shift() }
let cbAt = 0; (function feed() { let w; try { w = new WebSocket("wss://ws-feed.exchange.coinbase.com") } catch (e) { return }
  w.onopen = () => w.send(JSON.stringify({ type: "subscribe", product_ids: ["BTC-USD", "ETH-USD"], channels: ["ticker"] }));
  w.onmessage = e => { const d = JSON.parse(e.data); if (d.type === "ticker" && d.best_bid) { cbAt = Date.now(); add(d.product_id.slice(0, 3).toLowerCase(), (+d.best_bid + +d.best_ask) / 2) } }; w.onclose = () => setTimeout(feed, 3000) })();
setInterval(async () => { if (Date.now() - cbAt < 6000 || document.hidden) return; try { for (const x of await get('https://data-api.binance.vision/api/v3/ticker/price?symbols=["BTCUSDT","ETHUSDT"]')) add(x.symbol.slice(0, 3).toLowerCase(), +x.price) } catch (e) { } }, 3000);
async function backfill(c) { try { const js = await get(`https://api.exchange.coinbase.com/products/${c.toUpperCase()}-USD/candles?granularity=60&_=${Date.now()}`), f = SPOT[c].length ? SPOT[c][0][0] : 1e12; SPOT[c] = [...js.reverse().map(x => [x[0] + 60, x[4]]).filter(x => x[0] < f && x[0] > now() - 1900 && x[0] <= now()), ...SPOT[c]] } catch (e) { } }

/* ---- drawing ---- */
function spot() { const a = SPOT[U.coin], l = a[a.length - 1]; return l && now() - l[0] < 15 ? l[1] : null }
function baseline() { const m = mkt(), s = startOf(m), k = META[m + s]; if (k && k.base) return [k.base, true]; const w = SPOT[U.coin].filter(x => x[0] >= s - 61 && x[0] <= s + 1); return w.length ? [w.reduce((a, x) => a + x[1], 0) / w.length, false] : [null, false] }
function chart() {
  const c = $("cv"), r = devicePixelRatio || 1, W = c.clientWidth, H = c.clientHeight; if (!W) return; if (c.width !== W * r) { c.width = W * r; c.height = H * r } const g = c.getContext("2d"), css = getComputedStyle(document.documentElement), v = n => css.getPropertyValue(n).trim(); g.setTransform(r, 0, 0, r, 0, 0); g.clearRect(0, 0, W, H);
  const m = mkt(), P = sec(m), s = startOf(m), pts = SPOT[U.coin].filter(x => x[0] >= s - P * .15), [b] = baseline(); if (!pts.length) return;
  const ys = pts.map(x => x[1]); if (b) ys.push(b); let lo = Math.min(...ys), hi = Math.max(...ys); const pd = Math.max((hi - lo) * .15, hi * .00008); lo -= pd; hi += pd;
  const t0 = s - P * .15, X = t => (t - t0) / (P * 1.15) * W, Y = p => H - 16 - (p - lo) / (hi - lo) * (H - 24), cur = pts[pts.length - 1][1], col = v(b == null || cur > b ? "--up" : "--down");
  g.fillStyle = v("--grid"); g.globalAlpha = .45; g.fillRect(0, 0, X(s), H - 14); g.globalAlpha = 1; g.font = "11px Archivo, sans-serif"; g.fillStyle = v("--mute"); g.textAlign = "left"; g.fillText(hm(s), X(s) + 2, H - 2); g.textAlign = "right"; g.fillText(hm(s + P), W, H - 2);
  if (b) { g.strokeStyle = v("--mute"); g.setLineDash([5, 4]); g.beginPath(); g.moveTo(0, Y(b)); g.lineTo(W, Y(b)); g.stroke(); g.setLineDash([]); g.fillText("Baseline", W, Y(b) + (cur > b ? 13 : -5)) }
  g.strokeStyle = col; g.lineWidth = 2; g.lineJoin = "round"; g.beginPath(); pts.forEach((p, i) => i ? g.lineTo(X(p[0]), Y(p[1])) : g.moveTo(X(p[0]), Y(p[1]))); g.stroke(); const L = pts[pts.length - 1]; g.fillStyle = col; g.beginPath(); g.arc(X(L[0]), Y(L[1]), 4, 0, 7); g.fill();
}
function past() { const h = PAST[mkt()] || {}, k = Object.keys(h).map(Number).sort((a, b) => a - b).slice(-8); $("past").replaceChildren(...(k.length ? [el("span", "", "Pichle nateeje "), ...k.map(s => { const i = el("i", h[s] === "UP" ? "U" : "D", h[s] === "UP" ? "U" : "D"); i.title = hm(s); return i })] : [])) }
const num = i => { const x = parseFloat($(i).value.replace(/,/g, "")); return isFinite(x) ? x : 0 }, info = () => { const m = mkt(), s = startOf(m), [b, sure] = baseline(); return { mkt: m, start: s, end: s + sec(m), side: U.side, base: sure ? b : null, now: now() } };
function summary() {
  const m = mkt(), s = startOf(m), b = B[m + s], ok = live(), buy = U.bs === "buy", L = [], x = num("iA"), f = A.fee / 100, own = Demo.held(A, info()) - Demo.reserved(A, info());
  if (ok) { const bk = b[U.side];
    if (U.ot === "market") { const w = Demo.walk(buy ? bk.asks : bk.bids, buy ? { value: x } : { shares: x }, null, buy), fee = w.value * f;
      L.push(["Ausat price", ct(w.avg)], [buy ? "Shares" : "Milenge (fee se pehle)", buy ? usd(w.shares) : usd(w.value) + " USDT"], [`Fee (${A.fee}%)`, usd(fee) + " USDT"]);
      if (buy) L.push(["Jeetne par milega", usd(w.shares) + " USDT"], ["Faida / Nuqsan", `${sg(w.shares - w.value - fee)} / ${sg(-(w.value + fee))}`]); else L.push(["Haath mein aayega", usd(w.value - fee) + " USDT"]) }
    else { const p = num("iP") / 100, w = Demo.walk(buy ? bk.asks : bk.bids, { shares: x }, p, buy), rest = Math.max(0, x - w.shares), fee = w.value * f, cost = w.value + rest * p;
      L.push(["Foran bharega", usd(w.shares) + " shares"], ["Intezar karega", usd(rest) + " shares"], ["Fee", usd(fee) + " USDT"]); if (buy) L.push(["Kul lagega", usd(cost + fee) + " USDT"], ["Jeetne par faida", sg(x - cost - fee)]); else L.push(["Haath mein aayega", usd(cost - fee) + " USDT"]) } }
  let w0 = ""; if (ok && buy && x > 0 && U.ot === "market") { const w = Demo.walk(b[U.side].asks, { value: x }, null, true); if (w.avg && w.shares <= w.value * (1 + f)) w0 = "Is price pe jeet kar bhi nuqsan hoga: fee faide se zyada hai." }
  $("bad").hidden = !w0; $("bad").textContent = w0;
  if (!buy) L.unshift(["Aap ke paas", usd(own) + " shares"]);
  $("sum").replaceChildren(...L.flatMap(([a, c]) => [el("dt", "", a), el("dd", "", c)]));
  $("go").disabled = !ok || !(x > 0) || (!buy && !(own > 0)) || sending; $("go").style.setProperty("--c", `var(--${U.side === "UP" ? "up" : "down"})`);
  $("goT").textContent = sending ? "Bhej raha hoon…" : `Slide: ${buy ? "Buy" : "Sell"} ${U.side === "UP" ? "Up" : "Down"}`;
}
function lists() {
  $("cash").textContent = usd(A.cash); const act = A.pos.map(p => { const run = now() < p.end, q = best(p.mkt, p.start, p.side), v = run && q.bid != null ? p.shares * q.bid : null, d = el("div", "row"), t = el("div", "t"); t.append(el("span", p.side === "UP" ? "up" : "down", `${nm(p.mkt)} · ${p.side === "UP" ? "Up" : "Down"}`), el("span", v == null ? "mute" : v - p.cost >= 0 ? "up" : "down", v == null ? (run ? "—" : "Nateeje ka intezar") : sg(v - p.cost)));
    const a = el("div", "d"), b = el("div", "d"); a.append(el("span", "", `${usd(p.shares)} shares, lagat ${usd(p.cost)}`), el("span", "", run ? `ab ${ct(q.bid)}` : "")); const lf = Math.max(0, Math.floor(p.end - now())); b.append(el("span", "", `${hm(p.start)} – ${hm(p.end)}`), el("span", "", run ? `${Math.floor(lf / 60)}:${String(lf % 60).padStart(2, "0")} baqi` : `jeet par ${usd(p.shares)}`)); d.append(t, a, b);
    if (run) { const c = el("button", "", "Abhi bech dein"); c.type = "button"; c.onclick = () => { const x = p.mkt.match(/^(btc|eth)(\d+)$/); Object.assign(U, { coin: x[1], tf: x[2], side: p.side, bs: "sell", ot: "market" }); $("iA").value = String(Math.floor((Demo.held(A, p) - Demo.reserved(A, p)) * 100) / 100); controls(); paint(); $("bs").scrollIntoView({ block: "center" }) }; d.append(c) } return d });
  $("open").replaceChildren(...(act.length ? act : [el("p", "empty", "Koi khuli position nahi.")]));
  $("ords").replaceChildren(...(A.orders.length ? [el("h3", "", "Limit orders intezar mein")] : []), ...A.orders.map(o => { const d = el("div", "row"), t = el("div", "t"); t.append(el("span", o.side === "UP" ? "up" : "down", `${o.buy ? "Buy" : "Sell"} ${o.side === "UP" ? "Up" : "Down"} @ ${ct(o.price)}`), el("span", "", `${usd(o.left)} baqi`)); const a = el("div", "d"); a.append(el("span", "", `${nm(o.mkt)}, ${hm(o.start)}`)); const c = el("button", "", "Cancel"); c.type = "button"; c.onclick = () => { Demo.cancel(A, o.id); save(); paint() }; d.append(t, a, c); return d }));
  if (U.tab !== "Port") return; const s = Demo.stats(A), eq = Demo.equity(A, p => now() < p.end ? best(p.mkt, p.start, p.side).bid : null);
  $("st").replaceChildren(...[[usd(eq), "Kul raqam (USDT)", ""], [sg(s.pnl), "Mukammal trades ka nateeja", s.pnl > 0 ? "up" : s.pnl < 0 ? "down" : ""], [s.n ? Math.round(100 * s.rate) + "%" : "—", `Jeet (${s.w} / ${s.n})`, ""], [usd(s.fees), "Fee mein gaya", ""]].map(([b, t, c]) => { const d = el("div"); d.append(el("b", c, b), el("span", "", t)); return d }));
  $("hist").replaceChildren(...(A.hist.length ? A.hist.slice(0, 100).map(h => { const d = el("div", "row"), t = el("div", "t"), a = el("div", "d"), b = el("div", "d"); t.append(el("span", h.side === "UP" ? "up" : "down", `${nm(h.mkt)} · ${h.side === "UP" ? "Up" : "Down"}`), el("span", h.pnl >= 0 ? "up" : "down", sg(h.pnl))); a.append(el("span", "", `${usd(h.shares)} shares, lagat ${usd(h.spent)}`), el("span", "", h.res === "SOLD" ? "Pehle bech diya" : h.res === "VOID" ? "Cancel" : `${h.res === "UP" ? "Up" : "Down"} jeeta`)); b.append(el("span", "", new Date(h.start * 1000).toLocaleDateString("en-GB", { timeZone: "Asia/Karachi", day: "numeric", month: "short" }) + ", " + hm(h.start)), el("span", "", h.base && h.final ? `${usd(h.base)} → ${usd(h.final)}` : "")); d.append(t, a, b); return d }) : [el("p", "empty", "Pehla trade lagayein, nateeja yahan aayega.")]));
}
function controls() {
  for (const [i, k] of [["coin", "coin"], ["tf", "tf"], ["bs", "bs"], ["ot", "ot"]]) for (const b of $(i).children) b.setAttribute("aria-pressed", b.dataset.v === U[k]); $("bU").setAttribute("aria-pressed", U.side === "UP"); $("bD").setAttribute("aria-pressed", U.side === "DOWN");
  const sh = U.ot === "limit" || U.bs === "sell"; $("fP").hidden = U.ot !== "limit"; $("lA").textContent = sh ? "Shares" : "Amount"; $("uA").textContent = sh ? "" : "USDT";
  const c = U.bs === "sell" ? [["25%", .25], ["50%", .5], ["75%", .75], ["100%", 1]] : sh ? [["10", 10], ["50", 50], ["100", 100], ["Max", "max"]] : [["10", 10], ["50", 50], ["100", 100], ["Max", "max"]];
  $("chips").replaceChildren(...c.map(([t, v]) => { const b = el("button", "", t); b.type = "button"; b.onclick = () => { const f = 1 + A.fee / 100, fl = x => String(Math.max(0, Math.floor(x * 100) / 100)); $("iA").value = U.bs === "sell" ? fl((Demo.held(A, info()) - Demo.reserved(A, info())) * v) : v === "max" ? (sh ? fl(Math.min(10000, A.cash / f / Math.max(.001, num("iP") / 100))) : fl(A.cash / f)) : String(v); summary() }; return b })); saveUI();
}
function setLimit() { const q = best(mkt(), startOf(mkt()), U.side), p = U.bs === "buy" ? q.bid : q.ask; if (p) $("iP").value = String(Math.round(p * 1000) / 10) }
let lastS = 0;
function paint() {
  const m = mkt(), P = sec(m), s = startOf(m), l = Math.max(0, s + P - now()); if (lastS && lastS !== m + s && lastS.startsWith(m)) { if (U.bs === "sell") { U.bs = "buy"; controls() } meta() } lastS = m + s;
  $("ttl").textContent = `${U.coin === "btc" ? "Bitcoin" : "Ethereum"} Up ya Down?`; $("when").textContent = `${hm(s)} – ${hm(s + P)}`; $("clk").firstChild.data = `${Math.floor(l / 60)}:${String(Math.floor(l % 60)).padStart(2, "0")}`; $("clk").classList.toggle("hot", l <= 30);
  const p = spot(), [b, sure] = baseline(); $("base").textContent = usd(b); $("bnote").textContent = b && !sure ? "andaza, official aa raha hai" : ""; $("now").textContent = usd(p); $("gap").textContent = p && b ? `${p - b > 0 ? "▲" : "▼"} ${usd(Math.abs(p - b))}` : ""; $("gap").className = p && b ? p - b > 0 ? "up" : "down" : "";
  const ok = live(), u = ok ? best(m, s, "UP") : {}, d = ok ? best(m, s, "DOWN") : {}; for (const [i, n, q] of [["bU", "Up", u], ["bD", "Down", d]]) { $(i).firstChild.textContent = `${n} ${ct(q.ask)}`; $(i).lastChild.textContent = q.ask ? `Jeet par ${1 / q.ask >= 100 ? Math.round(1 / q.ask) : usd(1 / q.ask)}x` : "" }
  const mid = u.ask && u.bid ? (u.ask + u.bid) / 2 : u.ask ? u.ask : u.bid || null; $("bar").style.width = (mid == null ? 50 : mid * 100) + "%";
  const bad = !ok && bookErr > 3; $("net").hidden = !bad; if (bad) $("net").textContent = "Live order book nahi mil rahi, is liye trading ruki hui hai. Internet check karein. Agar ye rahe to mujhe chat mein batayein.";
  if ($("obd").open) { const k = B[m + s], t = el("tr"); ["Up: price", "shares", "Down: price", "shares"].forEach(x => t.append(el("th", "", x))); const R = [t]; if (ok) { const top = (sd, buy) => [...k[sd][buy ? "bids" : "asks"]].sort((x, y) => buy ? y[0] - x[0] : x[0] - y[0]).slice(0, 5); for (const z of [false, true]) { const a = top("UP", z), c = top("DOWN", z); if (!z) { a.reverse(); c.reverse() } for (let i = 0; i < Math.max(a.length, c.length); i++) { const r = el("tr"); for (const q of [a[i], c[i]]) r.append(el("td", z ? "up" : "down", q ? ct(q[0]) : ""), el("td", "", q ? usd(q[1], 0) : "")); R.push(r) } } } $("ob").replaceChildren(...R) }
  summary(); lists(); chart();
}
/* ---- order ---- */
let sending = false;
async function submit() {
  if (sending) return; sending = true; summary(); const buy = U.bs === "buy", M = info(), side = U.side, ot = U.ot, x = num("iA"), pr = num("iP") / 100;
  try { await tokens(M.mkt, M.start); if (!await books([[M.mkt, M.start]])) throw 0; const b = B[M.mkt + M.start]; if (Date.now() - b.at > 3000) throw 0;                    // price is read again AFTER the slide, like a real order
    const z = { ...M, side, now: now() }, r = ot === "market" ? Demo.market(A, z, buy, x, b[side]) : Demo.limit(A, z, buy, pr, x, b[side]); if (!r.ok) toast(r.why); else { save(); const n = side === "UP" ? "Up" : "Down"; toast(ot === "limit" && r.rest ? (r.shares ? `${usd(r.shares, 1)} foran bhare, ${usd(r.rest, 1)} intezar mein` : "Limit order lag gaya, intezar mein hai") : `${buy ? "Khareeda" : "Becha"}: ${usd(r.shares, 1)} ${n} @ ${ct(r.avg)}${r.partial ? " (poora nahi bhara)" : ""}`); if (!buy) { U.bs = "buy"; $("iA").value = "10"; controls() } }
  } catch (e) { toast("Order nahi laga: live book nahi mili. Dobara koshish karein.") } finally { sending = false; paint() }
}
(function () { const g = $("go"), k = g.querySelector("i"); let x0 = null, dx = 0, done = false; const mv = v => { dx = Math.max(0, Math.min(g.clientWidth - 52, v)); k.style.transform = `translateX(${dx}px)` };
  g.addEventListener("pointerdown", e => { if (g.disabled) return; x0 = e.clientX; done = false; try { g.setPointerCapture(e.pointerId) } catch (z) { } }); g.addEventListener("pointermove", e => { if (x0 != null) mv(e.clientX - x0) });
  const end = c => () => { if (x0 == null) return; const y = dx > (g.clientWidth - 52) * .8; x0 = null; mv(0); if (y && c) { done = true; submit() } }; g.addEventListener("pointerup", end(true)); g.addEventListener("pointercancel", end(false));
  g.addEventListener("click", e => { if (e.detail === 0) submit(); else if (!done) toast("Order lagane ke liye button ko daayein taraf slide karein") }) })();
for (const [i, k] of [["coin", "coin"], ["tf", "tf"], ["bs", "bs"], ["ot", "ot"]]) $(i).addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; const o = U[k]; U[k] = b.dataset.v; if (o !== U[k]) { if (k === "bs") $("iA").value = U.bs === "buy" ? "10" : String(Math.floor(Math.max(0, Demo.held(A, info()) - Demo.reserved(A, info())) * 100) / 100); if (k !== "coin" && k !== "tf") setLimit(); else { bookErr = 0; past(); meta(); poll().then(() => { setLimit(); paint() }) } } controls(); paint() });
for (const [i, s] of [["bU", "UP"], ["bD", "DOWN"]]) $(i).onclick = () => { U.side = s; if (U.bs === "sell") $("iA").value = String(Math.floor(Math.max(0, Demo.held(A, info()) - Demo.reserved(A, info())) * 100) / 100); setLimit(); controls(); paint() };
$("iA").oninput = $("iP").oninput = summary; $("iA").onfocus = $("iP").onfocus = e => e.target.select();
document.querySelector("nav.foot").addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; U.tab = b.dataset.t; for (const x of e.currentTarget.children) x === b ? x.setAttribute("aria-current", "page") : x.removeAttribute("aria-current"); for (const t of ["Trade", "Port", "Help"]) $("v" + t).hidden = t !== U.tab; scrollTo(0, 0); paint() });
$("sS").value = A.start; $("sF").value = A.fee;
$("saveF").onclick = () => { const f = num("sF"); if (f < 0 || f > 20) return toast("Fee 0 se 20% ke darmiyan rakhein"); A.fee = f; save(); paint(); toast("Fee save ho gayi") };
let arm = 0; $("reset").onclick = () => { const s = num("sS"), f = num("sF"); if (!(s >= 1 && s <= 1e6)) return toast("Balance 1 se 1,000,000 ke darmiyan rakhein"); if (Date.now() - arm > 5000) { arm = Date.now(); $("reset").textContent = "Pakka? Purana record mit jayega. Dobara dabayein"; setTimeout(() => $("reset").textContent = "Naya account shuru karein", 5000); return } arm = 0; A = Demo.fresh(s, f >= 0 && f <= 20 ? f : 2.5); save(); $("reset").textContent = "Naya account shuru karein"; paint(); toast("Naya demo account shuru") };
$("copy").onclick = async () => { const x = ["round,market,side,shares,avg_with_fee,spent,fees,got,pnl,result", ...A.hist.map(h => [new Date(h.start * 1000).toISOString(), h.mkt, h.side, h.shares, h.avg, h.spent, h.fees, h.got, h.pnl, h.res].join())].join("\n"); try { await navigator.clipboard.writeText(x); toast("Copy ho gaya, chat mein paste kar dein") } catch (e) { toast("Copy nahi ho saka") } };
$("iA").value = "10"; controls(); paint();
for (const c of ["btc", "eth"]) backfill(c); poll().then(() => { setLimit(); paint() }); meta(); settle();
setInterval(() => { if (!document.hidden) paint() }, 500); setInterval(poll, 1000); setInterval(meta, 7000); setInterval(settle, 5000);
setInterval(() => { if (!document.hidden) { const m = mkt(), n = startOf(m) + sec(m); if (n - now() < 40) tokens(m, n) } }, 5000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) { SPOT.btc = []; SPOT.eth = []; backfill("btc"); backfill("eth"); poll(); meta(); settle() } });
