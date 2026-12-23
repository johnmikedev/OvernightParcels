// Unpacks the small files in Data/ and draws one night at any second of it.
// Distances are km from the airport, times are seconds after noon on the evening's date.

export const INK = "#10233f", LATE = "#d8122b", UNSURE = "#70879e", GROUND = "#eaf0f6", NEAR = "#f8fbfd", SMALL = "#50657c";
const STATE = "#cfdce8", RIVER = "#c4d9ea", COAST = "#aac4da";

const LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_", VALUE = new Uint8Array(128);
[...LETTERS].forEach((c, i) => VALUE[c.charCodeAt(0)] = i);

export const GRACE = 15;                       // minutes past the usual time before a line turns red
const STEP = 10, TWIST = 240, LONG = 900, KEEP = 220;     // heavier every 10 minutes. Red goes down 4 minutes at a time, dark 15. A copy of the picture is kept every 220 pieces

export function unpack(text, width) {
  const out = [], last = new Array(width).fill(0);
  for (let i = 0, k = 0; i < text.length; k = (k + 1) % width) {
    let v = 0, bits = 0, c;
    do { c = VALUE[text.charCodeAt(i++)]; v |= (c & 31) << bits; bits += 5; } while (c & 32);
    out.push(last[k] += v & 1 ? ~(v >> 1) : v >> 1);
  }
  return out;
}

// A soft curve through the points, so a circling plane draws a circle and not a coin with corners.
function soften(p, quiet) {
  const n = p.length / 3, out = [], hush = [], turn = (a, b) => Math.abs((b - a + 3 * Math.PI) % (2 * Math.PI) - Math.PI);
  const at = i => [p[3 * i], p[3 * i + 1], p[3 * i + 2]], way = (a, b) => Math.atan2(b[2] - a[2], b[1] - a[1]), gap = (a, b) => Math.sqrt(Math.hypot(a[1] - b[1], a[2] - b[2])) || 1e-3;
  for (let i = 0; i < n - 1; i++) {
    const b = at(i), c = at(i + 1), a = i ? at(i - 1) : [0, 2 * b[1] - c[1], 2 * b[2] - c[2]], d = i < n - 2 ? at(i + 2) : [0, 2 * c[1] - b[1], 2 * c[2] - b[2]];
    const bend = Math.max(turn(way(a, b), way(b, c)), turn(way(b, c), way(c, d))), steps = Math.hypot(b[1], b[2]) > 900 || quiet.has(i) ? 1 : Math.min(9, Math.max(1, Math.round(bend / .13)));
    const g1 = gap(a, b), g2 = gap(b, c), g3 = gap(c, d), m = [1, 2].map(k => c[k] - b[k] + g2 * ((b[k] - a[k]) / g1 - (c[k] - a[k]) / (g1 + g2))), q = [1, 2].map(k => c[k] - b[k] + g2 * ((d[k] - c[k]) / g3 - (d[k] - b[k]) / (g2 + g3)));
    for (let j = 0; j < steps; j++) {
      const u = j / steps, u2 = u * u, u3 = u2 * u, h = [2 * u3 - 3 * u2 + 1, u3 - 2 * u2 + u, 3 * u2 - 2 * u3, u3 - u2];
      out.push([b[0] + (c[0] - b[0]) * u, h[0] * b[1] + h[1] * m[0] + h[2] * c[1] + h[3] * q[0], h[0] * b[2] + h[1] * m[1] + h[2] * c[2] + h[3] * q[1]]); hush.push(quiet.has(i));
    }
  }
  out.push(at(n - 1)); hush.push(false);
  return [out, hush];
}

// A plane. Its line is only worked out when somebody needs it.
class Flight {
  constructor([coming, number, place, at, usual, late, other, circled, holes, text], places) { Object.assign(this, { coming, number, place: places[place], at, usual, late, other, circled, holes, text, line: null }); }
  get t() { return this.open().t; } get x() { return this.open().x; } get y() { return this.open().y; } get strokes() { return this.open().strokes; } get start() { return this.open().start; } get end() { return this.open().end; }
  // Minutes late at second T. Coming in it grows while the plane is still up there. Going out it runs from how late it left to how late it landed.
  lateAt(T) {
    if (this.coming) return this.usual === null ? null : (T - this.usual) / 60;
    if (this.late === null) return null; const { t } = this, off = this.at ?? t[0], end = t[t.length - 1];
    return this.late + ((this.other ?? this.late) - this.late) * Math.min(1, Math.max(0, (T - off) / Math.max(1, end - off)));
  }
  open() {
    if (this.line) return this.line;
    const raw = unpack(this.text, 3); for (let i = 0; i < raw.length; i += 3) { raw[i] *= 4; raw[i + 1] *= .1; raw[i + 2] *= .1; }
    let [pts, hush] = soften(raw, new Set(this.holes));
    if (this.coming && this.usual !== null) {   // cut the line at the minutes where its weight changes
      const cut = [], more = [];
      for (let i = 0; i < pts.length; i++) {
        cut.push(pts[i]); more.push(hush[i]); if (i === pts.length - 1) break; const [a, b] = [pts[i], pts[i + 1]];
        for (let t = this.usual + GRACE * 60; t < b[0]; t += STEP * 60) if (t > a[0]) { const u = (t - a[0]) / (b[0] - a[0]); cut.push([t, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u]); more.push(hush[i]); }
      }
      pts = cut; hush = more;
    }
    const n = pts.length, t = new Float32Array(n), x = new Float32Array(n), y = new Float32Array(n), strokes = [], end = pts[n - 1][0];
    pts.forEach((p, i) => { t[i] = p[0]; x[i] = p[1]; y[i] = p[2]; });
    this.line = { t, x, y, strokes, start: t[0], end: this.coming ? this.at ?? end : end }; this.text = null;
    const stepAt = T => { const l = this.lateAt(T); return l === null ? -1 : l <= GRACE ? 0 : 1 + Math.floor((l - GRACE) / STEP); };
    for (let i = 0, a = 0, s = -2, h = false; i < n; i++) {
      const last = i === n - 1, step = last ? s : stepAt((t[i] + t[i + 1]) / 2), q = !last && hush[i];
      if (i && (last || step !== s || q !== h || t[i] - t[a] > (s > 0 ? TWIST : LONG))) { strokes.push([a, i, s, h]); a = i; }
      s = step; h = q;
    }
    return this.line;
  }
}

export async function loadNight(hub, date) {
  const r = await fetch(`Data/${hub[0]}${hub.slice(1).toLowerCase()}${date.replaceAll("-", "")}.json`);
  if (!r.ok) throw new Error(r.status);
  const d = await r.json(), all = d.flights.map(f => new Flight(f, d.places));
  const coming = all.filter(f => f.coming).sort((a, b) => a.end - b.end), going = all.filter(f => !f.coming).sort((a, b) => (a.at ?? a.start) - (b.at ?? b.start));
  const first = going.filter(f => f.at !== null).map(f => f.at);
  return { hub, date, weekday: d.weekday, complete: d.complete, weather: d.weather, coming, going, all, sorted: first.length > 20 ? first[Math.floor(first.length * .05)] : Infinity };
}

export async function loadGround(hub) {
  const d = await (await fetch(`Data/Ground${hub[0]}${hub.slice(1).toLowerCase()}.json`)).json();
  for (const k of ["coast", "border", "state", "river"]) d[k] = d[k].map(l => unpack(l, 2));
  return d;
}

export const weight = step => step < 1 ? .85 : Math.min(3.1, 1.1 + (step - 1) * .115);

const PLANE = new Path2D("M7.4 0C7.4.6 6.6 1 5.4 1L2.3 1.05-1.5 6.9-3 6.9-1.3 1.1-4.7 1-6 2.9-7 2.9-6.3 0-7-2.9-6-2.9-4.7-1-1.3-1.1-3-6.9-1.5-6.9 2.3-1.05 5.4-1C6.6-1 7.4-.6 7.4 0Z");

const seek = (t, T) => { let a = 0, b = t.length - 1; while (b - a > 1) { const m = a + b >> 1; if (t[m] <= T) a = m; else b = m; } return a; };

export function where(f, T) {
  const { t, x, y } = f.open(), i = seek(t, T), j = Math.min(i + 1, t.length - 1), u = j === i ? 0 : Math.min(1, Math.max(0, (T - t[i]) / (t[j] - t[i])));
  return { x: x[i] + (x[j] - x[i]) * u, y: y[i] + (y[j] - y[i]) * u, turn: Math.atan2(y[i] - y[j], x[j] - x[i]) };
}

// One piece of a plane's line, up to second T. Red goes down over a thin light edge, so lines that cross stay two lines.
function piece(g, f, [a, b, step, hush], T, { s, cx, cy, k }, strong = 0) {
  const { t, x, y } = f.line; g.beginPath(); g.moveTo(cx + x[a] * s, cy - y[a] * s);
  for (let i = a + 1; i <= b; i++) {
    if (t[i] > T) { const u = (T - t[i - 1]) / (t[i] - t[i - 1]); g.lineTo(cx + (x[i - 1] + (x[i] - x[i - 1]) * u) * s, cy - (y[i - 1] + (y[i] - y[i - 1]) * u) * s); break; }
    g.lineTo(cx + x[i] * s, cy - y[i] * s);
  }
  const w = (weight(step) + strong) * k;
  if (step > 0 || strong) { g.lineCap = "butt"; g.strokeStyle = NEAR; g.lineWidth = w + (.55 + w * .3) * 2; g.stroke(); }
  g.lineCap = "round"; g.strokeStyle = step > 0 ? LATE : step < 0 && !strong ? UNSURE : INK; g.lineWidth = w;
  if (hush) g.setLineDash([.1, w * 3.4]);
  g.stroke(); if (hush) g.setLineDash([]);
}
export function stroke(g, f, T, v, strong = 0) { g.lineJoin = "round"; for (const p of f.strokes) { if (f.t[p[0]] >= T) break; piece(g, f, p, T, v, strong); } }

// The plane is drawn once at each size and then stamped.
const stamps = new Map();
function stamp(size) {
  const key = Math.round(size * 20); let c = stamps.get(key); if (c) return c;
  const r = 9.5 * size; c = document.createElement("canvas"); c.width = c.height = Math.ceil(r * 2); const g = c.getContext("2d");
  g.translate(c.width / 2, c.height / 2); g.scale(size, size); g.lineJoin = "round"; g.lineWidth = 3; g.strokeStyle = NEAR; g.stroke(PLANE); g.fillStyle = INK; g.fill(PLANE); stamps.set(key, c); return c;
}
export function plane(g, f, T, v, w, h, dpr, size = 1) {
  const p = where(f, T), x = v.cx + p.x * v.s, y = v.cy - p.y * v.s; if (x < -20 || y < -20 || x > w + 20 || y > h + 20) return;
  const c = stamp(v.plane * size * dpr); g.save(); g.translate(x, y); g.rotate(p.turn); g.drawImage(c, -c.width / 2 / dpr, -c.height / 2 / dpr, c.width / dpr, c.height / dpr); g.restore();
}

export function ground(g, d, v, w, h, words = true) {
  g.fillStyle = GROUND; g.fillRect(0, 0, w, h);
  g.fillStyle = NEAR; g.beginPath(); g.arc(v.cx, v.cy, 200 * v.s, 0, 7); g.fill();
  g.lineJoin = g.lineCap = "round";
  for (const [name, colour, width] of [["river", RIVER, 1.8], ["state", STATE, 1.1], ["border", COAST, 1.2], ["coast", COAST, 1.2]]) {
    g.strokeStyle = colour; g.lineWidth = width * v.k; g.beginPath();
    for (const l of d[name]) for (let i = 0; i < l.length; i += 2) g[i ? "lineTo" : "moveTo"](v.cx + l[i] * v.s, v.cy - l[i + 1] * v.s);
    g.stroke();
  }
}

export function says(g, text, x, y, size, { colour = SMALL, weight = 500, align = "left", edge = NEAR } = {}) {
  g.font = `${weight} ${size}px Archivo, sans-serif`; g.textAlign = align; g.textBaseline = "alphabetic"; g.lineJoin = "round"; g.lineWidth = size * .34; g.strokeStyle = edge; g.strokeText(text, x, y); g.fillStyle = colour; g.fillText(text, x, y);
}

// One map. Lines go down in the order they were flown, a piece at a time, so a running clock only ever adds to the
// picture and any second drawn from nothing looks exactly the same.
export class Panel {
  constructor() { this.layers = ["back", "in", "out"].map(() => document.createElement("canvas")); }
  place(w, h, view, dpr) {
    Object.assign(this, { w, h, v: view, dpr, pens: null });
    for (const c of this.layers) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); }
  }
  show(night, land) { this.night = night; this.land = land; this.pens = null; this.lists = [pieces(night.coming), null]; this.first = Math.min(...night.going.map(f => f.at ?? f.start)); }
  later() { if (!this.lists[1]) { this.lists[1] = pieces(this.night.going); if (this.pens) this.seen[1] = this.sight(this.lists[1]); } }       // the departures, worked out when there's time or when they start
  prepare() {
    this.pens = this.layers.map(c => { const g = c.getContext("2d"); g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, c.width, c.height); g.scale(this.dpr, this.dpr); g.lineJoin = "round"; return g; });
    ground(this.pens[0], this.land, this.v, this.w, this.h); this.done = [0, 0]; this.kept = [[], []]; this.seen = this.lists.map(l => l ? this.sight(l) : []);
  }
  sight(list) {                                 // the pieces that touch the picture
    const { v, w, h } = this;
    return list.filter(([f, p]) => { const { x, y } = f.line; let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; for (let i = p[0]; i <= p[1]; i++) { const X = v.cx + x[i] * v.s, Y = v.cy - y[i] * v.s; if (X < x0) x0 = X; if (X > x1) x1 = X; if (Y < y0) y0 = Y; if (Y > y1) y1 = Y; } return x1 > -6 && y1 > -6 && x0 < w + 6 && y0 < h + 6; });
  }
  finish(T) {                                   // add the pieces flown since the last picture, or step back to a kept one if the clock went back
    if (T >= this.first) this.later(); if (!this.pens) this.prepare();
    this.seen.forEach((l, k) => {
      const g = this.pens[k + 1], layer = this.layers[k + 1], kept = this.kept[k];
      if (this.done[k] && l[this.done[k] - 1][2] > T) {
        let a = 0, b = this.done[k]; while (a < b) { const m = a + b >> 1; if (l[m][2] <= T) a = m + 1; else b = m; }
        g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, layer.width, layer.height); const from = Math.min(kept.length, Math.floor(a / KEEP)); if (from) g.drawImage(kept[from - 1], 0, 0); g.restore(); this.done[k] = from * KEEP;
      }
      while (this.done[k] < l.length && l[this.done[k]][2] <= T) {
        const [f, p] = l[this.done[k]++]; piece(g, f, p, Infinity, this.v);
        if (this.done[k] === (kept.length + 1) * KEEP) { const c = document.createElement("canvas"); c.width = layer.width; c.height = layer.height; c.getContext("2d").drawImage(layer, 0, 0); kept.push(c); }
      }
    });
  }
  // How strongly the arrivals are drawn: they step back when the planes start to leave.
  arrivals(T) { const u = Math.min(1, Math.max(0, (T - this.night.sorted + 1500) / 2400)); return 1 - .88 * u * u * (3 - 2 * u); }
  flying(T) { const n = this.night; return [n.coming.filter(f => f.start < T && T < f.end), T < this.first ? [] : n.going.filter(f => (f.at ?? f.start) < T && T < f.end)]; }
  spot(f, T) { const p = where(f, T); return { x: this.v.cx + p.x * this.v.s, y: this.v.cy - p.y * this.v.s }; }
  // Draws second T at the pen's corner. With a moving camera nothing can be kept from the last picture.
  draw(g, T, moving = false) {
    const fade = this.arrivals(T), air = this.flying(T), now = f => { for (const p of f.strokes) if (f.t[p[0]] < T && f.t[p[1]] > T) piece(g, f, p, T, this.v); }; g.lineJoin = "round";
    if (moving) { this.later(); ground(g, this.land, this.v, this.w, this.h); } else { this.finish(T); g.drawImage(this.layers[0], 0, 0, this.w, this.h); }
    for (const k of [0, 1]) {
      g.globalAlpha = k ? 1 : fade;
      if (moving) { for (const [f, p, end] of this.lists[k]) { if (end > T) break; piece(g, f, p, Infinity, this.v); } } else if (this.done[k]) g.drawImage(this.layers[k + 1], 0, 0, this.w, this.h);
      g.globalAlpha = 1; air[k].forEach(now);
    }
    for (const f of [...air[0], ...air[1]]) plane(g, f, T, this.v, this.w, this.h, this.dpr);
  }
}
const pieces = flights => flights.flatMap(f => f.strokes.map(p => [f, p, f.t[p[1]]])).sort((a, b) => a[2] - b[2]);
