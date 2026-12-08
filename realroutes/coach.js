"use strict";
// Coach: pick an intercity line and departure, then drive it stop to stop. Runs inside console.html: $, api, esc,
// show, mode, money, ding, RRMap and allMaps come from there.

// no map of its own: the tablet allows only a few WebGL maps per page, so the coach screen borrows the rides map
// (its element moves here while Coach is shown, and back when another screen is)
const cMap = rMap;
const rBox = $("rMap").parentElement, cBox = $("cMap").parentElement;
$("cMap").remove(); $("cRecenter").remove();
window.cMapHome = here => {
  const from = here ? rBox : cBox, to = here ? cBox : rBox;
  if (!from.firstElementChild) return;
  [...from.children].forEach(ch => to.appendChild(ch));
  if (rMap) { rMap.hud({}, null); rMap.pins([]); setTimeout(() => rMap.resize(), 50); }
};
const cMapNow = () => cMap;
let cBuses = [], cBusPick = "default";
let cLines = [], cSel = null, cRev = false, cLen = "normal", cGo = true, cv = null, cShownSummary = null, cWasActive = false;
const cDur = m => m >= 60 ? `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")} min` : `${m} min`;
const cClock = s => { s = Math.max(0, Math.round(s)); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60);
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}` : `${m}:${String(s % 60).padStart(2, "0")}`; };
const cKm = m => m == null ? "" : m >= 1000 ? (m / 1000).toFixed(m >= 10000 ? 0 : 1) + " km" : m + " m";
const KIND = {terminal: "Terminal", stop: "Stop", rest: "Rest stop"};

async function cLoad() {
  try { const r = await api("api/coach/lines?len=" + cLen); cLines = r.lines; cBuses = r.buses || []; cBusPick = r.bus || "default"; }
  catch (e) { return; }
  if (!cSel && cLines.length) cSel = cLines[0].id;
  cPaintPlan();
}
window.cOnShow = () => { cLoad(); setTimeout(() => cMap && cMap.resize(), 60); };

function cPaintPlan() {
  const ln = cLines.find(l => l.id === cSel); if (!ln) return;
  $("cLines").innerHTML = cLines.map(l => {
    const d = l.dirs[0];
    return `<button class="cline ${l.id === cSel ? "on" : ""}" data-id="${l.id}">
      <span class="cbadge" style="background:#${l.color}">${esc(l.id)}</span>
      <span class="ctx"><b>${esc(l.name)}</b><small>${esc(l.about)}</small><small>${d.km} km · ${cDur(d.minutes)} · ${d.stops.length} stops</small></span></button>`;
  }).join("");
  const d = ln.dirs[cRev ? 1 : 0];
  $("cDir").innerHTML = ln.dirs.map((x, k) => `<button data-v="${k}" class="${k === (cRev ? 1 : 0) ? "on" : ""}">to ${esc(x.headsign.split(",")[0])}</button>`).join("");
  const keep = $("cDep").value;
  $("cDep").innerHTML = `<option value="now">Now (boarding opens right away)</option>` +
    d.departures.map(t => `<option value="${t}">${t}</option>`).join("");
  if (keep && [...$("cDep").options].some(o => o.value === keep)) $("cDep").value = keep;
  $("cLenHint").textContent = {short: "Quick stops: a minute or so, rest stops about 5 minutes.",
    normal: "Like a real coach: 3–6 minutes at a stop, 10–15 at a rest stop.",
    long: "Unhurried: more time at every stop, more walk-ups."}[cLen];
  const opts = [["default", "A city bus (DT40L)"], ["current", "The vehicle I'm in now"]].concat(
    ...cBuses.map(b => b.configs.map(c => [`${b.model}/${c.key}`, `${b.name}: ${c.name}${c.custom ? " (yours)" : ""}`])));
  const cur = typeof cBusPick === "object" && cBusPick ? `${cBusPick.model}/${cBusPick.config || ""}` : cBusPick;
  const html = opts.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join("");
  if ($("cBus").dataset.h !== html) { $("cBus").dataset.h = html; $("cBus").innerHTML = html; $("cBus").value = cur; }
  $("cStopsTitle").textContent = `${d.from.split(",")[0]} → ${d.headsign.split(",")[0]} · ${d.km} km · ${cDur(d.minutes)}`;
  $("cPreview").innerHTML = d.stops.map((s, k) => `<li class="${s.kind}"><b>${esc(s.name)}</b>
    <small>${KIND[s.kind]}${k && k < d.stops.length - 1 ? ` · ${s.mins} min` : k ? "" : ` · boarding ${s.mins} min`}</small></li>`).join("");
}
$("cLines").onclick = e => { const b = e.target.closest(".cline"); if (b) { cSel = b.dataset.id; cPaintPlan(); } };
$("cDir").onclick = e => { const b = e.target.closest("button"); if (b) { cRev = b.dataset.v === "1"; cPaintPlan(); } };
$("cLen").onclick = e => {
  const b = e.target.closest("button"); if (!b) return;
  cLen = b.dataset.v; document.querySelectorAll("#cLen button").forEach(x => x.classList.toggle("on", x === b)); cLoad();
};
$("cGo").onclick = e => {
  const b = e.target.closest("button"); if (!b) return;
  cGo = b.dataset.v === "1"; document.querySelectorAll("#cGo button").forEach(x => x.classList.toggle("on", x === b));
};
$("cStart").onclick = async () => {
  const bv = $("cBus").value || "default";
  const bus = bv.includes("/") ? {model: bv.split("/")[0], config: bv.split("/").slice(1).join("/")} : bv;
  cBusPick = bus;
  const r = await api("api/coach", {action: "start", line: cSel, rev: cRev, dep: $("cDep").value, length: cLen, go: cGo, bus});
  $("cHint").textContent = r.ok ? "" : r.error || "Couldn't start";
};
document.querySelector("#cDrive .cctrl").onclick = e => {
  const b = e.target.closest("button"); if (!b) return;
  if (b.id === "cEnd") { if (confirm("End this coach trip?")) api("api/coach", {action: "end"}); return; }
  api("api/coach", {action: b.dataset.c});
};

function cSummary(s, c) {
  const box = $("cSummary");
  if (!s) { box.classList.remove("on"); return; }
  if (cShownSummary === c.line + c.dep0 + s.score) return;
  cShownSummary = c.line + c.dep0 + s.score;
  box.querySelector(".card").innerHTML = `
    <div class="muted">${esc(c.line)} ${esc(c.name)} · arrived at ${esc(c.headsign)}</div>
    <div class="score">${s.score}</div>
    <div class="row">${[["Your pay", money(s.pay)], ["Tickets sold", `${s.tickets} · ${money(s.fares)}`], ["Passengers", s.carried],
      ["Arrivals on time", s.on_time_pct + "%"], ["Left on time", s.departures_pct + "%"], ["Comfort", s.comfort], ["Distance", s.km + " km"],
      ["Waited for late ones", s.held]].map(([k, v]) => `<div class="stat"><b>${esc(v)}</b><span>${k}</span></div>`).join("")}
      ${s.stranded ? `<div class="stat" style="grid-column:1/-1"><b class="bad">${s.stranded}</b><span>Left at a rest stop</span></div>` : ""}
      ${s.left_behind ? `<div class="stat" style="grid-column:1/-1"><b class="bad">${s.left_behind}</b><span>Booked passengers left waiting</span></div>` : ""}
      ${s.missed ? `<div class="stat" style="grid-column:1/-1"><b class="bad">${s.missed}</b><span>Stops missed</span></div>` : ""}</div>
    <button class="go" id="cDone" style="width:100%">Done</button>`;
  $("cDone").onclick = () => { box.classList.remove("on"); api("api/coach", {action: "end"}); };
  box.classList.add("on");
  ding();
}

function renderCoach(st) {
  const c = st.coach;
  cv = c;
  const active = !!(c && c.state !== "done");
  if (mode === "coach") document.body.classList.toggle("driving", active);
  $("cPlan").style.display = c ? "none" : "";
  $("cDrive").style.display = c ? "grid" : "none";
  if (c && mode === "coach") cMapNow();
  if (c && !cWasActive && mode === "coach") setTimeout(() => cMap && cMap.resize(), 60);
  cWasActive = !!c;
  $("cPay").textContent = c ? money(c.pay) : "$0.00";
  $("cSub").textContent = c ? `${c.line} ${c.name} → ${c.headsign}` : "Intercity lines along the 401 and 416, with timed stops";
  if (!c) { if (mode === "coach" && !cLines.length) cLoad(); return; }
  cSummary(c.summary, c);
  const g = st.game || {};
  const n = c.next[0];
  let big, lbl, cls = "", sub = "";
  if (c.state === "at_stop" && c.at) {
    const a = c.at;
    if (a.left_s == null) { big = "End of line"; lbl = a.off ? `${a.off} getting off` : "Everyone's off"; cls = "ok"; }
    else if (a.left_s > 0) { big = cClock(a.left_s); lbl = `Departs ${a.dep}`; cls = a.left_s < 60 ? "late" : "early"; }
    else { big = a.ready ? "Go" : "+" + cClock(-a.left_s); lbl = a.ready ? "All aboard: close the doors and leave" : `Departure was ${a.dep}`; cls = a.ready ? "ok" : "late"; }
    const bits = [];
    if (a.off) bits.push(`<b>${a.off}</b> getting off`);
    if (a.here) bits.push(`<b>${a.here}</b> boarding`);
    if (a.coming) bits.push(a.late_runner ? `<span class="late">Someone's running for the coach!</span>` : `<b>${a.coming}</b> more expected`);
    if (a.on_break) bits.push(`<span class="${a.left_s != null && a.left_s < 120 ? "bad" : ""}"><b>${a.on_break}</b> still on their break</span>`);
    sub = `<div class="cnow">${KIND[a.kind]}: ${esc(a.name)}</div><div class="cbits">${bits.join(" · ") || "Nobody waiting"}</div>
      <div class="cbits">${a.boarded} on · ${a.alighted} off here${!c.doors && g.bus ? ` · <span class="late">open the doors to board</span>` : ""}</div>`;
  } else if (c.state === "to_stop" && n) {
    const d = c.deviation;
    big = c.eta || "–"; lbl = d == null ? "Estimated arrival" : Math.abs(d) < 120 ? "On time" : d > 0 ? `${Math.round(d / 60)} min late` : `${Math.round(-d / 60)} min early`;
    cls = d == null ? "" : Math.abs(d) < 120 ? "ok" : d > 600 ? "bad" : d > 0 ? "late" : "early";
    sub = `<div class="cnow">Next: ${esc(n.name)}</div><div class="cbits">${cKm(c.dist)} away · due ${n.arr}${n.kind === "rest" ? ` · <b>${n.mins} min rest stop</b>` : ""}
      ${n.off ? ` · ${n.off} getting off` : ""}${n.booked ? ` · ${n.booked} booked` : ""}</div>`;
  } else { big = "Done"; lbl = ""; cls = "ok"; }
  $("cMain").innerHTML = `
    <div class="chead"><span class="cbadge" style="background:#${c.color}">${esc(c.line)}</span><b>→ ${esc(c.headsign)}</b><span class="cclock">${esc(c.clock)}</span></div>
    <div class="cbig ${cls}">${esc(big)}</div><div class="clbl ${cls}">${esc(lbl)}</div>${sub}
    <div class="cstats">
      <div class="stat"><b>${c.onboard}<small>/${c.capacity}</small></b><span>On board</span></div>
      <div class="stat"><b>${c.speed}</b><span>km/h${g.speedLimit ? " · limit " + Math.round(g.speedLimit * 3.6) : ""}</span></div>
      <div class="stat"><b>${c.km_left}</b><span>km to go</span></div>
      <div class="stat"><b>${c.comfort}</b><span>Comfort</span></div></div>`;
  $("cDoors").textContent = c.doors ? "Close doors" : "Open doors";
  $("cDoors").classList.toggle("open", !!c.doors);
  $("cStops").innerHTML = c.next.map((s, k) => `<li class="${s.kind}${k ? "" : " now"}"><b>${esc(s.name)}</b>
    <small>${s.dep && k ? `${s.arr} → ${s.dep} · ${s.mins} min` : s.dep ? `departs ${s.dep}` : `arrives ${s.arr}`}${s.kind === "rest" ? " · rest stop" : ""}
    ${s.booked ? ` · ${s.booked} booked` : ""}${s.off ? ` · ${s.off} off` : ""}</small></li>`).join("");
  $("cLog").innerHTML = c.events.slice().reverse().map(e => `<span class="${e.kind}">${esc(e.text)}</span>`).join("");
  if (cMap && mode === "coach") {
    cMap.hud(g, n ? (c.state === "at_stop" && c.next[1] ? "Next: " + c.next[1].name : "Stop: " + n.name) : null);
    cMap.turn(st.nav);
    cMap.pins(c.next.filter(s => s.lat != null).map((s, k) => ({lat: s.lat, lon: s.lon, color: k ? "#ffb547" : "#f06ac0",
      label: s.name, small: k > 0, next: k === 0})));
  }
}
window.renderCoach = renderCoach;
