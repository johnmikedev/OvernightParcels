// Everything under the first screen: how late the planes landed, and the other nights at all three airports.
import { loadNight, loadGround, Panel, weight, INK, LATE, NEAR, SMALL, GRACE } from "./Map.js";
import { $, $$, calm, CITY, COMPANY, day, span, tell, near, view, labels } from "./App.js";

const NS = "http://www.w3.org/2000/svg", make = (tag, set, text) => { const e = document.createElementNS(NS, tag); for (const k in set) e.setAttribute(k, set[k]); if (text) e.textContent = text; return e; };

/* From how late it left to how late it landed, a line for every plane */
function slopes(night) {
  const box = $("#slopes"), planes = night.going.filter(f => f.late !== null && f.other !== null).sort((a, b) => a.late - b.late);
  const middle = key => { const v = night.going.map(f => f[key]).filter(v => v !== null).sort((a, b) => a - b); return (v[v.length - 1 >> 1] + v[v.length >> 1]) / 2; };
  let width = 0;
  const paint = () => {
    const W = box.clientWidth; if (!W || W === width) return; width = W; const H = Math.round(Math.min(520, Math.max(400, W * .72))), l = 84, r = W - (W > 520 ? 86 : 2), top = 34, low = H - 24, y = m => low - (m + 4) / 178 * (low - top);
    const svg = make("svg", { viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true" });
    for (const f of planes) { const d = `M${l} ${y(f.late).toFixed(1)}L${r} ${y(f.other).toFixed(1)}`, w = weight(1 + Math.floor((f.late - GRACE) / 10)); svg.append(make("path", { d, stroke: "#eaf0f6", "stroke-width": w + 1.6 }), make("path", { d, stroke: LATE, "stroke-width": w })); }
    svg.append(make("path", { d: `M${l} ${y(0)}H${r}`, stroke: INK, "stroke-width": 2.5 }));
    for (const [m, t] of [[0, "usual time"], [60, "1 hour late"], [120, "2 hours late"]]) svg.append(make("path", { d: `M${l - 7} ${y(m)}h5`, stroke: INK, "stroke-width": 1.5 }), make("text", { x: l - 12, y: y(m) + 4, "text-anchor": "end", class: m ? "" : "strong" }, t));
    svg.append(make("text", { x: l, y: 14, class: "strong" }, "Leaving Memphis"), make("text", { x: r, y: 14, class: "strong", "text-anchor": "end" }, "Landing at the other end"));
    const a = middle("late"), b = middle("other"), d = `M${l} ${y(a)}L${r} ${y(b)}`, says = (x, m, anchor) => svg.append(make("text", { x, y: y(m) + 4.5, "text-anchor": anchor, class: "strong" }, `${Math.round(m)} minutes`));
    svg.append(make("path", { d, stroke: "#eaf0f6", "stroke-width": 7 }), make("path", { d, stroke: INK, "stroke-width": 3.5 })); says(l - 12, a, "end");
    if (r < W - 9) { says(r + 10, b, "start"); svg.append(make("text", { x: r + 10, y: y(b) + 20 }, "the middle"), make("text", { x: r + 10, y: y(b) + 35 }, "plane")); }
    box.replaceChildren(svg);
  };
  paint(); new ResizeObserver(paint).observe(box);
}

/* The other nights */
async function others() {
  const list = (await (await fetch("Data/Nights.json")).json()).nights.map(([hub, date, weekday, complete, planesIn, planesOut, lateIn, lateOut, circled]) => ({ hub, date, weekday, complete, planesIn, planesOut, lateIn, lateOut, circled }));
  const grid = $("#grid"), dates = [...new Set(list.map(n => n.date))].sort(), small = innerWidth < 740, PER = small ? .92 : 1.3, ZERO = small ? 64 : 84, map = $("#onemap"), pen = map.getContext("2d"), panel = new Panel(), ground = {}, tapped = $$("#ways button");
  let pick = null, night = null, out = false, ink = 0, wanted = 0;
  for (const hub of ["MEM", "SDF", "LEJ"]) {
    const h = document.createElement("h3"), row = document.createElement("div"); h.textContent = `${COMPANY[hub]} in ${CITY[hub]}`; row.className = "row"; row.setAttribute("role", "group"); row.setAttribute("aria-label", h.textContent);
    dates.forEach((date, i) => {
      const n = list.find(n => n.hub === hub && n.date === date); if (!n) { row.append(document.createElement("b")); return; }
      const b = document.createElement("button"), bar = document.createElement("i"), t = document.createElement("span"); b.type = "button"; n.button = b; b.tabIndex = -1; b.setAttribute("aria-pressed", "false");
      b.setAttribute("aria-label", `${n.weekday} ${day(date)}, ${n.lateOut === null ? `${n.planesOut} planes left, too few to compare` : how(n.lateOut)}`); b.className = n.lateOut === null ? "few" : n.lateOut > GRACE ? "late" : "";
      const v = n.lateOut === null ? 0 : n.lateOut, tall = Math.max(2, Math.abs(v) * PER); bar.style.height = tall + "px"; bar.style.top = (v > 0 ? ZERO - tall : ZERO) + "px"; t.textContent = +date.slice(8); if (!i || date.endsWith("-01")) t.append(document.createElement("br"), i ? "Dec" : "Nov"); else if (small && +date.slice(8) % 5) t.textContent = ""; b.append(bar, t);
      if (v > GRACE) { const s = document.createElement("em"); s.textContent = Math.round(v); s.style.top = ZERO - tall - 17 + "px"; b.append(s); } b.onclick = () => choose(n); row.append(b);
    });
    row.onkeydown = e => { const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key], all = $$("button", row), i = all.indexOf(document.activeElement); if (step && all[i + step]) { all[i + step].focus(); all[i + step].click(); e.preventDefault(); } };
    grid.append(h, row);
  }
  function how(v) { return Math.abs(v) < 1 ? "the middle plane left on time" : `the middle plane left ${span(v)} ${v > 0 ? "late" : "early"}`; }
  // Dragging a finger along a row flips through its nights.
  for (const row of $$(".row", grid)) { let down = false; row.onpointerdown = e => { down = e.pointerType !== "mouse"; if (down) row.setPointerCapture(e.pointerId); }; row.onpointermove = e => { if (!down) return; const b = document.elementFromPoint(e.clientX, row.getBoundingClientRect().top + 20)?.closest(".row button"); if (b && b.getAttribute("aria-pressed") !== "true") b.click(); }; row.onpointerup = row.onpointercancel = () => { down = false; }; }

  async function choose(n) {
    const me = ++wanted; if (pick) { pick.button.setAttribute("aria-pressed", "false"); } for (const b of $$("button", n.button.parentNode)) b.tabIndex = -1;
    pick = n; n.button.setAttribute("aria-pressed", "true"); n.button.tabIndex = 0; $("#onename").textContent = `${CITY[n.hub]}, ${n.weekday} ${day(n.date)}`;
    const part = n.lateOut === null ? "" : `, the middle one ${Math.abs(n.lateOut) < 1 ? "on time" : `${span(n.lateOut)} ${n.lateOut > 0 ? "late" : "early"}`}`; $("#onesays").textContent = `${n.planesIn} planes came in. ${n.planesOut} left${part}.${n.circled > 4 ? ` ${n.circled} flew circles before they landed.` : ""}${n.complete ? "" : " Some planes are missing from this night's data."}`;
    const [g, x] = await Promise.all([ground[n.hub] ??= loadGround(n.hub), loadNight(n.hub, n.date)]); if (me !== wanted) return; night = x; night.land = g; show();
  }
  // The night draws itself in two seconds, or is simply there if motion is turned off.
  function show() {
    const w = map.clientWidth, h = map.clientHeight, dpr = Math.min(2.25, devicePixelRatio || 1); if (!night || !w) return; map.width = Math.round(w * dpr); map.height = Math.round(h * dpr);
    const v = view("", w, h, 360); panel.place(w, h, v, dpr); panel.show({ ...night, sorted: out ? -Infinity : Infinity, coming: out ? [] : night.coming, going: out ? night.going : [] }, night.land);
    const times = (out ? night.going : night.coming).filter(f => f.at).map(f => f.at).sort((a, b) => a - b), from = (times[Math.floor(times.length * .03)] ?? 32400) - (out ? 0 : 2400), to = (times[Math.ceil(times.length * .97) - 1] ?? 72000) + (out ? 2700 : 60), t0 = performance.now(), me = ++ink;
    const step = ms => { if (me !== ink) return; const u = calm.matches ? 1 : Math.min(1, (ms - t0) / 2200), T = u === 1 ? 1e6 : from + (to - from) * u; pen.setTransform(dpr, 0, 0, dpr, 0, 0); panel.draw(pen, T); labels(pen, panel, w, h); if (u < 1) requestAnimationFrame(step); };
    step(performance.now());
  }
  tapped.forEach((b, i) => b.onclick = () => { out = !!i; tapped.forEach((c, j) => c.setAttribute("aria-pressed", j === i)); show(); });
  let was = 0; new ResizeObserver(() => { if (map.clientWidth !== was) { was = map.clientWidth; show(); } }).observe(map);
  choose(list.find(n => n.hub === "SDF" && n.date === "2026-12-03")); for (const row of $$(".row", grid)) if (!$("button[tabindex='0']", row)) $("button", row).tabIndex = 0;
}

export function start(nights) {
  slopes(nights[1]);
  new IntersectionObserver((e, me) => { if (e.some(x => x.isIntersecting)) { me.disconnect(); others(); } }, { rootMargin: "600px" }).observe($("#every"));
  const host = location.hostname.match(/^([\w-]+)\.github\.io$/), repo = location.pathname.split("/")[1];
  if (host && repo) { const a = document.createElement("a"); a.href = `https://github.com/${host[1]}/${repo}`; a.textContent = "The code and the tables are here"; $("#code").append(a, "."); }
}
