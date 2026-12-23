import { loadNight, loadGround, Panel, plane, stroke, says, INK, LATE, UNSURE, NEAR, SMALL, GRACE } from "./Map.js";

export const $ = (q, el = document) => el.querySelector(q), $$ = (q, el = document) => [...el.querySelectorAll(q)];
const FROM = 9 * 3600, TO = 20 * 3600, START = 13 * 3600 + 59 * 60;     // 9 pm, 8 am, and 1:59 am, where the page opens
const SPEED = 12 * 60;                                                   // seconds of the night that pass in one of ours
const root = document.documentElement, embed = new URLSearchParams(location.search).has("embed"), cover = /^#cover/.test(location.hash), film = cover || location.hash === "#film";
export const calm = matchMedia("(prefers-reduced-motion: reduce)");
export const CITY = { MEM: "Memphis", SDF: "Louisville", LEJ: "Leipzig" }, COMPANY = { MEM: "FedEx", SDF: "UPS", LEJ: "DHL" };
const MONTHS = "January February March April May June July August September October November December".split(" ");
if (embed) root.classList.add("embed"); if (film) root.classList.add("film"); if (cover) root.classList.add("cover");

const sky = $("#sky"), pen = sky.getContext("2d"), pair = $("#pair"), boxes = $$(".night"), strip = $("#strip"), bars = $("#bars"), tip = $("#tip");
const panels = [new Panel(), new Panel()], nights = [], spots = [];
let now = START, over = false, tour = false, side = 1, running = false, seen = true, wide = false, land = null, focus = null, dpr = 1, before = 0, held = false, minute = -1, rest = 0;

/* Words */
export const day = d => { const [, m, n] = d.split("-").map(Number); return `${n} ${MONTHS[m - 1]}`; };
export function clock(t) { const m = Math.floor(t / 60 + 720) % 1440, h = Math.floor(m / 60); return `${h % 12 || 12}:${String(m % 60).padStart(2, "0")} ${h < 12 ? "am" : "pm"}`; }
export const span = v => { const m = Math.round(Math.abs(v)), h = Math.floor(m / 60), r = m % 60; return h ? `${h} h${r ? ` ${r} min` : ""}` : `${m} minute${m === 1 ? "" : "s"}`; };
const are = n => n === 1 ? "is" : "are", have = n => n === 1 ? "has" : "have", late = (a, all) => !a ? "" : a < all ? `, ${a} of them late` : all === 1 ? ", late" : ", all of them late";

// What has happened by second T, counted from the planes in the file.
export function count(n, T) {
  const air = n.coming.filter(f => f.start <= T && T < f.end), left = n.going.filter(f => (f.at ?? f.start) <= T);
  return { all: n.coming.length, landed: n.coming.filter(f => f.at !== null && f.at <= T).length, lost: n.coming.filter(f => f.at === null).length, air: air.length, lateAir: air.filter(f => f.lateAt(T) > GRACE).length, go: n.going.length, left: left.length, lateLeft: left.filter(f => f.late > GRACE).length, judged: left.filter(f => f.late !== null).length };
}
export function say(n, T, long = false) {
  const c = count(n, T), some = (a, all) => !a ? "" : a < all ? `, ${a} late` : ", all late";
  if (!film && !wide && !long) {                                         // one line on a phone
    if (c.left > 2) return c.left === c.go && c.lateLeft === c.judged && c.judged > 20 && c.judged < c.go ? `All ${c.go} have left, ${c.lateLeft} late, ${c.go - c.judged} can't be judged` : `${c.left < c.go ? `${c.left} of` : "All"} ${c.go} have left${some(c.lateLeft, c.left)}${c.air ? `, ${c.air} still coming in` : ""}`;
    if (c.landed && c.air) return `${c.landed} of ${c.all} have landed, ${c.air} ${are(c.air)} in the air${some(c.lateAir, c.air)}`;
  }
  if (film) return c.left > 2 ? `${c.left} of ${c.go} have left${late(c.lateLeft, c.left)}` : `${c.landed} of ${c.all} have landed`;
  if (c.left > 2) {
    if (c.left < c.go) return `${c.left} of ${c.go} have left${late(c.lateLeft, c.left)}.${c.air ? ` ${c.air} ${are(c.air)} still coming in.` : ""}`;
    return c.lateLeft === c.judged && c.judged > 20 && c.judged < c.go ? `All ${c.go} have left, ${c.lateLeft} of them late. The other ${c.go - c.judged} can't be judged.` : `All ${c.go} have left${late(c.lateLeft, c.left)}.`;
  }
  if (!c.landed) return `${c.air} ${are(c.air)} on ${c.air === 1 ? "its" : "their"} way in.`;
  if (c.air) return `${c.landed} of ${c.all} ${have(c.landed)} landed. ${c.air} ${are(c.air)} still in the air${late(c.lateAir, c.air)}.`;
  return c.landed === c.all ? `All ${c.all} have landed.` : `${c.landed} have landed${c.lost ? `, ${c.lost} dropped out of the data on the way` : ""}.`;
}
const weather = (n, T) => { let w = ""; for (const [t, words] of n.weather) if (t <= T) w = words; return w; };
const flightName = f => f.number.replace(/^FDX0*/, "FedEx ").replace(/^UPS0*/, "UPS ");

export function tell(f, T, hub) {
  const town = f.place[1] || "", name = `${flightName(f)}${town ? ` ${f.coming ? "from" : "to"} ${town}` : ""}`, out = [], verb = f.coming ? "land" : "leave", did = f.coming ? "Landed" : "Left";
  const against = l => Math.abs(l) < 1 ? "right on its usual time" : `${span(l)} ${l > 0 ? "after" : "before"} its usual ${clock(f.at - l * 60)}`;
  if (f.at === null) out.push(f.coming ? "Nobody heard it land." : "Nobody heard it take off.");
  else if (f.coming && T < f.at) { const l = f.lateAt(T); out.push(f.usual === null ? "Still in the air. It has no usual time." : `Still in the air. It usually lands at ${clock(f.usual)}${l > 1 ? `, ${span(l)} ago` : ""}.`); }
  else out.push(f.late === null ? `${did} at ${clock(f.at)}. It has no usual time.` : `${did} at ${clock(f.at)}, ${against(f.late)}.`);
  if (f.coming && f.circled && T >= f.end) out.push("It flew circles first.");
  if (!f.coming && f.other !== null) out.push(Math.abs(f.other) < 1 ? "It landed on time." : `It landed ${span(f.other)} ${f.other > 0 ? "late" : "early"}.`);
  return [name, out.join(" ")];
}

/* Where things go */
// The airport sits low and a little to the right, because the planes that had to wait did it north and west of it.
export function view(hub, w, h, half = 330, far = 0) {
  const s = Math.min(w / 2 / half, h / 2 / (half * .72)), size = Math.sqrt(w * h), m = hub === "MEM", mix = (a, b) => a + (b - a) * far;
  return { s, k: Math.min(2.1, Math.max(.82, size / 500)) * (cover ? 1.42 : 1), plane: Math.min(2.4, Math.max(.95, size / 460)) * (cover ? 1.3 : 1) * mix(1, .72), cx: w * mix(m ? .535 : .5, .6), cy: h * mix(m ? .59 : .5, .53) };
}
function layout() {
  wide = film ? innerWidth > innerHeight * 1.05 : root.clientWidth >= 740; root.classList.toggle("wide", wide); root.classList.toggle("tall", film && !wide);
  boxes.forEach((b, i) => b.hidden = !film && !wide && i !== side); $$("#which button").forEach((b, i) => b.setAttribute("aria-pressed", i === side));
  write(); const at = pair.getBoundingClientRect(), rects = boxes.map(b => b.hidden ? null : $(".map", b).getBoundingClientRect()), shown = rects.filter(Boolean);
  const x = Math.min(...shown.map(r => r.left)) - at.left, y = Math.min(...shown.map(r => r.top)) - at.top, w = Math.max(...shown.map(r => r.right)) - at.left - x, h = Math.max(...shown.map(r => r.bottom)) - at.top - y;
  over = !film && getComputedStyle($("#clock")).position === "absolute";                          // in a small frame the clock stands on the map
  dpr = Math.min(devicePixelRatio || 1, root.clientWidth < 740 ? 2.25 : 2.5);
  Object.assign(sky.style, { left: x + "px", top: y + "px", width: w + "px", height: h + "px" }); sky.width = Math.round(w * dpr); sky.height = Math.round(h * dpr);
  rects.forEach((r, i) => {
    spots[i] = r && { x: r.left - at.left - x, y: r.top - at.top - y, w: r.width, h: r.height };
    if (r && nights[i]) { panels[i].place(r.width, r.height, view(nights[i].hub, r.width, r.height, cover ? 305 : 330), dpr); panels[i].show(nights[i], land); }
  });
  drawBars(); draw(true);
}

/* Drawing */
export function labels(g, p, w, h, towns = true, low = 8) {
  const { cx, cy, s, k } = p.v, size = Math.max(12, 12.5 * Math.min(1.7, k));
  if (towns) for (const [name, x, y] of p.land.towns) {
    const X = cx + x * s, Y = cy - y * s; g.font = `500 ${size}px Archivo`; const t = g.measureText(name).width;
    if (X < 8 || X > w - 8 || Y < size + 4 || Y > h - low) continue;
    const left = X + t + 12 > w; g.beginPath(); g.arc(X, Y, 2.1 * k, 0, 7); g.lineWidth = 3; g.strokeStyle = NEAR; g.stroke(); g.fillStyle = SMALL; g.fill(); says(g, name, X + (left ? -6 : 6) * k, Y + size * .35, size, { align: left ? "right" : "left" });
  }
  const close = 200 * s > 5.5 * size; says(g, close ? `${CITY[p.night.hub]} airport` : CITY[p.night.hub], cx + 13 * k, cy + 30 * k, size * 1.12, { colour: INK, weight: 700 });
  if (close) for (const a of [1.57, 1.2, .95, .75]) {                     // on the edge of the pale disc, as low as fits
    const x = cx + (200 * s - 13) * Math.cos(a), y = cy + (200 * s - 13) * Math.sin(a) + 5; if (y < h - low - 2) { says(g, w > 520 && 200 * s > 130 ? "200 km from the airport" : "200 km", x, y, size, { align: a < 1.5 ? "right" : "center" }); break; }
  }
}
function draw(all = false, lens = null) {
  if (!land) return;
  pen.setTransform(dpr, 0, 0, dpr, 0, 0); pen.clearRect(0, 0, sky.width, sky.height);
  spots.forEach((s, i) => {
    if (!s || !nights[i]) return; const p = panels[i]; if (lens) p.v = view(p.night.hub, s.w, s.h, ...lens);
    pen.save(); pen.translate(s.x, s.y); pen.beginPath(); pen.rect(0, 0, s.w, s.h); pen.clip(); p.draw(pen, now, !!lens);
    if (focus && focus.i === i) { stroke(pen, focus.f, now, p.v, 1.4); if (focus.f.start < now && now < focus.f.end) plane(pen, focus.f, now, p.v, s.w, s.h, dpr, 1.35); }
    labels(pen, p, s.w, s.h, !cover && p.v.s > .42 && !(wide && i), over ? 58 : 8); pen.restore();
  });
  const u = (now - FROM) / (TO - FROM); $("#past").style.clipPath = `inset(0 ${100 - 100 * u}% 0 0)`; $("#hand").style.transform = `translateX(${u * bars.clientWidth}px)`;
  if (film) for (const c of $("#caps").children) c.style.opacity = Math.min(1, Math.max(0, (now - c.from) / 420 + 1));
  const m = Math.floor(now / 60); if (all || m !== minute) { minute = m; write(); }
}
function write() {
  $("#clock b").textContent = clock(now);
  boxes.forEach((b, i) => { if (!nights[i]) return; $(".now", b).textContent = say(nights[i], now); if (!cover) $("h2 span", b).textContent = weather(nights[i], now); });
  strip.setAttribute("aria-valuenow", Math.round((now - FROM) / 60)); strip.setAttribute("aria-valuetext", `${clock(now)}. ${nights.map(n => `Night of ${day(n.date)}: ${say(n, now, true)}`).join(" ")}`);
}

// Every landing hangs from the top of its row, every take-off stands under it, one bar for each plane.
function drawBars() {
  const w = bars.clientWidth, h = bars.clientHeight; if (!w) return;
  const x = t => w * (t - FROM) / (TO - FROM), space = Math.round(h * .1), row = (h - space) / 2, half = row / 2, thick = Math.min(3, Math.max(.75, w / 660 * .95));
  for (const id of ["pale", "full"]) {
    const c = $("#" + id), g = c.getContext("2d"), r = Math.min(3, devicePixelRatio || 1); c.width = Math.round(w * r); c.height = Math.round(h * r); c.style.width = w + "px"; c.style.height = h + "px"; g.scale(r, r); if (id === "pale") g.globalAlpha = film ? .13 : .34;
    nights.forEach((n, i) => { for (const f of n.all) if (f.at !== null && f.at >= FROM && f.at <= TO) { g.fillStyle = f.late === null ? UNSURE : f.late > GRACE ? LATE : INK; g.fillRect(x(f.at) - thick / 2, i * (row + space) + (f.coming ? 0 : half + 1), thick, half - 1); } });
  }
  const caps = $("#caps"), size = film ? half * .6 : Math.max(11.5, Math.min(half * .72, 13 + w / 700)); caps.style.fontSize = size + "px"; caps.replaceChildren();
  const cap = (text, i, low, css, from, strong) => { const s = document.createElement("span"); if (strong) { const b = document.createElement("b"); b.textContent = strong; s.append(b, " "); } s.append(text); s.style.top = i * (row + space) + (low ? half : 0) + (half - size) / 2 + "px"; Object.assign(s.style, css); s.from = from; caps.append(s); return s; };
  nights.forEach((n, i) => {
    const known = n.going.filter(f => f.late !== null).map(f => f.late).sort((a, b) => a - b), mid = known.length ? (known[known.length - 1 >> 1] + known[known.length >> 1]) / 2 : 0;
    const name = cap("landing", i, true, { left: 0 }, 0, day(n.date)), at = n.coming.filter(f => f.at).map(f => f.at); let gap = null;
    for (let j = 0; j + 12 < at.length; j++) if (at[j + 2] - at[j] > 1800 && (!gap || at[j + 2] - at[j] > gap[1] - gap[0])) gap = [at[j], at[j + 2]];
    if (w > 480) {
      const s = cap(Math.abs(mid) < 5 ? "leaving on time" : `leaving${w > 640 ? ", the middle one" : ""} ${span(mid)} ${mid > 0 ? "late" : "early"}`, i, false, { left: x(n.sorted) + "px" }, n.sorted + 1500); if (s.offsetLeft + s.offsetWidth > w) Object.assign(s.style, { left: "", right: 0 });
      if (gap) {
        const s = cap(`one plane from ${clock(gap[0]).slice(0, -3)} to ${clock(gap[1])}`, i, true, { right: w - x(gap[1]) + "px" }, gap[1] - 300), b = document.createElement("i"); b.from = s.from;
        if (s.offsetLeft < name.offsetWidth + 14) s.remove(); else { Object.assign(b.style, { left: x(gap[0]) + "px", width: x(gap[1]) - x(gap[0]) + "px", top: i * (row + space) + half - 2 + "px" }); caps.append(b); }
      }
    } else cap(`leaving ${Math.abs(mid) < 5 ? "on time" : `${Math.round(Math.abs(mid))} min ${mid > 0 ? "late" : "early"}`}`, i, false, { right: 0 });
  });
  const hours = $("#hours"), step = w < 560 ? 2 : 1; hours.replaceChildren();
  for (let H = 9; H <= 20; H += step) { const s = document.createElement("span"), c = (H + 12) % 24; s.textContent = !c ? "midnight" : `${c % 12 || 12}${H === 9 || H === 13 || H === 20 || step === 2 ? (c < 12 ? " am" : " pm") : ""}`; s.style.left = 100 * (H * 3600 - FROM) / (TO - FROM) + "%"; if (H === 9) s.style.transform = "none"; if (H === 20) s.style.transform = "translateX(-100%)"; hours.append(s); }
}

/* Running the night */
function set(t) { now = Math.min(TO, Math.max(FROM, t)); draw(); }
function run(on) {
  if (on && now >= TO && !tour) set(FROM);
  running = on; before = 0; $("#play").setAttribute("aria-label", on ? "Stop" : "Run the night"); $("#play path").setAttribute("d", on ? "M5 4h5v16H5zM14 4h5v16h-5z" : "M6 3.5v17L21 12z"); if (on) requestAnimationFrame(tick);
}
function tick(ms) {
  if (!running) return; requestAnimationFrame(tick);
  if (!seen || held || document.hidden) { before = 0; return; }
  const dt = before ? Math.min(.1, (ms - before) / 1000) : 0, was = now; before = ms;
  if (now >= TO) { if (!tour) return run(false); if ((rest += dt) > 3.5) { rest = 0; set(FROM); } return; }
  set(now + dt * SPEED); if (tour && was < START && now >= START) { tour = false; set(START); run(false); }
}

/* Touching it */
// The plane under the pointer, or else the nearest line.
export function near(p, x, y, T, reach) {
  const { cx, cy, s } = p.v; let best = null, d = reach * 1.6;
  for (const f of p.night.all) if (f.start < T && T < f.end && (f.coming || (f.at ?? f.start) < T)) { const q = p.spot(f, T), e = Math.hypot(q.x - x, q.y - y); if (e < d) { d = e; best = f; } }
  if (best) return best;
  d = reach; const going = T > p.night.sorted, X = (x - cx) / s, Y = (cy - y) / s;
  for (const f of going ? p.night.going : p.night.coming) for (let i = 1; i < f.t.length && f.t[i] <= T; i++) {
    const ax = f.x[i - 1], ay = f.y[i - 1], bx = f.x[i] - ax, by = f.y[i] - ay, u = Math.min(1, Math.max(0, ((X - ax) * bx + (Y - ay) * by) / (bx * bx + by * by || 1))), e = Math.hypot(ax + bx * u - X, ay + by * u - Y) * s;
    if (e < d) { d = e; best = f; }
  }
  return best;
}
function find(e) {
  const r = sky.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, i = spots.findIndex(s => s && x >= s.x && x <= s.x + s.w && y >= s.y && y <= s.y + s.h), f = i < 0 ? null : near(panels[i], x - spots[i].x, y - spots[i].y, now, e.pointerType === "mouse" ? 8 : 18);
  if (!f) { if (focus) { focus = null; tip.hidden = true; if (!running) draw(); } return; }
  const fresh = !focus || focus.f !== f; focus = { f, i };
  if (fresh || running) { const [a, b] = tell(f, now, nights[i].hub); tip.replaceChildren(Object.assign(document.createElement("b"), { textContent: a }), b); tip.hidden = false; }
  const box = pair.getBoundingClientRect(), tx = e.clientX - box.left, ty = e.clientY - box.top, tw = tip.offsetWidth, th = tip.offsetHeight;
  tip.style.left = Math.min(box.width - tw - 6, Math.max(6, tx + (tx + tw + 24 > box.width ? -tw - 16 : 16))) + "px"; tip.style.top = Math.max(0, Math.min(box.height - th, ty - th - 14 < 0 ? ty + 18 : ty - th - 14)) + "px";
  if (!running && fresh) draw();
}
function letGo() { if (focus) { focus = null; tip.hidden = true; if (!running) draw(); } }

function controls() {
  $("#play").onclick = () => { tour = false; run(!running); };
  $$("#which button").forEach((b, i) => b.onclick = () => { side = i; focus = null; tip.hidden = true; layout(); });
  strip.onkeydown = e => {
    const d = { ArrowRight: 5, ArrowUp: 5, ArrowLeft: -5, ArrowDown: -5, PageUp: 30, PageDown: -30 }[e.key], end = { Home: FROM, End: TO }[e.key];
    if (d === undefined && end === undefined) { if (e.key === " " || e.key === "Enter") { run(!running); e.preventDefault(); } return; }
    tour = false; run(false); set(end ?? (Math.round(now / 60) + d) * 60); e.preventDefault();
  };
  const drag = (el, begin, move, tap) => {
    let x0 = 0, state = 0;
    el.addEventListener("pointerdown", e => { if (e.button) return; x0 = e.clientX; state = begin(e) ? 2 : 1; held = true; tour = false; el.setPointerCapture(e.pointerId); });
    el.addEventListener("pointermove", e => { if (!state) return; if (state === 1 && Math.abs(e.clientX - x0) > 6) { state = 2; letGo(); } if (state === 2) move(e, e.clientX - x0); });
    for (const n of ["pointerup", "pointercancel"]) el.addEventListener(n, e => { if (state === 1 && n === "pointerup") tap(e); state = 0; held = false; before = 0; });
  };
  const jump = e => { const r = bars.getBoundingClientRect(); set(FROM + (e.clientX - r.left) / r.width * (TO - FROM)); };
  let from = 0; drag(strip, e => { jump(e); return true; }, jump, () => {});
  drag(sky, () => { from = now; return false; }, (e, dx) => set(from + dx / sky.clientWidth * (wide ? 7 : 4) * 3600), find);      // pull the map sideways and the clock follows
  sky.addEventListener("pointermove", e => { if (e.pointerType === "mouse" && !held) find(e); }); sky.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") letGo(); });
  addEventListener("keydown", e => { if (e.key === "Escape") letGo(); });
}

/* The film: the same picture, drawn for any second of a fixed run. #film, then film.seek(seconds). */
const REEL = [[0, 9], [3, 10.1], [10.5, 13.3], [14, 14], [17, 15.35], [22.6, 18.9], [24, 19.25]];             // seconds of film, hours after noon
function reel(s) {                                                                                             // a smooth clock through those points
  const n = REEL.length, d = REEL.slice(1).map((p, i) => (p[1] - REEL[i][1]) / (p[0] - REEL[i][0])), m = REEL.map((_, i) => !i ? d[0] : i === n - 1 ? d[n - 2] * .5 : 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]));
  s = Math.min(REEL[n - 1][0], Math.max(0, s)); let i = 0; while (i < n - 2 && s > REEL[i + 1][0]) i++;
  const h = REEL[i + 1][0] - REEL[i][0], u = (s - REEL[i][0]) / h, u2 = u * u, u3 = u2 * u;
  return 3600 * ((2 * u3 - 3 * u2 + 1) * REEL[i][1] + (u3 - 2 * u2 + u) * h * m[i] + (3 * u2 - 2 * u3) * REEL[i + 1][1] + (u3 - u2) * h * m[i + 1]);
}
function lens(s) {                                                                                             // the whole country, then the airport, then the country again
  const ease = u => { u = Math.min(1, Math.max(0, u)); return u * u * u * (u * (6 * u - 15) + 10); }, far = 1 - ease(s / 3.6) + ease((s - 18.2) / 5);
  const closer = 1 - .14 * (ease((s - 8.5) / 4) - ease((s - 14.5) / 3.5));                                      // and a step nearer while the planes wait
  return [330 * Math.pow(1500 / 330, far) * closer, far];
}

/* Start: the night of the storm first, then the ordinary one */
const DATES = ["2026-12-02", "2026-12-03"], getting = DATES.map(d => loadNight("MEM", d)), letters = Promise.all([document.fonts.load("700 20px Archivo"), document.fonts.load("500 20px Archivo")]);
boxes.forEach((b, i) => { const h = $("h2", b), s = document.createElement("span"); if (cover) s.textContent = `${i ? "Night" : "Memphis, night"} of ${day(DATES[i])} ${DATES[i].slice(0, 4)}, ${clock(START)}`; h.replaceChildren(cover ? (i ? "The night of the storm" : "An ordinary night") : `Night of ${day(DATES[i])}`, " ", s); });
[land, nights[1]] = await Promise.all([loadGround("MEM"), getting[1]]); if (film) await letters; layout(); performance.mark("picture");
nights[0] = await getting[0]; layout(); let size = `${innerWidth} ${$("#stage").clientHeight}`; root.dataset.ready = "yes";
letters.then(() => { drawBars(); draw(true); });
if (film) {
  const seek = s => { now = reel(s); draw(true, lens(s)); };
  if (!cover) { seek(0); addEventListener("resize", () => layout()); }
  window.film = { length: REEL[REEL.length - 1][0], seek };
} else {
  controls(); new ResizeObserver(() => { const s = `${innerWidth} ${$("#stage").clientHeight}`; if (s !== size) { size = s; layout(); } }).observe($("#stage"));
  new IntersectionObserver(e => { seen = e[0].isIntersecting; }, { threshold: .25 }).observe(pair);
  if (!calm.matches && !/still/.test(location.hash)) setTimeout(() => { if (now === START && !held) { tour = true; run(true); } }, 2200);      // once round the night, ending where it began
  if (!embed) import("./More.js").then(m => m.start(nights));
  const idle = window.requestIdleCallback ?? (f => setTimeout(f, 300)); idle(() => { panels[1].lists && panels[1].later(); idle(() => panels[0].lists && panels[0].later()); });
}
window.nightApp = { set, run, count, say, nights, panels, layout, get now() { return now; } };
