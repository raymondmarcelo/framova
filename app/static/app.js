// Stream Clipper — OpusClip-style workflow, Linear-style design. Stream text always goes in as text, never as HTML.
"use strict";
const $main = document.getElementById("main");
const S = { summary: null, projects: [], settings: null, ai: {}, fonts: [], view: localStorage.getItem("sc_view") || "grid" };

// ---------- helpers
function h(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "style") e.style.cssText = v;
    else if (k === "html") e.innerHTML = v;            // ONLY used with the constant icon strings below
    else if (k in e && k !== "list" && k !== "type") { try { e[k] = v; } catch { e.setAttribute(k, v); } }
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kids.flat(Infinity)) if (k != null && k !== false) e.append(k instanceof Node ? k : String(k));
  return e;
}
const ICONS = {
  reset: '<path d="M5.5 12a6.5 6.5 0 1 0 1.9-4.6"/><path d="M5 4.5v3.5h3.5"/>',
  alL: '<path d="M4.5 4v16"/><rect x="7.5" y="7" width="11" height="4" rx="1"/><rect x="7.5" y="13" width="7" height="4" rx="1"/>',
  alCH: '<path d="M12 4v16"/><rect x="5.5" y="7" width="13" height="4" rx="1"/><rect x="8" y="13" width="8" height="4" rx="1"/>',
  alR: '<path d="M19.5 4v16"/><rect x="5.5" y="7" width="11" height="4" rx="1"/><rect x="9.5" y="13" width="7" height="4" rx="1"/>',
  alT: '<path d="M4 4.5h16"/><rect x="7" y="7.5" width="4" height="11" rx="1"/><rect x="13" y="7.5" width="4" height="7" rx="1"/>',
  alCV: '<path d="M4 12h16"/><rect x="7" y="5.5" width="4" height="13" rx="1"/><rect x="13" y="8" width="4" height="8" rx="1"/>',
  alB: '<path d="M4 19.5h16"/><rect x="7" y="5.5" width="4" height="11" rx="1"/><rect x="13" y="9.5" width="4" height="7" rx="1"/>',
  link: '<path d="M10 14a4.5 4.5 0 0 0 6.4 0l3-3a4.5 4.5 0 0 0-6.4-6.4l-1 1"/><path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3 3a4.5 4.5 0 0 0 6.4 6.4l1-1"/>',
  folder: '<path d="M3.5 7a2 2 0 0 1 2-2h4l2 2h7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>',
  clip: '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M10 9l5 3-5 3z"/>',
  scissors: '<circle cx="6" cy="7" r="2.5"/><circle cx="6" cy="17" r="2.5"/><path d="M8 8.5 19 17M8 15.5 19 7"/>',
  download: '<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>',
  heart: '<path class="fillable" d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>',
  thumbdown: '<path d="M7 4h9.5a2 2 0 0 1 2 1.6l1.3 7A2 2 0 0 1 17.8 15H14l.8 3.4a1.8 1.8 0 0 1-3.3 1.3L8 15V4zM7 4H4v11h3"/>',
  grid: '<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>',
  list: '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4-4"/>',
  more: '<circle cx="5" cy="12" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="19" cy="12" r="1.3"/>',
  back: '<path d="M15 5l-7 7 7 7"/>', chev: '<path d="M9 5l7 7-7 7"/>',
  undo: '<path d="M9 7 4 12l5 5"/><path d="M4 12h10a6 6 0 0 1 0 12h-2" transform="translate(0 -6)"/>',
  redo: '<path d="m15 7 5 5-5 5"/><path d="M20 12H10a6 6 0 0 0 0 12h2" transform="translate(0 -6)"/>',
  spark: '<path d="M12 3l2 6.2L20 12l-6 2.8L12 21l-2-6.2L4 12l6-2.8z"/>',
  cc: '<rect x="3.5" y="5.5" width="17" height="13" rx="2.5"/><path d="M10.5 10.2a2.2 2.2 0 1 0 0 3.6M16.5 10.2a2.2 2.2 0 1 0 0 3.6"/>',
  hook: '<path d="M13 4v9a4 4 0 1 1-8 0v-1"/><circle cx="13" cy="4" r="1"/>',
  mic: '<rect x="9" y="3.5" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5v3"/>',
  text: '<path d="M5 6h14M12 6v13M9 19h6"/>',
  play: '<path d="M8 5l11 7-11 7z"/>', pause: '<path d="M8 5v14M16 5v14"/>',
  prev: '<path d="M18 6l-8 6 8 6zM6 6v12"/>', next: '<path d="M6 6l8 6-8 6zM18 6v12"/>',
  waveform: '<path d="M4 10v4M8 6v12M12 3v18M16 7v10M20 10v4"/>',
  speaker: '<path d="M4 9h4l5-4v14l-5-4H4zM16 9a4 4 0 0 1 0 6M18 6a8 8 0 0 1 0 12"/>',
  muted: '<path d="M4 9h4l5-4v14l-5-4H4zM16 10l4 4M20 10l-4 4"/>',
  fit: '<path d="M4 8V5h4M16 5h4v3M20 16v3h-4M8 19H4v-3M6 12h12"/>',
  addCaption: '<path d="M13 6H4v12h9M6 10h5M6 14h4M17 9v8M13 13h8"/>',
  wand: '<path d="m4 20 11-11M14 4l1 2 2 1-2 1-1 2-1-2-2-1 2-1zM19 12l.6 1.4L21 14l-1.4.6L19 16l-.6-1.4L17 14l1.4-.6z"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/>',
  eyeOff: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><path d="M4 20 20 4"/>',
  layers: '<path d="m12 4 8.5 4.5L12 13 3.5 8.5z"/><path d="m3.5 12.5 8.5 4.5 8.5-4.5"/><path d="m3.5 16.5 8.5 4.5 8.5-4.5"/>', minus: '<path d="M5 12h14"/>',
  copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
  cal: '<rect x="4" y="5.5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3.5v4M15 3.5v4"/>',
  lyStack: '<rect x="6.5" y="2.5" width="11" height="19" rx="2"/><path d="M6.5 9.5h11"/><circle cx="12" cy="6" r="1.5"/><path d="M10.6 13.4l3.6 2.1-3.6 2.1z"/>',
  lyFull: '<rect x="6.5" y="2.5" width="11" height="19" rx="2"/><path d="M10.4 9.6l4.4 2.4-4.4 2.4z"/>',
  swapV: '<path d="M8 4v15M8 4 5 7M8 4l3 3M16 20V5M16 20l-3-3M16 20l3-3"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  finder: '<path d="M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z"/><path d="M12 4c-1.5 3-1.5 9 0 16M8 9v1M16 9v1M8 15c2.5 1.5 5.5 1.5 8 0"/>',
  upload: '<path d="M12 16V5M7 9l5-5 5 5M5 20h14"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4h6v3"/>',
  magnet: '<path d="M5 4h4v8a3 3 0 0 0 6 0V4h4v8a7 7 0 0 1-14 0z"/><path d="M5 8h4M15 8h4"/>',
  magnetOff: '<path d="M5 4h4v8a3 3 0 0 0 6 0V4h4v8a7 7 0 0 1-14 0z"/><path d="M5 8h4M15 8h4"/><path d="M3 3l18 18"/>',
  check: '<path d="m5 12 5 5 9-10"/>',
  split: '<path d="M12 3v18"/><path d="M8.5 6.5H5v11h3.5M15.5 6.5H19v11h-3.5"/>',
  cursor: '<path d="M6 4l12 7-5.5 1.5L10 18z"/>',
  sticker: '<path d="M5 5h14v8l-6 6H5z"/><path d="M13 19v-6h6"/>',
  shots: '<rect x="3.5" y="6" width="17" height="12" rx="2"/><path d="M12 6v12"/>',
};
function icon(n, cls, style) {   // SVG needs its own namespace; the markup is one of the constant ICONS strings above
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true");
  if (cls) s.setAttribute("class", cls);
  if (style) s.setAttribute("style", style);
  s.innerHTML = ICONS[n] || "";
  return s;
}
async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({ error: "bad answer from the app" }));
  if (!r.ok || d.error) throw new Error(d.error || `HTTP ${r.status}`);
  return d;
}
function toast(msg) { const t = document.getElementById("toast"); t.textContent = msg; t.classList.add("show"); clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove("show"), 2600); }
async function act(fn, ok) { try { const r = await fn(); if (ok) toast(ok); return r; } catch (e) { toast(e.message); throw e; } }
const media = (sh, f) => `/media/${encodeURIComponent(sh.run)}/${encodeURIComponent(f || sh.file)}`;
const fmtT = s => { s = Math.max(0, Math.round(s || 0)); const hh = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), ss = s % 60; return (hh ? hh + ":" + String(m).padStart(2, "0") : String(m).padStart(2, "0")) + ":" + String(ss).padStart(2, "0"); };
const fmtDate = ts => new Date(ts * 1000).toLocaleDateString(undefined, { year: "numeric", month: "2-digit", day: "2-digit" }).replace(/\//g, ".");
const copy = async (txt, msg) => { await navigator.clipboard.writeText(txt); toast(msg || "Copied"); };
const qc = sh => (sh.qc && sh.qc.level) || "";
const scoreCls = n => n >= 80 ? "" : n >= 60 ? " mid" : " low";
const gradeCls = g => /^A/.test(g) ? "" : /^B/.test(g) ? "b" : "c";
const aiLabel = () => (S.ai[S.settings && S.settings.ai] || {}).label || "AI";
const aiOn = () => S.settings && S.settings.ai !== "none";
const postText = sh => `${sh.title}\n\n${sh.hashtags}` + (sh.channel ? `\n\nCredit: ${sh.channel}` : "");
function menu(x, y, items) {   // items: [label, fn, class, shortcut keys, disabled]
  document.querySelectorAll(".menu").forEach(m => m.remove());
  const wide = items.some(it => it[3]);
  const m = h("div", { class: "menu" + (wide ? " keyed" : ""), role: "menu", style: `left:${Math.min(x, innerWidth - (wide ? 260 : 190))}px;top:${Math.min(y, innerHeight - items.length * 32 - 20)}px` },
    items.map(([label, fn, cls, keys, disabled]) => h("button", { role: "menuitem", class: cls || "", disabled: !!disabled, onclick: () => { m.remove(); fn(); } }, h("span", {}, label),
      keys ? h("span", { class: "keys" }, keys.map(k => h("kbd", {}, k))) : null)));
  document.body.append(m);
  setTimeout(() => document.addEventListener("click", () => m.remove(), { once: true }), 0);
}

// ---------- data
async function loadBase() {
  const [sm, pj] = await Promise.all([api("/api/summary"), api("/api/projects")]);
  S.summary = sm; S.projects = pj.projects;
  if (S.uiAtLoad == null && sm.version) S.uiAtLoad = sm.version.ui;
  if (!S.settings) { const st = await api("/api/settings"); S.settings = st.settings; S.ai = st.ai; S.fonts = st.fonts; S.styles = st.styles; }
  badges();
}
function badges() {
  document.querySelectorAll("#rail .badge").forEach(b => b.remove());
  const n = S.summary ? S.summary.to_review : 0;
  if (n) document.querySelector('#rail a[data-page="review"]').append(h("span", { class: "badge" }, n > 99 ? "99+" : n));
  const dot = document.getElementById("aidot");
  if (S.settings) {
    const cl = S.summary && S.summary.claude;
    const bad = S.settings.ai === "claude" && cl && !cl.loggedIn;
    dot.classList.toggle("ok", aiOn() && !bad); dot.classList.toggle("bad", !!bad);
    dot.dataset.tip = bad ? "Claude isn't connected — click to connect" : aiOn() ? `AI: ${aiLabel()} picks your clips` : "AI is off — picks by loudness + chat";
  }
}

// ---------- newer editor code on disk: every page (also the editor) offers a Reload - drafts are kept in the browser
setInterval(async () => {
  if (document.getElementById("newver")) return;
  try {
    const v = (await api("/api/summary")).version;
    if (!v || S.uiAtLoad == null || !(v.ui > S.uiAtLoad + 1)) return;
    if (typeof writeDraft === "function" && route()[0] === "edit") { try { writeDraft(); } catch {} }
    document.body.append(h("div", { id: "newver", role: "status" }, "A new version of Framova is ready.",
      h("button", { class: "btn primary sm", onclick: () => location.reload() }, "Reload"), h("span", { class: "hint" }, "Your unsaved edits are kept")));
  } catch {}
}, 15000);

// ---------- tooltips for the icon rail
document.addEventListener("mouseover", e => {
  const el = e.target.closest("[data-tip]"); const tip = document.getElementById("tip");
  if (!el) { tip.classList.remove("show"); return; }
  const r = el.getBoundingClientRect(); tip.textContent = el.dataset.tip;
  tip.style.left = (r.right + 10) + "px"; tip.style.top = (r.top + r.height / 2 - 12) + "px"; tip.classList.add("show");
});

// ---------- jobs dock + "Claude is working" + Stop all
let jobTimer = null, polling = false, pollAgain = false, seenDone = new Set(), lastJobs = [];
async function pollJobs() {
  if (polling) { pollAgain = true; return; }
  polling = true; clearTimeout(jobTimer); let delay = 6000;
  try {
    const waitingFor = E.waitJob;
    const { jobs, ai_active, now } = await api("/api/jobs");
    lastJobs = jobs;
    showAI(ai_active || [], now);
    const dock = document.getElementById("jobs"); dock.replaceChildren();
    const running = jobs.filter(j => j.status === "running");
    if (E.waitJob === waitingFor) await settleEditorJob(jobs);
    let changed = false;
    for (const j of jobs.slice(0, 6)) {
      if (j.status !== "running" && !seenDone.has(j.id)) {
        seenDone.add(j.id); changed = true;
        if (j.status === "done") toast(j.label + " — done");
      }
      const hidden = (() => { try { return localStorage.getItem("hide_" + j.id); } catch { return null; } })();
      if (j.status !== "running" && (hidden || Date.now() / 1000 - j.started > 600)) continue;
      if (j.kind === "make" && j.run && location.hash.startsWith("#p/" + j.run)) continue;   // the project page shows it
      if (j.kind === "make" && j.status === "running" && route()[0] === "home") continue;   // its project card shows % + ETA
      dock.append(h("div", { class: "job " + j.status },
        h("div", { class: "hd" }, j.status === "running" ? h("span", { class: "spin" }) : j.status === "done" ? "✓" : j.status === "stopped" ? "■" : "✕",
          h("span", {}, j.label + (j.status === "stopped" ? " (stopped)" : j.status === "failed" ? " failed" : "")),
          j.status === "running" && ai_active && ai_active.length && running.length === 1 ? h("span", { class: "who" }, ai_active[0].label) : null,
          j.run && j.kind === "make" ? h("a", { class: "btn sm ghost", href: "#p/" + j.run }, "Open") : null,
          j.status !== "running" ? h("button", { class: "iconbtn x", "aria-label": "Hide", onclick: () => { try { localStorage.setItem("hide_" + j.id, 1); } catch {} pollJobs(); } }, "✕") : null),
        h("pre", {}, j.log.slice(-2).join("\n"))));
    }
    const sb = document.getElementById("stopall"); const nb = running.length;
    sb.classList.toggle("busy", nb > 0); sb.dataset.n = nb;
    if (changed) { await loadBase(); if (route()[0] !== "edit") refresh(true); }
    else if (running.length && route()[0] === "p") refresh(true);
    else if (running.length && route()[0] === "home") { S.projects = (await api("/api/projects")).projects; refresh(true); }
    delay = (ai_active && ai_active.length) ? 1000 : running.length ? 1500 : 6000;
  } catch { delay = 6000; }
  finally { polling = false; clearTimeout(jobTimer); jobTimer = setTimeout(pollJobs, pollAgain ? 50 : delay); pollAgain = false; }
}
let aiState = { list: [], skew: 0 };
function showAI(list, serverNow) {
  aiState.list = list; if (serverNow) aiState.skew = Date.now() / 1000 - serverNow;
  const on = list.length > 0;
  document.getElementById("aibar").hidden = !on;
  document.getElementById("aidot").classList.toggle("working", on);
  document.title = on ? `● ${list[0].label} is working – Framova` : "Framova";
  if (!on) return;
  document.getElementById("aibar-who").textContent = `${list[0].label} is working`;
  document.getElementById("aibar-what").textContent = list[0].what + (list.length > 1 ? ` (+${list.length - 1})` : "");
  tickAI();
}
function tickAI() { if (aiState.list.length) document.getElementById("aibar-time").textContent = fmtT(Date.now() / 1000 - aiState.skew - aiState.list[0].started); }
setInterval(tickAI, 1000);
document.getElementById("stopall").addEventListener("click", async () => {
  if (!confirm("Stop everything that's running?\n\nDownloads, transcribing, Claude and rendering stop now. Finished clips are kept.")) return;
  try { const r = await api("/api/stop-all", {}); toast(r.jobs ? `Stopped ${r.jobs} task${r.jobs === 1 ? "" : "s"}` : "Nothing was running"); }
  catch (e) { toast(e.message); }
  await loadBase(); refresh(); pollJobs();
});

// ---------- router
const pages = { home, projects: projectsPage, p: projectPage, review: reviewAll, edit: editorPage, streamers: streamersPage, schedule: schedulePage, settings: settingsPage, setup: setupPage };
function route() { return (location.hash.slice(1) || "home").split("/").map(decodeURIComponent); }
let renderSeq = 0;
async function render() {
  const [p, ...args] = route(); const seq = ++renderSeq;
  if (!S.settings) { try { await loadBase(); } catch { return; } if (seq !== renderSeq) return; }   // a page can't draw before settings load
  document.querySelectorAll("#rail > a[data-page]").forEach(a => a.classList.toggle("on", a.dataset.page === p || (p === "p" && a.dataset.page === "projects")));
  if (S.settings && !S.settings.setup_done && p === "home") { location.hash = "#setup"; return; }
  const node = await (pages[p] || home)(...args);
  if (seq !== renderSeq || !node) return;
  $main.replaceChildren(node);
  skyFor(p);
}
// Home page sky: the user's pixel clouds (static/sky.js, assets/clouds) behind Home only, not the new-project setup
let sky = null, skyAscii = null;   // skyAscii = www.wafer.ai's character texture over the sky (sky.js AsciiSky)
function skyFor(p) {
  const isHome = !pages[p] || p === "home";   // render() falls back to home for unknown pages
  const on = isHome && !(H.link.trim() && /^https?:\/\//.test(H.link.trim()));
  if (on && !document.body.classList.contains("sky-on")) {   // arriving at Home (not a refresh of it): fade in
    document.body.classList.remove("sky-enter"); void document.body.offsetWidth; document.body.classList.add("sky-enter");
    clearTimeout(skyFor.t); skyFor.t = setTimeout(() => document.body.classList.remove("sky-enter"), 700);
  }
  document.body.classList.toggle("sky-on", on);
  if (on && !sky && window.CloudBackground) sky = CloudBackground.mount(document.getElementById("sky"));
  if (sky) on ? sky.resume() : sky.pause();
  if (on && !skyAscii && window.AsciiSky) skyAscii = AsciiSky.mount(document.getElementById("sky-ascii"));
  if (skyAscii) on ? skyAscii.resume() : skyAscii.pause();
}
async function refresh(soft) {   // re-render the current page; soft = only if nothing is being typed or played
  if (soft) {
    const a = document.activeElement;
    if (a && a.matches("input, textarea, select")) return;
    if ([...document.querySelectorAll("video")].some(v => !v.paused)) return;
    if (route()[0] === "edit") return;
  }
  const y = $main.scrollTop; await render(); $main.scrollTop = y;
}
window.addEventListener("hashchange", () => { clearTimeout(E.wordTimer); E.wordClick = null; E.player?.close(); document.querySelectorAll("video").forEach(v => v.pause()); render().then(() => { $main.scrollTop = 0; }); });

// ======================================================= EDITING STYLES (sclip/styles.py)
// Each card is a real frame rendered by the app's own caption engine (sclip/render.style_preview): exactly what you get.
function styleCard(st, selected, onPick) {
  const ratio = st.canvas ? `${st.canvas[0]}/${st.canvas[1]}` : "9/16";
  return h("button", { class: "stylecard" + (selected ? " on" : ""), role: "radio", "aria-checked": String(!!selected), onclick: () => onPick(st.id), title: st.desc },
    h("div", { class: "mock", style: `aspect-ratio:${ratio}` },
      h("img", { src: `/api/style-preview/${st.id}.jpg`, alt: `${st.label} style preview`, loading: "lazy", style: "width:100%;height:100%;object-fit:cover;display:block" })),
    h("b", {}, st.label), h("small", {}, `like ${st.ref}`));
}
function stylePicker(selected, onPick) {
  const list = S.styles || [];
  const cur = list.find(s => s.id === selected);
  return h("div", {}, h("div", { class: "stylecards", role: "radiogroup", "aria-label": "Editing style" }, list.map(st => styleCard(st, st.id === selected, onPick))),
    cur ? h("p", { class: "hint", style: "margin:8px 0 0" }, cur.desc) : null);
}

// ======================================================= HOME
let H = { file: null, link: "", tab: "clip", length: "auto", count: null, focus: "", from: "", to: "" };
// version: what this copy of the app runs, and whether newer code is waiting (restart) or this page is old (reload)
const APP_VERSION = "v109"; // bump by hand: v1, v2, v3 ...
function versionBits() {
  const v = S.summary && S.summary.version; if (!v) return { card: null, line: null };
  if (S.uiAtLoad == null) S.uiAtLoad = v.ui;
  const reload = v.ui > S.uiAtLoad + 1;
  const restartNow = async btn => { btn.disabled = true; btn.textContent = "Restarting…";
    try { await api("/api/restart", {}); } catch (e) { btn.disabled = false; btn.textContent = "Restart now"; return toast(e.message); }
    const t0 = Date.now(); await new Promise(r => setTimeout(r, 1200));
    while (Date.now() - t0 < 30000) { try { const r = await fetch("/api/summary"); if (r.ok) { const j = await r.json(); if (j.version && !j.version.restart) break; } } catch {} await new Promise(r => setTimeout(r, 700)); }
    location.reload(); };
  const card = v.restart || reload ? h("div", { class: "card", role: "status", style: "max-width:640px;margin:24px auto -40px;display:flex;align-items:center;gap:14px" },
    h("div", { style: "flex:1" }, h("b", { style: "color:var(--paper);font-weight:510" }, v.restart ? `Update ready: ${v.on_disk}` : "This page is out of date"),
      h("div", { class: "hint" }, v.restart ? `The app is still running ${v.running}. Restart to use the newest version (takes a few seconds).` : "Reload to get the newest editor.")),
    v.restart ? h("button", { class: "btn primary", onclick: e => restartNow(e.currentTarget) }, "Restart now")
      : h("button", { class: "btn primary", onclick: () => location.reload() }, "Reload")) : null;
  const line = h("div", { class: "ver hint", title: "The version is the date and time of the newest code change" },
    `Framova (MAC) ${APP_VERSION}`, h("span", { class: v.restart ? "ver-new" : "ver-ok" }, v.restart ? " · update ready" : " · up to date"));
  return { card, line };
}
// Mac access (Windows --lan): shown only on the Acer itself - the address and code to type on the other device
function lanCard() {
  const l = S.summary && S.summary.lan; if (!l || !l.on) return null;
  return h("div", { class: "card", role: "status", style: "max-width:640px;margin:24px auto -40px;display:flex;align-items:center;gap:14px" },
    h("div", { style: "flex:1" }, h("b", { style: "color:var(--paper);font-weight:510" }, "Mac access is on"),
      h("div", { class: "hint" }, "On your Mac open ", h("span", { class: "mono", style: "color:var(--paper)" }, l.url), " and type the code ",
        h("span", { class: "mono", style: "color:var(--paper);letter-spacing:.08em" }, l.code),
        ` · ${l.devices} device${l.devices === 1 ? "" : "s"} paired · home Wi-Fi only`)),
    h("button", { class: "btn", title: "New code; every paired device has to pair again", onclick: async () => {
      try { await api("/api/lan/reset", {}); S.summary = await api("/api/summary"); refresh(); toast("All devices signed out · new code"); } catch (e) { toast(e.message); } } }, "Sign out all devices"));
}
function home() {
  const s = S.settings;
  const ver = versionBits();
  if (H.count == null) H.count = s.shorts_per_run || 10;
  const fileInput = h("input", { type: "file", accept: "video/*,.mkv,.flv,.ts", class: "sr", onchange: e => { const f = e.target.files[0]; if (f) { H.file = f; H.link = ""; refresh(); } } });
  const linkInput = h("input", { type: "text", inputmode: "url", autocapitalize: "off", spellcheck: false, placeholder: "Paste a YouTube, Twitch or Kick link", value: H.link, "aria-label": "Video link",
    oninput: e => { const had = !!H.link.trim(); H.link = e.target.value; if (!!H.link.trim() !== had) { const pos = e.target.selectionStart; refresh().then(() => { const i = $main.querySelector(".drop input"); if (i) { i.focus(); i.setSelectionRange(pos, pos); } }); } },
    onchange: () => { if (H.link.trim() !== (H.infoFor || "")) refresh(); },
    onkeydown: e => { if (e.key === "Enter") go(); } });
  const ready = !!(H.file || H.link.trim());
  const drop = h("div", { class: "drop" },
    icon("link", "link"),
    H.file ? h("div", { class: "file" }, icon("clip", "link"), h("span", {}, H.file.name), h("span", { class: "faint" }, `${(H.file.size / 2 ** 20).toFixed(0)} MB`),
      h("button", { class: "btn sm ghost", onclick: () => { H.file = null; refresh(); } }, "Remove")) : linkInput,
    h("button", { class: "btn white lg", onclick: () => go(false) }, ready ? "Get clips" : "Get clips in 1 click"));
  // The whole field is the text box: a click anywhere in it (not the button) focuses the link input, and in an empty
  // field the cursor always starts at the beginning. Without this the caret could land next to the button or inside the
  // grey hint text.
  drop.addEventListener("mousedown", e => {
    if (e.button !== 0 || e.target.closest("button, label, a")) return;
    const i = drop.querySelector("input:not([type=file])");
    if (!i || (e.target === i && i.value)) return;   // typed text: let the click place the cursor normally
    e.preventDefault(); i.focus();
    const at = i.value.length; i.setSelectionRange(at, at);
  });
  drop.addEventListener("dragover", e => { e.preventDefault(); drop.classList.add("drag"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("drag"));
  drop.addEventListener("drop", e => { e.preventDefault(); drop.classList.remove("drag"); const f = e.dataTransfer.files[0]; if (f) { H.file = f; H.link = ""; refresh(); } });
  const lengths = [["auto", "Auto (15–60s)"], ["punchy", "Punchy (8–20s)"], ["short", "<30s"], ["medium", "30–60s"], ["long", "60–90s"]];
  if (!H.style) H.style = s.look.style;
  if (H.link.trim() && /^https?:\/\//.test(H.link.trim())) {   // a link: the OpusClip-style setup page
    linkInfo(H.link.trim());
    return h("div", { class: "page" }, ver.card, lanCard(), setupView(drop, lengths), ver.line);
  }
  const opts = ready ? h("div", { class: "opts" },
    h("div", { class: "full" }, h("label", { class: "f" }, "Editing style"), stylePicker(H.style, id => { H.style = id; refresh(); })),
    h("div", { class: "full" }, h("label", { class: "f" }, "Clip length"), h("div", { class: "row" }, lengths.map(([k, l]) => h("button", { class: "pill" + (H.length === k ? " on" : ""), onclick: () => { H.length = k; refresh(); } }, l)))),
    h("div", {}, h("label", { class: "f", for: "hc" }, `Number of clips: ${H.count}`), h("input", { type: "range", id: "hc", min: 1, max: 30, value: H.count, oninput: e => { H.count = +e.target.value; e.target.previousSibling.textContent = `Number of clips: ${H.count}`; } })),
    h("div", {}, h("label", { class: "f" }, "Processing timeframe (optional)"), h("div", { class: "row", style: "flex-wrap:nowrap" },
      h("input", { type: "text", placeholder: "0:00:00", value: H.from, "aria-label": "From", oninput: e => { H.from = e.target.value; } }), h("span", { class: "faint" }, "to"),
      h("input", { type: "text", placeholder: "end", value: H.to, "aria-label": "To", oninput: e => { H.to = e.target.value; } }))),
    h("div", { class: "full" }, h("label", { class: "f", for: "hf" }, "Include specific moments (optional)"),
      h("input", { type: "text", id: "hf", placeholder: aiOn() ? "e.g. police chases, funny fails, when he finds the bank" : "Needs AI: turn it on in Settings", value: H.focus, disabled: !aiOn(), oninput: e => { H.focus = e.target.value; } })),
    h("div", { class: "full row", style: "margin-top:10px" }, h("span", { class: "hint" }, aiOn() ? `${aiLabel()} reads the whole transcript and picks the clips · runs on this Mac` : "No AI: clips are picked by loudness and chat spikes"))) : null;
  const projectList = h("div", { class: "projects", id: "home-projects" });
  const projectCount = h("span", { class: "home-project-count", "aria-live": "polite" });
  const showProjects = () => {
    const q = (H.projectQuery || "").trim().toLocaleLowerCase();
    const matches = q ? S.projects.filter(p => (p.title || "").toLocaleLowerCase().includes(q)) : S.projects.slice(0, 10);
    projectCount.textContent = q ? `${matches.length} found` : "";
    projectList.replaceChildren(...(matches.length ? matches.map(projCard) : [   // only reached while searching
      h("div", { class: "home-empty" }, icon("search"), h("b", {}, "No matching projects"), h("span", {}, "Try a different name."))]));
  };
  showProjects();
  const projectSearch = h("input", { type: "search", placeholder: "Find a project", "aria-label": "Search projects", "aria-controls": "home-projects", value: H.projectQuery || "",
    oninput: e => { H.projectQuery = e.target.value; showProjects(); },
    onkeydown: e => { if (e.key === "Escape") { e.target.value = H.projectQuery = ""; showProjects(); e.target.blur(); } } });
  const cl = S.summary && S.summary.claude;
  const needClaude = s.ai === "claude" && cl && !cl.loggedIn;
  return h("div", { class: "page home-page" },
    h("h1", { class: "sr" }, "Home"),
    h("div", { class: "home-notices" }, ver.card, lanCard(),
    needClaude ? h("div", { class: "card", role: "alert", style: "max-width:640px;margin:24px auto -40px;display:flex;align-items:center;gap:14px;box-shadow:rgba(217,119,87,.45) 0 0 0 1px inset" },
      h("span", { style: "width:32px;height:32px;border-radius:9px;background:var(--claude);display:grid;place-items:center;flex:none" }, icon("spark", null, "width:17px;height:17px;fill:#fff;stroke:none")),
      h("div", { style: "flex:1" }, h("b", { style: "color:var(--paper);font-weight:510" }, cl.installed ? "Claude isn't connected" : "Claude Code isn't installed"),
        h("div", { class: "hint" }, "Until it is, clips are picked by loudness and chat only.")),
      h("a", { class: "btn primary", href: "#settings" }, cl.installed ? "Connect Claude" : "Set up")) : null),
    h("div", { class: "hero" },
      h("nav", { class: "hero-tabs", "aria-label": "Create" },
        h("button", { class: "on", "aria-current": "page", onclick: () => $main.querySelector(".drop input")?.focus() }, icon("clip"), "Clip long video"),
        h("button", { class: "open", onclick: () => { const c = S.projects.find(p => p.clips); c ? (location.hash = "#p/" + c.id) : toast("Make a project first"); } }, icon("scissors"), "Open editor")),
      h("section", { class: "hero-card", "aria-label": "Add a video" }, drop,
        h("div", { class: "below" }, h("button", { class: "btn ghost", "aria-label": "Upload a video", onclick: () => fileInput.click() }, icon("folder"), "Upload"), fileInput,
          h("button", { class: "btn ghost home-discover", title: `Find newest “${s.query}” videos`, onclick: () => go(true) }, icon("search"), `Find newest “${s.query}” videos`)),
        opts)),
    h("nav", { class: "recipes", "aria-label": "Quick actions" },
      [["Clip gaming streams", "clip", () => $main.querySelector(".drop input")?.focus(), true],
       ["Speech cleanup", "wand", () => toast("Open a clip, then press Speech cleanup in the editor")],
       ["Reframe", "grid", () => toast("Open a clip to adjust the facecam and gameplay layout in the editor")],
       ["Review", "heart", () => { location.hash = "#review"; }], ["Calendar", "cal", () => { location.hash = "#schedule"; }]]
        .map(([label, ic, fn, dot]) => h("button", { class: "pill", onclick: fn }, icon(ic), label, dot ? h("span", { class: "new" }) : null))),
    // the heading row always shows; with no projects there is no
    // empty box and no search (user removed them)
    h("section", { class: "home-recent" + (S.projects.length ? "" : " none") },
      h("div", { class: "section-head" }, h("h2", {}, "Recent projects"), h("a", { href: "#projects" }, "View all", icon("chev")), projectCount,
        S.projects.length ? h("label", { class: "home-search" }, icon("search"), projectSearch) : null),
      S.projects.length ? projectList : null));
}
// ---------- new-project setup (link pasted): video + range, settings, time estimate
const fmtHMS = s => { s = Math.max(0, Math.round(s)); return `${Math.floor(s / 3600)}:${String(Math.floor(s / 60) % 60).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`; };
const parseHMS = v => { const p = String(v).trim().split(":").map(Number); if (!p.length || p.some(x => !isFinite(x))) return null; return p.reduce((a, x) => a * 60 + x, 0); };
function linkInfo(url) {
  if (H.infoFor === url) return;
  H.infoFor = url; H.info = null; H.infoErr = ""; H.rangeA = 0; H.rangeB = null; H.from = H.to = "";
  clearTimeout(H.infoT);
  H.infoT = setTimeout(async () => {
    try { const d = await api("/api/link?url=" + encodeURIComponent(url)); if (H.infoFor === url) { H.info = d; H.rangeB = d.duration || null; } }
    catch (e) { if (H.infoFor === url) H.infoErr = e.message; }
    if (H.infoFor === url && !$main.querySelector("input:focus")) refresh();
  }, 500);
}
function setWindow(a, b) {   // seconds; the full video = no window
  const D = H.info?.duration || 0;
  a = Math.max(0, Math.min(a, D)); b = Math.max(a + 10, Math.min(b, D));
  H.rangeA = a; H.rangeB = b;
  const full = a < 1 && b > D - 1;
  H.from = full ? "" : fmtHMS(a); H.to = full ? "" : fmtHMS(b);
}
// Rough time on this PC, measured on real runs (2026-11-23): fetch audio ~0.6 s per min of video, YouTube transcript
// a few s (Whisper much longer), Claude picking ~30 s per 50 min, per clip: moment download ~1.1x its window,
// cam/game + Whisper ~60 s, Claude edit ~40 s, render ~2.5x the clip length; 2 clips render side by side.
function estimate(n, lengthKey) {
  const D = H.info?.duration || 3600, span = Math.max(60, (H.rangeB ?? D) - (H.rangeA || 0));
  const youtube = /youtu\.?be/.test(H.infoFor || ""), ai = aiOn();
  const clipLen = { auto: 40, punchy: 14, short: 25, medium: 45, long: 75 }[lengthKey] || 40;
  const read = 6 + D / 60 * 0.6 + (youtube && S.settings.youtube_transcript !== false ? 5 : span * 0.12);
  const find = ai ? Math.max(20, span / 3000 * 30) : 10;
  const per = (clipLen + 40) * 1.1 + 60 + (ai && S.settings.ai_editor !== false ? 40 : 0) + clipLen * 2.5;
  const workers = Math.max(1, +S.settings.workers || 2);
  const make = per * Math.max(1, n / (workers * 0.8));
  return { read, find, make, total: read + find + make, youtube };
}
const fmtDur = s => s < 90 ? `${Math.round(s / 5) * 5 || 5} s` : s < 3600 ? `${Math.round(s / 60)} min` : `${Math.floor(s / 3600)} h ${Math.round(s % 3600 / 60)} min`;
function setupView(drop, lengths) {
  const I = H.info, D = I?.duration || 0;
  if (I && H.rangeB == null) H.rangeB = D;
  const leave = () => { H.link = ""; H.infoFor = null; H.info = null; H.from = H.to = ""; refresh(); };
  const caret = () => icon("chev", "su-caret");
  const sel = (label, value, options, onset) => h("label", { class: "su-sel" }, label ? h("span", {}, label) : null,
    h("select", { onchange: e => onset(e.target.value) }, options.map(([v, l]) => h("option", { value: v, selected: String(v) === String(value) }, l))), caret());
  const toggle = (on, onflip, title) => h("button", { class: "su-toggle" + (on ? " on" : ""), role: "switch", "aria-checked": String(on), title: title || "", disabled: !onflip,
    onclick: () => onflip && onflip() }, h("i"));
  // --- card 1: video (thumbnail + language/genre) and Adjust range
  const thumb = h("div", { class: "su-thumb" },
    h("div", { class: "su-img" },
      I?.thumb ? h("img", { src: "/api/link/img/" + I.thumb, alt: I.title || "" }) : h("div", { class: "su-thumb-empty" }, H.infoErr || "Loading…"),
      I?.height ? h("span", { class: "su-badge" }, `${Math.min(1080, I.height)}p`) : null,
      h("button", { class: "su-trash", title: "Remove this video", "aria-label": "Remove this video", onclick: leave }, icon("trash"))),
    h("div", { class: "su-meta" },
      sel("Speech language:", "en", [["en", "English"]], () => {}),
      sel("Genre:", H.genre || "auto", [["auto", "Auto"], ["gaming", "Gaming"], ["chatting", "Just chatting"], ["irl", "IRL"], ["podcast", "Podcast"], ["sports", "Sports"]], v => { H.genre = v; })));
  const startBox = h("input", { class: "su-time", value: fmtHMS(H.rangeA || 0), "aria-label": "Start", disabled: !I,
    onchange: e => { const v = parseHMS(e.target.value); if (v != null) setWindow(v, H.rangeB ?? D); refresh(); } });
  const endBox = h("input", { class: "su-time", value: fmtHMS(H.rangeB ?? D), "aria-label": "End", disabled: !I,
    onchange: e => { const v = parseHMS(e.target.value); if (v != null) setWindow(H.rangeA || 0, v); refresh(); } });
  const spanLbl = h("span", { class: "su-span" }, I ? fmtHMS((H.rangeB ?? D) - (H.rangeA || 0)) : "–");
  const win = h("div", { class: "su-win" }, h("i", { class: "l" }), h("i", { class: "r" }));
  const bar = h("div", { class: "su-bar" + (I ? "" : " off"), style: I?.strip ? `background-image:url("/api/link/img/${I.strip}")` : "" }, win);
  const place = () => { if (!D) return; win.style.left = (100 * (H.rangeA || 0) / D) + "%"; win.style.right = (100 - 100 * (H.rangeB ?? D) / D) + "%";
    startBox.value = fmtHMS(H.rangeA || 0); endBox.value = fmtHMS(H.rangeB ?? D); spanLbl.textContent = fmtHMS((H.rangeB ?? D) - (H.rangeA || 0)); };
  place();
  bar.addEventListener("pointerdown", e => {
    if (!D) return;
    const box = bar.getBoundingClientRect(), at = x => (x - box.left) / box.width * D;
    const t = at(e.clientX), a = H.rangeA || 0, b = H.rangeB ?? D, near = 14 / box.width * D;
    const mode = Math.abs(t - a) < near ? "a" : Math.abs(t - b) < near ? "b" : t > a && t < b ? "move" : t < a ? "a" : "b";
    const grab = t - a, len = b - a;
    bar.setPointerCapture(e.pointerId);
    const mv = ev => { const x = at(ev.clientX);
      if (mode === "a") setWindow(Math.min(x, (H.rangeB ?? D) - 10), H.rangeB ?? D);
      else if (mode === "b") setWindow(H.rangeA || 0, Math.max(x, (H.rangeA || 0) + 10));
      else { const s0 = Math.max(0, Math.min(D - len, x - grab)); setWindow(s0, s0 + len); }
      place(); };
    mv(e);
    bar.onpointermove = mv;
    bar.onpointerup = () => { bar.onpointermove = bar.onpointerup = null; refresh(); };
  });
  const partial = I && (H.rangeA > 0 || (H.rangeB ?? D) < D);
  const rangeCol = h("div", { class: "su-range" },
    h("div", { class: "su-rhead" }, h("span", {}, "Adjust range ", h("span", { class: "su-info", title: "Only this part of the video is searched for clips. Drag the edges or the window, or type the times." }, "i")),
      h("button", { class: "su-saver", disabled: !partial, onclick: () => { setWindow(0, D); refresh(); } }, partial ? "Whole video" : "Time saver")),
    bar,
    h("div", { class: "su-times" }, startBox, spanLbl, endBox),
    h("div", { class: "su-layout" }, h("span", { class: "faint" }, "Layout"), h("span", { class: "su-phone" }), h("span", {}, "9:16, auto layout"),
      h("span", { class: "faint", title: "Every clip gets cam + game, full game or camera only, picked per clip and changeable in the editor" }, "picked per clip")));
  const videoCard = h("div", { class: "su-card su-video" }, thumb, rangeCol);
  // --- card 2: clipping + captions
  if (H.captions == null) H.captions = true;
  const strip = h("div", { class: "su-styles" }, (S.styles || []).map(st => h("button", { class: "su-style" + (st.id === H.style ? " on" : ""), title: st.desc, onclick: () => { H.style = st.id; refresh(); } },
    st.id === H.style ? h("span", { class: "su-selected" }, "Selected") : null,
    h("img", { src: `/api/style-preview/${st.id}.jpg`, alt: "", loading: "lazy" }),
    h("b", {}, st.label))));
  const settings = h("div", { class: "su-card su-settings" },
    h("div", { class: "su-row" }, h("span", { class: "su-ic" }, icon("scissors")), h("b", {}, "Clipping"), toggle(true, null, "Always on: the app finds the clips")),
    h("div", { class: "su-picks" },
      sel("AI picks:", H.count, [["auto", "Auto"], ...Array.from({ length: 30 }, (_, i) => [i + 1, String(i + 1)])], v => { H.count = v === "auto" ? "auto" : +v; refresh(); }),
      sel("Clip length:", H.length, lengths, v => { H.length = v; refresh(); })),
    h("div", { class: "su-mhead" }, h("label", { for: "hf" }, "Moments to include (optional)"),
      h("span", { title: "Describe what to look for in plain words, e.g. \"when he finally sees his son\" or \"every police chase\"." }, "How to prompt ", h("span", { class: "su-info" }, "i"))),
    h("input", { type: "text", id: "hf", placeholder: aiOn() ? "Example: find moments when he finally meets his son" : "Needs AI: turn it on in Settings", value: H.focus, disabled: !aiOn(), oninput: e => { H.focus = e.target.value; } }),
    h("div", { class: "su-ess" }, "Essentials"),
    h("div", { class: "su-row" }, h("span", { class: "su-ic" }, icon("cc")), h("b", {}, "Captions"), toggle(H.captions, () => { H.captions = !H.captions; refresh(); })),
    h("div", { class: "su-stylewrap" + (H.captions ? "" : " off") }, strip));
  // --- summary: time instead of credits
  const n = H.count === "auto" ? (S.settings.shorts_per_run || 10) : H.count;
  const est = estimate(n, H.length);
  const line = (l, v) => h("div", { class: "su-line" }, h("span", {}, l), h("span", {}, v));
  const summary = h("aside", { class: "su-sum" },
    h("b", { class: "su-sum-h" }, "Summary"),
    line("Reading the video", "≈ " + fmtDur(est.read)),
    line("Finding the moments", "≈ " + fmtDur(est.find)),
    line(`Making ${n} clip${n === 1 ? "" : "s"}`, "≈ " + fmtDur(est.make)),
    h("div", { class: "su-rule" }),
    line(aiOn() ? `${aiLabel()} picks and edits` : "Picked by loudness and chat", H.captions ? "Captions on" : "Captions off"),
    h("div", { class: "su-rule" }),
    h("div", { class: "su-line su-total" }, h("span", {}, "Estimated time"), h("span", {}, "≈ " + fmtDur(est.total))),
    h("button", { class: "su-go", disabled: !I && !H.infoErr, onclick: () => go(false) }, "Create"),
    h("p", { class: "su-note" }, "Runs on this computer. Nothing is posted."));
  const top = h("div", { class: "su-back" }, h("button", { "aria-label": "Back", onclick: leave }, icon("back")), h("span", {}, I?.title || "New project"));
  return h("div", {}, top, h("div", { class: "setup" }, h("div", { class: "su-main" }, videoCard, settings), summary));
}
async function go(search) {
  search = search === true;   // only the "Find newest" button searches; anything else uses your link or file
  if (search && (H.file || H.link.trim())) { if (!confirm("Search YouTube for the newest videos instead of the link/file you added?")) return; H.file = null; H.link = ""; }
  if (!search && !H.file && !H.link.trim()) { toast("Paste a link or upload a video"); return; }
  const genre = { gaming: "Gaming stream", chatting: "Just chatting stream", irl: "IRL stream", podcast: "Podcast", sports: "Sports stream" }[H.genre];
  const body = { eta: Math.round(estimate(H.count === "auto" ? (S.settings.shorts_per_run || 10) : H.count, H.length).total),
    count: H.count === "auto" ? (S.settings.shorts_per_run || 10) : H.count, captions: H.captions !== false, length: H.length, focus: [genre, H.focus.trim()].filter(Boolean).join(". "), style: H.style, window: (H.from || H.to) ? `${H.from || "0"}-${H.to || "99:00:00"}` : "" };
  try {
    if (H.file) {
      toast("Uploading… keep this page open");
      const up = await fetch("/api/upload", { method: "POST", headers: { "X-Filename": encodeURIComponent(H.file.name), "Content-Type": "application/octet-stream" }, body: H.file }).then(r => r.json());
      if (up.error) throw new Error(up.error);
      body.file = up.path;
    } else if (!search) body.links = H.link.trim();
    const r = await api("/api/make", body);
    // stay on Home (OpusClip): the new project's card shows "15% (ETA 4m)"; click it to open the project
    H.file = null; H.link = ""; H.focus = ""; H.infoFor = null; H.info = null; H.from = H.to = ""; H.rangeA = 0; H.rangeB = null; H.projectQuery = "";
    if (route()[0] !== "home") location.hash = "#home";
    await loadBase(); await refresh(); pollJobs();
    document.querySelector(".projects")?.scrollIntoView({ behavior: "smooth", block: "center" });
  } catch (e) { toast(e.message); }
}
// time left: the start estimate counted down, handed over to the measured pace as progress grows
function etaLeft(p) {
  const pct = Math.max(0, Math.min(99, p.progress || 0)), took = Math.max(0, (p.now || Date.now() / 1000) - p.created);
  const plan = p.eta ? p.eta - took : null;
  const pace = pct >= 5 && took > 15 ? took * (100 - pct) / pct : null;
  const left = plan == null ? pace : pace == null ? plan : plan * (1 - pct / 100) + pace * pct / 100;
  if (left == null) return "";
  if (left < 60) return "<1m";
  return left < 3600 ? `${Math.round(left / 60)}m` : `${Math.floor(left / 3600)}h ${Math.round(left % 3600 / 60)}m`;
}
// Project card = OpusClip's (user's screenshot): thumbnail with a status strip along its bottom and a "New" badge,
// then the title + ⋯ menu, then "N clips | date". On Home each card sits on its own dark frosted tile (.home-recent).
function projCard(p) {
  const st = p.status, open = () => { location.hash = "#p/" + p.id; };
  const fresh = p.created && Date.now() / 1000 - p.created < 86400;
  const clips = p.clips ? `${p.clips} clip${p.clips === 1 ? "" : "s"}` : st === "processing" ? "Making clips" : "No clips";
  const menuBtn = h("button", { class: "iconbtn", "aria-label": "Project menu", onclick: e => { e.stopPropagation(); projMenu(p, e.clientX, e.clientY); } }, icon("more"));
  let strip = null, cover = null;
  if (st === "processing") {
    const eta = etaLeft(p);
    cover = h("div", { class: "eta-pill" }, icon("clock"), `${Math.round(p.progress || 0)}%` + (eta ? ` (ETA ${eta})` : ""));
    strip = h("div", { class: "strip" }, h("span", {}, `${p.step || "Working"}…`), h("div", { class: "bar" }, h("i", { style: `width:${p.progress || 2}%` })));
  } else if (st === "failed" || st === "stopped") {
    strip = h("div", { class: "strip" }, h("span", { class: "state " + st }, st === "failed" ? "Failed" : "Stopped"), h("span", { class: "dim" }, " · open to see why"));
  }
  return h("div", { class: "proj", tabindex: 0, role: "link", title: st === "processing" ? `${p.step}${p.detail ? " · " + p.detail : ""}` : null, onclick: open,
    onkeydown: e => { if (e.target === e.currentTarget && e.key === "Enter") open(); } },
    h("div", { class: "thumb" + (st === "processing" ? " working" : "") },
      p.thumbnail ? h("img", { src: p.thumbnail, alt: "", loading: "lazy", onerror: e => e.target.remove() }) : null,
      fresh ? h("span", { class: "badge-new" }, "New") : null, cover, strip),
    h("div", { class: "meta" },
      h("div", { style: "min-width:0;flex:1" }, h("b", {}, p.title),
        h("small", {}, h("span", {}, clips), h("i", { class: "sep" }), h("span", {}, fmtDate(p.created)))),
      menuBtn));
}
function projMenu(p, x, y) {
  menu(x, y, [["Open", () => { location.hash = "#p/" + p.id; }],
    ["Rename", async () => { const t = prompt("Project name", p.title); if (t) { await act(() => api("/api/project/rename", { run: p.id, title: t })); await loadBase(); refresh(); } }],
    ["Show in Finder", () => api("/api/open-folder", { run: p.id })],
    ["Delete project", async () => { if (!confirm(`Delete “${p.title}” and all its clips? This can't be undone.`)) return; await act(() => api("/api/project/delete", { run: p.id }), "Project deleted"); await loadBase(); if (route()[0] === "p") location.hash = "#home"; else refresh(); }, "danger"]]);
}
function projectsPage() {
  return h("div", {}, h("div", { class: "topbar" }, h("div", { class: "crumbs" }, h("b", {}, "Projects")), h("div", { class: "grow" }), h("a", { class: "btn primary", href: "#home" }, icon("plus"), "New project")),
    h("div", { class: "page" }, S.projects.length ? h("div", { class: "projects", style: "margin-top:8px" }, S.projects.map(projCard)) : h("div", { class: "empty" }, "No projects yet.")));
}

// ======================================================= PROJECT
let P = { q: "", sort: "score", filter: "all" };
async function projectPage(rid, sub) {
  if (sub === "review") return reviewPage(rid);
  let data; try { data = await api("/api/project/" + encodeURIComponent(rid)); } catch { return h("div", { class: "page" }, h("div", { class: "empty" }, "Project not found. ", h("a", { href: "#home", style: "color:var(--paper)" }, "Back home"))); }
  const pr = data.project;
  const latest = {}; for (const c of data.clips) if (!latest[c.root] || c.version > latest[c.root].version) latest[c.root] = c;
  let clips = Object.values(latest);
  const q = P.q.toLowerCase();
  if (q) clips = clips.filter(c => (c.title + " " + c.hook + " " + c.text + " " + c.analysis).toLowerCase().includes(q));
  if (P.filter !== "all") clips = clips.filter(c => P.filter === "review" ? !c.decision : c.decision === P.filter);
  clips.sort((a, b) => P.sort === "time" ? a.start - b.start : (b.score || 0) - (a.score || 0));
  const job = lastJobs.find(j => j.run === rid && j.status === "running");
  const search = h("label", { class: "search" }, icon("search"), h("input", { type: "search", placeholder: "Find keywords or moments…", value: P.q, "aria-label": "Search clips",
    oninput: e => { P.q = e.target.value; const pos = e.target.selectionStart; refresh().then(() => { const i = $main.querySelector(".search input"); if (i) { i.focus(); i.setSelectionRange(pos, pos); } }); } }), h("kbd", {}, "⌘K"));
  return h("div", {},
    h("div", { class: "topbar" }, h("div", { class: "crumbs" }, h("a", { href: "#projects" }, "My projects"), h("span", {}, "/"), h("b", {}, pr.title)), h("div", { class: "grow" }), search, h("div", { class: "grow" }),
      clips.some(c => !c.decision) ? h("a", { class: "btn", href: `#p/${rid}/review` }, "Review clips") : null,
      h("button", { class: "iconbtn", "aria-label": "Project menu", onclick: e => projMenu(pr, e.clientX, e.clientY) }, icon("more"))),
    h("div", { class: "page", style: "padding-top:0" },
      pr.status === "processing" || job ? processing(pr, job) : null,
      pr.status === "failed" ? h("div", { class: "card", style: "margin-top:16px;box-shadow:rgba(235,87,87,.5) 0 0 0 1px inset" }, h("h2", {}, "This project failed"), h("p", { class: "hint" }, pr.detail || "See the log.")) : null,
      pr.guard_note ? h("div", { class: "card", role: "status", style: "margin-top:16px;box-shadow:rgba(212,255,42,.35) 0 0 0 1px inset" }, h("h2", {}, "Blocked a possible prompt injection"),
        h("p", { style: "margin:6px 0 0;color:var(--mist)" }, pr.guard_note, " Nothing else to do: Claude never saw it, and it can't run anything anyway.")) : null,
      pr.ai_warning ? h("div", { class: "card", role: "alert", style: "margin-top:16px;box-shadow:rgba(242,201,76,.5) 0 0 0 1px inset" }, h("h2", { style: "color:var(--amber)" }, "Claude didn't pick these clips"),
        h("p", { style: "margin:6px 0 0;color:var(--mist)" }, pr.ai_warning), h("div", { class: "row", style: "margin-top:12px" }, h("a", { class: "btn", href: "#settings" }, "Test connection in Settings"))) : null,
      h("div", { class: "subbar" },
        h("div", { class: "seg" }, h("button", { class: S.view === "grid" ? "on" : "", "aria-label": "Grid view", onclick: () => setView("grid") }, icon("grid")), h("button", { class: S.view === "list" ? "on" : "", "aria-label": "List view", onclick: () => setView("list") }, icon("list"))),
        h("span", { class: "title" }, `Clips (${Object.keys(latest).length})`),
        pr.source_url && pr.source_url.startsWith("http") ? h("a", { class: "tag", href: pr.source_url, target: "_blank", rel: "noopener", title: pr.source_url }, "Source: ", pr.channel || new URL(pr.source_url).hostname, " ↗") : null,
        pr.options && pr.options.length && pr.options.length !== "auto" ? h("span", { class: "tag" }, { short: "<30s", medium: "30–60s", long: "60–90s" }[pr.options.length]) : null,
        pr.options && pr.options.focus ? h("span", { class: "tag violet" }, `“${pr.options.focus}”`) : null,
        h("div", { class: "grow" }),
        h("div", { class: "seg" }, [["all", "All"], ["review", "To review"], ["approved", "Liked"], ["rejected", "Disliked"]].map(([k, l]) => h("button", { class: P.filter === k ? "on" : "", onclick: () => { P.filter = k; refresh(); } }, l))),
        h("select", { "aria-label": "Sort", style: "width:auto", onchange: e => { P.sort = e.target.value; refresh(); } }, h("option", { value: "score", selected: P.sort === "score" }, "Sort: Score"), h("option", { value: "time", selected: P.sort === "time" }, "Sort: Time in video")),
        h("button", { class: "btn", onclick: async () => { const t = clips.map(c => `#${c.rank || ""} ${postText(c)}`).join("\n\n------\n\n"); t ? copy(t, `Copied post text of ${clips.length} clips`) : toast("No clips yet"); } }, icon("copy"), "Copy all post text")),
      clips.length ? (S.view === "list" ? h("div", {}, clips.map(listRow)) : h("div", { class: "clips" }, clips.map(gridCard)))
        : pr.status === "processing" ? null : h("div", { class: "empty" }, q || P.filter !== "all" ? "No clips match." : "No clips in this project.")));
}
function setView(v) { S.view = v; try { localStorage.setItem("sc_view", v); } catch {} refresh(); }
function processing(pr, job) {
  if (job && job.kind !== "make" && pr.status !== "processing")   // one clip saving / exporting, not the whole project
    return h("div", { class: "card progress-card", style: "margin-top:20px" },
      h("div", {}, h("h2", {}, job.label ? `${job.label}…` : "Saving clip…"),
        h("p", { class: "hint", style: "margin:4px 0 0" }, "Drawing your edited clip into a new MP4 (no download or transcribing)."),
        h("button", { class: "btn danger", style: "margin-top:10px", onclick: () => document.getElementById("stopall").click() }, "Stop")),
      h("div", {}, h("h3", { style: "margin-bottom:8px" }, "Log"), h("div", { class: "log" }, job.log.join("\n") || "…")));
  const steps =["Downloading", "Transcribing", "Finding moments", "Claude is choosing clips", "Rendering"];
  const idx = Math.max(0, steps.indexOf(pr.step));
  return h("div", { class: "card progress-card", style: "margin-top:20px" },
    h("div", {}, h("h2", {}, pr.step === "Queued" ? "Starting…" : `${pr.step}…`), h("p", { class: "hint", style: "margin:4px 0 0" }, pr.detail || ""),
      h("div", { class: "bigbar" }, h("i", { style: `width:${pr.progress || 2}%` })),
      h("ul", { class: "steps" }, steps.filter(st => aiOn() || st !== "Claude is choosing clips").map((st, i) => {
        const k = steps.indexOf(st); return h("li", { class: k < idx ? "done" : k === idx ? "now" : "" }, h("i"), st);
      })),
      h("button", { class: "btn danger", style: "margin-top:10px", onclick: () => document.getElementById("stopall").click() }, "Stop")),
    h("div", {}, h("h3", { style: "margin-bottom:8px" }, "Log"), h("div", { class: "log" }, job ? job.log.join("\n") : "…")));
}
function clipActions(c, extra) {
  return [
    h("button", { class: "iconbtn" + (c.decision === "approved" ? " on" : ""), "aria-label": c.decision === "approved" ? "Liked" : "Like", title: "Like (approve)", onclick: e => { e.stopPropagation(); decide(c, "approved"); } }, icon("heart")),
    h("button", { class: "iconbtn" + (c.decision === "rejected" ? " off" : ""), "aria-label": "Dislike", title: "Dislike (reject)", onclick: e => { e.stopPropagation(); decide(c, "rejected"); } }, icon("thumbdown")),
    h("a", { class: "iconbtn", href: media(c), download: c.file, "aria-label": "Download", title: "Download", onclick: e => e.stopPropagation() }, icon("download")),
    h("a", { class: "iconbtn", href: `#edit/${encodeURIComponent(c.run)}/${encodeURIComponent(c.name)}`, "aria-label": "Edit clip", title: "Edit clip" }, icon("scissors")), extra];
}
async function decide(c, d) { const next = c.decision === d ? null : d; await act(() => api("/api/decide", { key: c.key, decision: next })); c.decision = next; await loadBase(); refresh(); }
function gridCard(c) {
  const vid = h("div", { class: "vid", onclick: () => { location.hash = `#edit/${encodeURIComponent(c.run)}/${encodeURIComponent(c.name)}`; } },
    c.cover ? h("img", { src: media(c, c.cover), alt: "", loading: "lazy" }) : null,
    h("div", { class: "tl" }, qc(c) && qc(c) !== "PASS" ? h("span", { class: "tag " + qc(c) }, qc(c)) : null, c.version > 1 ? h("span", { class: "tag" }, "edited") : null),
    h("span", { class: "dur" }, fmtT(c.duration)));
  vid.addEventListener("mouseenter", () => { let v = vid.querySelector("video"); if (!v) { v = h("video", { src: media(c), muted: true, loop: true, playsInline: true }); vid.insertBefore(v, vid.children[1] || null); } v.play().then(() => vid.classList.add("playing")).catch(() => {}); });
  vid.addEventListener("mouseleave", () => { const v = vid.querySelector("video"); if (v) { v.pause(); vid.classList.remove("playing"); } });
  return h("div", { class: "clip" }, vid,
    h("div", { class: "actions" }, h("span", { class: "score" + scoreCls(c.score) }, c.score ?? "–"), clipActions(c)),
    h("div", { class: "name", onclick: () => { location.hash = `#edit/${encodeURIComponent(c.run)}/${encodeURIComponent(c.name)}`; } }, c.title || c.hook));
}
function listRow(c) {
  const g = c.grades || {};
  return h("div", { class: "lrow" },
    h("div", { class: "scorebox" }, h("span", { class: "score" + scoreCls(c.score) }, c.score ?? "–", h("small", {}, "/100")),
      h("div", { class: "grades" }, ["hook", "flow", "value", "trend"].flatMap(k => [h("b", { class: gradeCls(g[k] || "") }, g[k] || "–"), h("span", {}, k[0].toUpperCase() + k.slice(1))])),
      h("div", { class: "row", style: "margin-top:14px;gap:2px" }, clipActions(c).slice(0, 2))),
    h("div", { class: "player" }, h("video", { src: media(c), controls: true, playsInline: true, preload: "none", poster: c.cover ? media(c, c.cover) : null })),
    h("div", { class: "info" }, h("h2", {}, h("span", { class: "rank" }, `#${c.rank || "–"}`), c.title || c.hook),
      h("div", { class: "lbl" }, "Scene analysis"), h("p", {}, c.analysis || "–"),
      h("div", { class: "ts" }, `[${fmtT(c.start)} – ${fmtT(c.end)}]`, qc(c) ? h("span", { class: "tag " + qc(c), style: "margin-left:8px" }, qc(c)) : null),
      h("div", { class: "tx" }, c.text || "")),
    h("div", { class: "side" },
      h("a", { class: "btn", href: `#edit/${encodeURIComponent(c.run)}/${encodeURIComponent(c.name)}` }, icon("scissors"), "Edit clip"),
      h("a", { class: "btn", href: media(c), download: c.file }, icon("download"), "Download"),
      h("button", { class: "btn", onclick: () => copy(postText(c), "Post text copied") }, icon("copy"), "Copy post text"),
      h("hr"), h("span", { class: "tag", style: "align-self:flex-start" }, "9:16"),
      c.qc && c.qc.notes && c.qc.notes.length ? h("span", { class: "hint" }, c.qc.notes.join(" · ")) : null));
}

// ======================================================= REVIEW (A like · X dislike · arrows)
let R = { list: [], i: 0, rid: null };
async function reviewAll() {
  const sh = (await api("/api/shorts")).shorts;
  const latest = {}; for (const c of sh) { const k = c.run + "/" + c.root; if (!latest[k] || c.version > latest[k].version) latest[k] = c; }
  return reviewView(Object.values(latest).filter(c => !c.decision), "All projects", "#projects");
}
async function reviewPage(rid) {
  const d = await api("/api/project/" + encodeURIComponent(rid));
  const latest = {}; for (const c of d.clips) if (!latest[c.root] || c.version > latest[c.root].version) latest[c.root] = c;
  return reviewView(Object.values(latest).filter(c => !c.decision).sort((a, b) => (b.score || 0) - (a.score || 0)), d.project.title, "#p/" + rid);
}
function reviewView(list, title, backHref) {
  const key = location.hash;
  if (R.key !== key) { R = { key, list, i: 0, done: 0, liked: 0 }; }
  else {
    const currentKey = R.list[R.i]?.key;
    R.list = list;
    const index = list.findIndex(c => c.key === currentKey);
    R.i = index >= 0 ? index : Math.max(0, Math.min(R.i, list.length - 1));
  }
  const c = R.list[R.i];
  const top = h("div", { class: "topbar" }, h("div", { class: "crumbs" }, h("a", { href: backHref }, title), h("span", {}, "/"), h("b", {}, "Review")), h("div", { class: "grow" }),
    h("span", { class: "hint" }, `${R.done} reviewed · ${R.liked} liked`), h("a", { class: "btn", href: backHref }, "Done ", h("kbd", {}, "Esc")));
  if (!c) return h("div", {}, top, h("div", { class: "page" }, h("div", { class: "empty", style: "margin-top:40px" }, "Nothing left to review. ", h("a", { href: "#schedule", style: "color:var(--paper)" }, "Plan your posts →"))));
  const g = c.grades || {};
  return h("div", {}, top, h("div", { class: "thinbar" }, h("i", { style: `width:${(R.i) / R.list.length * 100}%` })),
    h("div", { class: "page" }, h("div", { class: "review" },
      h("div", { class: "player" }, h("video", { src: media(c), controls: true, autoplay: true, loop: true, playsInline: true, poster: c.cover ? media(c, c.cover) : null }),
        h("button", { class: "nav l", "aria-label": "Previous", onclick: () => rMove(-1) }, "‹"), h("button", { class: "nav r", "aria-label": "Next", onclick: () => rMove(1) }, "›")),
      h("div", {},
        h("div", { class: "row" }, h("span", { class: "score" + scoreCls(c.score), style: "font-size:40px" }, c.score ?? "–"), h("span", { class: "faint" }, `${R.i + 1} / ${R.list.length}`)),
        h("div", { class: "grades", style: "grid-template-columns:repeat(4,auto 1fr);max-width:420px;margin:14px 0" }, ["hook", "flow", "value", "trend"].flatMap(k => [h("b", { class: gradeCls(g[k] || "") }, g[k] || "–"), h("span", {}, k[0].toUpperCase() + k.slice(1))])),
        h("h1", {}, c.title || c.hook), h("p", { class: "hint" }, `${c.channel || ""} · ${fmtT(c.start)}–${fmtT(c.end)} · ${Math.round(c.duration)} s`),
        h("p", { style: "color:var(--mist);max-width:560px" }, c.analysis || ""),
        h("div", { class: "row", style: "margin-top:20px" },
          h("button", { class: "btn primary lg", onclick: () => rDecide("approved") }, icon("heart"), "Like ", h("kbd", {}, "A")),
          h("button", { class: "btn lg", onclick: () => rDecide("rejected") }, icon("thumbdown"), "Dislike ", h("kbd", {}, "X")),
          h("a", { class: "btn lg", href: `#edit/${encodeURIComponent(c.run)}/${encodeURIComponent(c.name)}` }, icon("scissors"), "Edit ", h("kbd", {}, "E"))),
        h("p", { class: "hint", style: "margin-top:20px" }, "Keys: ", h("kbd", {}, "←"), " ", h("kbd", {}, "→"), " move · ", h("kbd", {}, "Space"), " pause")))));
}
function rMove(d) { R.i = Math.max(0, Math.min(R.list.length - 1, R.i + d)); refresh(); }
async function rDecide(d) {
  const c = R.list[R.i]; if (!c) return;
  await act(() => api("/api/decide", { key: c.key, decision: d })); c.decision = d; R.done++; if (d === "approved") R.liked++;
  R.list.splice(R.i, 1); if (R.i >= R.list.length) R.i = Math.max(0, R.list.length - 1);
  loadBase(); refresh();
}

// ======================================================= EDITOR
let E = {};
async function editorPage(run, name) {
  const [pd, loadedWords] = await Promise.all([
    api("/api/project/" + encodeURIComponent(run)),
    E.key !== run + "/" + name ? api(`/api/clip/words?run=${encodeURIComponent(run)}&name=${encodeURIComponent(name)}`) : Promise.resolve(null)
  ]);
  if (route().join("/") !== "edit/" + run + "/" + name) return null;
  const sh = pd.clips.find(c => c.name === name);
  if (!sh) return h("div", { class: "page" }, h("div", { class: "empty" }, "Clip not found."));
  if (E.key !== run + "/" + name) {
    const wd = loadedWords;
    if (route().join("/") !== "edit/" + run + "/" + name) return null;
    const cutWord = w => wordInCuts(w, wd.cuts);
    const cutPause = p => pauseInCuts(p, wd.cuts);
    E.player?.close();
    E = { source: wd.preview_source, key: run + "/" + name, run, name, sh, family: pd.clips.filter(c => c.root === sh.root).sort((a, b) => a.version - b.version),
      words: wd.words, cues: wd.caption_cues || [], capLog: wd.caption_log || [], endingAt: wd.ending_at, pauses: wd.pauses, start: wd.start, end: wd.end, savedCuts: wd.cuts,
      before: wd.before || [], after: wd.after || [], gv: wd.game_voice || [], txMode: "cut",
      del: new Set(wd.words.filter(cutWord).map(w => w.i)), pcut: new Set(wd.pauses.map((p, i) => cutPause(p) ? i : -1).filter(i => i >= 0)),
      changes: {}, hist: [], fut: [], tool: E.tool || (sh.plan ? "fx" : "captions"), waitJob: null, project: pd.project,
      planBase: planRaw(wd.body_plan || (wd.body_motion && sh.plan ? {...sh.plan, motion:wd.body_motion} : sh.plan), sh.start, sh.style),
      // the AI's big titles (planRaw leaves out the ones the style doesn't draw; presets stay in): coverSpans
      baseTexts: ((wd.body_plan || (wd.body_motion && sh.plan ? {...sh.plan, motion:wd.body_motion} : sh.plan))?.motion || [])
        .filter(m => m.type === "text").map(m => ({...m, at: +(m.at - sh.start).toFixed(2)})),
      wholesomeRepair: !!wd.wholesome_repair,
      punchline: wd.punchline, songs: wd.songs || [], punchlineShown: wd.punchline_shown || {}, savedPunchlineAt: wd.punchline_at ?? wd.ending_at, legacyPunchline: !!wd.punchline && (wd.punchline_at == null || !!wd.wholesome_repair), sel: null };
    E.savedPages = captionPages(E.source?.count);
    E.savedDel = new Set(E.del); E.savedPcut = new Set(E.pcut);
    E.base = snap(); E.baseCuts = JSON.stringify([[...E.del].sort((a, b) => a - b), [...E.pcut].sort((a, b) => a - b)]);
    E.saved = E.base;
    if (wd.saved_draft && wd.saved_draft !== E.base) {   // your saved edit (Save keeps it; Export renders it)
      try {
        const draft = JSON.parse(wd.saved_draft);
        if (Array.isArray(draft.d) && Array.isArray(draft.p) && draft.c && typeof draft.c === "object") {
          E.del = new Set(draft.d); E.pcut = new Set(draft.p); E.changes = draft.c; E.saved = wd.saved_draft;
        }
      } catch {}
    }
    readDraft();
    if (E.waitJob) setTimeout(pollJobs, 0);
    else if (dirty()) setTimeout(scheduleExport, 0);   // a saved edit: pick up (or start) its background export
    // the original download is louder than the clip's own (rendered) talking: play it at the render's level, or the
    // ending's music sounds softer as soon as you shorten a clip (server.raw_gain_db)
    E.rawGain = 0; E.stemsDb = 0; E.stemsEndDb = 0;
    const gainFor = E;
    api(`/api/clip/raw-gain?run=${encodeURIComponent(run)}&name=${encodeURIComponent(name)}`)
      .then(r => { if (E === gainFor) { E.rawGain = Number(r.db) || 0; E.stemsDb = Number(r.stems_db) || 0; E.stemsEndDb = Number(r.stems_end_db ?? r.stems_db) || 0; E.player?.syncAudio?.(); } }).catch(() => {});
  } else { E.sh = sh; E.family = pd.clips.filter(c => c.root === sh.root).sort((a, b) => a.version - b.version); }
  return editorView();
}
function draftKey(editor) { return "sc.draft.1/" + editor.key + "/" + editor.sh.made; }
function writeDraft() {
  const state = snap();
  if (E.storedState === state) return;
  const key = draftKey(E);
  try {
    const previous = sessionStorage.getItem(key);
    if (state === E.base || state === E.saved) {
      if (localStorage.getItem(key) === previous) localStorage.removeItem(key);
      sessionStorage.removeItem(key);
    } else {
      sessionStorage.setItem(key, state);
      localStorage.setItem(key, state);
    }
    E.storedState = state;
    E.storageError = false;
  } catch { E.storageError = true; }
}
function readDraft() {
  const key = draftKey(E);
  try {
    const state = sessionStorage.getItem(key) || localStorage.getItem(key);
    if (state) {
      const draft = JSON.parse(state);
      if (Array.isArray(draft.d) && Array.isArray(draft.p) && draft.c && typeof draft.c === "object") {
        if (draft.c.style && !S.styles.some(st => st.id === draft.c.style)) delete draft.c.style;
        E.hist.push(E.base);
        E.del = new Set(draft.d); E.pcut = new Set(draft.p); E.changes = draft.c;
        sessionStorage.setItem(key, state);
      }
    }
    const pending = JSON.parse(sessionStorage.getItem(key + "/render") || "null");
    if (pending?.id) { E.pending = pending; E.waitJob = pending.id; }
    E.storedState = snap();
  } catch { E.storageError = true; }
}
function clearFinishedDraft(editor, state) {
  const key = draftKey(editor);
  try {
    for (const store of [localStorage, sessionStorage]) {
      if (store.getItem(key) === state) store.removeItem(key);
    }
  } catch {}
}
function downloadClip(run, file) {
  const link = h("a", {href:media({run, file}), download:file});
  document.body.append(link); link.click(); link.remove();
}
const exportHandles = new Map();
async function deliverExport(run,name,file,options) {
  const {format,codec,width,fps,rate,audio,filename,token}=options;
  const direct=format==="mp4" && codec==="h264" && width==="source" && fps==="source" && rate==="auto" && audio;
  const handle=exportHandles.get(token);
  exportHandles.delete(token);
  let url=media({run,file}), objectUrl;
  try {
    if (!direct || handle) {
      toast(direct ? "Saving export…" : "Encoding export…");
      const response=direct ? await fetch(url) : await fetch("/api/clip/export",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({run,name,format,codec,width,fps,rate,audio})});
      if (!response.ok) throw new Error((await response.json()).error || "Export failed");
      if (handle) {
        const stream=await handle.createWritable();
        await response.body.pipeTo(stream);
        toast("Export saved"); return;
      }
      objectUrl=URL.createObjectURL(await response.blob()); url=objectUrl;
    }
    const link=h("a",{href:url,download:filename}); document.body.append(link);link.click();link.remove();
    toast("Download started");
  } catch(error) {toast(error.message);}
  finally {if(objectUrl)setTimeout(()=>URL.revokeObjectURL(objectUrl),60000);}
}
function exportWindow() {
  const editor = E, sh = editor.sh;
  const dialog = h("dialog", {class:"export-window", "aria-label":"Export"});
  const controls = [];
  let mode = "video";
  let listNumber = 0;

  function dropdown(label, choices, changed = () => {}) {
    const listId = "export-list-" + listNumber++;
    const text = h("span");
    const button = h("button", {
      type:"button", class:"export-select", role:"combobox", "aria-label":label,
      "aria-haspopup":"listbox", "aria-expanded":"false", "aria-controls":listId
    }, text, icon("chev"));
    const list = h("div", {id:listId, class:"export-select-menu", popover:"auto", role:"listbox", "aria-label":label});
    let value = choices[0][0];
    let active = 0;
    const options = choices.map(([key, name], index) => {
      const option = h("button", {
        type:"button", class:"export-option", role:"option", tabindex:-1,
        "aria-selected":String(index === 0), onclick:() => choose(index)
      }, name, h("span", {class:"export-option-check", "aria-hidden":"true"}, "✓"));
      list.append(option);
      return option;
    });
    function paint() {
      text.textContent = choices.find(([key]) => key === value)[1];
      options.forEach((option, index) => option.setAttribute("aria-selected", String(choices[index][0] === value)));
    }
    function choose(index) {
      value = choices[index][0];
      active = index;
      paint();
      list.hidePopover();
      button.focus();
      changed();
    }
    function open() {
      if (button.disabled) return;
      controls.forEach(control => control.close());
      const rect = button.getBoundingClientRect();
      const below = innerHeight - rect.bottom - 10;
      const height = Math.min(choices.length * 31 + 8, 230);
      list.style.width = rect.width + "px";
      list.style.left = Math.min(rect.left, innerWidth - rect.width - 10) + "px";
      list.style.maxHeight = Math.min(230, Math.max(below, rect.top - 10)) + "px";
      list.style.top = (below >= height ? rect.bottom + 4 : Math.max(10, rect.top - height - 4)) + "px";
      list.showPopover();
      active = choices.findIndex(([key]) => key === value);
      options[active].focus();
    }
    function keyboard(event) {
      if (["ArrowDown", "ArrowUp", "Home", "End", "Escape"].includes(event.key)) {
        event.preventDefault();
        event.stopPropagation();
      } else return;
      if (event.key === "Escape") {
        list.hidePopover();
        button.focus();
        return;
      }
      if (!list.matches(":popover-open")) return open();
      if (event.key === "Home") active = 0;
      else if (event.key === "End") active = options.length - 1;
      else active = (active + (event.key === "ArrowUp" ? -1 : 1) + options.length) % options.length;
      options[active].focus();
    }
    button.onclick = () => list.matches(":popover-open") ? list.hidePopover() : open();
    button.onkeydown = keyboard;
    list.onkeydown = keyboard;
    list.addEventListener("toggle", () => button.setAttribute("aria-expanded", String(list.matches(":popover-open"))));
    paint();
    const control = {
      element:h("div", {class:"export-select-wrap"}, button, list),
      get value() { return value; },
      setDisabled(disabled) { button.disabled = disabled; if (disabled) list.hidePopover(); },
      close() { if (list.matches(":popover-open")) list.hidePopover(); }
    };
    controls.push(control);
    return control;
  }

  function field(label, control, extraClass = "") {
    return h("div", {class:"export-field " + extraClass}, h("span", {}, label), control);
  }
  const filename = h("input", {
    type:"text", class:"export-name", value:sh.name, required:true, maxLength:140, "aria-label":"Name",
    autocomplete:"off", spellcheck:false
  });
  const destination = dropdown("Export to", [
    ["download", "Downloads"],
    ...(window.showSaveFilePicker ? [["choose", "Choose location…"]] : [])
  ]);
  const chooseLocation = h("button", {
    type:"button", class:"export-folder", "aria-label":"Choose export location",
    title:window.showSaveFilePicker ? "Choose a location when exporting" : "Files save to your browser’s download location",
    disabled:!window.showSaveFilePicker,
    onclick:() => {
      destination.element.querySelector("button").click();
    }
  }, icon("folder"));
  const originalWidth = sh.canvas[0];
  const resolutionLabel = width => width === 2160 ? "4K" : width + "P";
  const width = dropdown("Resolution", [
    ["source", resolutionLabel(originalWidth)],
    ...[480,720,1080,2160].filter(size => size !== originalWidth).map(size => [String(size),resolutionLabel(size)])
  ], updateEstimate);
  const rate = dropdown("Bit rate", [["auto","Recommended"],["4","4 Mbps"],["8","8 Mbps"],["16","16 Mbps"]], updateEstimate);
  const codec = dropdown("Codec", [["h264","H.264"],["hevc","HEVC"]]);
  const format = dropdown("Video format", [["mp4","mp4"],["mov","mov"]]);
  const fps = dropdown("Frame rate", [
    ["source",(sh.fps || 30) + "fps"], ...["15","24","30","60"].filter(value => +value !== sh.fps).map(value => [value,value + "fps"])
  ], updateEstimate);
  const audioFormat = dropdown("Audio format", [["mp3","MP3"]]);
  const includeAudio = h("input", {type:"checkbox", checked:true, "aria-label":"Include audio"});
  const size = h("span", {class:"export-size"});
  const status = h("p", {class:"export-status", role:"status", hidden:true});
  const button = h("button", {class:"export-submit", type:"submit"}, "Export");
  const choices = [];

  function outputSection(value, label, content) {
    const input = h("input", {
      type:"radio", name:"export-output", value, checked:value === mode,
      onchange:() => {
        mode = value;
        videoFields.disabled = mode !== "video";
        [width,rate,codec,format,fps].forEach(control => control.setDisabled(mode !== "video"));
        audioFormat.setDisabled(mode !== "audio");
        choices.forEach(choice => choice.section.classList.toggle("inactive", choice.value !== mode));
        updateEstimate();
      }
    });
    const section = h("section", {class:"export-section" + (value === mode ? "" : " inactive")},
      h("label", {class:"export-section-title"}, input, h("span", {}, label)),
      content
    );
    choices.push({value,section});
    return section;
  }

  const videoFields = h("fieldset", {class:"export-video-settings"},
    field("Resolution",width.element),
    field("Bit rate",rate.element),
    field("Codec",codec.element),
    field("Format",format.element),
    field("Frame rate",fps.element),
    h("label", {class:"export-audio-toggle"}, "Include audio", includeAudio)
  );
  const options = h("div", {class:"export-options"},
    h("div", {class:"export-general"},
      field("Name",filename),
      field("Export to",h("div", {class:"export-destination"},destination.element,chooseLocation))
    ),
    outputSection("video","Video",videoFields),
    outputSection("audio","Audio",field("Format",audioFormat.element)),
    outputSection("gif","Export GIF",null)
  );
  audioFormat.setDisabled(true);
  options.addEventListener("scroll", () => controls.forEach(control => control.close()));
  const resized = () => controls.forEach(control => control.close());
  window.addEventListener("resize", resized);

  function updateEstimate() {
    if (!size) return;
    const duration = editDuration();
    let mbps = rate.value === "auto" ? (+(fps.value === "source" ? sh.fps : fps.value) >= 60 ? 10 : 8) : +rate.value;
    if (mode === "audio") mbps = .192;
    size.textContent = mode === "gif" ? "" : " · Size about " + Math.max(1,Math.round(duration * mbps / 8)) + " MB";
  }
  updateEstimate();
  const preview = h("div", {class:"export-preview"},
    h("div", {class:"export-cover"}, sh.cover ? h("img", {src:media(sh,sh.cover),alt:"Clip cover"}) : null)
  );
  const close = h("button", {type:"button",class:"export-close","aria-label":"Close export",onclick:() => dialog.close()}, "×");
  const form = h("form", {},
    h("header", {class:"export-heading"}, h("h2", {},"Export"), close),
    h("div", {class:"export-body"}, preview, options),
    status,
    h("footer", {class:"export-footer"},
      h("div", {class:"export-summary"}, "Duration " + editDuration().toFixed(1).replace(/\.0$/,"") + "s", size),
      button, h("button", {class:"export-cancel",type:"button",onclick:() => dialog.close()}, "Cancel")
    )
  );
  form.onsubmit = async event => {
    event.preventDefault();
    const base = filename.value.trim().replace(/[<>:"/\\|?*]/g,"_");
    if (!base) { filename.focus(); return; }
    const ext = mode === "video" ? format.value : mode === "audio" ? "mp3" : "gif";
    const token = String(Date.now());
    const opts = {
      token,filename:base + "." + ext,format:ext,width:width.value,fps:fps.value,
      codec:codec.value,rate:rate.value,audio:mode === "audio" || (mode === "video" && includeAudio.checked)
    };
    button.disabled = true;
    try {
      if (destination.value === "choose") exportHandles.set(token,await window.showSaveFilePicker({suggestedName:opts.filename}));
      dialog.close();
      if (dirty() || editor.legacyPunchline || songStale()) await saveEdits(opts);
      else await deliverExport(editor.run,editor.name,sh.file,opts);
    } catch (error) {
      if (error.name !== "AbortError") { status.hidden = false; status.textContent = error.message; }
    } finally { button.disabled = false; }
  };
  dialog.append(form);
  document.body.append(dialog);
  dialog.addEventListener("close", () => {
    controls.forEach(control => control.close());
    window.removeEventListener("resize",resized);
    dialog.remove();
  }, {once:true});
  dialog.showModal();
}
async function settleEditorJob(jobs) {
  const editor = E;
  if (!editor.waitJob || route().join("/") !== "edit/" + editor.key) return;
  const job = jobs.find(j => j.id === editor.waitJob);
  if (job?.status === "running") return;
  const pending = editor.pending;
  editor.waitJob = null; editor.pending = null;
  try { sessionStorage.removeItem(draftKey(editor) + "/render"); } catch {}
  if (job?.status !== "done" || !job.result?.name) {
    editorRefresh();
    toast(job?.error || (job?.status === "stopped" ? "Render stopped. Your draft is available." : "Render unavailable. You can retry from your draft."));
    return;
  }
  const name = job.result.name;
  if (typeof pending?.download === "object" && pending.download) deliverExport(editor.run,name,name+".mp4",pending.download);
  else if (pending?.download) downloadClip(editor.run, name + ".mp4");
  if (pending ? snap() === pending.state : !dirty()) {
    if (pending) clearFinishedDraft(editor, pending.state);
    location.hash = "#edit/" + encodeURIComponent(editor.run) + "/" + encodeURIComponent(name);
    return;
  }
  const data = await api("/api/project/" + encodeURIComponent(editor.run));
  if (E !== editor || route().join("/") !== "edit/" + editor.key) return;
  editor.family = data.clips.filter(c => c.root === editor.sh.root).sort((a,b) => a.version-b.version);
  editorRefresh();
  toast("Version saved. Your newer edits are still in this draft.");
}
function snap() { return JSON.stringify({ d: [...E.del].sort((a, b) => a - b), p: [...E.pcut].sort((a, b) => a - b), c: E.changes }); }
function dirty() { return snap() !== E.base; }       // differs from the rendered video (Export renders it)
function unsaved() { return snap() !== E.saved; }    // differs from what you last saved
function remember() { E.hist.push(snap()); E.fut = []; if (E.hist.length > 100) E.hist.shift(); }
function restore(s) { E.sel = null; const o = JSON.parse(s); E.del = new Set(o.d); E.pcut = new Set(o.p); E.changes = o.c; editorRefresh(); }
function undo() { if (!E.hist.length) return; E.fut.push(snap()); restore(E.hist.pop()); }
function redo() { if (!E.fut.length) return; E.hist.push(snap()); restore(E.fut.pop()); }
function buildCuts() {
  const base = E.changes.cuts ?? E.savedCuts;
  let c = base.map(x => [...x]);
  const edited = !!E.changes.cuts;
  function change(a, b, cut, saved) {
    if (cut === saved) return;
    if (cut) c.push([a, b]);
    else c = c.flatMap(([s, e]) => b <= s || a >= e ? [[s, e]]
      : [[s, Math.min(a, e)], [Math.max(b, s), e]].filter(([lo, hi]) => hi > lo));
  }
  for (const w of E.words) change(w.s - 0.02, w.e + 0.02, E.del.has(w.i), edited ? wordInCuts(w, base) : E.savedDel.has(w.i));
  E.pauses.forEach((p, i) => { if (p.len > 0.3) change(p.s + 0.12, p.e - 0.12, E.pcut.has(i), edited ? pauseInCuts(p, base) : E.savedPcut.has(i)); });
  c = c.map(([a,b]) => [Math.max(E.sh.start,a),Math.min(E.sh.end,b)]).filter(([a,b]) => b > a);
  c.sort((a, b) => a[0] - b[0]);
  const out = []; for (const x of c) { if (out.length && x[0] <= out[out.length - 1][1] + 0.02) out[out.length - 1][1] = Math.max(out[out.length - 1][1], x[1]); else out.push(x); }
  return out;
}
const L = () => ({ ...S.settings.look, ...(E.sh.look || {}), ...E.changes });
function setChange(k, v) { remember(); E.changes[k] = v; editorRefresh(); }
const wordInCuts = (w, cuts) => cuts.some(([a,b]) => a <= (w.s+w.e)/2 && (w.s+w.e)/2 < b);
const pauseInCuts = (p, cuts) => cuts.some(([a,b]) => Math.min(b,p.e)-Math.max(a,p.s) > (p.e-p.s)*.4);
const clamp = (value, lo, hi) => Math.max(lo, Math.min(hi, value));
const sourceRound = t => Math.round(t * 10000) / 10000;

function elapsedAt(source, cuts) {
  let t = source - E.sh.start;
  for (const [a,b] of cuts) if (a < source) t -= Math.max(0, Math.min(source,b)-a);
  return t;
}
function sourceAt(elapsed, cuts) {
  let t = E.sh.start + elapsed;
  for (const [a,b] of cuts) if (a <= t + 1e-7) t += b-a;
  return t;
}
function savedOut(source) {
  const t = elapsedAt(source, E.savedCuts);
  return E.source?.slow && E.endingAt != null && t > E.endingAt ? E.endingAt + 2*(t-E.endingAt) : t;
}
function savedSource(t) {
  if (E.source?.slow && E.endingAt != null && t > E.endingAt) t = E.endingAt + (t-E.endingAt)/2;
  return sourceAt(t, E.savedCuts);
}
function toOut(source) { return E.draftClock ? elapsedAt(source, E.draftClock) : savedOut(source); }
function fromOut(t) { return E.draftClock ? sourceAt(t, E.draftClock) : savedSource(t); }
function mainDuration() {
  if (!E.draftClock) return E.punchline ? E.savedPunchlineAt ?? Math.max(0,E.sh.duration-E.punchline.duration) : E.sh.duration;
  const total = Math.max(0,toOut(E.sh.end));
  return E.punchline ? Math.max(1,Math.round(total*(E.sh.fps || 30)))/(E.sh.fps || 30) : total;
}
function editDuration() {
  return E.draftClock ? mainDuration() + (E.punchline?.duration || 0) : E.sh.duration;
}
function playTime(video = document.getElementById("ev")) {
  if (!video) return 0;
  if (!E.draftClock) return video.currentTime;
  const tail = E.endingPreview?.current();
  if (tail != null) return mainDuration() + tail;
  const src = E.rawPlayback ? video.currentTime + E.source.offset : savedSource(video.currentTime);
  return clamp(toOut(src), 0, mainDuration());
}
function seekTime(video, t) {
  t = clamp(t, 0, editDuration());
  E.seekSerial = (E.seekSerial || 0) + 1;   // you moved the playhead: the timeline sound starts again from here
  if (E.draftClock && E.punchline && E.keptPieces.length && t >= mainDuration()) {
    E.endingPreview.seek(t-mainDuration(), E.endingPreview.playing() || !video.paused);
    return;
  }
  const resume = E.endingPreview?.playing();
  E.endingPreview?.reset();
  const last = E.keptPieces?.at(-1);
  const src = E.draftClock && last && t >= mainDuration() ? Math.max(last[0],last[1] - 1/(E.sh.fps || 30)) : fromOut(t);
  video.currentTime = Math.max(0, E.rawPlayback ? src - E.source.offset : E.draftClock ? savedOut(src) : t);
  if (resume) video.play().catch(() => {});
}
function updateCutClock(video, cuts) {
  const previousRaw = E.rawPlayback;
  const src = previousRaw ? video.currentTime + E.source.offset : savedSource(video.currentTime);
  const changed = JSON.stringify(cuts) !== JSON.stringify(E.savedCuts);
  const offsetChanged = E.punchline && E.changes.audio_offset != null && E.changes.audio_offset !== (E.sh.audio_offset || 0);
  const previousClock = E.draftClock;
  const tracksEdited = !!E.changes.tracks && !E.sh.tracks_live;
  // a new layout / flipped facecam isn't in the rendered picture: draw it from the source (drawSourceFrame) until Export
  const lay = c => c === "auto" ? (E.sh.layout === "stack" ? "stack" : "full") : c;
  const layoutEdited = (E.changes.layout != null && lay(E.changes.layout) !== lay(E.sh.layout_choice ?? "auto")) ||
    (E.changes.flip != null && !!E.changes.flip !== !!E.sh.look?.flip);
  // an older render has the text presets in its picture: an edited one plays the source until Export
  const presetsEdited = !E.sh.texts_live && !!E.changes.plan && presetKey(E.changes.plan) !== presetKey(E.planBase);
  E.draftClock = changed || offsetChanged || E.changes.audio_mix || E.wholesomeRepair || tracksEdited || layoutEdited || presetsEdited ? cuts : null;
  E.rawPlayback = !!E.draftClock && E.source?.offset != null && !E.rawFailed;
  if (JSON.stringify(previousClock) !== JSON.stringify(E.draftClock) || !!previousRaw !== E.rawPlayback) E.endingPreview?.reset();
  if (!!previousRaw === E.rawPlayback) return;
  if (E.rawPlayback) E.player.holdPicture();
  video.pause();
  video.src = E.rawPlayback ? "/api/clip/source?" + new URLSearchParams({run:E.run,name:E.name}) : media(E.sh, E.source?.transport);
  seekTime(video, toOut(src));
}
function editorRefresh(keepPanel = false) {
  if (route().join("/") !== "edit/" + E.key) return;
  writeDraft();
  scheduleExport();
  const stage = $main.querySelector(".ed-prev .stage");
  if (!stage) return;
  const scroll = [".ed-panel"].map(sel => [sel, $main.querySelector(sel)?.scrollTop || 0]);
  const timeline = $main.querySelector(".time-viewport");
  const {scrollLeft, scrollTop} = timeline;
  const next = editorView(stage);
  for (const sel of [".ed-top", ".ed-prev .tools", ".ed-panel", ".ed-tl"]) {
    if (keepPanel !== true || sel !== ".ed-panel") $main.querySelector(sel).replaceWith(next.querySelector(sel));
  }
  $main.querySelector(".time-viewport").scrollTo(scrollLeft, scrollTop);
  for (const [sel, top] of scroll) $main.querySelector(sel).scrollTop = top;
  document.getElementById("ev").ontimeupdate();
}
function captionText(w) {
  return E.changes.words_fix?.[w.i]?.w ?? w.w;
}
// why a word is not in the captions (empty = it is): from what the last render actually did, then your changes
const WHY = { cut: "Cut out", you: "Hidden by you", noise: "Not clear speech", game: "Game voice", other: "Other voice (game)", title: "In a big title",
  action: "Under an action caption", ending: "After the music drop" };
function captionStatus(w) {
  if (E.del.has(w.i)) return WHY.cut;
  const show = E.changes.words_fix?.[w.i]?.show ?? w.show;
  if (show === false || !captionText(w).trim()) return WHY.you;
  if (show === true) return "";
  const cover = coverSpans(), live = cover.key !== coverBaseKey();
  if (live) {   // titles / action captions / cards moved since the render: decide it like the render does (coverSpans)
    const t = toOut((w.s + w.e) / 2);
    if (cover.gone.has(w.i) || cover.cards.some(c => c.a <= t && t < c.b)) return WHY.title;
    if (cover.beats.some(c => c.a <= t && t < c.b)) return WHY.action;
    if (!E.draftClock && E.endingAt != null && t >= E.endingAt) return WHY.ending;
    return cover.texts.some(c => c.a <= t && t < c.b) ? WHY.title : "";
  }
  const log = (E.capLog || []).find(x => Math.abs(x.s - w.s) < 0.03);
  // every word is shown unless you hide it: older renders' auto reasons (noise / game / other) no longer apply
  if (log) return (E.draftClock && log.why === "ending") || ["cut", "you", "noise", "game", "other"].includes(log.why) ? "" : (WHY[log.why] || "");
  const mid = (w.s + w.e) / 2;   // clips rendered before the log existed: a best guess
  if (!E.draftClock && E.endingAt != null && toOut(mid) >= E.endingAt) return WHY.ending;
  const time = mid - E.sh.start, p = curPlan();
  const beats = p?.beats?.length ? p.beats : (E.sh.beats || []).map(b => ({...b, at: b.at - E.sh.start}));
  if (beats.some(b => b.at <= time && time < b.at + b.dur)) return WHY.action;
  for (const m of p?.motion || []) if (m.type === "text" && m.at <= time && time < m.at + m.dur) return WHY.title;
  return "";
}
// ONE text at a time (render.py): what covers the captions, in
// output time, by the render's own rules - a big title (two never overlap; it gives the line back when he says
// something else, at least 0.6 s; the words it SAYS leave the captions), an action caption (at least 0.9 s, never
// under a title or card), a payoff card (its whole length). The preview hides the caption while one is up.
function coverInputs(plan, del, fix) {
  return JSON.stringify([plan?.motion?.filter(m => m.type === "text" || m.type === "payoff"), plan?.beats, E.sh.beats, [...del].sort((a, b) => a - b), fix || null,
    E.changes.cuts || null, E.changes.start ?? null, E.changes.end ?? null]);
}
function coverBaseKey() { return E.coverBase ??= coverInputs(E.planBase, E.savedDel || new Set(), null); }
function coverSpans() {
  const p = curPlan(), key = coverInputs(p, E.del, E.changes.words_fix);
  if (E.cover?.key === key) return E.cover;
  const tok = x => String(x).toLowerCase().replace(/[^a-z0-9']/g, "");
  const motion = p?.motion || [], own = motion.filter(m => m.type === "text");
  const texts = (p?.edited || own.length ? own : E.baseTexts || []).map(m => ({m, a: relOut(m.at), b: relOut(m.at) + (+m.dur || 1.5),
    said: new Set(String(m.text || "").split(/\s+/).map(tok).filter(Boolean))})).sort((x, y) => x.a - y.a);
  for (let i = 0; i + 1 < texts.length; i++) if (texts[i].b > texts[i+1].a - .05) texts[i].b = Math.max(texts[i].a + .2, texts[i+1].a - .05);
  const cards = motion.filter(m => m.type === "payoff").map(m => ({a: relOut(m.at), b: relOut(m.at) + (+m.dur || 1.75)}));
  for (const e of texts) for (const c of cards) {   // a title never runs over a payoff card (render.py, same rule)
    if (c.a - .05 <= e.a && e.a < c.b) e.b = e.a;
    else if (e.a < c.a && c.a < e.b + .05) e.b = Math.max(e.a + .2, c.a - .05);
  }
  for (let i = texts.length - 1; i >= 0; i--) if (texts[i].b <= texts[i].a) texts.splice(i, 1);
  const gone = new Set(), talk = [];
  for (const w of E.words) {
    const f = E.changes.words_fix?.[w.i];
    if (E.del.has(w.i) || (f?.show ?? w.show) === false || !captionText(w).trim()) continue;
    const t = toOut(w.s), forced = (f?.show ?? w.show) === true;
    if (!forced && texts.some(e => e.a - .8 <= t && t <= e.b + 1 && e.said.has(tok(captionText(w))))) gone.add(w.i);
    else talk.push(t);
  }
  talk.sort((x, y) => x - y);
  const nextTalk = (a0, a1) => talk.find(t => a0 + .05 < t && t < a1);
  for (const e of texts) { const nt = nextTalk(e.a, e.b); if (nt != null) e.b = e.a + Math.max(.6, nt - .05 - e.a); }
  if (E.punchline) for (const e of texts) if (e.a < mainDuration() && mainDuration() < e.b) e.b = Math.max(e.a + .2, mainDuration());
  const raw = p?.beats?.length ? p.beats.map(b => ({a: relOut(b.at), d: +b.dur || 1.6})) : (E.sh.beats || []).map(b => ({a: toOut(b.at), d: +b.dur || 1.6}));
  const beats = raw.map(({a, d}) => ({a, b: Math.max(a + .9, Math.min(a + d, (nextTalk(a, a + d) ?? a + d) - .05))}))
    .filter(b => ![...texts, ...cards].some(c => b.a < c.b && c.a < b.b));
  return E.cover = {key, texts, beats, cards, gone};
}
// a title / action caption / card is up: the speech caption steps aside (your own caption block does not, except
// for a card, which is part of the picture)
function captionCovered(t, cue) {
  const c = coverSpans(), on = x => x.a <= t && t < x.b;
  return c.cards.some(on) || (!cue && (c.texts.some(on) || c.beats.some(on)));
}
function patchWord(w, update) {
  const edits = E.changes.words_fix ||= {};
  edits[w.i] = {s: w.s, old: w.original ?? w.w, ...edits[w.i], ...update};
}
// ---- word accents (the coloured words in a caption): shown and picked right in the Text panel's text
// your pick for a word: "RRGGBB", "" = you took the accent off, undefined = none (Claude's mark, if any, decides)
// k = which typed word of it (a word you retyped as "please SPEED" is two): each has its own pick (`colors`)
function ownAccent(w, k = 0) {
  const f = E.changes.words_fix?.[w.i], one = (f?.colors ?? w.colors)?.[k];
  if (typeof one === "string") return one;
  return typeof f?.color === "string" ? f.color : typeof w.color === "string" ? w.color : undefined;
}
// colour typed words of a line: a word that reads as several gets a colour per part, never all of them at once
function setTokenAccents(toks, color) {
  remember();
  for (const { w, j, n } of toks) {
    if (n <= 1) { patchWord(w, { color }); continue; }
    const f = E.changes.words_fix?.[w.i];
    patchWord(w, { colors: { ...(f?.colors ?? w.colors ?? {}), [j]: color } });
  }
}
// the colour Claude's mark is drawn in: the wholesome style uses their own highlight until the plan is edited
function claudeAccent(c) {
  const style = E.sh.style === "auto" ? curPlan()?.style || E.sh.plan?.style : E.sh.style;
  if (!c || E.sh.plan?.edited || E.changes.plan || style !== "wholesome") return c || null;
  return E.sh.highlight_color || E.source?.caption?.emph || c;
}
function lineTokens(line) { return line.flatMap(w => { const ts = captionText(w).split(/\s+/).filter(Boolean); return ts.map((t, j) => ({ w, t, j, n: ts.length })); }); }
function lineOwnAccents(line) {   // your picks by word position, for when a line becomes its own caption block
  const out = {};
  lineTokens(line).forEach(({ w, j }, k) => { const own = ownAccent(w, j); if (own !== undefined) out[k] = own; });
  return out;
}
function lineTokenColors(line) {   // one colour (or null) per word of the line's text
  const acc = lineAccents(line);
  return lineTokens(line).map(({ w, j }) => { const own = ownAccent(w, j); return own !== undefined ? own || null : claudeAccent(acc[line.indexOf(w)]); });
}
function cueTokenColors(c) {
  return c.w.split(/\s+/).filter(Boolean).map((_, k) => { const own = c.accent_you?.[k];
    return typeof own === "string" ? own || null : claudeAccent(c.accent?.[k]); });
}
const ACCENT_SWATCHES = ["FFE14D", "FFF000", "7EFD03", "39FF14", "3FE0FF", "3A7BFF", "B04BFF", "FF5FD2", "FF3B3B", "FF9A1F", "FFFFFF"];
function closeAccentPop() { document.querySelectorAll(".accent-pop").forEach(p => p.remove()); }
document.addEventListener("pointerdown", e => { if (!e.target.closest?.(".accent-pop")) closeAccentPop(); }, true);
document.addEventListener("keydown", e => { if (e.key === "Escape") closeAccentPop(); }, true);
function accentPop(anchor, word, current, pick) {   // a word you clicked: pick a colour, change it, or take it off
  closeAccentPop();
  const r = anchor.getBoundingClientRect(), keep = e => e.preventDefault();   // the text box keeps its caret
  const emph = E.source?.caption?.emph;
  const swatches = [...new Set([...(emph ? [emph.toUpperCase()] : []), ...ACCENT_SWATCHES])];
  const custom = h("input", { type: "color", class: "tp-color", value: "#" + (current || emph || "FFE14D"), title: "Any colour",
    onchange: e => { closeAccentPop(); pick(e.target.value.slice(1).toUpperCase()); } });
  const pop = h("div", { class: "accent-pop", role: "dialog", "aria-label": "Word accent" },
    h("div", { class: "accent-pop-h" }, h("span", {}, current ? "Accent colour" : "Make it an accent"), h("b", { style: current ? `color:#${current}` : "" }, word)),
    h("div", { class: "swatches" }, swatches.map(c => h("button", { class: (current || "").toUpperCase() === c ? "on" : "", style: `background:#${c}`,
      "aria-label": "#" + c, title: "#" + c, onpointerdown: keep, onclick: () => { closeAccentPop(); pick(c); } })), custom),
    current ? h("button", { class: "btn sm ghost accent-off", onpointerdown: keep, onclick: () => { closeAccentPop(); pick(""); } }, "Remove accent") : null);
  document.body.append(pop);
  const pw = pop.offsetWidth, ph = pop.offsetHeight;
  pop.style.left = clamp(r.left + r.width / 2 - pw / 2, 8, innerWidth - pw - 8) + "px";
  pop.style.top = (r.bottom + ph + 10 > innerHeight ? r.top - ph - 6 : r.bottom + 6) + "px";
}
function chooseCaption(kind, index, seek) {
  E.captionSel = {kind, index}; E.tool = "captions"; E.sel = null;
  editorRefresh();
  document.querySelector(".ed-body")?.classList.add("panel");
  if (seek != null) seekTime(document.getElementById("ev"), seek);
  document.querySelector(".caption-detail input")?.focus({preventScroll:true});
}
function chooseLine(ids, seek) {   // a whole caption line (one block on the timeline)
  E.captionSel = { kind: "line", ids }; E.tool = "captions"; E.sel = null;
  editorRefresh(); document.querySelector(".ed-body")?.classList.add("panel");
  if (seek != null) seekTime(document.getElementById("ev"), seek);
}
// Keep matching transcript tokens on their original speech intervals. New words
// share a neighbouring interval, and replacements use the vacated intervals.
function alignLine(slots, text) {
  const tokens = text.trim().split(/\s+/).filter(Boolean);
  const old = slots.flatMap((s, slot) => s.split(/\s+/).filter(Boolean).map(t => ({t, slot})));
  const norm = t => t.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "") || t;
  const dp = Array.from({length: old.length + 1}, () => new Uint16Array(tokens.length + 1));
  for (let i = old.length - 1; i >= 0; i--) for (let j = tokens.length - 1; j >= 0; j--)
    dp[i][j] = norm(old[i].t) === norm(tokens[j]) ? 1 + dp[i+1][j+1] : Math.max(dp[i+1][j], dp[i][j+1]);
  const result = slots.map(() => []);
  let i = 0, j = 0, previous = -1, pending = 0;
  function fill(next) {
    const available = Math.max(1, next - previous - 1);
    const first = next > previous + 1 ? previous + 1 : Math.max(0, previous);
    for (let k = pending; k < j; k++)
      result[Math.min(slots.length - 1, first + Math.floor((k-pending)*available/(j-pending)))].push(tokens[k]);
  }
  while (i < old.length && j < tokens.length) {
    if (norm(old[i].t) === norm(tokens[j])) {
      fill(old[i].slot);
      previous = old[i++].slot;
      result[previous].push(tokens[j++]);
      pending = j;
    } else if (dp[i+1][j] >= dp[i][j+1]) i++;
    else j++;
  }
  j = tokens.length;
  fill(slots.length);
  return result.map(parts => parts.join(" "));
}
function setLineText(ws, text, show = true, restore = true) {
  const parts = alignLine(ws.map(w => w.w), text);
  ws.forEach((w, k) => {
    if (restore) E.del.delete(w.i);
    if (!restore && captionText(w) === parts[k]) return;
    const update = {w: parts[k]};
    if (!parts[k] || !show || restore || captionStatus(w)) update.show = !!parts[k] && show;
    patchWord(w, update);
  });
}
function captionCues() { return E.changes.caption_cues ?? E.cues; }
// ONE kind of caption (user asked): a line that becomes a block keeps where each of its words is said, as shares of
// the block [from, to] (`at`; render.cue_word_at), so moving / stretching the block moves / stretches the words with
// it - they no longer spread evenly. Same tokens as the block's text, or null.
function lineAt(ws, text) {
  const parts = ws.flatMap(w => { const ts = (captionText(w) || w.original || w.w || "").split(/\s+/).filter(Boolean);
    const a = toOut(w.s), st = (toOut(w.e) - a)/Math.max(1, ts.length); return ts.map((_, k) => [a + k*st, a + (k + 1)*st]); });
  if (!parts.length || parts.length !== String(text).split(/\s+/).filter(Boolean).length) return null;
  const A = parts[0][0], L = Math.max(.001, parts.at(-1)[1] - A);
  return parts.map(([x, y]) => [+clamp((x - A)/L, 0, 1).toFixed(3), +clamp((y - A)/L, 0, 1).toFixed(3)]);
}
// the starts of a block's words in output time (where he says them, else spread evenly)
function cueStarts(c) {
  const n = String(c.text ?? c.w).trim().split(/\s+/).length, a = c.start ?? toOut(c.s), b = c.end ?? toOut(c.e);
  return Array.from({length: n}, (_, i) => a + (c.at?.length === n ? c.at[i][0] : i/n)*(b - a));
}
// CapCut-style timing: a line you re-time becomes its own caption block (text + start/end); its words leave the
// automatic captions (audio kept). Times here are in the clip's output clock (what the timeline shows).
function retimeLine(ws, text, a, b) {
  remember();
  const acc = lineAccents(ws), mine = lineOwnAccents(ws), at = lineAt(ws, text);   // read before the words are emptied
  ws.forEach(w => patchWord(w, { w: "", show: false, moved: true }));
  const cue0 = { s: fromOut(Math.max(0, a)), e: fromOut(Math.min(editDuration(), b)), w: text };
  if (at) cue0.at = at;
  if (Object.keys(acc).length) cue0.accent = acc;
  if (Object.keys(mine).length) cue0.accent_you = mine;
  const next = [...captionCues(), cue0];
  E.changes.caption_cues = next; E.captionSel = { kind: "cue", index: next.length - 1 }; E.tool = "captions"; E.sel = null;
  editorRefresh(); document.querySelector(".ed-body")?.classList.add("panel");
}
function retimeCue(i, a, b, record = true) {
  if (record) remember();
  const next = [...captionCues()];
  next[i] = { ...next[i], s: fromOut(Math.max(0, a)), e: fromOut(Math.min(editDuration(), b)) };
  E.changes.caption_cues = next; E.captionSel = { kind: "cue", index: i }; E.tool = "captions"; E.sel = null;
  editorRefresh(); document.querySelector(".ed-body")?.classList.add("panel");
}
const isMoved = w => (E.changes.words_fix?.[w.i]?.moved ?? w.moved) && captionStatus(w);
// drag a caption block: edges change start / end, the middle moves it; a plain click opens it
function capDrag(ev, el, a, b, dur, onTime, onClick) {
  if (ev.button !== 0) return;
  ev.stopPropagation(); ev.preventDefault();
  const lane = el.parentElement.getBoundingClientRect(), r = el.getBoundingClientRect(), x0 = ev.clientX;
  const mode = x0 - r.left < 7 ? "a" : r.right - x0 < 7 ? "b" : "move";
  let na = a, nb = b, moved = false;
  const laneEl = el.parentElement, targets = dragTargets(el, dur), thr = SNAP_PX * dur / Math.max(1, lane.width), room = laneRoom(el, dur, a, b);
  el.setPointerCapture(ev.pointerId);
  el.onpointermove = e => {
    const dt = (e.clientX - x0) / lane.width * dur;
    if (Math.abs(e.clientX - x0) > 3) moved = true;
    if (!moved) return;
    if (mode === "a") na = Math.min(b - 0.1, Math.max(0, a + dt));
    else if (mode === "b") nb = Math.max(a + 0.1, Math.min(dur, b + dt));
    else { const len = b - a; na = Math.max(0, Math.min(dur - len, a + dt)); nb = na + len; }
    let at; [na, nb, at] = snapSpan(mode, na, nb, targets, thr, 0, dur);
    const kept = keepRoom(mode, na, nb, room, .1);
    if (kept) [na, nb] = kept; else [na, nb] = [a, b];
    showSnap(laneEl, at != null && (Math.abs(na - at) < 1e-3 || Math.abs(nb - at) < 1e-3) ? at : null, dur);
    el.style.left = (100 * na / dur) + "%"; el.style.width = (100 * (nb - na) / dur) + "%";
    el.title = `${na.toFixed(2)} s → ${nb.toFixed(2)} s`;
  };
  el.onpointerup = () => { el.onpointermove = el.onpointerup = null; showSnap(laneEl, null); moved ? onTime(na, nb) : onClick(); };
}
// copy / cut / attributes for text blocks (captions and the AI edit's animated text); kept across clips
const CLIP = { item: null, attrs: null };
const MOTION_ATTRS = ["font", "size", "color", "from_color", "outline", "glow", "look_color", "rot", "in", "out", "loop"];
function textTarget(sel = E.tool === "captions" ? E.captionSel : null, planSel = E.tool === "fx" ? E.sel : null) {   // the text block in the open panel
  if (sel?.kind === "cue" && captionCues()[sel.index]) {
    const c = captionCues()[sel.index];
    return { kind: "caption", text: c.w, a: Math.max(0, toOut(c.s)), b: Math.min(editDuration(), toOut(c.e)), style: c.style || {},
      remove: () => { E.changes.caption_cues = captionCues().filter((_, i) => i !== sel.index); E.captionSel = null; },
      setStyle: st => { const next = [...captionCues()]; next[sel.index] = { ...next[sel.index], style: { ...st } }; if (!Object.keys(st).length) delete next[sel.index].style; E.changes.caption_cues = next; } };
  }
  if (sel?.kind === "line") {
    const line = sel.ids.map(i => E.words.find(w => w.i === i)).filter(Boolean);
    if (!line.length) return null;
    return { kind: "caption", text: line.map(captionText).filter(Boolean).join(" ") || line.map(w => w.original || w.w).join(" "),
      a: Math.max(0, toOut(line[0].s)), b: Math.min(editDuration(), toOut(line[line.length - 1].e)), style: {},
      remove: () => { line.forEach(w => patchWord(w, { show: false })); E.captionSel = null; },
      setStyle: st => { const i = lineToCue(line, line.map(captionText).filter(Boolean).join(" ")); const next = [...captionCues()]; next[i] = { ...next[i], style: { ...st } }; E.changes.caption_cues = next; } };
  }
  const selection = E.sel;
  if (selection?.kind === "footage") {
    const piece = E.keptPieces[selection.i];
    if (!piece) return null;
    return {kind:"footage", item:{piece, key:E.key}, style:{av_linked:E.changes.av_linked ?? E.sh.av_linked ?? true},
      protected:E.keptPieces.length < 2 || (selection.audio && !(E.changes.av_linked ?? E.sh.av_linked ?? true)),
      remove:() => commitFootage(E.keptPieces.filter((_,i)=>i!==selection.i),null),
      setStyle:attrs=>Object.assign(E.changes,attrs)};
  }
  if (selection?.kind === "punchline") return {kind:"punchline",item:endingTitle() || {},style:{color:endingTitle()?.color || "39FF14"},protected:true,
    setStyle:attrs=>{E.changes.punchline_title={...endingTitle(),...attrs};}};
  if (selection?.kind === "hook") return {kind:"hook",item:{hook:E.changes.hook ?? E.sh.hook},style:{hook_mode:E.changes.hook_mode ?? E.sh.hook_mode},
    remove:()=>{E.changes.hook_mode="none";E.sel=null;},setStyle:attrs=>Object.assign(E.changes,attrs)};
  if (selection?.kind === "savedShot") return {kind:"savedShot",item:selection.item,style:{layout:selection.item.layout},protected:true,readOnly:true};
  const item = curPlan()?.[planSel?.kind]?.[planSel?.i];
  if (item) {
    const kind = planSel.kind;
    const style = Object.fromEntries(Object.entries(item).filter(([key])=>!["at","from","to","dur","type","text","emoji"].includes(key)));
    return {kind:kind==="motion" ? "motion/"+item.type : kind, list:kind,item,style,
      protected:kind==="shots" && planSel.i===0,
      remove:()=>{const p=structuredClone(curPlan()); if(kind==="shots") p.shots[planSel.i-1].to=item.to;
        p[kind].splice(planSel.i,1); E.changes.plan=p; E.sel=null;},
      setStyle:attrs=>{const p=structuredClone(curPlan());Object.assign(p[kind][planSel.i],attrs);E.changes.plan=p;}};
  }
  return null;
}
function textAction(action, t = textTarget()) {
  if (action === "paste") return pasteText();
  if (!t || (t.protected && ["cut","delete"].includes(action)) || (action==="pasteAttrs" && (t.readOnly || CLIP.attrs?.kind!==t.kind))) return;
  if (action === "copy" || action === "cut") {
    CLIP.item = t.kind === "caption" ? { kind: "caption", text: t.text, len: Math.max(.2, t.b - t.a), style: { ...t.style } }
      : { kind:t.kind, list:t.list, item:structuredClone(t.item) };
    if (action === "copy") return toast("Copied");
  }
  if (action === "copyAttrs") {
    CLIP.attrs = {kind:t.kind, style:structuredClone(t.style)};
    return toast("Attributes copied");
  }
  if (t.kind==="footage" && ["cut","delete"].includes(action)) return t.remove();
  remember();
  if (action === "pasteAttrs") { if (t.readOnly || !CLIP.attrs || CLIP.attrs.kind !== t.kind) return; t.setStyle(structuredClone(CLIP.attrs.style)); }
  else if (action === "cut" || action === "delete") t.remove();
  editorRefresh();
}
function pasteText() {   // Ctrl+V: the copied text block again, at the playhead
  const c = CLIP.item; if (!c) return;
  const t = playTime(), v = document.getElementById("ev");
  if (c.kind==="footage") {
    if (c.item.key!==E.key) return toast("Footage belongs to another clip");
    const [a,b]=c.item.piece;
    if (E.keptPieces.some(([x,y])=>x<b && y>a)) return toast("This footage is already on the timeline");
    return commitFootage([...E.keptPieces,[a,b]].sort((x,y)=>x[0]-y[0]),null);
  }
  if (c.kind==="savedShot") return toast("This layout is part of the rendered footage");
  if (c.kind==="punchline" && !E.punchline) return toast("This clip has no ending block");
  remember();
  if (c.kind === "caption") {
    const end = Math.min(editDuration(), t + c.len);
    if (end - t < .05) return toast("Move the playhead before the end of the clip");
    const cue = { s: fromOut(t), e: fromOut(end), w: c.text }; if (Object.keys(c.style || {}).length) cue.style = { ...c.style };
    const next = [...captionCues(), cue]; E.changes.caption_cues = next; E.captionSel = { kind: "cue", index: next.length - 1 }; E.tool = "captions"; E.sel = null;
  } else if (c.kind==="punchline") E.changes.punchline_title=structuredClone(c.item);
  else if (c.kind==="hook") Object.assign(E.changes,c.item,{hook_mode:"intro"});
  else if (curPlan() && c.list) {
    const p=structuredClone(curPlan()), item=structuredClone(c.item), at=Math.max(0,outRel(t));
    if(c.list==="shots") {
      const i=p.shots.findIndex(s=>s.from<=at && at<s.to);
      if(i<0) return;
      item.from=at; item.to=p.shots[i].to;
      if(at===p.shots[i].from) p.shots[i]=item;
      else {p.shots[i].to=at;p.shots.splice(i+1,0,item);}
    } else {
      if("from" in item){item.to=at+(item.to-item.from);item.from=at;} else item.at=at;
      p[c.list].push(item);
    }
    E.changes.plan=p; E.sel={kind:c.list,i:p[c.list].indexOf(item)}; E.tool="fx";
  } else return;
  editorRefresh(); if (v) seekTime(v, t);
}
function textMenu(e, t, extra = []) {   // right-click on a text block
  e.preventDefault(); e.stopPropagation();
  const mac = /Mac/.test(navigator.platform), C = mac ? "⌘" : "Ctrl", S = mac ? "⇧" : "Shift";
  menu(e.clientX, e.clientY, [
    ["Copy", () => textAction("copy", t), "", [C, "C"]],
    ["Cut", () => textAction("cut", t), "", [C, "X"], t.protected],
    ["Copy attributes", () => textAction("copyAttrs", t), "", [C, S, "C"]],
    ["Paste attributes", () => textAction("pasteAttrs", t), "", [C, S, "V"], t.readOnly || !CLIP.attrs || CLIP.attrs.kind !== t.kind],
    ["Delete", () => textAction("delete", t), "", ["D"], t.protected], ...extra]);
}
function captionLane(dur) {
  // words grouped into short lines (one block per line, readable), shown and hidden lines apart
  // a word off the captions (deleted in the text box, said by a preset...) is left out WITHOUT breaking its line: the
  // line stays one block (deleting "speed" from "please speed i need
  // this" left a "pl" block and an "i need this" block)
  // ...but a word that became one of your caption blocks (moved), and any of your blocks, END the line there: a line
  // never runs under your own caption (one line had stretched from 2 s to 16 s under them)
  const cueSpans = captionCues().map(c => [toOut(c.s), toOut(c.e)]);
  const groups = []; let g = null, heard = -1;
  for (const w of E.words) {
    const a = Math.max(0, toOut(w.s)), b = Math.min(dur, toOut(w.e)); if (b <= a) continue;
    const st = captionStatus(w), txt = captionText(w) || w.original || w.w;
    if (st) { if (isMoved(w)) { g = null; heard = -1; } else heard = Math.max(heard, b); continue; }
    const crossesCue = g && cueSpans.some(([x, y]) => x < b && y > g.b);
    if (g && !crossesCue && !E.lineStarts?.has(w.i) && a - Math.max(g.b, heard) < 0.45 && g.ws.length < 6) { g.ws.push(w); g.txt.push(txt); g.b = Math.max(g.b, b); }
    else { g = { off: false, a, b, ws: [w], txt: [txt], why: [] }; groups.push(g); }
    heard = b;
  }
  E.lineStarts ??= new Set(groups.map(group => group.ws[0].i));
  // no two blocks on top of each other (the rough game-voice timings can overlap): each starts where the last ended
  let last = 0;
  for (const g of groups) { g.a = Math.max(g.a, last); g.b = Math.max(g.b, g.a + 0.15); last = g.b; }
  for (const g of groups) for (const [x, y] of cueSpans) {   // a line drawn beside your caption, never under it
    if (!(g.a < y && x < g.b)) continue;
    if (x > g.a) g.b = Math.max(g.a + .05, x); else g.a = Math.min(g.b - .05, y);
  }
  const blk = (cls, a, b, label, title, onclick, on, onTime) => { const el = h("button", { class: "blk spoken-block" + cls + (on ? " sel" : ""), title: title + " · drag the edges to change the timing",
    style: `left:${100 * a / dur}%;width:${100 * (b - a) / dur}%`, onclick: e => { e.stopPropagation(); if (e.detail === 0) onclick(); } }, label);
    el.addEventListener("pointerdown", e => capDrag(e, el, a, b, dur, onTime, onclick));
    el.addEventListener("contextmenu", e => { onclick(); textMenu(e, textTarget()); }); return el; };
  return h("div", { class: "lane spoken-lane", "aria-label": "Captions" },
    // words off the captions (you deleted them, a preset already says them, noise...) are not drawn at all (user:
    // "what are these hidden texts when we could just delete the text"); Ctrl Z brings a deleted one back
    groups.filter(g => !g.off && !g.ws.every(isMoved)).map(g => blk("", g.a, g.b, g.txt.join(" "),
      g.txt.join(" ") + (g.off ? " · not shown: " + g.why.join(", ") + " · click to edit" : " · click to edit"),
      () => chooseLine(g.ws.map(w => w.i), g.a), E.captionSel?.kind === "line" && E.captionSel.ids[0] === g.ws[0].i,
      (na, nb) => retimeLine(g.ws.filter(w => !captionStatus(w) || g.off), g.txt.join(" "), na, nb))),
    captionCues().map((c, i) => { const a = Math.max(0, toOut(c.s)), b = Math.min(dur, toOut(c.e));
      return b > a ? blk("", a, b, c.w, c.w + " · click to edit", () => chooseCaption("cue", i, a), E.captionSel?.kind === "cue" && E.captionSel.index === i,
        (na, nb) => retimeCue(i, na, nb)) : null; }));
}
// how many words each caption shows at once (the clip's pace): in the Captions panel's Text section
function paceRow() {
  return h("div", { class: "tp-row" }, h("span", { class: "tp-l" }, "Pace"), h("div", { class: "tp-c" },
    h("div", { class: "tp-seg pace", title: "Words per caption" }, [0, 1, 2, 3].map(n => h("button", { class: +(E.changes.words_per_page ?? E.source?.count ?? 0) === n ? "on" : "",
      onclick: () => setChange("words_per_page", n) }, n === 0 ? "Style default" : `${n} word${n > 1 ? "s" : ""}`)))));
}
function textPanel(cfg) {
  const st = { ...(cfg.style || {}) };
  const row = (label, ...kids) => h("div", { class: "tp-row" }, h("span", { class: "tp-l" }, label), h("div", { class: "tp-c" }, ...kids));
  const ta = h("textarea", { class: "tp-text", rows: 3, "aria-label": "Caption text", maxlength: 200 }, cfg.text);
  let typed = false;
  // word accents: the text is drawn again underneath with each accent word in its colour (the box's own text is
  // see-through); click a word to give it a colour, change it or take it off
  const hl = h("div", { class: "tp-hl", "aria-hidden": "true" });
  const paint = () => {
    if (!cfg.accents) return;
    const cols = cfg.accents(); let k = 0;
    hl.replaceChildren(...ta.value.split(/(\s+)/).filter(Boolean).map(part => {
      if (/^\s+$/.test(part)) return part;
      const c = cols[k++];
      return h("span", c ? { class: "acc", style: `color:#${c}` } : {}, part);
    }), "\n");
    hl.scrollTop = ta.scrollTop;
  };
  ta.addEventListener("input", () => { closeAccentPop(); cfg.onText(ta.value.replace(/\s+/g, " ").trim(), !typed); typed = true; paint(); });
  ta.addEventListener("blur", () => { typed = false; });
  ta.addEventListener("scroll", () => { hl.scrollTop = ta.scrollTop; });
  // click a word = that word; highlight some text = exactly the words the highlight touches
  ta.addEventListener("click", () => {
    if (!cfg.accents) return closeAccentPop();
    const a = ta.selectionStart, b = ta.selectionEnd, hits = []; let at = 0, n = 0;
    for (const part of ta.value.split(/(\s+)/)) {
      if (!part) continue;
      if (!/^\s+$/.test(part)) {
        if (a === b ? a >= at && a <= at + part.length : at < b && a < at + part.length) hits.push(n);
        n++;
      }
      at += part.length;
      if (a === b && hits.length) break;
    }
    const spans = hl.querySelectorAll("span"), cols = cfg.accents(), ks = hits.filter(k => spans[k] && k < cols.length);
    if (!ks.length) return closeAccentPop();
    const label = ks.map(k => spans[k].textContent).join(" "), cur = ks.every(k => cols[k] === cols[ks[0]]) ? cols[ks[0]] : null;
    accentPop(spans[ks[0]], label, cur, c => cfg.onAccent(ks, c));
  });
  paint();
  // look
  const set = (k, v) => { if (v === undefined || v === null || v === "") delete st[k]; else st[k] = v; cfg.onStyle({ ...st }); };
  const fonts = [["", "Clip style"], ...(S.fonts || []).map(f => [f, f])];
  const fontSel = h("select", { class: "tp-sel", onchange: e => set("font", e.target.value || null) }, fonts.map(([v, l]) => h("option", { value: v, selected: (st.font || "") === v }, l)));
  const sizePct = Math.round(100 * (st.size || 1));
  const sizeNum = h("input", { type: "number", class: "tbox", min: 30, max: 300, value: sizePct, onchange: e => set("size", Math.min(3, Math.max(.3, +e.target.value / 100))) });
  const sizeRange = h("input", { type: "range", min: 30, max: 300, value: sizePct, oninput: e => { sizeNum.value = e.target.value; }, onchange: e => set("size", +e.target.value / 100) });
  const tog = (k, label, cls) => h("button", { class: "tp-btn " + cls + (st[k] ? " on" : ""), "aria-pressed": String(!!st[k]), onclick: () => set(k, st[k] ? null : true) }, label);
  const seg = (k, opts) => h("div", { class: "tp-seg" }, opts.map(([v, l, t]) => h("button", { class: (st[k] || "") === v ? "on" : "", title: t || "", onclick: () => set(k, v || null) }, l)));
  const colour = h("input", { type: "color", class: "tp-color", value: "#" + (st.color || (E.source?.caption?.color) || "FFFFFF"), onchange: e => set("color", e.target.value.slice(1).toUpperCase()) });
  const spacing = h("input", { type: "number", class: "tbox", min: -10, max: 60, step: 1, value: Math.round(100 * (st.spacing || 0)), onchange: e => set("spacing", +e.target.value ? +e.target.value / 100 : null) });
  const lineH = h("input", { type: "number", class: "tbox", min: 60, max: 200, step: 5, value: Math.round(100 * (st.line || 1)), onchange: e => set("line", +e.target.value !== 100 ? +e.target.value / 100 : null) });
  const ypct = Math.round(100 * (st.y || 0));
  const yRange = h("input", { type: "range", min: 5, max: 95, value: ypct || 50, oninput: e => { yLbl.textContent = e.target.value + "%"; }, onchange: e => set("y", +e.target.value / 100) });
  const yLbl = h("span", { class: "tp-len" }, ypct ? ypct + "%" : "style");
  for (const range of [sizeRange, yRange]) {
    const fill = () => range.style.setProperty("--fill", 100*(range.value-range.min)/(range.max-range.min)+"%");
    fill(); range.addEventListener("input",fill);
  }
  return h("div", { class: "textpanel" },
    h("div", { class: "tp-tabs" }, h("b", {}, "Text"), h("span", { class: "hint" }, cfg.title)),
    cfg.accents ? h("div", { class: "tp-textwrap" }, hl, ta) : ta,
    cfg.accents ? h("p", { class: "hint tp-acc-hint" }, "Click a word to colour it as an accent") : null,
    paceRow(),
    h("div", { class: "tp-sec" }, "Typography"),
    row("Font", fontSel),
    row("Font size", sizeRange, sizeNum),
    row("Height", yRange, yLbl, st.y ? h("button", { class: "btn sm ghost", onclick: () => set("y", null) }, "Reset") : null),
    row("Style", tog("bold", "B", "b"), tog("underline", "U", "u"), tog("italic", "I", "i")),
    row("Case", seg("case", [["", "Aa", "Clip style"], ["upper", "TT"], ["lower", "tt"], ["title", "Tt"]])),
    row("Color", colour, st.color ? h("button", { class: "btn sm ghost", onclick: () => set("color", null) }, "Reset") : null),
    row("Character", spacing, h("span", { class: "tp-l", style: "margin:0 6px 0 14px" }, "Line"), lineH),
    row("Alignment", seg("align", [["left", "⇤", "Left"], ["", "≡", "Centre"], ["right", "⇥", "Right"]])),
    h("p", { class: "hint" }, "Drag either edge of a caption on the timeline to trim it. Right-click it to copy, cut or delete."));
}
function lineAccents(line) {
  const marks = (curPlan()?.colors || []).map(c => ({ at: E.sh.start + c.at, color: c.color })), acc = {};
  for (const m of marks) {
    const cand = line.map((w, k) => [w, k]).filter(([w]) => w.s - 0.2 <= m.at && m.at <= w.e + 0.1);
    if (!cand.length) continue;
    cand.sort((a, b) => ((!(a[0].s <= m.at && m.at < a[0].e)) - (!(b[0].s <= m.at && m.at < b[0].e))) || Math.abs(a[0].s - m.at) - Math.abs(b[0].s - m.at));
    acc[cand[0][1]] = m.color;
  }
  return acc;
}
function lineToCue(line, text) {   // a transcript line becomes its own caption block (first time timing/look changes)
  const a = Math.max(0, toOut(line[0].s)), b = Math.min(editDuration(), toOut(line[line.length - 1].e));
  const acc = lineAccents(line), mine = lineOwnAccents(line), cue = { s: fromOut(a), e: fromOut(b), w: text }, at = lineAt(line, text);
  if (at) cue.at = at;
  line.forEach(w => patchWord(w, { w: "", show: false, moved: true }));
  if (Object.keys(acc).length) cue.accent = acc;
  if (Object.keys(mine).length) cue.accent_you = mine;
  const next = [...captionCues(), cue];
  E.changes.caption_cues = next; E.captionSel = { kind: "cue", index: next.length - 1 }; E.tool = "captions";
  return next.length - 1;
}
function cuePanel(index) {
  const c = captionCues()[index];
  const upd = (fn) => { const next = [...captionCues()]; next[index] = fn({ ...next[index] }); E.changes.caption_cues = next; };
  return textPanel({ text: c.w, a: Math.max(0, toOut(c.s)), b: Math.min(editDuration(), toOut(c.e)), style: c.style, title: "Caption",
    onText: (t, first) => { if (!t) return; if (first) remember(); upd(x => {
      const before = c.w.split(/\s+/), parts = alignLine(before, t);
      const remap = m => {   // coloured words follow their word when you retype the text
        const out = {}; let pos = 0;
        parts.forEach((part, i) => {
          const ts = part.split(/\s+/).filter(Boolean);
          const match = ts.findIndex(v => v.toLowerCase() === before[i].toLowerCase());
          if (ts.length && typeof m[i] === "string" && (m[i] || m === c.accent_you)) out[pos + Math.max(0, match)] = m[i];
          pos += ts.length;
        });
        return out;
      };
      // each old word's time goes to what you typed in its place (several share it); words you add next to it too
      const at = c.at?.length === before.length ? parts.flatMap((part, i) => { const ts = part.split(/\s+/).filter(Boolean), [x, y] = c.at[i];
        return ts.map((_, k) => [+(x + (y - x)*k/ts.length).toFixed(3), +(x + (y - x)*(k + 1)/ts.length).toFixed(3)]); }) : null;
      const y = {...x, w: t, ...(c.accent ? {accent: remap(c.accent)} : {}), ...(c.accent_you ? {accent_you: remap(c.accent_you)} : {})};
      if (at && at.length === t.split(/\s+/).filter(Boolean).length) y.at = at; else delete y.at;
      return y;
    }); editorRefresh(true); },
    accents: () => cueTokenColors(captionCues()[index]),
    onAccent: (ks, color) => { remember(); upd(x => ({ ...x, accent_you: { ...(x.accent_you || {}), ...Object.fromEntries(ks.map(k => [k, color])) } })); editorRefresh(); },
    onStyle: st => { remember(); upd(x => { const y = { ...x }; if (Object.keys(st).length) y.style = st; else delete y.style; return y; }); editorRefresh(); },
    onRemove: () => { remember(); E.changes.caption_cues = captionCues().filter((_, i) => i !== index); E.captionSel = null; editorRefresh(); }, removeLabel: "Delete caption" });
}
function captionControls() {
  if (E.captionSel?.kind === "cue" && captionCues()[E.captionSel.index]) return h("div", { class: "caption-controls" }, cuePanel(E.captionSel.index));
  const cues = captionCues(), selection = E.captionSel;
  const word = selection?.kind === "word" && E.words.find(w => w.i === selection.index);
  const cue = selection?.kind === "cue" && cues[selection.index];
  const status = word && captionStatus(word);
  const line = selection?.kind === "line" ? selection.ids.map(i => E.words.find(w => w.i === i)).filter(Boolean) : null;
  if (line && line.length && !line.every(w => captionStatus(w))) {   // a shown line: the Text panel
    const txt = line.map(w => captionText(w)).filter(Boolean).join(" ") || line.map(w => w.original || w.w).join(" ");
    const a = Math.max(0, toOut(line[0].s)), b = Math.min(editDuration(), toOut(line[line.length - 1].e));
    return h("div", { class: "caption-controls" }, textPanel({ text: txt, a, b, style: null, title: "Caption",
      onText: (t, first) => { if (first) remember(); setLineText(line, t, true, false); editorRefresh(true); },
      accents: () => lineTokens(line).length ? lineTokenColors(line) : [],
      onAccent: (ks, color) => { const all = lineTokens(line), toks = ks.map(k => all[k]).filter(Boolean); if (!toks.length) return; setTokenAccents(toks, color); editorRefresh(); },
      onStyle: st => { remember(); const i = lineToCue(line, line.map(captionText).filter(Boolean).join(" ")); const next = [...captionCues()]; next[i] = { ...next[i], style: st }; E.changes.caption_cues = next; editorRefresh(); },
      onRemove: () => { remember(); line.forEach(w => patchWord(w, { show: false })); E.captionSel = null; editorRefresh(); toast("Line hidden"); }, removeLabel: "Hide line" }));
  }
  if (line && line.length) {   // one block = one line: its text, and Hide / Show for all of it
    const lineTxt = line.map(w => captionText(w)).filter(Boolean).join(" ");
    const off = line.every(w => captionStatus(w));
    const box = h("input", { "aria-label": "Line text", value: lineTxt || line.map(w => w.original || w.w).join(" "), maxlength: 200 });
    let typed = false;
    box.addEventListener("focus", () => { typed = false; });
    box.addEventListener("input", () => {
      if (!typed) remember();
      typed = true;
      setLineText(line, box.value.trim(), !off, false);
      editorRefresh(true);
    });
    box.addEventListener("keydown", event => {
      if (event.key === "Enter") { event.preventDefault(); box.blur(); editorRefresh(); }
    });
    return h("div", { class: "caption-controls" },
      h("div", { class: "caption-detail" },
        h("label", { class: "f" }, `${off ? "Hidden line" : "Line"} · ${fmtT(Math.max(0, toOut(line[0].s)))} · ${line.length} word${line.length > 1 ? "s" : ""}`), box,
        h("div", { class: "row wrap" },
          h("button", { class: "btn", onclick: () => { const t = box.value.trim(); if (!t) return toast("Type the line, or press Hide line"); if (!typed || off) { remember(); setLineText(line, t); } editorRefresh(); toast("Line updated"); } }, off ? "Show line" : "Apply text"),
          off ? null : h("button", { class: "btn", onclick: () => { remember(); line.forEach(w => patchWord(w, { show: false })); editorRefresh(); toast("Line hidden"); } }, "Hide line"),
          h("button", { class: "btn ghost", onclick: () => { E.captionSel = null; editorRefresh(); } }, "All words"))),
      h("p", { class: "hint" }, "Click another block on the timeline to edit that line. Export renders a new version."));
  }
  const input = h("input", {"aria-label":"Caption text", value:word ? captionText(word) : cue ? cue.w : "", maxlength:word ? 60 : 200});
  const time = () => playTime();
  const length = h("input", {type:"number","aria-label":"Caption duration in seconds",min:0.05,step:0.05,value:cue ? +(toOut(cue.e)-toOut(cue.s)).toFixed(3) : 1});
  const updateCue = () => {
    const text = input.value.trim();
    if (!text || !(+length.value > 0)) return toast("Enter caption text and a positive duration");
    const t = cue ? toOut(cue.s) : time(), end = Math.min(editDuration(), t + +length.value);
    if (end <= t) return toast("Move the playhead before the end of the clip");
    const item = {s:cue ? cue.s : fromOut(t), e:fromOut(end), w:text};
    remember(); const next = [...cues], i = cue ? selection.index : next.length;
    next[i] = item; E.changes.caption_cues = next; chooseCaption("cue", i);
  };
  const hidden = E.words.filter(w => !E.del.has(w.i) && captionStatus(w) && !isMoved(w));
  return h("div", {class:"caption-controls"},
    h("div", {class:"textpanel", style:"margin-bottom:12px"}, paceRow()),
    h("div",{class:"row wrap"},h("button",{class:"btn",onclick:() => chooseCaption("new", -1)},"Add at playhead"),
      h("button",{class:"btn",disabled:!hidden.length,onclick:() => { remember(); hidden.forEach(w => patchWord(w,{show:true, w:captionText(w) || w.original || w.w})); editorRefresh(); }},`Show hidden (${hidden.length})`)),
    selection ? h("div",{class:"caption-detail"},
      h("label",{class:"f"},word ? (status || "Shown") + " · " + fmtT(Math.max(0,toOut(word.s))) : cue ? "Added caption" : "New caption at playhead"),input,
      word ? h("div",{class:"row wrap"},
        h("button",{class:"btn",onclick:() => { const text=input.value.trim(); if(!text)return toast("Enter caption text or choose Hide"); remember(); patchWord(word,{w:text,show:true}); E.del.delete(word.i); editorRefresh(); }},status === WHY.cut ? "Restore word and footage" : status ? "Show caption" : "Apply text"),
        !status ? h("button",{class:"btn",onclick:() => {remember(); patchWord(word,{show:false}); editorRefresh();}},"Hide caption") : null)
      : [
         cue ? null : h("label",{class:"f"},"Duration in seconds"), cue ? null : length, h("div",{class:"row wrap"},
          h("button",{class:"btn",onclick:updateCue},cue ? "Apply caption" : "Add caption"),
          cue ? h("button",{class:"btn",onclick:() => {remember(); E.changes.caption_cues = cues.filter((_,i)=>i!==selection.index); E.captionSel=null; editorRefresh();}},"Remove") : null)]) : null,
    h("div",{class:"caption-word-list","aria-label":"All caption words"},E.words.map(w => {
      const state=captionStatus(w); return h("button",{class:"pill"+(state ? " muted-word" : ""),title:state || "Shown",onclick:() => chooseCaption("word",w.i,toOut(w.s))},captionText(w) || w.original || "Hidden word",state ? h("small",{},state) : null);
    }),cues.map((w,i)=>h("button",{class:"pill",onclick:()=>chooseCaption("cue",i,toOut(w.s))},w.w))),
    h("details",{},h("summary",{},"Caption style"),captionEditor({...L(), words_per_page:E.changes.words_per_page ?? E.source?.count ?? 0},setChange,true)));
}
// Timings are in the saved player's clock, including its existing cuts.
function captionPages(count) {
  const spec = E.source?.caption || {}, pages = [];
  const limit = count || spec.words || 1;
  let page;
  for (const word of E.words) {
    if (captionStatus(word)) continue;
    const tokens = captionText(word).trim().split(/\s+/);
    tokens.forEach((token, i) => {
      const text = token.replace(/[^\p{L}\p{N}_'?!%$#&*-]/gu, "").replace(/^(n[i1]gg\w*|f[a4]gg?\w*|retard\w*)$/i, v => "*".repeat(v.length));
      if (!text) return;
      const step = (word.e - word.s) / tokens.length;
      const start = toOut(word.s + i * step), end = toOut(word.s + (i + 1) * step);
      const pair = !count && page?.words.length === 1 && spec.pairs?.some(([a,b]) => a === page.words[0].text.toLowerCase() && b === text.toLowerCase());
      if (!page || (page.words.length >= limit && !pair) || start - page.end > .6 || page.length + text.length > (spec.max_chars || (limit <= 2 ? 12 : 26))) {
        page = {start, end, length: 0, words: []};
        pages.push(page);
      }
      const own = ownAccent(word, i);   // c: your accent colour for it ("" = none), drawn like the render does
      page.words.push({start, text, s: word.s + i * step, e: word.s + (i + 1) * step, ...(own !== undefined ? {c: own} : {})});   // s/e: video time (word colours)
      page.end = end;
      page.length += text.length + 1;
      if (/[.?!]$/.test(token) && i === tokens.length - 1) page = null;   // "bro!! haha" typed into one word stays one caption
    });
  }
  pages.forEach((p, i) => { p.end = Math.min(p.end + (i + 1 < pages.length ? .4 : .6), pages[i+1]?.start ?? Infinity); });
  return pages;
}

function previewText(pages, cues, time, build) {
  const cue = cues.findLast(c => c.start <= time && time < c.end);
  if (cue) {
    const words = cue.text.trim().split(/\s+/), count = Math.max(1, cueStarts(cue).filter(s => s <= time).length);
    return build ? words.slice(0, count).join(" ") : cue.text;
  }
  const page = pages.find(p => p.start - .05 <= time && time < p.end);
  return page?.words.filter(w => !build || w.start <= time).map(w => w.text).join(" ") || "";
}
const timedCues = cues => cues.map(c => ({start:toOut(c.s), end:toOut(c.e), text:c.w, style:c.style, accent:c.accent, accent_you:c.accent_you, at:c.at, src:[c.s, c.e]}));

// The saved video remains the transport and sound mix. Only caption passages that
// differ use original footage beneath the editable browser text.
// Compose the original media at its source timestamp, including frames restored between saved cuts.
// Two layouts (user asked): gameplay + facecam (stack) or gameplay only (full). "Auto" = what the clip was made with,
// shown as that option picked; clicking it again keeps auto (the AI's shots), the other one sets it by hand.
// Flip (facecam at the bottom) only means something with the facecam.
// the line between the facecam and the gameplay (render.divider): your colour (clip field line_color), else the style's
const lineSaved = () => (E.sh.line_color || E.sh.line?.color || "FFFFFF").toUpperCase();
const lineColor = () => ("line_color" in E.changes ? E.changes.line_color || E.sh.line?.color : lineSaved()).toUpperCase();
const lineEdited = () => "line_color" in E.changes && lineColor() !== lineSaved();
function setLineColor(c) {
  const style = (E.sh.line?.color || "").toUpperCase(), saved = (E.sh.line_color || "").toUpperCase();
  const v = c && c.toUpperCase() !== style ? c.toUpperCase() : "";   // the style's own colour = no colour of your own
  remember();
  if (v === saved) delete E.changes.line_color; else E.changes.line_color = v;
  editorRefresh();
}
function linePop(anchor) {   // Line colour: swatches, any colour, back to the style's
  closeAccentPop();
  const r = anchor.getBoundingClientRect(), now = lineColor(), style = (E.sh.line?.color || "FFFFFF").toUpperCase();
  const swatches = [...new Set([style, ...ACCENT_SWATCHES, "000000"])];
  const pop = h("div", { class: "accent-pop", role: "dialog", "aria-label": "Line colour" },
    h("div", { class: "accent-pop-h" }, h("span", {}, "Line colour"), h("b", { style: `color:#${now}` }, "#" + now)),
    h("div", { class: "swatches" }, swatches.map(c => h("button", { class: now === c ? "on" : "", style: `background:#${c}`,
      "aria-label": "#" + c, title: c === style ? "#" + c + " (the style's own)" : "#" + c, onclick: () => { closeAccentPop(); setLineColor(c); } })),
      h("input", { type: "color", class: "tp-color", value: "#" + now, title: "Any colour",
        onchange: e => { closeAccentPop(); setLineColor(e.target.value.slice(1)); } })),
    now !== style ? h("button", { class: "btn sm ghost accent-off", onclick: () => { closeAccentPop(); setLineColor(""); } }, "Back to the style's colour") : null);
  document.body.append(pop);
  const pw = pop.offsetWidth, ph = pop.offsetHeight;
  pop.style.left = clamp(r.left + r.width / 2 - pw / 2, 8, innerWidth - pw - 8) + "px";
  pop.style.top = (r.bottom + ph + 10 > innerHeight ? r.top - ph - 6 : r.bottom + 6) + "px";
}
// a new line colour shows at once: a bar in the picture (under the captions, moves with the ending's whip) over the
// saved video's line, until Export draws it in
function syncLinePaint() {
  const base = E.endingPreview?.picture?.querySelector(".preview-base");
  if (!base) return;
  let bar = base.querySelector(".line-paint");
  const choice = E.changes.layout ?? E.sh.layout_choice ?? "auto";
  const stack = choice === "auto" ? E.sh.layout === "stack" : choice === "stack";
  const show = lineEdited() && stack && E.sh.line && E.source && !E.rawPlayback;
  if (!show) { if (bar) bar.hidden = true; return; }
  if (!bar) { bar = h("div", { class: "line-paint", "aria-hidden": "true" }); base.append(bar); }
  const flipped = E.changes.flip != null && !!E.changes.flip !== !!E.sh.look?.flip;
  const bottom = flipped ? !E.source.bottom : E.source.bottom;
  const seam = bottom ? 1 - E.source.fraction : E.source.fraction, px = (E.sh.line.px || 8) / E.sh.canvas[1];
  bar.hidden = false;
  bar.style.cssText = `top:${100 * (seam - Math.floor((E.sh.line.px || 8) / 2) / E.sh.canvas[1])}%;height:${100 * px}%;background:#${lineColor()}`;
}
function layoutPicker(sh, look) {
  const choice = E.changes.layout ?? sh.layout_choice ?? "auto";
  const now = choice === "auto" ? (sh.layout === "stack" ? "stack" : "full") : choice;
  const opts = [["stack", "lyStack", "Gameplay + facecam"], ["full", "lyFull", "Gameplay only"]];
  return h("div", { class: "layout-pick" },
    h("div", { class: "lp-seg", role: "radiogroup", "aria-label": "Layout" }, opts.map(([k, ic, label]) =>
      h("button", { type: "button", role: "radio", "aria-checked": String(now === k), class: "lp-opt" + (now === k ? " on" : ""),
        onclick: () => {
          if (now === k) return;
          const saved = sh.layout_choice ?? "auto", was = saved === "auto" ? (sh.layout === "stack" ? "stack" : "full") : saved;
          if (k === was) { remember(); delete E.changes.layout; editorRefresh(); }   // back to what it was (auto keeps the AI's shots)
          else setChange("layout", k);
        } }, icon(ic), h("span", {}, label)))),
    now === "stack" ? h("button", { type: "button", class: "lp-flip" + (look.flip ? " on" : ""), "aria-pressed": String(!!look.flip),
      title: look.flip ? "Facecam at the bottom - click to put it on top" : "Facecam on top - click to put it at the bottom",
      onclick: () => { if (!look.flip === !!sh.look?.flip) { remember(); delete E.changes.flip; editorRefresh(); } else setChange("flip", !look.flip); } }, icon("swapV"), h("span", {}, look.flip ? "Cam at bottom" : "Cam on top")) : null,
    now === "stack" && sh.line ? h("button", { type: "button", class: "lp-flip lp-line", title: "Colour of the line between the facecam and the gameplay",
      onclick: e => { e.stopPropagation(); linePop(e.currentTarget); } }, h("i", { class: "lp-dot", style: `background:#${lineColor()}` }), h("span", {}, "Line")) : null);
}
// sclip/motion.py FLICKER / flicker_gain, number for number: (EV, Hz, phase) sines -> a brightness multiplier
const FLICKER = [[0.12, 3.85, 0.0], [0.09, 2.31, 1.3], [0.06, 6.07, 0.4]];
function flickerGain(t, amount = 1) {
  return 2 ** (amount * FLICKER.reduce((ev, [a, f, ph]) => ev + a * Math.sin(2 * Math.PI * f * t + ph), 0));
}
function drawSourceFrame(ctx, video, sourceTime, spec, clip) {
  const {width, height} = ctx.canvas;
  const fw = video.videoWidth, fh = video.videoHeight;
  const choice = E.changes.layout ?? clip.layout_choice ?? "auto";
  const shots = choice === "auto" && !spec.fixed_layout ? curPlan()?.shots : null;
  const rel = sourceTime - clip.start;
  const shot = shots?.find(s => s.from <= rel && rel < s.to) ?? shots?.at(-1);
  const savedTime = savedOut(sourceTime);
  const segment = clip.segments?.find(s => s.start <= savedTime && savedTime < s.end);
  const stack = choice === "stack" || (choice === "auto" && clip.layout === "stack");
  const camVisible = stack && spec.cam && (spec.fixed_layout || spec.detected_cam || choice === "stack" ||
    !segment || ["gameplay","cam","game"].includes(segment.layout));
  const layout = spec.fixed_layout ? "split" : shot?.layout ?? (choice === "auto" ? segment?.layout : null);
  const bigCam = layout === "cam";
  const focused = (h, focus, zoom) => {
    const aspect = width / h;
    const sw = Math.min(fw, fh * aspect / Math.max(1,zoom)), sh = sw / aspect;
    return [clamp(focus[0]*fw-sw/2,0,fw-sw), clamp(focus[1]*fh-sh/2,0,fh-sh), sw, sh];
  };
  const zoom = spec.no_zoom ? 1 : shot?.zoom || 1;
  if (camVisible && layout !== "game") {
    const ch = Math.round(height * (bigCam ? .66 : spec.fraction)), gh = height-ch;
    const bottom = !bigCam && (E.changes.flip != null && !!E.changes.flip !== !!clip.look?.flip ? !spec.bottom : spec.bottom);
    const seam = bottom ? gh : ch;
    const game = shot?.focus ? focused(gh,shot.focus,zoom) : bigCam ? spec.big_game : spec.game;
    ctx.drawImage(video, ...(bigCam ? spec.big_cam : spec.cam), 0,bottom ? gh : 0,width,ch);
    ctx.drawImage(video, ...game, 0,bottom ? 0 : ch,width,gh);
    if (!bigCam && spec.divider) {
      const px = Math.max(1,Math.round((spec.divider.px || 8)*height/clip.canvas[1]));
      ctx.fillStyle = "#" + lineColor();
      ctx.fillRect(0,seam-Math.floor(px/2),width,px);
    }
    return seam / height;
  }
  const g = spec.game;
  const center = camVisible && g ? [(g[0]+g[2]/2)/fw,(g[1]+g[3]/2)/fh] : [.5,.5];
  const focus = layout === "game" || !spec.no_zoom ? shot?.focus ?? center : center;
  ctx.drawImage(video,...focused(height,focus,zoom),0,0,width,height);
  return null;
}

// Screen-blend the renderer's looping textures on the edited output clock. The
// master video can jump between source pieces or pause on the ending frame.
function previewTexture(name) {
  const video = h("video", {class:"preview-texture", muted:true, playsInline:true, loop:true, hidden:true});
  let at = 0, running = false, rate = 1, closed = false;
  function synchronize() {
    if (video.hidden || !Number.isFinite(video.duration) || video.duration <= 0) return;
    const target = at % video.duration;
    if (!video.seeking && Math.abs(video.currentTime-target) > (running ? .12 : .017)) video.currentTime = target;
    video.playbackRate = rate;
    if (running && video.paused) video.play().catch(() => {});
    else if (!running && !video.paused) video.pause();
  }
  video.addEventListener("loadeddata", synchronize);
  video.addEventListener("seeked", synchronize);
  return {video, update(time, amount, play, speed) {
    if (closed) return;
    at = Math.max(0,time); running = play; rate = speed;
    const opacity = clamp(amount,0,1);
    video.hidden = opacity <= .001;
    if (video.hidden) { if (!video.paused) video.pause(); return; }
    video.style.opacity = opacity;
    if (!video.hasAttribute("src")) video.src = "/api/clip/overlay?name=" + name;
    synchronize();
  }, close() {
    closed = true;
    video.removeEventListener("loadeddata", synchronize);
    video.removeEventListener("seeked", synchronize);
    video.pause();
    if (video.hasAttribute("src")) { video.removeAttribute("src"); video.load(); }
  }};
}

function draftTextures(master, spec) {
  const dust = previewTexture("dust");   // the film grain is an item on your Overlay track now (trackOverlays)
  let bodyDust = [];
  return {layers:[dust.video], updatePlan() {
    const plan = curPlan();
    bodyDust = !spec?.dust || !plan ? [] : planItems(plan)
      .filter(it => it.kind === "motion" && plan.motion[it.i].kind === "dust")
      .map(it => ({start:relOut(it.t0), end:relOut(it.t1), amount:plan.motion[it.i].amount}));
  }, draw(output, tail, playing) {
    const particle = E.punchline?.particles;
    const block = tail != null ? (particle?.kind === "dust" && {start:mainDuration(),end:editDuration(),amount:particle.amount})
      : E.rawPlayback && bodyDust.find(b => b.start <= output && output < b.end);
    const envelope = block ? clamp(Math.min(output-block.start,block.end-output)/.4,0,1) : 0;
    const rate = tail != null ? 1 : master.playbackRate;
    dust.update(output,spec?.dust && block ? envelope*(.6+.6*(block.amount ?? .5)) : 0,playing,rate);
  }, close() { dust.close(); }};
}

function liveCaptionLayer(master, textures) {
  const spec = E.source, clip = E.sh, ending = E.endingAt;
  const width = 540, height = Math.round(width * clip.canvas[1] / clip.canvas[0]);
  const canvas = h("canvas", {width, height});
  const composition = h("canvas", {class:"source-composition",width,height,hidden:true});
  const picture = composition.getContext("2d", {alpha:false});
  let sourceSeam = null;
  // cut pre-roll (see park): the standby copy of the source and whether it is on screen
  let standby = null, parkedAt = null, covering = false, coverLoop = 0, coverSince = 0, coverSerial = 0, coverTuned = false;
  let cutTimer = null;

  const text = h("span", {class:"live-caption-text"});
  const capCv = h("canvas", {class:"live-caption-img", hidden:true});
  const layer = h("div", {class:"live-caption-layer", hidden:true}, canvas, text, capCv);
  // The caption is drawn by the app with the SAME code as the final video (font, glow, Claude's word colours) - ONE
  // picture per caption plus where each word sits; the word-by-word build is revealed here, so nothing loads mid-play.
  const capData = new Map();   // key -> {img, cells, w, h} | "loading" | "failed"
  const capCtx = capCv.getContext("2d");
  let capShown = "", capWhy = "", presentedTime = master.currentTime;
  function capReq(pg, cue) {
    const ch = {}; for (const k of ["font", "caption_size", "caption_color", "words_per_page"]) if (E.changes[k] != null) ch[k] = E.changes[k];
    return cue ? { words: cue.text.split(/\s+/).filter(Boolean).map(w => ({ w, s: 0, e: 0 })), style: { cue: true, src: cue.src, ...(cue.style || {}), ...(cue.accent ? { accent: cue.accent } : {}), ...(cue.accent_you ? { accent_you: cue.accent_you } : {}) }, changes: ch }
      : { words: pg.words.map(w => ({ w: w.text, s: +(+w.s).toFixed(3), e: +(+w.e).toFixed(3), ...(w.c !== undefined ? { c: w.c } : {}) })), changes: ch };
  }
  function capFetch(pg, cue) {
    const d = capReq(pg, cue), key = JSON.stringify(d);
    if (capData.has(key)) return key;
    capData.set(key, "loading");
    api("/api/clip/caption?" + new URLSearchParams({ run: clip.run, name: clip.name, d: key })).then(r => {
      if (!r.img) { capData.set(key, "failed"); return; }
      const img = new Image();
      img.onload = () => { capData.set(key, { img, cells: r.cells || [], w: r.w, h: r.h }); draw(); };
      img.onerror = () => { capData.set(key, "failed"); capWhy = "the browser couldn't open the caption picture"; };
      img.src = r.img;
    }).catch(e => { capData.set(key, "failed"); capWhy = e.message || "no answer"; draw(); });
    return key;
  }
  function showCaption(pg, cue, t) {   // true when the app's picture is on screen
    if (!pg && !cue) { capCv.hidden = true; text.hidden = false; return false; }
    const key = capFetch(pg, cue), d = capData.get(key);
    if (d === "failed") {   // say so under the video: the plain-text look is only a stand-in
      capCv.hidden = true; text.hidden = false;
      note.textContent = `${APP_VERSION} · Simple caption preview (${capWhy || "caption picture unavailable"}) · Export shows the real look`;
      return false;
    }
    if (!d || d === "loading") { capCv.hidden = true; text.hidden = true; return true; }   // a blink of nothing, never a different look
    const starts = cue ? cueStarts(cue) : pg.words.map(w => w.start);
    const page = cue || pg;
    const fade = Math.min(1, Math.max(0, (page.end - t) / Math.max(.01, Math.min(.16, (page.end - page.start) / 3))));
    const animated = build && d.cells.length;
    const state = animated ? key + "|" + t : key;
    if (state !== capShown) {
      capShown = state;
      if (capCv.width !== d.w || capCv.height !== d.h) { capCv.width = d.w; capCv.height = d.h; capCv.style.aspectRatio = `${d.w} / ${d.h}`; }
      capCtx.clearRect(0, 0, d.w, d.h);
      if (!animated) capCtx.drawImage(d.img, 0, 0);
      else for (const [x0, y0, x1, y1, i] of d.cells) {
        const alpha = Math.min(1, Math.max(0, (t - starts[i]) / .09)) * fade;
        if (!alpha) continue;
        capCtx.globalAlpha = alpha;
        capCtx.drawImage(d.img, x0, y0, x1 - x0, y1 - y0, x0, y0, x1 - x0, y1 - y0);
      }
      capCtx.globalAlpha = 1;
    }
    capCv.hidden = false; text.hidden = true; return true;
  }
  const ctx = canvas.getContext("2d", {alpha:false});
  let source, active = false, styleChanged = false, pages = [], cues = [], frame, sourceFailed = false;
  const build = spec?.caption.anim === "build";
  const original = E.savedPages, originalCues = timedCues(E.cues);
  const note = h("div", {class:"hint preview-note"});
  let baseCss = "", baseSize = 6, lastStyle = null;
  // your Text panel settings on one caption block, drawn over the clip's own caption look
  const FAMILY = { Anton: "SC Anton", BebasNeue: "SC Bebas", "Bebas Neue": "SC Bebas", Montserrat: "SC Montserrat" };
  function styleFor(st) {
    const key = st ? JSON.stringify(st) : "";
    if (key === lastStyle) return; lastStyle = key;
    const top = text.style.top; text.style.cssText = baseCss; text.style.top = top;
    if (!st) return;
    if (st.font) text.style.fontFamily = `"${FAMILY[st.font] || st.font}", sans-serif`;
    if (st.size) text.style.fontSize = (baseSize * st.size) + "cqw";
    if (st.color) text.style.color = "#" + st.color;
    if (st.spacing != null) text.style.letterSpacing = st.spacing + "em";
    if (st.line) text.style.lineHeight = st.line;
    if (st.bold) text.style.fontWeight = "900";
    if (st.italic) text.style.fontStyle = "italic";
    if (st.underline) text.style.textDecoration = "underline";
    if (st.case) text.style.textTransform = { upper: "uppercase", lower: "lowercase", title: "capitalize", none: "none" }[st.case];
    if (st.align) text.style.textAlign = st.align;
  }
  const position = t => {
    if (spec.picture) return t;
    if (ending != null && t >= ending) {
      if (spec.still) t = ending;

    }
    return Math.max(0, fromOut(t) - spec.offset);
  };
  function draw(t = master.paused || master.seeking ? master.currentTime : presentedTime) {
    composition.hidden = !E.rawPlayback;
    if (covering) t = standby.currentTime;   // the standby shows the new piece while the main video seeks
    const frameFrom = covering ? standby : master;
    if (E.rawPlayback && frameFrom.readyState >= 2 && !frameFrom.seeking) {
      // the style's steady flashing light, as the render draws it over the picture (sclip/motion.py flicker_gain)
      picture.filter = spec.flicker ? `brightness(${flickerGain(toOut(t+spec.offset), spec.flicker)})` : "none";
      sourceSeam = drawSourceFrame(picture, frameFrom, t+spec.offset, spec, clip);
      picture.filter = "none";
    }
    if (E.endingPreview?.current() == null) {
      textures.draw(E.rawPlayback ? toOut(t+spec.offset) : t, null, !master.paused && !master.seeking);
    }
    if (!active || !spec || (sourceFailed && !E.rawPlayback) || E.endingPreview?.current() != null ||
        (!E.draftClock && E.punchline && t >= mainDuration())) { layer.hidden = true; return; }
    if (E.rawPlayback) t = toOut(t + spec.offset);
    const cueAt = cues.findLast(c => c.start <= t && t < c.end);
    const hush = captionCovered(t, cueAt);   // one text at a time, like the render
    const value = hush ? "" : previewText(pages, cues, t, build);
    const cueNow = hush ? null : cueAt;
    const pageAt = (list, x) => hush ? null : list.find(p => p.start - .05 <= x && x < p.end);
    const pg = cueNow ? null : pageAt(pages, t);
    if (spec.transport || E.rawPlayback) {
      layer.hidden = master.seeking || !(pg || cueNow);
      if (layer.hidden) return;
      canvas.style.display = "none";
      styleFor(cueNow?.style);
      const savedTime = E.rawPlayback ? savedOut(fromOut(t)) : t;
      const layout = clip.segments?.find(s => s.start <= savedTime && savedTime < s.end)?.layout;
      const split = layout === "gameplay" || layout === "cam" || (!layout && clip.layout === "stack");
      const seam = layout === "cam" ? .66 : spec.bottom ? 1-spec.fraction : spec.fraction;
      const pictureSeam = E.rawPlayback ? sourceSeam : split ? seam : null;
      const y = cueNow?.style?.y ?? (spec.caption.y === "low" ? .78 : pictureSeam ?? spec.caption.y_full ?? .64);
      capCv.style.top = text.style.top = (100 * y) + "%";
      if (!showCaption(pg, cueNow, t)) text.textContent = value;
      return;
    }
    canvas.style.display = "";
    const savedText = hush ? "" : previewText(original, originalCues, t, build);
    const spg = pageAt(original, t);
    const savedCue = hush ? null : originalCues.findLast(c => c.start <= t && t < c.end);
    const samePage = pg === spg || (pg && spg && pg.end === spg.end &&
      pg.words.length === spg.words.length && pg.words.every((w, i) =>
        w.text === spg.words[i].text && w.start === spg.words[i].start));
    const pageChanged = cueNow || savedCue
      ? JSON.stringify(cueNow) !== JSON.stringify(savedCue)
      : !samePage;
    const changed = (styleChanged && !!(pg || cueNow)) || value !== savedText || pageChanged;
    layer.hidden = !changed;
    styleFor(cueNow?.style);
    if (!changed) { if (source && !source.paused) source.pause(); return; }
    // The saved video has no caption here (e.g. a word you un-hid): keep its picture - zooms, divider, grade - and
    // only draw the text on top. Rebuilding the picture from source footage made it jump/zoom.
    const usePic = showCaption(pg, cueNow, t);
    if (!savedText && !spec.picture) {
      canvas.style.visibility = "hidden"; text.textContent = usePic ? "" : value;
      if (source && !source.paused) source.pause();
      const layout = clip.segments?.find(s => s.start <= t && t < s.end)?.layout;
      const split = spec.cam && (layout === "gameplay" || layout === "cam" || (!layout && clip.layout === "stack"));
      const seam = layout === "cam" ? .66 : spec.bottom ? 1-spec.fraction : spec.fraction;
      text.style.top = 100 * (spec.caption.y === "low" ? .78 : split ? seam : spec.caption.y_full || .64) + "%";
      if (cueNow?.style?.y) text.style.top = (100 * cueNow.style.y) + "%";
      capCv.style.top = text.style.top;
      return;
    }
    if (!source) {
      source = h("video", {muted:true, playsInline:true, preload:"auto"});
      source.onloadedmetadata = () => draw();
      source.onseeked = () => draw();
      source.onloadeddata = () => draw();
      source.onerror = () => { sourceFailed = true; layer.hidden = true; note.textContent = "Showing saved video · the browser could not play the source footage"; };
      source.src = spec.picture ? media(clip, spec.picture) : "/api/clip/source?" + new URLSearchParams({run:clip.run, name:clip.name});
    }
    const desired = position(t), freeze = !spec.picture && spec.still && ending != null && t >= ending;
    const tolerance = master.paused || freeze ? .023 : .10;
    if (source.readyState >= 1 && !source.seeking && Math.abs(source.currentTime - desired) > tolerance) source.currentTime = desired;
    if (master.paused || freeze) source.pause();
    else {
      source.playbackRate = master.playbackRate * (!spec.picture && spec.slow && ending != null && t >= ending ? .5 : 1);
      if (source.paused && source.readyState >= 2) source.play().catch(() => {});
    }
    text.textContent = usePic ? "" : value;
    // Source not in step yet: show the saved video under the text instead of a black frame (no flashing)
    const synced = !(source.seeking || source.readyState < 2 || Math.abs(source.currentTime - desired) > .22);
    canvas.style.visibility = synced ? "visible" : "hidden";
    if (!synced) { layer.hidden = true; return; }
    const layout = clip.segments?.find(s => s.start <= t && t < s.end)?.layout;
    const split = (spec.cam || spec.picture) && (layout === "gameplay" || layout === "cam" || (!layout && clip.layout === "stack"));
    let seam = spec.fraction;
    if (spec.picture) {
      ctx.drawImage(source, 0, 0, width, height);
      seam = layout === "cam" ? .66 : spec.bottom ? 1-spec.fraction : spec.fraction;
    } else if (split) {
      const fraction = layout === "cam" ? .66 : spec.fraction, ch = Math.round(height * fraction), gh = height - ch;
      const bottom = layout !== "cam" && spec.bottom;
      ctx.drawImage(source, ...spec.cam, 0, bottom ? gh : 0, width, ch);
      ctx.drawImage(source, ...spec.game, 0, bottom ? 0 : ch, width, gh);
      seam = bottom ? 1-fraction : fraction;
    } else {
      const sw = Math.min(source.videoWidth, source.videoHeight * width / height), sh = sw * height / width;
      ctx.drawImage(source, (source.videoWidth-sw)/2, (source.videoHeight-sh)/2, sw, sh, 0, 0, width, height);
    }
    text.style.top = 100 * (spec.caption.y === "low" ? .78 : split ? seam : spec.caption.y_full || .64) + "%";
    if (cueNow?.style?.y) text.style.top = (100 * cueNow.style.y) + "%";
    capCv.style.top = text.style.top;
  }
  function stopFrames() {
    if (frame == null) return;
    if (master.cancelVideoFrameCallback) master.cancelVideoFrameCallback(frame);
    else cancelAnimationFrame(frame);
    frame = null;
  }
  function tick(_, metadata) {
    frame = null;
    if (!master.isConnected || master.paused || (!active && !E.draftClock)) { source?.pause(); return; }
    const time = metadata?.mediaTime ?? master.currentTime;
    presentedTime = time;
    lastTick = performance.now();
    advanceDraft(time);
    draw(time);
    schedule();
  }
  function schedule() {
    if ((active || E.draftClock) && frame == null && !master.paused) frame = master.requestVideoFrameCallback ? master.requestVideoFrameCallback(tick) : requestAnimationFrame(tick);
  }
  // Cuts without a freeze (FilmCraft keeps the next clip's decoder ready before the playhead gets there): a second,
  // hidden copy of the source waits PAUSED on the next piece's first frame from ~2.5 s before the cut. At the cut it
  // starts playing and the preview draws from it while the main video seeks (0.15-0.7 s, the picture used to freeze
  // there: "every time there's a split it lags"); once the main video shows the new piece again it takes back over.
  function park(start) {
    if (!master.currentSrc || !master.parentNode) return;
    if (!standby) {
      standby = h("video", {class:"cut-standby", muted:true, playsInline:true, preload:"auto", "aria-hidden":"true"});
      standby.muted = true;
    }
    if (standby.parentNode !== master.parentNode) master.parentNode.append(standby);
    if (standby.src !== master.currentSrc) { standby.src = master.currentSrc; parkedAt = null; }
    if (parkedAt === start || covering) return;
    parkedAt = start;
    standby.pause();
    // parked a little into the piece: by the time it has started playing, the sound is there (E.coverLead, learned)
    standby.currentTime = Math.max(0, start - spec.offset + (E.coverLead ?? .03));
  }
  function cover(start) {
    if (!standby || parkedAt !== start || standby.seeking || standby.readyState < 2) return;
    covering = true; coverSince = performance.now(); coverSerial = E.seekSerial; coverTuned = false;
    standby.play().catch(() => {});
    const loop = () => {
      coverLoop = 0;
      if (!covering) return;
      const heard = E.player?.audioClock?.();
      if (!coverTuned && heard != null && performance.now() - coverSince > 150 && !standby.paused) {
        coverTuned = true;   // how far the standby's picture trails the sound once it runs: park that much further on
        E.coverLead = clamp((E.coverLead ?? .03) - .7*(toOut(standby.currentTime + spec.offset) - heard), 0, .25);
      }
      // hand back once the main video shows the new piece in step (or you moved the playhead / it stalled)
      if (E.seekSerial !== coverSerial || performance.now() - coverSince > 2500 || !E.rawPlayback ||
          (!master.seeking && master.readyState >= 2 && master.currentTime >= standby.currentTime - .02)) {
        uncover(); draw(); return;
      }
      draw(standby.currentTime);
      coverLoop = requestAnimationFrame(loop);
    };
    loop();
  }
  // the cut happens on the SOUND's clock (a timer), not on the next video frame callback: those come late (and are
  // throttled when the page is in the background), so frames from inside the cut used to show first
  function cutTo(start, serial) {
    cutTimer = null;
    if (!E.rawPlayback || master.paused || master.seeking || E.seekSerial !== serial) return;
    if (covering) uncover();   // a short piece: the standby is still on screen - never let it play into the cut
    cover(start);
    master.currentTime = start - spec.offset + (E.jumpLead ?? .15);
  }
  function uncover() {
    if (covering) { covering = false; cancelAnimationFrame(coverLoop); }
    if (standby && !standby.paused) standby.pause();
    parkedAt = null;
  }
  function advanceDraft(mediaTime) {
    if (!E.draftClock || master.seeking || master.readyState < 1) return;
    const src = E.rawPlayback ? mediaTime + spec.offset : savedSource(mediaTime);
    const pieces = E.keptPieces;
    if (!pieces?.length) { master.pause(); return; }
    const next = pieces.find(([a,b]) => src < b - .0001);
    if (E.rawPlayback && !master.paused && next && src >= next[0] - .0001) {
      const after = pieces[pieces.indexOf(next) + 1];
      if (after && after[0] > next[1] + .001) {
        if (next[1] - src < 2.5) park(after[0]);
        const heard = E.player?.audioClock?.();
        const left = heard != null ? toOut(next[1]) - heard : next[1] - src;
        if (left < .35 && cutTimer == null) cutTimer = setTimeout(cutTo, Math.max(0, left*1000), after[0], E.seekSerial);
      }
    }
    if (!next || (!E.rawPlayback && E.punchline && mediaTime >= E.savedPunchlineAt)) {
      if (!master.paused && E.punchline) {
        E.endingPreview.seek(0, true);
        layer.hidden = true;
      } else if (!master.paused) master.pause();
      return;
    }
    if (src < next[0] - .0001) {
      if (E.rawPlayback && !master.paused && !covering) cover(next[0]);
      // playing the source: land as far on as the jump takes to show, since the sound (the clock) doesn't wait
      const target = E.rawPlayback ? next[0] - spec.offset + (master.paused ? 0 : E.jumpLead ?? .15) : savedOut(next[0]);
      if (Math.abs(master.currentTime-target) > .001) master.currentTime = target;
    }
  }
  master.addEventListener("play", () => {
    if (E.draftClock && playTime(master) >= editDuration() - .02) seekTime(master, 0);
  });
  master.addEventListener("timeupdate", () => { if (!master.paused) advanceDraft(master.currentTime); });
  master.addEventListener("ended", () => {
    if (E.draftClock && E.punchline && E.endingPreview.current() == null) E.endingPreview.seek(0,true);
  });
  master.addEventListener("play", schedule);
  master.addEventListener("pause", () => { stopFrames(); clearTimeout(cutTimer); cutTimer = null; uncover(); source?.pause(); draw(); });
  let lastTick = 0;   // per-frame callbacks can stall (background tab): then the plain time updates redraw too
  for (const type of ["seeking","seeked","loadeddata","timeupdate"]) master.addEventListener(type, () => { if (master.paused || type !== "timeupdate" || performance.now() - lastTick > 120) { presentedTime = master.currentTime; draw(presentedTime); } });
  return {layer, note, composition, holdPicture() {
    if (master.readyState >= 2) picture.drawImage(master,0,0,width,height);
  }, update() {
    textures.updatePlan();
    if (E.draftClock) { source?.pause(); advanceDraft(master.currentTime); }
    styleChanged = ["font","caption_size","caption_color"].some(key => key in E.changes);
    active = !!spec?.transport || styleChanged || !!(E.changes.words_fix || E.changes.caption_cues || E.changes.words_per_page != null);
    if (E.draftClock) active = E.rawPlayback;
    if (active && spec) {
      pages = captionPages(E.changes.words_per_page ?? spec.count);
      cues = timedCues(captionCues());
      // fetch the pictures of every caption you changed now, so playback never waits for one
      const savedAt = x => original.find(p => p.start - .05 <= x && x < p.end);
      const txtOf = q => q ? q.words.map(w => w.text).join(" ") : "";
      for (const pg of pages) if (spec.transport || E.rawPlayback || txtOf(pg) !== txtOf(savedAt(pg.start + .01))) capFetch(pg, null);
      for (const c of cues) { const sc = originalCues.find(o => Math.abs(o.start - c.start) < .01); if (spec.transport || E.rawPlayback || !sc || sc.text !== c.text || c.style) capFetch(null, c); }
      const cs = spec.caption;
      const family = E.changes.font || spec.font || cs.font[0];
      text.style.fontFamily = {"Bebas Neue":"SC Bebas", Anton:"SC Anton", Montserrat:"SC Montserrat"}[family] || family || "sans-serif";
      text.style.color = "#" + (E.changes.caption_color || spec.color || cs.color || "FFFFFF");
      text.style.webkitTextStrokeWidth = (cs.stroke || 0) + "em";
      // the style's glow / shadow layers (same numbers the renderer uses, as fractions of the font size)
      const colour = text.style.color, shadows = (cs.fx || []).flatMap(f => {
        const c = f.color ? "#" + f.color : colour, a = f.alpha ?? 1;
        const rgba = `color-mix(in srgb, ${c} ${Math.round(a * 100)}%, transparent)`;
        if (f.type === "glow") return [`0 0 ${(f.blur || 0) + (f.spread || 0)}em ${rgba}`, ...(f.spread ? [`0 0 ${f.spread}em ${rgba}`] : [])];
        if (f.type === "shadow") return [`${f.dx || 0}em ${f.dy || 0}em ${f.blur || 0}em ${rgba}`];
        return [];
      });
      if (cs.glow) shadows.push(`0 0 .08em #${cs.glow}`);
      text.style.textShadow = shadows.length ? shadows.join(", ") : "";
      const face = (Array.isArray(cs.font) ? cs.font[1] : "") || "";
      text.style.fontWeight = /black|heavy/i.test(face) ? "900" : /bold/i.test(face) ? "700" : "";
      text.style.fontSize = (cs.size * (E.changes.caption_size || spec.size || 1) / 10.8) + "cqw";
      text.style.textTransform = cs.case === "upper" ? "uppercase" : cs.case === "lower" ? "lowercase" : "none";
      baseCss = text.style.cssText; baseSize = cs.size * (E.changes.caption_size || spec.size || 1) / 10.8;
    } else { stopFrames(); source?.pause(); }
    note.textContent = active ? (spec && !sourceFailed ? (spec.picture ? "Live captions · Export for final text styling" : "Live captions · edited passages use source footage. Export for final styling.") : "Showing saved video · source footage unavailable for live captions") : dirty() ? "Preview shows the saved version · changes appear after Export" : "";
    if (E.draftClock) note.textContent = E.rawPlayback ? "Source preview · Export for final styling and audio mix" : "Saved preview · Export to render restored footage";
    draw(); schedule();
  }, close() {
    active = false; stopFrames(); clearTimeout(cutTimer); uncover();
    if (standby) { standby.removeAttribute("src"); standby.load(); standby.remove(); }
    if (source) { source.onloadedmetadata = source.onloadeddata = source.onseeked = source.onerror = null; source.pause(); source.removeAttribute("src"); source.load(); }
  }};
}

const paneSizes = {};
try {
  const stored = JSON.parse(localStorage.getItem("clipper-pane-sizes") || "{}");
  for (const pane of ["transcript", "inspector", "timeline"])
    if (Number.isFinite(stored[pane])) paneSizes[pane] = stored[pane];
} catch {}
function paneDivider(pane) {
  const vertical = pane !== "timeline";
  const handle = h("div", {class:"pane-divider " + pane, role:"separator", tabindex:0,
    "aria-label":"Resize " + pane, "aria-orientation":vertical ? "vertical" : "horizontal",
    title:"Drag to resize · double-click to reset"});
  function save() { try { localStorage.setItem("clipper-pane-sizes", JSON.stringify(paneSizes)); } catch {} }
  function resize(point) {
    const editor = handle.closest(".editor"), box = editor.getBoundingClientRect();
    const otherWidth = vertical ? editor.querySelector(pane === "inspector" ? ".ed-tx" : ".ed-panel").offsetWidth : 0;
    const length = vertical ? box.width : box.height;
    const requested = pane === "timeline" ? box.bottom - point : pane === "transcript" ? point - box.left : box.right - 56 - point;
    const min = vertical ? (pane === "inspector" ? 265 : 190) : 130;
    const max = vertical ? length - otherWidth - 280 : length - 235;
    paneSizes[pane] = 100 * Math.min(max, Math.max(min, requested)) / length;
    editor.style.setProperty("--" + pane, paneSizes[pane] + "%");
  }
  handle.onpointerdown = e => {
    if (e.button !== 0) return;
    e.preventDefault(); handle.setPointerCapture(e.pointerId);
    handle.onpointermove = ev => resize(vertical ? ev.clientX : ev.clientY);
    handle.onlostpointercapture = () => { handle.onpointermove = null; save(); };
  };
  handle.ondblclick = () => { delete paneSizes[pane]; handle.closest(".editor").style.removeProperty("--" + pane); save(); };
  handle.onkeydown = e => {
    const direction = (vertical ? ["ArrowLeft","ArrowRight"] : ["ArrowUp","ArrowDown"]).indexOf(e.key);
    if (direction < 0) return;
    e.preventDefault(); e.stopPropagation();
    const box = handle.getBoundingClientRect();
    resize((vertical ? box.left : box.top) + (direction ? 16 : -16)); save();
  };
  return handle;
}

function timelineNavigation(viewport, track, ruler, video, duration) {
  E.zoom ||= 1;
  const fit = timelineButton("fit", "Fit timeline (backslash)", () => zoom(1));
  const out = timelineButton("minus", "Zoom out (−)", () => zoom(E.zoom / 1.5));
  const inc = timelineButton("plus", "Zoom in (+)", () => zoom(E.zoom * 1.5));
  const slider = h("input", {type:"range", class:"zoom-slider", min:0, max:5, step:.01,
    "aria-label":"Timeline zoom", oninput:e => zoom(2 ** Number(e.target.value))});
  function layout() {
    slider.value = Math.log2(E.zoom);
    slider.style.setProperty("--fill", (slider.value * 20) + "%");
    track.style.width = `calc(${100 * E.zoom}% - ${E.zoom - 1} * var(--track-gutter))`;
    out.disabled = E.zoom <= 1; inc.disabled = E.zoom >= 32;
    const interval = duration / (ruler.offsetWidth || Math.max(320, document.documentElement.clientWidth - 220) * E.zoom) * 72;
    const step = [.1,.2,.5,1,2,5,10,15,30,60,120,300].find(s => s >= interval) || 600;
    track.style.setProperty("--time-grid", (100 * step / duration) + "%");
    ruler.style.setProperty("--ruler-grid", (20 * step / duration) + "%");
    const ticks = [];
    for (let i = 0; i * step < duration; i++) {
      const t = i * step;
      ticks.push(h("span", {style:`left:${100*t/duration}%`}, step < 1 ? fmtT(Math.floor(t)) + "." + Math.round(t * 10) % 10 : fmtT(t)));
    }
    ruler.replaceChildren(...ticks);
  }
  function zoom(value, pointer) {
    const left = viewport.scrollLeft;
    const width = viewport.clientWidth - ruler.offsetLeft;
    const play = playTime(video) / duration * ruler.offsetWidth - left;
    const anchor = pointer ?? (play >= 0 && play <= width ? play : width / 2);
    const fraction = (left + anchor) / Math.max(1,ruler.offsetWidth);
    E.zoom = Math.max(1,Math.min(32,value)); layout();
    viewport.scrollLeft = fraction * ruler.offsetWidth - anchor;
  }
  layout();
  ruler.onpointerdown = e => {
    if (e.button !== 0) return;
    e.preventDefault();
    const scrub = ev => {
      const box = ruler.getBoundingClientRect();
      seekTime(video, duration * clamp((ev.clientX - box.left) / box.width, 0, 1));
    };
    ruler.setPointerCapture(e.pointerId);
    scrub(e);
    ruler.onpointermove = scrub;
    ruler.onlostpointercapture = () => { ruler.onpointermove = null; };
  };
  viewport.addEventListener("wheel", e => {
    if (e.ctrlKey || e.metaKey || e.altKey) {
      e.preventDefault();
      const pointer = Math.max(0, e.clientX - viewport.getBoundingClientRect().left - ruler.offsetLeft);
      zoom(E.zoom * Math.exp(-Math.max(-200,Math.min(200,e.deltaY)) * .004), pointer);
    } else if (e.shiftKey && E.zoom > 1) {
      e.preventDefault(); viewport.scrollLeft += e.deltaX || e.deltaY;
    }
  }, {passive:false});
  viewport.addEventListener("pointerdown", e => {
    if (e.button !== 1) return;
    e.preventDefault(); e.stopPropagation(); viewport.setPointerCapture(e.pointerId);
    const x = e.clientX, start = viewport.scrollLeft;
    viewport.onpointermove = ev => { viewport.scrollLeft = start + x - ev.clientX; };
    viewport.onlostpointercapture = () => { viewport.onpointermove = null; };
  }, true);
  return h("div", {class:"timeline-navigation", title:"Ctrl / ⌘ + wheel to zoom · Shift + wheel or middle-drag to pan"}, out, slider, inc, fit);
}

// the ending's title as it will be rendered: yours from the Ending panel, else the saved one (null = no title)
function endingTitle() {
  const t = E.punchline?.title, o = E.changes.punchline_title;
  if (!o) return t || null;
  return o.text ? {...(t || {font:"montserrat_xb", size:.05, pos:[.5,.56], color:"3FFF3A"}), text:o.text, color:o.color || t?.color || "3FFF3A"} : null;
}
// the saved render's own ending frames can be played when the draft freezes on the same frame with the same title
function realEnding() {
  if (!E.punchline || E.savedPunchlineAt == null || E.legacyPunchline || E.changes.punchline_title || E.changes.tracks || lineEdited()) return false;
  if (E.changes.end != null && Math.abs(+E.changes.end - E.sh.end) > .001) return false;
  const last = E.keptPieces?.at(-1), saved = footagePieces(E.sh, E.savedCuts).at(-1);
  return !!last && !!saved && Math.abs(last[1] - saved[1]) < .001;
}
// The ending in the editor = the render's own ending, number for number (sclip/render.py _wholesome_ending, motion.camera
// grade "memory" + flash "decay", motion.overlays, render._vertical_whip, motion.fade_out), stacked in the same order:
// [picture + film/dust] -> grade -> white flash -> big see-through heart -> heart -> title -> jolt over everything -> fade.
// When the draft freezes on the saved frame with the saved title, the rendered frames themselves play instead.
const ENDING_W = 1080;   // the wholesome canvas width the render draws at
function punchlinePreview(video, textures) {
  const picture = h("div", {class:"preview-picture"});
  const base = h("div", {class:"preview-base"});   // the picture + film grain + dust: what the grade colours
  const svgNS = "http://www.w3.org/2000/svg";
  const el = (tag, attrs = {}, ...kids) => { const n = document.createElementNS(svgNS, tag); for (const [k,v] of Object.entries(attrs)) n.setAttribute(k, v); n.append(...kids); return n; };
  // jolt: vertical box smear (render: quarter size, 1 x n box, brightness 1 + .15k)
  const smear = el("feConvolveMatrix", {order:"1 1", kernelMatrix:"1", divisor:"1", edgeMode:"duplicate", preserveAlpha:"true"});
  const whipF = el("filter", {id:"punchline-whip", x:"0", y:"0", width:"1", height:"1", "color-interpolation-filters":"sRGB"}, smear);
  // grade "memory": g = (f*.45 + grey*.55) * (R 1.08, G .95, B .86) * .8 + 14, x vignette, + bloom * .6, + grain; eased in 0.2 s
  const row = m => { const a = .8*m*(.45+.55/3), o = .8*m*.55/3; return [a, o, o]; };
  const [r1, g1, b1] = [1.08, .95, .86].map(row);
  const mix = el("feColorMatrix", {type:"matrix", in:"SourceGraphic", result:"g", values:[
    r1[0], r1[1], r1[2], 0, 14/255,
    g1[1], g1[0], g1[2], 0, 14/255,
    b1[1], b1[2], b1[0], 0, 14/255,
    0, 0, 0, 1, 0].join(" ")});
  const vigImg = el("feImage", {result:"vig", preserveAspectRatio:"none", x:"0", y:"0"});
  const grainImg = el("feImage", {result:"grain", preserveAspectRatio:"none", x:"0", y:"0"});
  const bloomBlur = el("feGaussianBlur", {in:"hi", result:"bloom", stdDeviation:"6"});
  const ease = el("feComposite", {in:"grained", in2:"SourceGraphic", operator:"arithmetic", k1:"0", k2:"1", k3:"0", k4:"0"});
  const gradeF = el("filter", {id:"punchline-grade", x:"0", y:"0", width:"1", height:"1", "color-interpolation-filters":"sRGB"},
    mix, vigImg,
    el("feComposite", {in:"g", in2:"vig", operator:"arithmetic", k1:"1", k2:"0", k3:"0", k4:"0", result:"gv"}),
    el("feComponentTransfer", {in:"gv", result:"hi"}, ...["R","G","B"].map(c => el("feFunc" + c, {type:"linear", slope:"1", intercept:String(-120/255)}))),
    bloomBlur,
    el("feComposite", {in:"gv", in2:"bloom", operator:"arithmetic", k1:"0", k2:"1", k3:".6", k4:"0", result:"gb"}),
    grainImg,
    el("feComposite", {in:"gb", in2:"grain", operator:"arithmetic", k1:"0", k2:"1", k3:"1", k4:"-.5", result:"grained"}),
    ease);
  const svg = el("svg", {width:"0", height:"0", "aria-hidden":"true"}, el("defs", {}, whipF, gradeF));
  svg.style.position = "absolute";
  picture.append(svg, base);
  let gradeSize = "", grains = [];
  function gradeImages(w, h) {   // vignette + film grain pictures for this preview size (made once per size)
    const key = w + "x" + h;
    if (key === gradeSize) return;
    gradeSize = key;
    const vw = Math.max(2, Math.round(w)), vh = Math.max(2, Math.round(h));
    const c = document.createElement("canvas"); c.width = vw; c.height = vh;
    const ctx = c.getContext("2d"), im = ctx.createImageData(vw, vh);
    for (let y = 0; y < vh; y++) for (let x = 0; x < vw; x++) {
      const r2 = ((x+.5-vw/2)/(vw/2))**2 + ((y+.5-vh/2)/(vh/2))**2;
      const v = Math.round(255*clamp(1.15-.45*r2, .45, 1)), i = 4*(y*vw+x);
      im.data[i] = im.data[i+1] = im.data[i+2] = v; im.data[i+3] = 255;
    }
    ctx.putImageData(im, 0, 0);
    vigImg.setAttribute("href", c.toDataURL());
    // grain: 4 frames of gaussian noise (sd 7 of 255) at half the 1080 canvas, cycled 24 times a second like the render
    const gw = ENDING_W/2, gh = Math.round(ENDING_W/2*vh/vw);
    grains = [0,1,2,3].map(() => {
      const g = document.createElement("canvas"); g.width = gw; g.height = gh;
      const gc = g.getContext("2d"), d = gc.createImageData(gw, gh);
      for (let i = 0; i < gw*gh; i++) {
        const n = Math.sqrt(-2*Math.log(Math.random() || 1e-9))*Math.cos(2*Math.PI*Math.random());
        const v = clamp(Math.round(127.5 + 7*n), 0, 255);
        d.data[4*i] = d.data[4*i+1] = d.data[4*i+2] = v; d.data[4*i+3] = 255;
      }
      gc.putImageData(d, 0, 0);
      return g.toDataURL();
    });
    for (const n of [vigImg, grainImg]) { n.setAttribute("width", vw); n.setAttribute("height", vh); }
    bloomBlur.setAttribute("stdDeviation", (36*vw/ENDING_W).toFixed(2));   // render: sigma 6 at 1/6 size
  }
  // the ending emoji of this clip (its style's mood: wholesome = the heart)
  const heartSrc = E.punchline ? "/api/clip/punchline-heart?" + new URLSearchParams({run:E.sh.run, name:E.sh.name}) : null;
  const flash = h("span", {class:"punchline-flash"});
  const echo = h("img", {src:heartSrc, alt:"", class:"punchline-echo"});
  const heart = h("img", {src:heartSrc, alt:"", class:"punchline-heart"});
  const title = h("img", {alt:"", class:"punchline-title"});
  const real = h("video", {class:"punchline-real", muted:true, playsInline:true, preload:"auto", hidden:true});
  const ovl = h("div", {class:"punchline-overlays"}, echo, heart, title);   // what bounces on top of the still white
  const layer = h("div", {class:"punchline-preview", hidden:true}, flash, ovl, real);
  let titleKey = "", titleBox = null;
  async function titlePicture(tt) {   // the title drawn by the render's own text drawer
    const key = tt ? tt.text + "|" + (tt.color || "") : "";
    if (key === titleKey) return;
    titleKey = key; titleBox = null; title.removeAttribute("src");
    if (!tt) return;
    try {
      const r = await api("/api/clip/ending-title?" + new URLSearchParams({run:E.sh.run, name:E.sh.name, text:tt.text, color:tt.color || ""}));
      if (titleKey !== key || !r.img) return;
      titleBox = r; title.src = r.img; paint();
    } catch {}
  }
  // the big see-through heart's opacity keys, exactly as the render writes them (scale stays 1)
  const smooth = q => q*q*(3-2*q);
  const echoKeys = [[0,.6],[.33,.55], ...Array.from({length:10}, (_,i) => [+(.33+.5*(i+1)/10).toFixed(3), +(.55*(1-smooth((i+1)/10))).toFixed(3)])];
  const echoAt = t => {
    if (t <= 0) return echoKeys[0][1];
    for (let i = 1; i < echoKeys.length; i++) if (t <= echoKeys[i][0]) {
      const [ta,va] = echoKeys[i-1], [tb,vb] = echoKeys[i];
      return va + (vb-va)*(t-ta)/(tb-ta);
    }
    return echoKeys.at(-1)[1];
  };
  function showReal(t, play) {   // the rendered ending itself: exactly what Save keeps
    park();
    const at = E.savedPunchlineAt + t;
    if (!play && Math.abs(real.currentTime - at) > .01 && !real.seeking) real.currentTime = at;
    if (play && real.paused) { if (Math.abs(real.currentTime - at) > .03) real.currentTime = at; real.play().catch(() => {}); }
    if (!play && !real.paused) real.pause();
  }
  function park() {   // load the rendered ending ahead of time, parked on its first frame, so it starts on time
    if (!realEnding()) return;
    const src = media(E.sh, E.source?.transport);
    if (!real.src.endsWith(src)) { real.src = src; real.currentTime = E.savedPunchlineAt; }
    else if (position == null && real.paused && !real.seeking && Math.abs(real.currentTime - E.savedPunchlineAt) > .01) real.currentTime = E.savedPunchlineAt;
  }
  let position = null, started = null, frame = 0, song;
  const current = () => position == null ? null : clamp(position +
    (started == null ? 0 : (performance.now()-started)/1000), 0, E.punchline.duration);
  const playing = () => started != null;
  let songCtx = null, songGain = null;
  function songLevel(v) {   // above 100 %: through a gain node (an audio element can't go louder)
    if (v > 1 && !songGain) {
      songCtx ??= new AudioContext();
      songGain = songCtx.createGain(); songCtx.createMediaElementSource(song).connect(songGain); songGain.connect(songCtx.destination);
    }
    if (songGain) { if (songCtx.state === "suspended") songCtx.resume().catch(() => {}); songGain.gain.value = v; song.volume = 1; }
    else song.volume = Math.min(1, v);
  }
  function syncMusic() {
    park();
    // the ending's music is its own track: the render's music stem when there is one (exactly as mixed), else the
    // song itself while the original footage plays. Its own mute and volume - never the clip audio's.
    const stem = musicEdited() ? null : E.sh.audio_stems?.music;
    if (stem) { song?.pause(); E.player?.syncAudio?.(); return; }   // the music stem plays on the timeline sound clock
    const enabled = musicSong() && musicOn() && !E.musicMuted && (E.rawPlayback || position != null || musicEdited());
    if (!enabled || (!playing() && video.paused)) { song?.pause(); return; }
    const src = stem ? media(E.sh, stem) : "/api/clip/punchline-music?" + new URLSearchParams({track:musicSong()});
    if (!song || song.dataset.src !== src) {
      song?.pause(); songGain = null;
      song = new Audio(src); song.dataset.src = src;
      song.addEventListener("loadedmetadata", syncMusic);
    }
    const time = playTime(video), main = mainDuration();
    const at = stem ? time - main + E.savedPunchlineAt : songDrop() - dropAt() + time;   // the song's drop lands on the drop keyframe
    if (at < 0 || video.seeking && position == null) { song.pause(); return; }
    const gain = 10 ** ((musicDb() - (stem ? savedMusicDb() : 0)) / 20);
    const envelope = Math.min(1,time/.4) * clamp((editDuration()-time)/1.3,0,1);
    // the render's curve (render._sound_bed): 19 -> 7 dB under the drop level while he talks, full from the drop on
    const drop = dropAt(), rise = 10**((-19 + 12*clamp(time/drop, 0, 1))/20);
    songLevel(stem ? gain : (time < drop ? .52*rise : .52)*envelope*gain);
    if (!song.readyState) return;
    if (song.paused || Math.abs(song.currentTime-at) > .15) song.currentTime = at;
    if (song.paused) song.play().catch(() => {});
  }
  function clearLook() {
    picture.style.opacity = "";
    for (const n of [base, ovl]) n.style.transform = n.style.filter = n.style.webkitBoxReflect = "";
  }
  function paint() {
    const t = current();
    layer.hidden = t == null;
    const useReal = t != null && realEnding();
    real.hidden = !useReal;
    for (const n of [echo, heart, title, flash]) n.hidden = useReal;
    if (t == null || useReal) {
      clearLook();
      if (useReal) showReal(t, playing()); else if (!real.paused) real.pause();
      return;
    }
    const spec = E.punchline, shown = E.punchlineShown || {}, tt = endingTitle();
    const W = picture.clientWidth || 1, H = picture.clientHeight || 1, px = W/ENDING_W;   // px = preview pixels per render pixel
    textures.draw(mainDuration()+t,t,playing());
    // grade (under the heart and title), easing in over 0.2 s
    gradeImages(W, H);
    if (grains.length) grainImg.setAttribute("href", grains[Math.floor((mainDuration()+t)*24) % 4]);
    const k = Math.min(1, t/.2);
    ease.setAttribute("k2", k); ease.setAttribute("k3", 1-k);
    base.style.filter = "url(#punchline-grade)";
    // white flash "decay": snaps on over 0.04 s, drains over 0.36 s
    flash.style.opacity = t < .36 ? Math.min(1, t/.04)*(1-t/.36)**1.3 : 0;
    // hearts: the small one stays; the big one is 0.85 of the width and fades on its keys
    const [x,y] = shown.heart ?? spec.heart?.pos ?? [.5,.62];
    for (const img of [echo,heart]) { img.style.left = 100*x+"%"; img.style.top = 100*y+"%"; }
    heart.style.height = (spec.heart?.size || .11)*W + "px";   // render: emoji pictures are size x canvas width TALL
    echo.style.height = .85*W + "px";
    echo.style.opacity = t < .84 ? echoAt(t) : 0;
    // title: the render's own picture, centred where the render put it
    titlePicture(tt);
    const same = tt && spec.title && tt.text === spec.title.text;
    const [tx,ty] = (same && shown.title) || tt?.pos || [.5,.56];
    title.hidden = !titleBox;
    if (titleBox) { title.style.left = 100*tx+"%"; title.style.top = 100*ty+"%"; title.style.width = 100*titleBox.w + "%"; }
    // the jolt (render.finish_ending): the picture and the heart/title bounce - up/down 6% of the height, 2.5
    // bounces dying out over 0.33 s, mirrored edges, smeared vertically by how fast it moves - the white stays STILL
    const p = t/spec.transition;
    let move = "", smearF = "";
    if (p < 1) {
      const decay = (1-p)**1.5, ph = 2*Math.PI*2.5*p;
      const dy = .06*decay*Math.sin(ph);
      const vel = Math.abs(Math.cos(ph))*decay;
      const kk = Math.max(vel, p < .7 ? 1-p/.7 : 0);
      move = `translateY(${100*dy}%)`;
      base.style.webkitBoxReflect = dy < 0 ? "below" : "above";
      if (kk > .02) {
        const n = Math.max(3, Math.floor(kk*.16*ENDING_W*(H/W)/4)) | 1;   // render: box of n rows at quarter size
        const m = Math.max(1, Math.round(n*4*px)) | 1;                     // the same box at this preview's size
        smear.setAttribute("order", "1 " + m);
        smear.setAttribute("kernelMatrix", Array(m).fill(1).join(" "));
        smear.setAttribute("divisor", m);
        smearF = ` url(#punchline-whip) brightness(${1+.15*kk})`;
      }
    } else base.style.webkitBoxReflect = "";
    base.style.transform = ovl.style.transform = move;
    base.style.filter = "url(#punchline-grade)" + smearF;
    ovl.style.filter = smearF.trim();
    // fade to black over the last 0.5 s, text and hearts too
    const f0 = Math.max(0, spec.duration-.5);
    picture.style.opacity = t >= f0 ? 1-Math.min(1, (t-f0)/Math.max(.1, spec.duration-f0)) : 1;
  }
  function tick() {
    const t = current();
    if (!video.isConnected || t >= E.punchline.duration) {
      position = E.punchline.duration;
      started = null;
      real.pause();
    }
    paint(); syncMusic(); E.player?.syncAudio?.(); video.ontimeupdate?.();
    if (playing()) frame = requestAnimationFrame(tick);
  }
  function seek(t, resume) {
    cancelAnimationFrame(frame);
    position = clamp(t,0,E.punchline.duration);
    started = resume && position < E.punchline.duration ? performance.now() : null;
    video.pause();
    const last = E.keptPieces.at(-1);
    const frameSeconds = 1/(E.sh.fps || 30);
    const sourceFrame = Math.max(last[0],last[1]-frameSeconds);
    const freeze = E.rawPlayback ? sourceFrame-E.source.offset
      : Math.max(0,Math.min(savedOut(sourceFrame), (E.savedPunchlineAt ?? E.sh.duration)-frameSeconds));
    if (Math.abs(video.currentTime-freeze) > .001) video.currentTime = freeze;
    tick();
  }
  function reset() {
    position = started = null;
    cancelAnimationFrame(frame);
    real.pause();
    paint();
  }
  function toggle() {
    if (playing()) seek(current(), false);
    else if (position != null && position < E.punchline.duration) seek(position, true);
    else {
      if (position != null) seekTime(video,0);
      video.paused ? video.play().catch(() => {}) : video.pause();
    }
  }
  const events = ["play","pause","timeupdate","seeking","seeked","ratechange","ended"];
  for (const event of events) video.addEventListener(event,syncMusic);
  return {picture, base, layer, current, playing, seek, reset, toggle, syncMusic, close() {
    reset();
    for (const event of events) video.removeEventListener(event,syncMusic);
    if (song) { song.removeEventListener("loadedmetadata",syncMusic); song.pause(); song.removeAttribute("src"); song.load(); }
    songCtx?.close();
    real.pause(); real.removeAttribute("src"); real.load();
  }};
}
function audioMixes() { return E.changes.audio_mix ?? E.sh.audio_mix ?? []; }
function pieceMix(piece) {
  const mid=(piece[0]+piece[1])/2;
  return audioMixes().find(m=>m.start<=mid && mid<m.end) || {db:0,fade_in:0,fade_out:0};
}
function setPieceMix(i,key,value) {
  const piece=E.keptPieces[i];
  if (!piece || !Number.isFinite(value)) return;
  const [start,end]=piece, mix={...pieceMix(piece),start,end,[key]:value};
  const rest=audioMixes().flatMap(m=>{
    if(m.end<=start || m.start>=end) return [m];
    return [m.start<start && {...m,end:start}, m.end>end && {...m,start:end}].filter(Boolean);
  });
  setChange("audio_mix",[...rest,mix]);
}
function audioPanel() {
  const i=E.sel?.i ?? 0, piece=E.keptPieces[i];
  if (!piece) return h("div",{class:"pb"},"Select clip audio");
  const mix=pieceMix(piece), len=piece[1]-piece[0];
  return h("div",{},h("div",{class:"ph cc-ph"},h("h2",{},"Clip"),h("span",{class:"hint"},`${len.toFixed(2)} s of footage`)),
    ccPanel([["audio","Audio"]],() => [ccSub([["basic","Basic"]],"basic"),
      ccSection("Basic",{key:"fbasic",onReset:() => { setPieceMix(i,"db",0); setPieceMix(i,"fade_in",0); setPieceMix(i,"fade_out",0); }},
        ccSlider({label:"Volume",value:mix.db||0,min:-60,max:12,step:.1,unit:"dB",digits:1,commit:v => setPieceMix(i,"db",v)}),
        ccSlider({label:"Fade in",value:mix.fade_in||0,min:0,max:+len.toFixed(1),step:.1,unit:"s",digits:1,commit:v => setPieceMix(i,"fade_in",v)}),
        ccSlider({label:"Fade out",value:mix.fade_out||0,min:0,max:+len.toFixed(1),step:.1,unit:"s",digits:1,commit:v => setPieceMix(i,"fade_out",v)}))]));
}
function volumeLine(i) {
  const db=pieceMix(E.keptPieces[i]).db;
  const top=v=>v<0 ? 30-v*65/60 : 30-v*25/12;
  const line=h("button",{type:"button",class:"volume-line",title:"Volume "+db+" dB",style:`top:${top(db)}%`,"aria-label":"Adjust audio volume",onclick:e=>e.stopPropagation()});
  line.onpointerdown=e=>{
    if(e.button!==0)return;
    e.preventDefault();e.stopPropagation();
    const y=e.clientY; let value=db;
    line.setPointerCapture(e.pointerId);
    line.onpointermove=ev=>{value=clamp(Math.round((db+(y-ev.clientY)*.5)*10)/10,-60,12);line.style.top=top(value)+"%";line.title=value+" dB";};
    line.onpointerup=()=>{line.onpointermove=line.onpointerup=null;E.sel={kind:"footage",i,audio:true};E.tool="audio";if(value!==db)setPieceMix(i,"db",value);else editorRefresh();};
    line.onpointercancel=()=>{line.onpointermove=line.onpointerup=null;line.style.top=top(db)+"%";};
  };
  return line;
}
// Timeline sound, FilmCraft's way (apps/filmcraft-web/src/audio.rs: "playback follows the audio clock"; the mixer
// reads each clip's samples straight off the timeline). While you edit cuts, every kept piece of the source's sound is
// scheduled sample-exact on ONE Web Audio clock and the picture follows that clock. Before, the video element's own
// sound was seeked at every cut and (the original is up to 12 dB quieter than the render) routed through a
// MediaElementSource gain node: Chrome let that sound fall further behind the picture with each jump.
// The sound effects are their own track (the render's sfx stem), on the same clock.
function audioPreview(video, sh) {
  let sound, ctx = null, clipBus = null, fxBus = null, musicBus = null, tracksBus = null, live = null, loop = 0, closed = false;
  let correctedAt = 0, seekFrom = false, jumped = false;
  const buffers = new Map();   // url -> AudioBuffer, false while loading, null when it failed
  function context() {
    if (!ctx) {
      ctx = new AudioContext({latencyHint:"interactive"});
      clipBus = ctx.createGain(); fxBus = ctx.createGain(); musicBus = ctx.createGain(); tracksBus = ctx.createGain();
      for (const bus of [clipBus, fxBus, musicBus, tracksBus]) bus.connect(ctx.destination);
    }
    return ctx;
  }
  function buffer(url) {
    if (!url) return null;
    const have = buffers.get(url);
    if (have !== undefined) return have || null;
    buffers.set(url, false);
    fetch(url).then(r => { if (!r.ok) throw new Error(String(r.status)); return r.arrayBuffer(); })
      .then(data => context().decodeAudioData(data))
      .then(buf => { if (!closed) { buffers.set(url, buf); kick(); } })
      .catch(() => buffers.set(url, null));
    return null;
  }
  const offsetNow = () => Number(E.changes.audio_offset ?? sh.audio_offset ?? 0);
  const rawUrl = () => "/api/clip/source-audio?" + new URLSearchParams({run:E.run, name:E.name});
  const fxUrl = () => sh.audio_stems?.sfx ? media(sh, sh.audio_stems.sfx) : null;
  const musicUrl = () => sh.audio_stems?.music && E.punchline?.track && musicOn() && !musicEdited() ? media(sh, sh.audio_stems.music) : null;
  // the ending's music stem: its drop stays on the ending wherever the draft moves it (as the old song element did)
  function musicSegments(buf) {
    const main = mainDuration(), saved = E.savedPunchlineAt ?? main, from = Math.max(0, saved - main), at = Math.max(0, main - saved);
    const g = 10**((musicDb() - savedMusicDb())/20);
    const dur = Math.min(buf.duration - from, editDuration() - at);
    return dur > .002 ? [{buf, from, at, dur, gain:t => g*endingLift(t)}] : [];
  }
  function mixGain(src) {
    const m = audioMixes().find(m => m.start <= src && src < m.end);
    return m ? 10**(m.db/20)*Math.min(1,m.fade_in?(src-m.start)/m.fade_in:1)*Math.min(1,m.fade_out?(m.end-src)/m.fade_out:1) : 1;
  }
  // the clip's talking: each kept piece of the source, at the render's loudness and your piece volumes, ending where
  // the render ends it (0.05 s fade into the ending)
  function clipSegments(buf) {
    const off = offsetNow(), main = mainDuration(), raw = 10**((E.rawGain || 0)/20), segs = [];
    for (const [a,b] of E.keptPieces || []) {
      const at0 = toOut(a) + off;
      let at = at0, from = a - E.source.offset, dur = b - a;
      if (from < 0) { at -= from; dur += from; from = 0; }
      if (at < 0) { from -= at; dur += at; at = 0; }
      dur = Math.min(dur, (E.punchline ? main : Infinity) - at, buf.duration - from);
      if (dur > .002) segs.push({buf, from, at, dur, gain:t => {
        const v = raw*mixGain(a + t - at0);
        return Math.max(0, E.punchline ? v*clamp((main-t)/.05, 0, 1) : v);
      }});
    }
    return segs;
  }
  // the sound effects stem is in the SAVED video's time: each effect keeps its source moment in the draft, and the
  // ending's effects stay on the ending
  // the export's loudness step lifts the ending more than the talking part (it is dynamic): this much more there
  function endingLift(t) {
    if (!E.punchline) return 1;
    const k = clamp((t - mainDuration() + .1)/.2, 0, 1);
    return 10**(k*((E.stemsEndDb || 0) - (E.stemsDb || 0))/20);
  }
  function fxSegments(buf) {
    // the sounds you removed (right-click > Remove this sound) are silent here, as they will be in the export
    const one = t => sfxRemovedAt(t) ? 0 : endingLift(t);
    return sfxMap(buf.duration).map(x => ({...x, buf, gain:one}));
  }
  // your audio tracks and the sound of video clips you added: each item from its own file, at its own level with
  // its fades (the export adds them after the loudness step: tracks.audio_mix)
  function trackSegments() {
    const segs = [];
    for (const tr of tracksNow()) if (tr.kind === "audio" ? !tr.muted : !tr.hidden) for (const it of tr.items) {
      if (tr.kind === "video" && !it.sound) continue;
      const buf = buffer(mediaUrl(it.src));
      if (!buf) continue;
      const [a, b] = itemSpan(it), g0 = 10**((it.volume_db || 0)/20), rate = it.speed || 1;
      // a video's sound has its own fades (Audio tab); its picture's are fade_in / fade_out
      const fd = tr.kind === "video" ? {fade_in:it.afade_in, fade_out:it.afade_out} : it, fades = fd.fade_in || fd.fade_out;
      const gain = fades ? t => g0*fadeK(fd, t, a, b) : () => g0, key = [g0, fd.fade_in || 0, fd.fade_out || 0, rate];
      let at = a, from = Math.min(it.in || 0, buf.duration);
      while (at < b - .002) {
        const dur = Math.min(b - at, (buf.duration - from)/rate);   // output seconds
        if (dur <= .002) break;
        segs.push({buf, from, at, dur, gain, key, rate});
        at += dur; from = 0;
        if (!it.loop) break;
      }
    }
    return segs;
  }
  function stop() {
    for (const n of live?.nodes || []) { try { n.stop(); } catch {} n.disconnect(); }
    live = null;
  }
  // output time t0 is on screen now; output time u is heard at context time c0 + (u - t0)
  function start(t0, key, parts) {
    stop();
    const c = context();
    if (c.state === "suspended") c.resume().catch(() => {});
    const c0 = c.currentTime, lat = (c.outputLatency || 0) + (c.baseLatency || 0), first = t0 + .03 + lat;
    const nodes = [];
    for (const [bus, segs] of parts) for (const s of segs) {
      const skip = Math.max(0, first - s.at), dur = s.dur - skip;
      if (dur <= .002) continue;
      const when = c0 - lat + (s.at + skip - t0), node = c.createBufferSource(), g = c.createGain();
      node.buffer = s.buf;
      const rate = s.rate || 1;   // a sped-up clip: more of its file per second, higher (as the export)
      if (rate !== 1) node.playbackRate.value = rate;
      const n = Math.max(2, Math.ceil(dur*50) + 1), curve = new Float32Array(n);
      for (let i = 0; i < n; i++) curve[i] = s.gain(s.at + skip + dur*i/(n-1));
      if (curve.every(v => v === curve[0])) g.gain.value = curve[0];
      else g.gain.setValueCurveAtTime(curve, when, dur);
      node.connect(g).connect(bus);
      node.start(when, s.from + skip*rate, dur*rate);
      nodes.push(node);
    }
    live = {c0, t0, key, serial:E.seekSerial, nodes};
  }
  const heard = () => live.t0 + (ctx.currentTime - live.c0);
  const playingNow = () => video.isConnected && (!!E.endingPreview?.playing() || (!video.paused && !video.ended));
  function calmRate() { if (video.playbackRate !== 1) video.playbackRate = 1; }
  // the saved preview's own sound (no cuts edited): the render's talking stem, kept in step with the video
  function savedSound() {
    const offset = offsetNow();
    const stem = sh.audio_stems?.stream;
    // the preview video's own sound: the transport carries the talking stem itself (server.caption_transport)
    const ownIsStem = !!stem && /\.talk\.mp4$/.test(E.source?.transport || "") && !E.draftClock;
    video.volume = 1;
    if ((!stem || ownIsStem) && (E.endingPreview?.current() != null || offset === Number(sh.audio_offset || 0))) {
      sound?.pause(); video.muted = !!E.audioMuted; return;
    }
    video.muted = true;
    if (E.audioMuted) { sound?.pause(); return; }
    const url = new URL(media(sh, stem || sh.audio_original || sh.file),location.href).href;
    if (sound?.src !== url) {
      sound?.pause();
      sound = new Audio(url);
      sound.addEventListener("loadedmetadata", kick);
    }
    const at = playTime(video) - offset;
    if (!video.isConnected || video.paused || video.seeking || at < 0 || at >= mainDuration()) { sound.pause(); return; }
    const t = E.draftClock ? savedOut(fromOut(at)) : at;
    if (sound.readyState && (sound.paused || Math.abs(sound.currentTime - t) > .09)) sound.currentTime = Math.max(0,t);
    sound.volume = 1;
    sound.playbackRate = video.playbackRate;
    if (sound.readyState && sound.paused) sound.play().catch(() => {});
  }
  function update() {
    if (closed) return;
    const raw = E.rawPlayback, clipSrc = raw ? buffer(rawUrl()) : null, fxSrc = buffer(fxUrl()), musicSrc = buffer(musicUrl());
    // the audio clock only leads once the browser lets it run (it starts suspended until you press something)
    // your tracks' sound (audio items, videos you added): their files load (and the clock is made) even when the
    // clip has no stems of its own
    const trackSound = tracksNow().some(tr => tr.items.some(it => tr.kind === "audio" || it.sound));
    if (trackSound) context();
    const trackAll = trackSound ? trackSegments() : [];
    if ((clipSrc || fxSrc || musicSrc || trackSound) && ctx?.state === "suspended" && playingNow()) ctx.resume().then(kick, () => {});
    const on = ctx?.state === "running", clipBuf = on ? clipSrc : null, fxBuf = on ? fxSrc : null, musicBuf = on ? musicSrc : null;
    if (clipBuf) { sound?.pause(); video.muted = true; }
    else if (raw) {   // the source's sound is still loading (or failed): the video's own, never through a gain node
      sound?.pause();
      const src = fromOut(playTime(video) - offsetNow());
      video.muted = !!E.audioMuted || E.endingPreview?.current() != null;
      video.volume = Math.min(1, 10**((E.rawGain || 0)/20)*mixGain(src));
    } else savedSound();
    // the music and effects stems are saved before the export's loudness step: play them at the export's level
    const stemsGain = 10**((E.stemsDb || 0)/20);
    if (ctx) {
      clipBus.gain.value = E.audioMuted ? 0 : 1;
      fxBus.gain.value = E.sfxMuted ? 0 : stemsGain;
      musicBus.gain.value = E.musicMuted ? 0 : stemsGain;
    }
    const trackSegs = on ? trackAll : [];
    if (!(clipBuf || fxBuf || musicBuf || trackSegs.length) || !playingNow()) { stop(); calmRate(); return; }
    const tail = E.endingPreview?.current() != null, t = playTime(video);
    const key = JSON.stringify([raw, !!clipBuf, !!fxBuf, !!musicBuf, E.keptPieces, offsetNow(), audioMixes(), E.rawGain, E.savedCuts,
      mainDuration(), E.savedPunchlineAt, musicDb(), E.stemsDb, E.stemsEndDb, sfxOff(), trackSegs.map(x => [x.at, x.from, x.dur, x.key ?? x.gain(0)])]);
    const parts = () => [[clipBus, clipBuf && !tail ? clipSegments(clipBuf) : []], [fxBus, fxBuf ? fxSegments(fxBuf) : []],
      [musicBus, musicBuf ? musicSegments(musicBuf) : []], [tracksBus, trackSegs]];
    if (!live || live.key !== key || live.serial !== E.seekSerial) {
      // the sound starts with the picture: wait until the video can actually play from here
      if (!tail && (video.seeking || video.readyState < 3)) { stop(); return; }
      calmRate();
      return start(t, key, parts());
    }
    if (!tail && video.seeking) return;
    const d = t - heard();   // > 0: the picture is ahead of the sound
    if (clipBuf && !tail) {
      // the sound is the clock: the picture follows it. A jump between pieces freezes the picture while the video
      // seeks (~0.15-0.3 s) and the sound plays on: the next jump lands that much further on (learned from the lag
      // seen right after each jump), and what's left is caught up by speed (muted video, so it isn't heard). A seek
      // to correct would freeze it again, so only a big drift (a stall) jumps.
      if (Math.abs(d) > .6) return start(t, key, parts());
      if (jumped) { jumped = false; E.jumpLead = clamp((E.jumpLead ?? .15) - .7*d, 0, .5); }
      const now = performance.now();
      if (Math.abs(d) > .45 && now - correctedAt > 1500) {
        correctedAt = now; calmRate();
        video.currentTime = Math.max(0, fromOut(heard() + (E.jumpLead ?? .15)) - E.source.offset);
        return;
      }
      video.playbackRate = Math.abs(d) < .012 ? 1 : clamp(1 - 2.5*d, .85, 1.25);
    } else {
      calmRate();   // the picture (or the ending's own clock) leads: the effects follow it
      if (Math.abs(d) > .06) start(t, key, parts());
    }
  }
  function frame() { loop = 0; update(); if (playingNow() && !closed) loop = requestAnimationFrame(frame); }
  function kick() { update(); if (!loop && playingNow() && !closed) loop = requestAnimationFrame(frame); }
  // a jump made while the source plays: the lag right after it tunes E.jumpLead (see update)
  function seeking() { seekFrom = E.rawPlayback && !video.paused && !!live; kick(); }
  function seeked() { jumped = seekFrom; seekFrom = false; kick(); }
  const events = ["play","pause","timeupdate","waiting","playing","ended","canplay"];
  for (const event of events) video.addEventListener(event,kick);
  video.addEventListener("seeking",seeking); video.addEventListener("seeked",seeked);
  return {sync:kick, clock:() => live && ctx ? heard() : null, close() {
    closed = true;
    for (const event of events) video.removeEventListener(event,kick);
    video.removeEventListener("seeking",seeking); video.removeEventListener("seeked",seeked);
    cancelAnimationFrame(loop); stop(); calmRate();
    ctx?.close();
    if (sound) { sound.removeEventListener("loadedmetadata",kick); sound.pause(); sound.removeAttribute("src"); sound.load(); }
  }};
}

function timelineButton(symbol, label, action, options = {}) {
  return h("button", {type:"button", class:"timeline-icon", "aria-label":label, title:label, onclick:action, ...options}, icon(symbol));
}

const TRACK_ICONS = {Captions:"cc", Hook:"hook", Text:"text", Effects:"sticker", Shots:"shots", Video:"clip", Audio:"waveform", "Sound effects":"speaker", Punchline:"heart", Music:"waveform"};
// the ending's music: its own track, tied to the Ending block (its drop lands where the ending starts)
function musicDb() { return Number(E.changes.music_db ?? E.sh.music_db ?? 0); }
// the clip's song: the one you picked in the Music panel (one of its style's songs), else the rendered one
function musicSong() { return E.changes.music_track ?? E.punchline?.track ?? E.sh.music_used?.track ?? null; }
// a song picked but not exported yet: the render's music stem is the OLD song, so the preview plays the file itself
function songChanged() { return !!E.changes.music_track && E.changes.music_track !== (E.punchline?.track ?? E.sh.music_used?.track); }
// where the drop is IN the song: what you typed for this clip's song (music_cue), else the song's own drop
function musicCue() { const c = E.changes.music_cue !== undefined ? E.changes.music_cue : E.sh.music_cue; return c && c.track === musicSong() ? c : null; }
function songOwnDrop() { return (E.songs || []).find(x => x.track === musicSong())?.chorus ?? E.punchline?.chorus ?? 0; }
function songDrop() { return musicCue()?.at ?? songOwnDrop(); }
function cueChanged() { return E.changes.music_cue !== undefined && JSON.stringify(E.changes.music_cue) !== JSON.stringify(E.sh.music_cue ?? null); }
// "1:27.5" / "87.5" -> seconds (null when it isn't a time)
function parseClock(v) { const m = String(v).trim().match(/^(?:(\d+):)?(\d+(?:\.\d+)?)$/); return m ? (+(m[1] || 0))*60 + +m[2] : null; }
function clock(s) { return `${Math.floor(s/60)}:${(s%60).toFixed(1).padStart(4,"0")}`; }
// the drop keyframe on the Music track: seconds from the ending start (clip field music_drop, 0 = on the ending)
function musicShift() { return Number(E.changes.music_drop ?? E.sh.music_drop ?? 0); }
function dropAt() { return clamp(mainDuration() + musicShift(), 1, Math.max(1, editDuration() - .5)); }
function dropChanged() { return E.changes.music_drop != null && Math.abs(E.changes.music_drop - Number(E.sh.music_drop ?? 0)) > .005; }
// the rendered music stem no longer matches (another song / a moved drop): the preview plays the song file itself
// the song's drop was moved (assets/music/<song>.json) after this clip was rendered: its stem has the OLD timing
// so preview the file and let Export render it
function songStale() { const u = E.sh.music_used; return !!u && u.chorus != null && !songChanged() && !cueChanged() && musicSong() === u.track && Math.abs(songDrop() - u.chorus) > .05; }
function musicEdited() { return songChanged() || dropChanged() || cueChanged() || songStale(); }
function savedMusicDb() { return Number(E.sh.music_db ?? 0); }
function musicOn() { return (E.changes.music ?? E.sh.music) !== false; }
function openMusic(e) {
  e?.stopPropagation(); E.sel = {kind:"music"}; E.captionSel = null; E.tool = "music"; editorRefresh();
  document.querySelector(".ed-body")?.classList.add("panel");
}
// an SVG element (text and numbers only, like h())
function svg(tag, attrs = {}, ...kids) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  n.append(...kids); return n;
}
function musicTrack(dur, punchAt) {
  const stem = E.sh.audio_stems?.music, on = musicOn(), db = musicDb(), total = editDuration();
  const name = String(musicSong() || "Music").replace(/\.[a-z0-9]+$/i, "");
  const top = v => clamp(v < 0 ? 30 - v*65/60 : 30 - v*25/12, 2, 98);   // same scale as the clip audio's volume line
  const drop = dropAt(), x = t => 100*clamp(t, 0, total)/total;
  // the volume as Premiere-style keyframes, the render's own curve (render._sound_bed): fades in over 0.4 s, rises
  // from 19 dB to 7 dB under the drop level while he talks, jumps up AT the drop, fades out over the last 1.3 s
  const pts = [[0, top(db - 60)], [.4, top(db - 19)], [drop - .03, top(db - 19 + 12*clamp((drop-.03)/drop,0,1))], [drop, top(db)],
    [total - 1.3, top(db)], [total, top(db - 60)]].map(([t, y]) => `${x(t)},${y}`).join(" ");
  const curve = svg("svg", {class:"music-curve", viewBox:"0 0 100 100", preserveAspectRatio:"none"},
    svg("polyline", {points:pts, fill:"none", "vector-effect":"non-scaling-stroke"}));
  // the volume: drag the line up / down (your Music volume, dB)
  const line = h("button", {type:"button", class:"volume-line music-vol", title:"Music volume " + db + " dB", style:`top:${top(db)}%;left:${x(drop)}%;width:${100 - x(drop)}%`,
    "aria-label":"Adjust music volume", onclick:e => e.stopPropagation()});
  line.onpointerdown = e => {
    if (e.button !== 0) return;
    e.preventDefault(); e.stopPropagation();
    const y = e.clientY; let value = db;
    line.setPointerCapture(e.pointerId);
    line.onpointermove = ev => { value = clamp(Math.round((db + (y - ev.clientY)*.5)*10)/10, -30, 12); line.style.top = top(value) + "%"; line.title = value + " dB"; };
    line.onpointerup = () => { line.onpointermove = line.onpointerup = null; E.sel = {kind:"music"}; E.tool = "music"; if (value !== db) setChange("music_db", value); else editorRefresh(); };
    line.onpointercancel = () => { line.onpointermove = line.onpointerup = null; line.style.top = top(db) + "%"; };
  };
  // the DROP keyframe: drag it left / right to put the drop where you want it (snaps to the ending start)
  const key = h("button", {type:"button", class:"music-key" + (dropChanged() ? " moved" : ""), style:`left:${x(drop)}%;top:${top(db)}%`,
    title:`Drop at ${drop.toFixed(2)} s - drag to move it (double-click: back on the ending)`, "aria-label":"Move the music drop",
    onclick:e => e.stopPropagation(), ondblclick:e => { e.stopPropagation(); setChange("music_drop", 0); }});
  key.onpointerdown = e => {
    if (e.button !== 0) return;
    e.preventDefault(); e.stopPropagation();
    const box = key.parentElement.getBoundingClientRect(); let t = drop;
    key.setPointerCapture(e.pointerId);
    key.onpointermove = ev => {
      t = clamp((ev.clientX - box.left)/box.width*total, 1, total - .5);
      if (Math.abs(t - punchAt)/total*box.width < 8) t = punchAt;   // snaps onto the ending start
      key.style.left = x(t) + "%"; key.title = `Drop at ${t.toFixed(2)} s`; label.textContent = `drop at ${t.toFixed(2)} s`;
    };
    key.onpointerup = () => { key.onpointermove = key.onpointerup = null; E.sel = {kind:"music"}; E.tool = "music";
      const shift = +(t - punchAt).toFixed(2); if (Math.abs(shift - musicShift()) > .005) setChange("music_drop", shift); else editorRefresh(); };
    key.onpointercancel = () => { key.onpointermove = key.onpointerup = null; key.style.left = x(drop) + "%"; };
  };
  // the music stem covers the saved clip; keep its drop under the ending when the draft moves it
  const wave = stem && !songChanged() && !cueChanged() ? h("img", {class:"music-wave", alt:"", draggable:false,
    src:"/api/clip/waveform?" + new URLSearchParams({run:E.sh.run, name:E.sh.name, part:"music"}),
    style:`left:${100*(punchAt - (E.savedPunchlineAt ?? punchAt))/total}%;width:${100*E.sh.duration/total}%`}) : null;
  const label = h("time", {}, on ? `drop at ${drop.toFixed(2)} s` : "");
  const blk = h("div", {class:"music-clip" + (E.sel?.kind === "music" ? " selected" : "") + (on ? "" : " off"),
    style:`left:0;width:${100*total/dur}%`, onclick:openMusic, title:on ? "Ending music · click to change" : "Music off · click to turn it on"},
    h("span", {class:"music-name"}, "♪ " + (on ? name : "Music off"), label),
    h("div", {class:"music-body"}, wave, on ? curve : null, on ? line : null, on ? key : null));
  blk.oncontextmenu = e => { e.preventDefault(); e.stopPropagation();
    menu(e.clientX, e.clientY, [["Music settings", () => openMusic()], [on ? "Turn music off" : "Turn music on", () => setChange("music", !on)],
      [E.musicMuted ? "Unmute music preview" : "Mute music preview", () => { E.musicMuted = !E.musicMuted; E.endingPreview.syncMusic(); editorRefresh(); }]]); };
  const mute = timelineButton(E.musicMuted ? "muted" : "speaker", E.musicMuted ? "Unmute music preview" : "Mute music preview",
    () => { E.musicMuted = !E.musicMuted; E.endingPreview.syncMusic(); editorRefresh(); }, {"aria-pressed":String(!!E.musicMuted)});
  return timelineRow("Music", h("div", {class:"lane music-lane" + (E.musicMuted ? " muted-track" : "")}, blk), "audio-track music-track", [mute]);
}
// the sound effects: their own track (the render's sfx stem - never inside the clip audio), with their own mute
// the sound effects stem is in the SAVED video's time: where each part of it plays in the draft (each effect keeps
// its source moment; the ending's effects stay on the ending). [{from (stem s), at (output s), dur}]
function sfxMap(stemDur) {
  const sh = E.sh, shift = E.punchline ? 0 : Number(E.changes.audio_offset ?? sh.audio_offset ?? 0);
  if (!E.draftClock) return [{from:0, at:shift, dur:stemDur}];
  const saved = [], segs = [];
  let cursor = sh.start;
  for (const [c,d] of E.savedCuts || []) { if (c > cursor) saved.push([cursor, Math.min(sh.end, c)]); cursor = Math.max(cursor, d); }
  if (sh.end > cursor) saved.push([cursor, sh.end]);
  const savedMain = E.punchline ? (E.savedPunchlineAt ?? stemDur) : stemDur;
  const main = E.punchline ? mainDuration() : Infinity;
  for (const [a,b] of E.keptPieces || []) for (const [c,d] of saved) {
    const x = Math.max(a,c), y = Math.min(b,d), from = savedOut(x), at = toOut(x) + shift;
    const dur = Math.min(y - x, savedMain - from, main - at, stemDur - from);
    if (dur > .002 && at >= 0) segs.push({from, at, dur});
  }
  if (E.punchline && E.savedPunchlineAt != null && stemDur > E.savedPunchlineAt)
    segs.push({from:E.savedPunchlineAt, at:mainDuration(), dur:stemDur - E.savedPunchlineAt});
  return segs;
}
// where the sound effects actually play (the stem is silence between them): loaded once per render
const SPANS = new Map();
function stemSpans(part) {
  const key = E.sh.run + "/" + E.sh.name + "/" + part + "/" + (E.sh.audio_stems?.[part] || "");
  const have = SPANS.get(key);
  if (have !== undefined) return have;
  SPANS.set(key, null);
  api("/api/clip/sound-spans?" + new URLSearchParams({run:E.sh.run, name:E.sh.name, part}))
    .then(r => { SPANS.set(key, r); editorRefresh(); }, () => SPANS.set(key, {duration:0, spans:[]}));
  return null;
}
// sound effects you removed: clip field sfx_off [{src: source s | end: s into the ending, len}] - by source time, so
// they stay on their moment when cuts change (render.sfx_muted does the same)
function sfxOff() { return E.changes.sfx_off ?? E.sh.sfx_off ?? []; }
function sfxOffAt(m) { return m.end != null ? mainDuration() + m.end : toOut(m.src); }
function sfxRemovedAt(t) { return sfxOff().some(m => { const a = sfxOffAt(m); return t >= a - .05 && t <= a + (m.len || .3) + .05; }); }
function sfxPieceOff(p) { return sfxOff().findIndex(m => Math.abs(sfxOffAt(m) - p.at) < .3); }
function sfxPieceMenu(e, p) {
  e.preventDefault(); e.stopPropagation();
  const i = sfxPieceOff(p), toggle = () => { E.sfxMuted = !E.sfxMuted; E.player?.syncAudio?.(); editorRefresh(); };
  const entry = E.punchline && p.at >= mainDuration() - .02 ? {end:+Math.max(0, p.at - mainDuration()).toFixed(2), len:+p.len.toFixed(2)}
    : {src:+fromOut(p.at).toFixed(2), len:+p.len.toFixed(2)};
  menu(e.clientX, e.clientY, [
    i < 0 ? ["Remove this sound", () => setChange("sfx_off", [...sfxOff(), entry])]
          : ["Bring this sound back", () => setChange("sfx_off", sfxOff().filter((_, k) => k !== i))],
    [E.sfxMuted ? "Unmute sound effects preview" : "Mute sound effects preview", toggle]]);
}
function soundTrack(dur, blocks) {
  const stem = E.sh.audio_stems?.sfx;
  if (!stem && !blocks.length) return null;
  const toggle = () => { E.sfxMuted = !E.sfxMuted; E.player?.syncAudio?.(); editorRefresh(); };
  // CapCut / FilmCraft: a block only where an effect plays, as long as its sound - not one bar over the whole clip
  const found = stem ? stemSpans("sfx") : null, waves = [];
  const waveUrl = "/api/clip/waveform?" + new URLSearchParams({run:E.sh.run, name:E.sh.name, part:"sfx"});
  if (found?.duration) {
    const pieces = [];
    for (const [s, e] of found.spans) for (const m of sfxMap(found.duration)) {
      const x = Math.max(s, m.from), y = Math.min(e, m.from + m.dur);
      if (y - x < .01) continue;
      const at = m.at + (x - m.from), last = pieces.at(-1);
      if (last && Math.abs(last.at + last.len - at) < .02 && Math.abs(last.x + last.len - x) < .02) last.len += y - x;   // one piece of sound
      else pieces.push({x, at, len:y - x});
    }
    for (const p of pieces) waves.push(h("div", {class:"sfx-clip" + (sfxPieceOff(p) >= 0 ? " removed" : ""),
      title:(sfxPieceOff(p) >= 0 ? "Removed - Export leaves it out · " : "Sound effect · ") + `${p.len.toFixed(2)} s at ${p.at.toFixed(2)} s · right-click for options`,
      style:`left:${100*p.at/dur}%;width:${100*p.len/dur}%`, oncontextmenu:e => sfxPieceMenu(e, p)},
      h("img", {class:"sfx-wave", alt:"", draggable:false, src:waveUrl,
        style:`width:${100*found.duration/p.len}%;left:${-100*p.x/p.len}%`})));
  }
  const lane = h("div", {class:"lane plane sfx-lane" + (E.sfxMuted ? " muted-track" : "")}, ...waves, ...blocks);
  lane.oncontextmenu = e => { if (e.target.closest(".blk")) return; e.preventDefault(); e.stopPropagation();
    menu(e.clientX, e.clientY, [[E.sfxMuted ? "Unmute sound effects preview" : "Mute sound effects preview", toggle]]); };
  const mute = timelineButton(E.sfxMuted ? "muted" : "speaker", E.sfxMuted ? "Unmute sound effects preview" : "Mute sound effects preview",
    toggle, {"aria-pressed":String(!!E.sfxMuted)});
  return timelineRow("Sound effects", lane, "audio-track sound-track", stem ? [mute] : null);
}
// ---------- your tracks (FilmCraft's model: V2, V3 ... over the footage, A2 ... under it; sclip/tracks.py)
// An item = a media file at an output time; video items have opacity + blend (FilmCraft's Opacity effect), audio
// items a volume. The style's film grain is an item on the Overlay track. Export renders them; the editor draws them
// live: overlays as videos over the picture (CSS mix-blend-mode = the render's W3C blend), sound on the sound clock.
const BLENDS = [["normal","Normal"],["multiply","Multiply"],["screen","Screen"],["overlay","Overlay"],["darken","Darken"],
  ["lighten","Lighten"],["color-dodge","Color dodge"],["color-burn","Color burn"],["hard-light","Hard light"],
  ["soft-light","Soft light"],["difference","Difference"],["exclusion","Exclusion"],["hue","Hue"],["saturation","Saturation"],
  ["color","Color"],["luminosity","Luminosity"]];
function tracksNow() { return E.changes.tracks ?? E.sh.tracks ?? E.sh.tracks_default ?? []; }
function setTracks(next) { setChange("tracks", next); }
function itemSpan(it) { const total = editDuration(); return it.full ? [0, total] : [it.start, Math.min(total, it.start + it.dur)]; }
const mediaUrl = src => "/api/media/file?" + new URLSearchParams({src});
function mediaInfo(src) { return (E.media || []).find(m => m.src === src); }
async function loadMedia(force) {
  if (E.media && !force) return E.media;
  try { E.media = (await api("/api/media/library?" + new URLSearchParams({ style: clipStyle() || "" }))).media || []; } catch { E.media = E.media || []; }
  return E.media;
}
function editTracks(fn) {   // change a copy of the tracks (one undo step)
  const next = JSON.parse(JSON.stringify(tracksNow()));
  if (fn(next) === false) return;
  setTracks(next);
}
function findItem(list, sel = E.sel) {
  const tr = list.find(t => t.id === sel?.track), it = tr?.items.find(i => i.id === sel?.item);
  return tr && it ? {tr, it} : null;
}
function newId(prefix) { return prefix + Math.random().toString(36).slice(2, 8); }
function addTrack(kind) {
  editTracks(list => {
    const n = list.filter(t => t.kind === kind).length;
    list.push({id:newId(kind === "video" ? "v" : "a"), kind, name:kind === "video" ? (n ? `Video ${n + 2}` : "Overlay") : `Audio ${n + 2}`, hidden:false, muted:false, items:[]});
  });
}
// pictures go on video tracks (FilmCraft places a still on the matching video track, whatever row it lands on)
const trackKind = kind => kind === "image" ? "video" : kind;
// at: output time (default the playhead); track: the row it was dropped on, used when it is that kind and free there
function addMedia(m, {at = null, track = null, select = true} = {}) {
  const total = editDuration(), kind = trackKind(m.kind);
  at = clamp(at ?? playTime(), 0, Math.max(0, total - .5));
  const dur = +Math.max(.5, Math.min(m.kind === "image" ? 3 : (m.duration || 5), total - at)).toFixed(3);
  const yours = m.folder !== "overlays";   // a clip you add: fitted inside the frame like CapCut, with its own sound
  const item = {id:newId("i"), src:m.src, name:m.name, start:+at.toFixed(3), dur, in:0, loop:false, full:false,
    ...(kind === "video" ? {opacity:1, blend:yours ? "normal" : "screen", ...(yours ? {fit:"fit"} : {}),
      ...(yours && m.kind === "video" ? {sound:true, volume_db:0} : {})} : {volume_db:0})};
  let where = null;
  editTracks(list => {
    // a track holds one clip at a time (FilmCraft): the row it was dropped on, the selected or top track if it is
    // free there, else a new one
    const free = t => t.kind === kind && t.items.every(x => { const [a, b] = itemSpan(x); return b <= at + 1e-3 || a >= at + dur - 1e-3; });
    let tr = [list.find(t => t.id === track), list.find(t => t.id === E.sel?.track), ...list.filter(t => t.kind === kind).reverse()].find(t => t && free(t));
    if (!tr) {
      const n = list.filter(t => t.kind === kind).length;
      tr = {id:newId(kind === "video" ? "v" : "a"), kind, name:kind === "video" ? (n ? `Video ${n + 2}` : "Overlay") : `Audio ${n + 2}`, hidden:false, muted:false, items:[]};
      list.push(tr);
    }
    tr.items.push(item); where = tr.id;
  });
  if (select) { E.sel = {kind:"trackItem", track:where, item:item.id}; E.tool = "track"; editorRefresh();
    document.querySelector(".ed-body")?.classList.add("panel"); }
  return {item, track:where};
}
const MEDIA_ACCEPT = "video/*,audio/*,image/png,image/jpeg,image/webp,.mp4,.mov,.webm,.m4v,.mkv,.mp3,.wav,.m4a,.aac,.ogg,.opus,.flac,.png,.jpg,.jpeg,.webp";
// files from the upload button or dropped from File Explorer (FilmCraft: "files dropped onto the Timeline are placed
// at the pointer"): uploaded one by one into workspace/media, each kind laid end to end from `at`
async function addFiles(files, {at = null, track = null} = {}) {
  files = [...files || []];
  if (!files.length) return;
  const run = E.run, name = E.name, start = at ?? playTime(), next = {}, added = [];
  for (const f of files) {
    toast("Adding " + f.name + "…");
    try {
      const r = await fetch("/api/media/upload", {method:"POST", headers:{"X-Filename":encodeURIComponent(f.name)}, body:f});
      const j = await r.json();
      if (!r.ok) throw new Error(j.error || "upload failed");
      if (E.run !== run || E.name !== name) return;   // you left the clip while it uploaded
      await loadMedia(true);
      const kind = trackKind(j.kind);
      const got = addMedia(j, {at:next[kind] ?? start, track:added.length ? null : track, select:false});
      next[kind] = got.item.start + got.item.dur;
      added.push(got);
    } catch (e) { toast(f.name + ": " + String(e.message || e)); }
  }
  const last = added.at(-1);
  if (last) { E.sel = {kind:"trackItem", track:last.track, item:last.item.id}; E.tool = "track"; editorRefresh();
    document.querySelector(".ed-body")?.classList.add("panel"); toast(added.length > 1 ? `Added ${added.length} files` : "Added " + last.item.name); }
}
const hasFiles = e => [...(e.dataTransfer?.types || [])].includes("Files");
// a place you can drop files from File Explorer onto; where(e) -> {at, track}
function fileDropZone(el, where) {
  let depth = 0;
  el.addEventListener("dragenter", e => { if (!hasFiles(e)) return; e.preventDefault(); depth++; el.classList.add("file-over"); });
  el.addEventListener("dragover", e => { if (!hasFiles(e)) return; e.preventDefault(); e.dataTransfer.dropEffect = "copy";
    const row = e.target.closest?.(".trk-row");
    el.querySelectorAll(".trk-row.file-row").forEach(r => { if (r !== row) r.classList.remove("file-row"); });
    row?.classList.add("file-row"); });
  el.addEventListener("dragleave", e => { if (!hasFiles(e)) return; if (--depth <= 0) { depth = 0; el.classList.remove("file-over"); el.querySelectorAll(".file-row").forEach(r => r.classList.remove("file-row")); } });
  el.addEventListener("drop", e => {
    if (!hasFiles(e)) return;
    e.preventDefault(); e.stopPropagation(); depth = 0;
    el.classList.remove("file-over"); el.querySelectorAll(".file-row").forEach(r => r.classList.remove("file-row"));
    addFiles(e.dataTransfer.files, where(e));
  });
}
// a file dropped anywhere else in the editor must not open in the tab (and lose your edit)
for (const ev of ["dragover", "drop"]) document.addEventListener(ev, e => { if (hasFiles(e) && route()[0] === "edit") e.preventDefault(); });
function uploadMedia() {
  const input = h("input", {type:"file", multiple:true, accept:MEDIA_ACCEPT});
  input.onchange = () => addFiles(input.files);
  input.click();
}
async function addMenu(e) {
  const box = e.currentTarget.getBoundingClientRect();
  const lib = await loadMedia();
  const label = m => ({video:"▶ ", image:"▣ "}[m.kind] || "♪ ") + m.name + (m.folder === "media" ? "" : " · " + m.folder);
  menu(box.left, box.bottom + 4, [["Add video track", () => addTrack("video")], ["Add audio track", () => addTrack("audio")],
    ["Upload video, picture or audio… (or drag files here)", uploadMedia], ...lib.map(m => [label(m), () => addMedia(m)])]);
}
// ---------- snapping (FilmCraft timeline/snap.rs: edits, the playhead and markers within SNAP_PX, nearest first)
const SNAP_PX = 8;
// Snapping is ON by default for every block you drag (FilmCraft / Premiere: the toolbar's magnet, `sequence.snap`, S);
// the magnet button (or S) turns it off and the choice is remembered
const SNAP = { on: localStorage.getItem("framova.snap") !== "off" };
function toggleSnap() {
  SNAP.on = !SNAP.on; localStorage.setItem("framova.snap", SNAP.on ? "on" : "off");
  toast(SNAP.on ? "Snapping on" : "Snapping off - blocks move freely"); editorRefresh();
}
// what a dragged block snaps to: the edits, the playhead, the ending and every other block's edges on the timeline
// (captions, texts, effects, your tracks, footage pieces), read once when the drag starts
function dragTargets(el, dur, skip = () => false) {
  if (!SNAP.on) return [];
  const out = snapTargets();
  for (const b of document.querySelectorAll(".ed-tl .track .blk, .ed-tl .track .trk-item, .ed-tl .track .footage-pieces > *")) {
    if (b === el || el?.contains(b) || skip(b)) continue;
    const l = b.style.left, w = b.style.width;
    if (!l.endsWith("%") || !w.endsWith("%")) continue;
    const a = parseFloat(l)/100*dur, z = a + parseFloat(w)/100*dur;
    if (Number.isFinite(a) && Number.isFinite(z)) out.push(a, z);
  }
  return out;
}
// a block from a to b being dragged (mode a / b = one edge, move = both): the snapped a, b and the line to draw
function snapSpan(mode, a, b, targets, thr, lo, hi) {
  const hit = targets.length ? snapNear(mode === "a" ? [a] : mode === "b" ? [b] : [a, b], targets, thr) : null;
  if (!hit) return [a, b, null];
  if (mode === "a") return [clamp(a + hit[0], lo, b - .1), b, hit[1]];
  if (mode === "b") return [a, clamp(b + hit[0], a + .1, hi), hit[1]];
  const len = b - a, na = clamp(a + hit[0], lo, hi - len);
  return [na, na + len, hit[1]];
}
// FilmCraft (edit/captions.rs move_captions / trim_caption): blocks on one track NEVER overlap. A move stops at its
// neighbours (it never jumps over one), an edge stops at the neighbour. Read from the block's own lane when the drag
// starts; a block already lying across it (an old overlap) doesn't hold it back.
function laneRoom(el, dur, a, b) {
  let lo = 0, hi = dur;
  for (const o of el.parentElement?.children || []) {
    if (o === el || o.classList.contains("snap-line")) continue;
    const l = o.style.left, w = o.style.width;
    if (!l.endsWith("%") || !w.endsWith("%")) continue;
    const s = parseFloat(l)/100*dur, e = s + parseFloat(w)/100*dur;
    if (e <= a + 1e-3) lo = Math.max(lo, e);
    else if (s >= b - 1e-3) hi = Math.min(hi, s);
  }
  return [lo, hi];
}
function keepRoom(mode, a, b, [lo, hi], min = .05) {
  if (mode === "a") return [clamp(a, Math.min(lo, b - min), b - min), b];
  if (mode === "b") return [a, clamp(b, a + min, Math.max(hi, a + min))];
  const len = b - a;
  if (hi - lo < len) return null;   // no room between the neighbours: it stays
  const na = clamp(a, lo, hi - len);
  return [na, na + len];
}
function snapTargets(exceptItem) {
  const out = [0, editDuration(), playTime()];
  for (const tr of tracksNow()) for (const it of tr.items) if (it.id !== exceptItem) out.push(...itemSpan(it));
  for (const [a, b] of E.keptPieces || []) out.push(toOut(a), toOut(b));
  if (E.punchline) out.push(mainDuration());
  return out.filter(Number.isFinite);
}
// the nearest target to any of `edges` within `thr` seconds: [shift, target] or null
function snapNear(edges, targets, thr) {
  let best = null;
  for (const e of edges) for (const t of targets) { const d = t - e; if (Math.abs(d) <= thr && (!best || Math.abs(d) < Math.abs(best[0]))) best = [d, t]; }
  return best;
}
function showSnap(lane, t, dur) {
  let line = lane.querySelector(".snap-line");
  if (t == null) { line?.remove(); return; }
  if (!line) lane.append(line = h("span", {class:"snap-line", "aria-hidden":"true"}));
  line.style.left = 100*t/dur + "%";
}
function trackRow(tr, dur) {
  const video = tr.kind === "video";
  const toggle = timelineButton(video ? (tr.hidden ? "eyeOff" : "eye") : (tr.muted ? "muted" : "speaker"),
    video ? (tr.hidden ? "Show track" : "Hide track") : (tr.muted ? "Unmute track" : "Mute track"),
    e => { e.stopPropagation(); editTracks(list => { const t = list.find(x => x.id === tr.id); if (video) t.hidden = !t.hidden; else t.muted = !t.muted; }); },
    {"aria-pressed":String(video ? !!tr.hidden : !!tr.muted)});
  const lane = h("div", {class:"lane trk-lane" + ((video ? tr.hidden : tr.muted) ? " muted-track" : "")}, tr.items.map(it => trackItemBlock(tr, it, dur)));
  // a video that plays its own sound shows it under its picture, like the footage (picture + audio band)
  const tall = video && tr.items.some(it => it.sound && !isStill(it));
  const header = h("div", {class:"track-header", title:tr.name},
    h("span", {class:"track-symbol"}, icon(video ? "layers" : "waveform")), h("span", {class:"trk-name"}, tr.name),
    h("div", {class:"track-actions"}, toggle));
  header.oncontextmenu = e => { e.preventDefault(); e.stopPropagation(); menu(e.clientX, e.clientY, [
    ["Rename track", () => { const n = prompt("Track name", tr.name); if (n && n.trim()) editTracks(list => { list.find(x => x.id === tr.id).name = n.trim().slice(0, 40); }); }],
    [video ? (tr.hidden ? "Show track" : "Hide track") : (tr.muted ? "Unmute track" : "Mute track"), () => toggle.click()],
    ["Delete track", () => editTracks(list => { list.splice(list.findIndex(x => x.id === tr.id), 1); if (E.sel?.track === tr.id) E.sel = null; }), "danger"]]); };
  return h("div", {class:"timeline-row trk-row " + (video ? "trk-video" : "audio-track trk-audio") + (tall ? " trk-tall" : ""), role:"group", "aria-label":tr.name + " track", "data-track":tr.id}, header, lane);
}
function isStill(it) { return mediaInfo(it.src)?.kind === "image" || /\.(png|jpe?g|webp)$/i.test(it.src); }
function trackItemBlock(tr, it, dur) {
  const [a, b] = itemSpan(it), sel = E.sel?.kind === "trackItem" && E.sel.item === it.id;
  const info = mediaInfo(it.src), still = isStill(it);
  const sound = tr.kind === "audio" || it.sound, vSound = tr.kind === "video" && !!it.sound && !still;
  const len = Math.max(.01, b - a);
  // where the file's own time sits in the block (in-point, looping aside)
  const sp = it.speed || 1;   // the file plays this many times faster: its own seconds per block second
  const span = info?.duration ? `width:${100*info.duration/(len*sp)}%;left:${-100*(it.in||0)/(len*sp)}%` : "width:100%;left:0";
  const thumb = still ? mediaUrl(it.src) : tr.kind === "video" && info?.folder === "media" ? "/api/media/thumb?" + new URLSearchParams({src:it.src}) : null;
  const blk = h("div", {class:"trk-item " + tr.kind + (still ? " still" : "") + (thumb ? " thumbed" : "") + (vSound ? " has-sound" : "") + (sel ? " selected" : ""),
    style:`left:${100*a/dur}%;width:${100*Math.max(0,b-a)/dur}%` + (thumb ? `;--thumb:url("${thumb}")` : ""),
    title:`${it.name} · ${(b - a).toFixed(2)} s` + (tr.kind === "video" ? ` · ${it.blend} ${Math.round(100*it.opacity)}%` : "") + (sound ? ` · ${it.volume_db || 0} dB` : "")},
    tr.kind === "audio" ? h("img", {class:"trk-wave", alt:"", draggable:false, src:"/api/media/waveform?" + new URLSearchParams({src:it.src}), style:span}) : null,
    vSound ? h("div", {class:"trk-aband", title:`Its sound · ${it.volume_db || 0} dB`},
      h("img", {class:"trk-wave", alt:"", draggable:false, src:"/api/media/waveform?" + new URLSearchParams({src:it.src}), style:span})) : null,
    it.fade_in ? h("span", {class:"trk-fade in", style:`width:${100*Math.min(it.fade_in, len)/len}%`}) : null,
    it.fade_out ? h("span", {class:"trk-fade out", style:`width:${100*Math.min(it.fade_out, len)/len}%`}) : null,
    h("span", {class:"trk-label"}, (tr.kind === "video" && it.sound ? "♪ " : "") + it.name + (tr.kind === "video" ? ` · ${BLENDS.find(x => x[0] === it.blend)?.[1] || it.blend}` + (it.opacity < 1 ? ` ${Math.round(100*it.opacity)}%` : "") : "")),
    // CapCut / FilmCraft fade handles: drag the little dot at a top corner inwards
    h("span", {class:"trk-fade-grip l", title:"Drag to fade in"}), h("span", {class:"trk-fade-grip r", title:"Drag to fade out"}),
    h("span", {class:"trk-edge l"}), h("span", {class:"trk-edge r"}));
  blk.onclick = e => e.stopPropagation();
  blk.oncontextmenu = e => { e.preventDefault(); e.stopPropagation(); selectTrackItem(tr, it);
    menu(e.clientX, e.clientY, [["Split at playhead (Ctrl B)", () => splitTrackItem()], ["Duplicate", () => duplicateTrackItem()],
      still ? null : [it.loop ? "Don't loop" : "Loop", () => editTracks(list => { const f = findItem(list); f.it.loop = !f.it.loop; })],
      ["Fill the whole clip", () => editTracks(list => { const f = findItem(list); Object.assign(f.it, {full:true, start:0, dur:0}); })],
      ["Delete", () => deleteTrackItem(), "danger"]].filter(Boolean)); };
  blk.onpointerdown = e => {
    if (e.button !== 0) return;
    e.preventDefault(); e.stopPropagation();
    const laneEl = blk.parentElement, lane = laneEl.getBoundingClientRect(), perPx = dur / Math.max(1, lane.width);
    const cls = e.target.classList;
    const edge = cls.contains("trk-fade-grip") ? (cls.contains("l") ? "fi" : "fo") : cls.contains("l") ? "l" : cls.contains("r") ? "r" : "move";
    // pictures have no length of their own: their edges stretch freely
    const x0 = e.clientX, media = still ? Infinity : (info?.duration || Infinity), total = editDuration(), sp = it.speed || 1;
    const free = it.loop || still, targets = SNAP.on ? [...snapTargets(it.id), ...dragTargets(blk, dur)] : [], thr = SNAP_PX * perPx;
    let s0 = a, len0 = b - a, in0 = it.in || 0, out = null;
    const [lo, hi] = laneRoom(blk, dur, a, b);   // a track holds one clip at a time: never over the next one
    blk.setPointerCapture(e.pointerId);
    blk.onpointermove = ev => {
      const d = (ev.clientX - x0) * perPx;
      if (Math.abs(ev.clientX - x0) < 3 && !out) return;
      let s = s0, ln = len0, inn = in0, snapAt = null;
      if (edge === "fi" || edge === "fo") {
        const v = +clamp((edge === "fi" ? d : -d) + ((edge === "fi" ? it.fade_in : it.fade_out) || 0), 0, len0/2).toFixed(2);
        out = {[edge === "fi" ? "fade_in" : "fade_out"]:v};
        const g = blk.querySelector(".trk-fade." + (edge === "fi" ? "in" : "out")) ||
          blk.insertBefore(h("span", {class:"trk-fade " + (edge === "fi" ? "in" : "out")}), blk.querySelector(".trk-label"));
        g.style.width = 100*v/len0 + "%"; blk.title = (edge === "fi" ? "Fade in " : "Fade out ") + v.toFixed(2) + " s";
        return;
      }
      if (edge === "move") {
        s = clamp(s0 + d, 0, Math.max(0, total - len0));
        const hit = snapNear([s, s + len0], targets, thr);
        if (hit) { s = clamp(s + hit[0], 0, Math.max(0, total - len0)); snapAt = hit[1]; }
        if (hi - lo >= len0) s = clamp(s, lo, hi - len0); else s = s0;
      } else if (edge === "l") {
        let dd = d;
        const hit = snapNear([s0 + d], targets, thr);
        if (hit) { dd += hit[0]; snapAt = hit[1]; }
        dd = clamp(dd, -Math.min(s0 - Math.min(lo, s0), free ? s0 : in0/sp), len0 - .1); s = s0 + dd; ln = len0 - dd; inn = free ? in0 : in0 + dd*sp;
      } else {
        let e2 = s0 + len0 + d;
        const hit = snapNear([e2], targets, thr);
        if (hit) { e2 += hit[0]; snapAt = hit[1]; }
        ln = clamp(e2 - s0, .1, Math.min(total - s0, Math.max(hi, s0 + len0) - s0, free ? Infinity : (media - in0)/sp));
      }
      if (snapAt != null && Math.abs(s - snapAt) > 1e-3 && Math.abs(s + ln - snapAt) > 1e-3) snapAt = null;
      showSnap(laneEl, snapAt, dur);
      out = {start:+s.toFixed(3), dur:+ln.toFixed(3), in:+Math.max(0, inn).toFixed(3), full:false};
      blk.style.left = 100*s/dur + "%"; blk.style.width = 100*ln/dur + "%";
    };
    blk.onpointerup = blk.onpointercancel = () => {
      blk.onpointermove = blk.onpointerup = blk.onpointercancel = null;
      showSnap(laneEl, null);
      if (out) editTracks(list => { const f = list.find(t => t.id === tr.id)?.items.find(i => i.id === it.id); if (f) Object.assign(f, out); E.sel = {kind:"trackItem", track:tr.id, item:it.id}; });
      else selectTrackItem(tr, it);
    };
  };
  return blk;
}
function selectTrackItem(tr, it) {
  E.sel = {kind:"trackItem", track:tr.id, item:it.id}; E.captionSel = null; E.tool = "track"; editorRefresh();
  document.querySelector(".ed-body")?.classList.add("panel");
}
function deleteTrackItem() {
  editTracks(list => { const f = findItem(list); if (!f) return false; f.tr.items.splice(f.tr.items.indexOf(f.it), 1); });
  E.sel = null; editorRefresh();
}
function splitTrackItem() {
  const t = playTime();
  let ok = false;
  editTracks(list => {
    const f = findItem(list); if (!f) return false;
    const [a, b] = itemSpan(f.it);
    if (!(t > a + .05 && t < b - .05)) return false;
    const info = mediaInfo(f.it.src), d = info?.duration, cut = t - a;
    const right = {...JSON.parse(JSON.stringify(f.it)), id:newId("i"), full:false, start:+t.toFixed(3), dur:+(b - t).toFixed(3),
      in:+(f.it.loop && d ? ((f.it.in || 0) + cut*(f.it.speed || 1)) % d : (f.it.in || 0) + cut*(f.it.speed || 1)).toFixed(3)};
    Object.assign(f.it, {full:false, start:+a.toFixed(3), dur:+cut.toFixed(3)});
    // the fades in stay on the left piece, the fades out on the right
    delete f.it.fade_out; delete f.it.afade_out; delete right.fade_in; delete right.afade_in;
    f.tr.items.push(right); E.sel = {kind:"trackItem", track:f.tr.id, item:right.id}; ok = true;
  });
  if (!ok) toast("Move the playhead inside the selected clip");
}
function duplicateTrackItem() {
  editTracks(list => {
    const f = findItem(list); if (!f) return false;
    const [a, b] = itemSpan(f.it), copy = {...JSON.parse(JSON.stringify(f.it)), id:newId("i"), full:false,
      start:+Math.min(b, Math.max(0, editDuration() - (b - a))).toFixed(3), dur:+(b - a).toFixed(3)};
    f.tr.items.push(copy); E.sel = {kind:"trackItem", track:f.tr.id, item:copy.id};
  });
}
// ---------- the clip panel, laid out like CapCut's: tabs (Video / Audio / Speed / Animation / Adjustment), a Basic
// bar, sections with a tick box, a fold arrow and a reset, and every value as a slider plus a number box with steppers.
// Only what the export really does is shown (no keyframes, Mask, Remove BG, Stabilize or AI stylize).
const ccNum = (v, digits) => (+v).toFixed(digits);
function ccBox({value, min, max, step, unit = "", digits = 0, commit, label, prefix}) {
  const input = h("input", {type:"text", inputMode:"decimal", class:"cc-in", value:ccNum(value, digits) + unit, "aria-label":label});
  const set = v => { v = clamp(Number(v), min, max); if (Number.isFinite(v)) commit(+v.toFixed(Math.max(digits, 3))); };
  input.onfocus = () => { input.value = ccNum(value, digits); input.select(); };
  input.onblur = () => { input.value = ccNum(value, digits) + unit; };
  input.onkeydown = e => {
    if (e.key === "Enter") { e.preventDefault(); set(parseFloat(input.value)); input.blur(); }
    else if (e.key === "Escape") input.blur();
    else if (e.key === "ArrowUp" || e.key === "ArrowDown") { e.preventDefault(); set(value + (e.key === "ArrowUp" ? 1 : -1)*step*(e.shiftKey ? 10 : 1)); }
  };
  input.onchange = () => set(parseFloat(input.value));
  const stepBtn = (d, sym) => h("button", {type:"button", class:"cc-step", tabIndex:-1, "aria-label":(d > 0 ? "Increase " : "Decrease ") + label,
    onclick:() => set(value + d*step)}, sym);
  return h("span", {class:"cc-box"}, prefix ? h("span", {class:"cc-pre"}, prefix) : null, input,
    h("span", {class:"cc-steps"}, stepBtn(1, "▴"), stepBtn(-1, "▾")));
}
// a label line, then the slider and its number box (CapCut's row); the slider shows live, one undo step on release
function ccSlider({label, value, min, max, step = 1, unit = "", digits = 0, commit, toSlider = v => v, fromSlider = v => v, smin, smax, sstep}) {
  const box = ccBox({value, min, max, step, unit, digits, commit, label});
  const range = h("input", {type:"range", min:smin ?? min, max:smax ?? max, step:sstep ?? step, value:toSlider(value), "aria-label":label,
    oninput:e => { const v = fromSlider(Number(e.target.value)); box.querySelector("input").value = ccNum(v, digits) + unit; },
    onchange:e => commit(+fromSlider(Number(e.target.value)).toFixed(Math.max(digits, 3)))});
  return h("div", {class:"cc-row"}, h("div", {class:"cc-label"}, label), h("div", {class:"cc-ctl"}, range, box));
}
function ccSwitch(label, on, fn) {
  return h("label", {class:"cc-row cc-inline"}, h("span", {class:"cc-label"}, label),
    h("input", {type:"checkbox", role:"switch", class:"cc-switch", checked:!!on, onchange:e => fn(e.target.checked)}));
}
function ccSection(title, {check, onCheck, onReset, key} = {}, ...rows) {
  E.ccFold = E.ccFold || {};
  const fold = key && E.ccFold[key];
  return h("section", {class:"cc-sec" + (fold ? " folded" : "") + (check === false ? " off" : "")},
    h("div", {class:"cc-head"},
      check == null ? null : h("input", {type:"checkbox", class:"cc-check", checked:!!check, "aria-label":"Use " + title, onchange:e => onCheck(e.target.checked)}),
      h("button", {type:"button", class:"cc-title", "aria-expanded":String(!fold), onclick:() => { E.ccFold[key] = !fold; editorRefresh(); }}, title, h("span", {class:"cc-caret"}, fold ? "▾" : "▴")),
      h("span", {class:"grow"}),
      onReset ? h("button", {type:"button", class:"cc-reset", title:"Reset", "aria-label":"Reset " + title, onclick:onReset}, icon("reset")) : null),
    fold ? null : h("div", {class:"cc-body"}, rows.flat().filter(Boolean)));
}
function ccTabs(tabs, active, pick) {
  return h("div", {class:"cc-tabs", role:"tablist"}, tabs.map(([k, l]) =>
    h("button", {type:"button", role:"tab", class:"cc-tab" + (k === active ? " on" : ""), "aria-selected":String(k === active), onclick:() => pick(k)}, l)));
}
function ccSub(list, active, pick) {
  return h("div", {class:"cc-sub", role:"tablist"}, list.map(([k, l]) =>
    h("button", {type:"button", role:"tab", class:"cc-subtab" + (k === active ? " on" : ""), "aria-selected":String(k === active), onclick:() => pick?.(k)}, l)));
}
function ccPanel(tabs, body) {
  E.ccTab = tabs.some(([k]) => k === E.ccTab) ? E.ccTab : tabs[0][0];
  return h("div", {class:"cc-panel"}, ccTabs(tabs, E.ccTab, k => { E.ccTab = k; editorRefresh(); }), h("div", {class:"cc-pane"}, body(E.ccTab)));
}
// the rotate knob: drag round it (Shift: 15° steps)
function ccKnob(deg, commit) {
  const dot = h("span", {class:"cc-knob-hand", style:`transform:rotate(${deg}deg)`});
  const knob = h("span", {class:"cc-knob", role:"slider", tabIndex:0, "aria-label":"Rotate", "aria-valuenow":deg}, dot);
  knob.onpointerdown = e => {
    e.preventDefault(); knob.setPointerCapture(e.pointerId);
    const r = knob.getBoundingClientRect(), cx = r.left + r.width/2, cy = r.top + r.height/2;
    let v = deg;
    knob.onpointermove = ev => { v = Math.atan2(ev.clientX - cx, cy - ev.clientY)*180/Math.PI; if (ev.shiftKey) v = Math.round(v/15)*15; v = +v.toFixed(1); dot.style.transform = `rotate(${v}deg)`; };
    knob.onpointerup = () => { knob.onpointermove = knob.onpointerup = null; if (v !== deg) commit(v); };
  };
  return knob;
}

function trackItemPanel() {
  const f = findItem(tracksNow());
  if (!f) return h("div", {}, h("div", {class:"ph"}, h("h2", {}, "Tracks")), h("div", {class:"pb"},
    h("p", {class:"hint"}, "Click a clip on a track to change it. Drag videos, pictures or songs from File Explorer onto the timeline, or use the + button for your overlays, sound effects, music and uploads.")));
  const {tr, it} = f, video = tr.kind === "video", [a, b] = itemSpan(it), len = b - a;
  const info = mediaInfo(it.src), still = isStill(it), [W, H] = E.sh.canvas || [1080, 1920];
  const upd = fn => editTracks(list => { const g = findItem(list); if (!g) return false; fn(g.it, g.tr); });
  const tabs = video ? [["video", "Video"], ...(still || info?.folder === "overlays" ? [] : [["audio", "Audio"]]), ...(still ? [] : [["speed", "Speed"]]),
    ["animation", "Animation"], ["adjust", "Adjustment"]] : [["audio", "Audio"], ["speed", "Speed"]];
  const fadeMax = +Math.max(.1, Math.min(10, len/2)).toFixed(1);
  const pane = tab => {
    if (tab === "video") {
      const dims = itemDims(it, document.querySelector(`.track-overlay[data-id="${it.id}"]`));
      const bx = dims ? placeBox(it, dims[0], dims[1]) : {w:1, h:1};
      const uniform = it.scale_y == null, sx = Math.round(100*(it.scale ?? 1)), sy = Math.round(100*(it.scale_y ?? it.scale ?? 1));
      const pct = (label, value, fn) => ccSlider({label, value, min:5, max:500, step:1, unit:"%", smax:400, commit:fn});
      const align = (sym, label, fn) => h("button", {type:"button", class:"cc-align", title:label, "aria-label":label, onclick:() => upd(fn)}, icon(sym));
      return [ccSub([["basic", "Basic"]], "basic"),
        ccSection("Transform", {key:"transform", onReset:() => upd(x => { for (const k of ["x", "y", "scale", "scale_y", "rot"]) delete x[k]; })},
          uniform ? pct("Scale", sx, v => upd(x => { if (v === 100) delete x.scale; else x.scale = +(v/100).toFixed(4); }))
            : [pct("Scale width", sx, v => upd(x => { x.scale = +(v/100).toFixed(4); })), pct("Scale height", sy, v => upd(x => { x.scale_y = +(v/100).toFixed(4); }))],
          ccSwitch("Uniform scale", uniform, on => upd(x => { if (on) delete x.scale_y; else x.scale_y = x.scale ?? 1; })),
          h("div", {class:"cc-row cc-inline"}, h("span", {class:"cc-label"}, "Position"),
            h("span", {class:"cc-pair"},
              ccBox({value:Math.round(((it.x ?? .5) - .5)*W), min:-4*W, max:4*W, step:1, label:"Position X", prefix:"X", commit:v => upd(x => { x.x = +(.5 + v/W).toFixed(5); })}),
              ccBox({value:Math.round((.5 - (it.y ?? .5))*H), min:-4*H, max:4*H, step:1, label:"Position Y", prefix:"Y", commit:v => upd(x => { x.y = +(.5 - v/H).toFixed(5); })}))),
          h("div", {class:"cc-row cc-inline"}, h("span", {class:"cc-label"}, "Rotate"),
            h("span", {class:"cc-pair"}, ccBox({value:it.rot || 0, min:-3600, max:3600, step:1, unit:"°", digits:2, label:"Rotate", commit:v => upd(x => { if (v) x.rot = v; else delete x.rot; })}),
              ccKnob(it.rot || 0, v => upd(x => { if (v) x.rot = v; else delete x.rot; })))),
          h("div", {class:"cc-aligns"},
            align("alL", "Align left", x => { x.x = +(bx.w/2).toFixed(5); }), align("alCH", "Center horizontally", x => { x.x = .5; }),
            align("alR", "Align right", x => { x.x = +(1 - bx.w/2).toFixed(5); }), align("alT", "Align top", x => { x.y = +(bx.h/2).toFixed(5); }),
            align("alCV", "Center vertically", x => { x.y = .5; }), align("alB", "Align bottom", x => { x.y = +(1 - bx.h/2).toFixed(5); })),
          h("div", {class:"cc-row cc-inline"}, h("span", {class:"cc-label"}, "Size"),
            h("span", {class:"cc-seg"}, [["fit", "Fit"], ["fill", "Fill"]].map(([k, l]) => h("button", {type:"button", class:(it.fit || "fill") === k ? "on" : "",
              "aria-pressed":String((it.fit || "fill") === k), onclick:() => upd(x => { if (k === "fill") delete x.fit; else x.fit = k; })}, l))))),
        ccSection("Blend", {key:"blend", check:!it.blend_off, onCheck:on => upd(x => { if (on) delete x.blend_off; else x.blend_off = true; }),
            onReset:() => upd(x => { x.opacity = 1; x.blend = "normal"; delete x.blend_off; })},
          h("div", {class:"cc-row cc-inline"}, h("span", {class:"cc-label"}, "Mode"),
            h("select", {class:"cc-select", "aria-label":"Blend mode", onchange:e => upd(x => { x.blend = e.target.value; })},
              BLENDS.map(([k, l]) => h("option", {value:k, selected:k === it.blend}, l)))),
          ccSlider({label:"Opacity", value:Math.round(100*(it.opacity ?? 1)), min:0, max:100, unit:"%", commit:v => upd(x => { x.opacity = +(v/100).toFixed(3); })})),
        h("p", {class:"hint cc-hint"}, "Drag it on the video to move it; drag a corner to resize.")];
    }
    if (tab === "audio") {
      const fi = video ? "afade_in" : "fade_in", fo = video ? "afade_out" : "fade_out";
      return [ccSub([["basic", "Basic"]], "basic"),
        ccSection("Basic", {key:"abasic", check:video ? !!it.sound : undefined, onCheck:on => upd(x => { x.sound = on; if (on && x.volume_db == null) x.volume_db = 0; }),
            onReset:() => upd(x => { x.volume_db = 0; delete x[fi]; delete x[fo]; })},
          ccSlider({label:"Volume", value:it.volume_db || 0, min:-60, max:12, step:.1, unit:"dB", digits:1, commit:v => upd(x => { x.volume_db = v; })}),
          ccSlider({label:"Fade in", value:it[fi] || 0, min:0, max:fadeMax, step:.1, unit:"s", digits:1, commit:v => upd(x => { if (v > 0) x[fi] = v; else delete x[fi]; })}),
          ccSlider({label:"Fade out", value:it[fo] || 0, min:0, max:fadeMax, step:.1, unit:"s", digits:1, commit:v => upd(x => { if (v > 0) x[fo] = v; else delete x[fo]; })}))];
    }
    if (tab === "speed") {
      const sp = it.speed || 1;
      // the same part of the file plays faster or slower: the clip gets shorter or longer (CapCut)
      const setSpeed = v => upd(x => { const old = x.speed || 1, [s0, e0] = itemSpan(x), src = (e0 - s0)*old;
        if (Math.abs(v - 1) < 1e-3) delete x.speed; else x.speed = +v.toFixed(3);
        Object.assign(x, {full:false, start:+s0.toFixed(3), dur:+Math.max(.1, Math.min(src/v, editDuration() - s0)).toFixed(3)}); });
      return [ccSub([["normal", "Normal"]], "normal"),
        ccSection("Speed", {key:"speed", onReset:() => setSpeed(1)},
          ccSlider({label:"Speed", value:sp, min:.1, max:10, step:.1, unit:"x", digits:1, smin:-1, smax:1, sstep:.01,
            toSlider:v => Math.log10(v), fromSlider:v => +(10**v).toFixed(2), commit:setSpeed}),
          h("div", {class:"cc-row cc-inline"}, h("span", {class:"cc-label"}, "Duration"),
            ccBox({value:len, min:.1, max:editDuration(), step:.1, unit:"s", digits:1, label:"Duration", commit:v => setSpeed(clamp(len*sp/v, .1, 10))})),
          still ? null : ccSwitch("Loop the file to fill its length", !!it.loop, on => upd(x => { x.loop = on; })),
          (video && it.sound) || !video ? h("p", {class:"hint cc-hint"}, "Faster also makes its sound higher, slower makes it lower.") : null)];
    }
    if (tab === "animation") {
      E.ccAnim = E.ccAnim === "out" ? "out" : "in";
      const key = E.ccAnim === "in" ? "fade_in" : "fade_out", on = (it[key] || 0) > 0;
      const pick = (k, l) => h("button", {type:"button", class:"cc-anim" + ((k === "fade") === on ? " on" : ""), "aria-pressed":String((k === "fade") === on),
        onclick:() => upd(x => { if (k === "fade") x[key] = x[key] || Math.min(.5, fadeMax); else delete x[key]; })}, h("span", {class:"cc-anim-pic " + k}), l);
      return [ccSub([["in", "In"], ["out", "Out"]], E.ccAnim, k => { E.ccAnim = k; editorRefresh(); }),
        h("div", {class:"cc-anims"}, pick("none", "None"), pick("fade", E.ccAnim === "in" ? "Fade in" : "Fade out")),
        on ? ccSlider({label:"Duration", value:it[key], min:.1, max:fadeMax, step:.1, unit:"s", digits:1, commit:v => upd(x => { x[key] = v; })}) : null];
    }
    // adjustment (the browser's brightness / contrast / saturate filters = tracks.adjust)
    const adj = it.adj || {}, setAdj = (k, v) => upd(x => { const n = {...(x.adj || {})}; if (v) n[k] = v; else delete n[k];
      if (Object.keys(n).length) x.adj = n; else { delete x.adj; delete x.adj_off; } });
    return [ccSub([["basic", "Basic"]], "basic"),
      ccSection("Adjust", {key:"adjust", check:!it.adj_off, onCheck:on => upd(x => { if (on) delete x.adj_off; else x.adj_off = true; }),
          onReset:() => upd(x => { delete x.adj; delete x.adj_off; })},
        [["brightness", "Brightness"], ["contrast", "Contrast"], ["saturation", "Saturation"]].map(([k, l]) =>
          ccSlider({label:l, value:adj[k] || 0, min:-50, max:50, step:1, commit:v => setAdj(k, v)})))];
  };
  return h("div", {}, h("div", {class:"ph cc-ph"}, h("h2", {}, it.name), h("span", {class:"hint"}, still ? "Picture" : video ? "Video" : "Audio")),
    ccPanel(tabs, pane));
}
// where a picture of mw x mh sits on the frame, as fractions of it: {left, top, w, h} (= tracks.place in Python)
function placeBox(it, mw, mh) {
  const [W, H] = E.sh.canvas || [1080, 1920];
  const k = ((it.fit || "fill") === "fill" ? Math.max : Math.min)(W/mw, H/mh);
  const w = mw*k*(it.scale ?? 1)/W, hh = mh*k*(it.scale_y ?? it.scale ?? 1)/H;
  return {left:(it.x ?? .5) - w/2, top:(it.y ?? .5) - hh/2, w, h:hh};
}
// CapCut's Adjustment as CSS filters, in the order tracks.adjust draws them
function itemFilter(it) {
  const adj = it.adj;
  if (!adj || it.adj_off) return "";
  const f = v => +(1 + (v || 0)/100).toFixed(4);
  return `brightness(${f(adj.brightness)}) contrast(${f(adj.contrast)}) saturate(${Math.max(0, f(adj.saturation))})`;
}
// 0-1: an item's fade in / out at output time t (= tracks.fade)
function fadeK(it, t, a, b) {
  let k = 1;
  if (it.fade_in > 0) k = Math.min(k, (t - a)/it.fade_in);
  if (it.fade_out > 0) k = Math.min(k, (b - t)/it.fade_out);
  return clamp(k, 0, 1);
}
function itemDims(it, el) {
  const w = el?.videoWidth || el?.naturalWidth, hh = el?.videoHeight || el?.naturalHeight;
  if (w && hh) return [w, hh];
  const m = mediaInfo(it.src);
  return m?.w && m?.h ? [m.w, m.h] : null;
}
// the selected picture on the video: drag it to move, a corner to resize (FilmCraft's Program monitor,
// monitor_view.rs snap_move: the box's edges and centre snap to the frame's edges and centre within SNAP_PX)
function trackItemHandle() {
  if (E.sel?.kind !== "trackItem") return null;
  const f = findItem(tracksNow());
  if (!f || f.tr.kind !== "video" || f.tr.hidden) return null;
  const {tr, it} = f, d = itemDims(it, document.querySelector(`.track-overlay[data-id="${it.id}"]`));
  if (!d) return null;
  let box = placeBox(it, d[0], d[1]);
  const [a, b] = itemSpan(it), t = playTime();
  const frame = h("div", {class:"trk-handle" + (t >= a && t < b ? "" : " away"), title:"Drag to move · corners resize"},
    ...["nw", "ne", "sw", "se"].map(c => h("span", {class:"trk-corner " + c, "data-c":c})));
  const guides = [h("span", {class:"trk-guide v"}), h("span", {class:"trk-guide h"})];
  const draw = (el, bx) => Object.assign(el.style, {left:100*bx.left + "%", top:100*bx.top + "%", width:100*bx.w + "%", height:100*bx.h + "%",
    transform:it.rot ? `rotate(${it.rot}deg)` : ""});
  draw(frame, box);
  frame.onpointerdown = e => {
    if (e.button !== 0) return;
    e.preventDefault(); e.stopPropagation();
    const vb = frame.parentElement.getBoundingClientRect(), corner = e.target.dataset.c, start = {...box};
    const cx0 = start.left + start.w/2, cy0 = start.top + start.h/2, x0 = e.clientX, y0 = e.clientY;
    const radius = (x, y) => Math.hypot((x - vb.left)/vb.width - cx0, ((y - vb.top)/vb.height - cy0)*vb.height/vb.width);
    const r0 = radius(x0, y0) || 1e-3, scale0 = it.scale ?? 1, scaleY0 = it.scale_y;
    let next = null;
    frame.setPointerCapture(e.pointerId);
    frame.onpointermove = ev => {
      if (!next && Math.hypot(ev.clientX - x0, ev.clientY - y0) < 3) return;
      if (corner) {   // resize about the centre
        const sc = clamp(scale0*radius(ev.clientX, ev.clientY)/r0, .05, 5), k = sc/scale0;
        box = {w:start.w*k, h:start.h*k, left:cx0 - start.w*k/2, top:cy0 - start.h*k/2};
        next = {scale:+sc.toFixed(4), ...(scaleY0 != null ? {scale_y:+clamp(scaleY0*k, .05, 5).toFixed(4)} : {})};
      } else {
        let dx = (ev.clientX - x0)/vb.width, dy = (ev.clientY - y0)/vb.height;
        const sx = snapNear([start.left + dx, cx0 + dx, start.left + start.w + dx], [0, .5, 1], SNAP_PX/vb.width);
        const sy = snapNear([start.top + dy, cy0 + dy, start.top + start.h + dy], [0, .5, 1], SNAP_PX/vb.height);
        if (sx) dx += sx[0];
        if (sy) dy += sy[0];
        guides[0].style.display = sx ? "block" : ""; if (sx) guides[0].style.left = 100*sx[1] + "%";
        guides[1].style.display = sy ? "block" : ""; if (sy) guides[1].style.top = 100*sy[1] + "%";
        box = {...start, left:start.left + dx, top:start.top + dy};
        next = {x:+(cx0 + dx).toFixed(4), y:+(cy0 + dy).toFixed(4)};
      }
      draw(frame, box);
      const live = document.querySelector(`.track-overlay[data-id="${it.id}"]`);
      if (live) draw(live, box);
    };
    frame.onpointerup = frame.onpointercancel = () => {
      frame.onpointermove = frame.onpointerup = frame.onpointercancel = null;
      for (const g of guides) g.style.display = "";
      if (next) editTracks(list => { const g = list.find(x => x.id === tr.id)?.items.find(i => i.id === it.id); if (!g) return false;
        if (next.scale_y != null) { g.scale = next.scale; g.scale_y = next.scale_y; }
        else if (next.scale != null) { if (Math.abs(next.scale - 1) < .005) delete g.scale; else g.scale = next.scale; }
        if (next.x != null) { if (Math.abs(next.x - .5) < 1e-3 && Math.abs(next.y - .5) < 1e-3) { delete g.x; delete g.y; } else { g.x = next.x; g.y = next.y; } } });
    };
  };
  return [frame, ...guides];
}
// the overlay videos in the preview: one <video> per visible item, blended with CSS (W3C = the render's maths), on
// the sound clock - they never pause or re-seek at cuts (the film grain used to stall at every split)
function trackOverlays(master) {
  const box = h("div", {class:"track-overlays", "aria-hidden":"true"});
  const els = new Map();
  let loop = 0, closed = false;
  const running = () => master.isConnected && (!!E.endingPreview?.playing() || (!master.paused && !master.ended));
  function items() {
    // a saved render made before overlays were live has them in its picture already
    if (!(E.rawPlayback || E.sh.tracks_live)) return [];
    if (E.endingPreview?.current() != null && realEnding()) return [];   // the rendered ending frames carry them
    const out = [];
    for (const tr of tracksNow()) if (tr.kind === "video" && !tr.hidden) for (const it of tr.items) {
      const [a, b] = itemSpan(it);
      if (b - a > .001) out.push({it, a, b});
    }
    return out;
  }
  function sync() {
    if (closed) return;
    const list = items(), clock = E.player?.audioClock?.(), t = clock ?? playTime(master), run = running(), keep = new Set();
    list.forEach(({it, a, b}, k) => {
      const still = mediaInfo(it.src)?.kind === "image" || /\.(png|jpe?g|webp)$/i.test(it.src);
      let el = els.get(it.id);
      if (el && (el.tagName === "IMG") !== still) { el.remove(); els.delete(it.id); el = null; }
      if (!el) {
        el = still ? h("img", {class:"track-overlay", alt:"", draggable:false})
          : h("video", {class:"track-overlay", muted:true, playsInline:true, preload:"auto"});
        el.muted = true; el.dataset.id = it.id; els.set(it.id, el);
        el.addEventListener(still ? "load" : "loadedmetadata", () => { kick(); E.player?.syncHandle?.(); });
      }
      if (box.children[k] !== el) box.insertBefore(el, box.children[k] || null);
      keep.add(it.id);
      const src = mediaUrl(it.src);
      if (el.dataset.src !== src) { el.dataset.src = src; el.src = src; }
      // the Blend box unticked: plain, full strength (tracks.apply)
      el.style.mixBlendMode = it.blend_off ? "normal" : it.blend || "normal";
      el.style.opacity = (it.blend_off ? 1 : it.opacity ?? 1)*fadeK(it, t, a, b);
      el.style.filter = itemFilter(it);
      // placed like CapCut's picture-in-picture (the render's tracks.place), turned about its centre; the old
      // full-frame cover otherwise
      const dims = itemDims(it, el), bx = dims ? placeBox(it, dims[0], dims[1]) : null;
      if (bx) { el.classList.add("placed"); Object.assign(el.style, {left:100*bx.left + "%", top:100*bx.top + "%", width:100*bx.w + "%", height:100*bx.h + "%",
        transform:it.rot ? `rotate(${it.rot}deg)` : ""}); }
      else { el.classList.remove("placed"); el.style.transform = ""; }
      if (still) { el.style.visibility = t >= a && t < b ? "" : "hidden"; return; }
      el.loop = !!it.loop;
      const d = el.duration;
      const sp = it.speed || 1;
      let on = t >= a && t < b, target = (it.in || 0) + (t - a)*sp;
      if (on && Number.isFinite(d) && d > 0) { if (it.loop) target %= d; else if (target >= d) on = false; }
      el.style.visibility = on ? "" : "hidden";
      if (!on) {
        if (!el.paused) el.pause();
        if (t < a && a - t < 2 && el.readyState && !el.seeking && Math.abs(el.currentTime - (it.in || 0)) > .02) el.currentTime = it.in || 0;   // parked
        return;
      }
      let diff = el.currentTime - target;
      if (it.loop && Number.isFinite(d) && d > 0) diff = ((diff + d/2) % d + d) % d - d/2;
      if (run) {   // in step with the sound by speed (a seek would stall it); only a big slip jumps
        const rate = sp*(Math.abs(diff) < .025*sp ? 1 : clamp(1 - 1.5*diff/sp, .9, 1.1));
        if (Math.abs(el.playbackRate - rate) > .005*sp) el.playbackRate = rate;
        if (el.paused) { if (Math.abs(diff) > .05) el.currentTime = target; el.play().catch(() => {}); }
        else if (!el.seeking && Math.abs(diff) > .35) el.currentTime = target;
      } else {
        if (!el.paused) el.pause();
        if (el.playbackRate !== 1) el.playbackRate = 1;
        if (!el.seeking && el.readyState && Math.abs(diff) > .02) el.currentTime = target;
      }
    });
    for (const [id, el] of els) if (!keep.has(id)) { el.pause?.(); el.removeAttribute("src"); el.load?.(); el.remove(); els.delete(id); }
  }
  function frame() { loop = 0; sync(); if (running() && !closed) loop = requestAnimationFrame(frame); }
  function kick() { sync(); if (!loop && running() && !closed) loop = requestAnimationFrame(frame); }
  const events = ["play","pause","seeked","timeupdate","loadeddata"];
  for (const ev of events) master.addEventListener(ev, kick);
  return {box, sync:kick, close() {
    closed = true; cancelAnimationFrame(loop);
    for (const ev of events) master.removeEventListener(ev, kick);
    for (const el of els.values()) { el.pause?.(); el.removeAttribute("src"); el.load?.(); }
    els.clear();
  }};
}
// The pack's text presets, drawn live over the caption-preview picture (the render leaves them out of it: texts_live)
// with the render's own frames (/api/clip/preset-text = pack.text_frame), laid like pack.paste: picture x (1 - alpha)
// + premultiplied colour (the glow adds light: plus-lighter). Times / lengths as render.py trims them; where the render
// placed each one (preset_texts) unless you moved it. While a selected preset is paused it holds its settled frame.
const PRESET_SHEETS = new Map();
const PRESET_FAILS = new Map();   // key -> failed asks (retried, slower each time)
const presetSheetKey = (m, dur, still, pos) => [m.look, m.text, m.look_color || "", m.size ?? "", m.rot || 0, dur.toFixed(3), still ? 1 : 0,
  ...presetPixel(pos).map(v => v % 2)].join("|");
const presetPixel = pos => [Math.round(pos[0]*E.sh.canvas[0]), Math.round(pos[1]*E.sh.canvas[1])];   // paste's centre pixel
function presetKey(p) {
  return JSON.stringify((p?.motion || []).filter(m => m.type === "text" && m.look)
    .map(m => [m.at, m.dur, m.text, m.look, m.look_color, m.size, m.pos, m.rot]));
}
function presetSpans() {
  const p = curPlan(), clipDur = E.sh.end - E.sh.start, recs = E.sh.preset_texts || [];
  const isPreset = m => m.type === "text" && m.look && PACK_TEXT.some(([x]) => x === m.look);
  const texts = [], cards = [];
  (p?.motion || []).forEach((m, i) => {   // motion.build: at within the clip, dur 0.2-4 s and not past the end
    if (m.at == null || !["text", "payoff"].includes(m.type)) return;
    const at = clamp(+m.at, 0, clipDur - .1), dur = Math.min(clamp(+m.dur || 2, .2, 4), clipDur - at);
    if (m.type === "payoff") { cards.push([relOut(at), relOut(at) + (+m.dur || 1.75)]); return; }
    texts.push({m, i, at, t0: relOut(at), dur, preset: isPreset(m)});
  });
  texts.sort((a, b) => a.t0 - b.t0);
  for (let k = 0; k + 1 < texts.length; k++)   // two big lines never overlap
    if (texts[k].t0 + texts[k].dur > texts[k+1].t0 - .05) texts[k].dur = Math.max(.2, texts[k+1].t0 - .05 - texts[k].t0);
  for (const e of texts) for (const [a0, a1] of cards) {   // nor run over a payoff card
    if (a0 - .05 <= e.t0 && e.t0 < a1) e.dur = 0;
    else if (e.t0 < a0 && a0 < e.t0 + e.dur + .05) e.dur = Math.max(.2, a0 - .05 - e.t0);
  }
  // ... and it gives the line back once he says something else (render._next_talk; the same span the captions step
  // aside for: coverSpans) - the preset's animation is stretched over what is left
  const cover = coverSpans().texts;
  return texts.filter(e => e.preset && e.dur > 0).map(e => {
    const base = E.planBase?.motion?.find(b => b.type === "text" && b.at === e.m.at && b.dur === e.m.dur);
    const rec = recs.find(r => Math.abs(r.at - (E.sh.start + e.at)) < .02);
    const c = cover.find(x => x.m === e.m);
    return {...e, dur: rec && base ? rec.dur : c ? Math.min(e.dur, c.b - c.a) : e.dur, pos: e.m.pos || rec?.pos || [.5, .5]};
  }).filter(e => e.dur > 0);
}
// a sheet is decoded ONCE, off the main thread, and kept decoded: as CSS backgrounds the 3670 x 2928 sheets were decoded
// again each time a preset came up (a 67-83 ms stall on its first frames) and rescaled every frame
// Each frame is its own small bitmap (cut out off the main thread too): one 43 MB sheet went to the GPU in one go on
// its first draw (a ~0.6 s stall the first time a preset played)
async function presetDecode(r) {
  if (!r?.n) return r;
  r.cells = await Promise.all([r.mask, r.color].map(async u => {
    const b = await fetch(u).then(x => x.blob()), whole = await createImageBitmap(b);
    const cw = Math.round(whole.width / r.cols), ch = Math.round(whole.height / r.rows);
    const cells = await Promise.all(Array.from({length: r.n}, (_, i) => createImageBitmap(whole, (i % r.cols)*cw, Math.floor(i / r.cols)*ch, cw, ch)));
    whole.close();
    return cells;
  }));
  delete r.mask; delete r.color;   // the bitmaps are all that's drawn; the 4 MB of text can go
  return r;
}
// the same preset already drawn at another length (you stretched it, or its line got cut shorter): the animation is
// stretched over the element's dur, so it plays that one, timed to fit, while the exact frames are drawn
function drawnAnim(m, pos) {
  const want = presetSheetKey(m, 1, false, pos).split("|");
  for (const [k, e] of PRESET_SHEETS) {
    const q = k.split("|");
    if (e.ready?.n > 1 && q.length === want.length && q.every((x, j) => j === 5 || x === want[j])) return e.ready;
  }
  return null;
}
function presetTexts(master) {
  const box = h("div", {class:"preset-texts", "aria-hidden":"true"});
  const els = new Map(), seen = new Map();
  let loop = 0, timer = 0, closed = false;
  const running = () => master.isConnected && !master.paused && !master.ended;
  function sheet(m, dur, still, pos) {   // asked for once the preset stops changing (you may be typing)
    const key = presetSheetKey(m, dur, still, pos), [cx, cy] = presetPixel(pos);
    const s = PRESET_SHEETS.get(key);
    if (s) return s.ready;
    const now = performance.now(), first = seen.get(key) ?? now;
    seen.set(key, first);
    if (now - first < (still ? 250 : 1200)) { clearTimeout(timer); timer = setTimeout(kick, still ? 260 : 1210); return null; }
    const entry = {ready: null};
    PRESET_SHEETS.set(key, entry);
    api("/api/clip/preset-text?" + new URLSearchParams({run:E.run, name:E.name, look:m.look, text:m.text, color:m.look_color || "",
      size:m.size ?? "", rot:m.rot || 0, dur:dur.toFixed(3), still:still ? "1" : "0", px:cx % 2, py:cy % 2}))
      .then(presetDecode).then(r => { entry.ready = r; PRESET_FAILS.delete(key); kick(); }, () => {   // the server may be restarting: ask again
        const n = (PRESET_FAILS.get(key) || 0) + 1;
        PRESET_FAILS.set(key, n);
        setTimeout(() => { if (PRESET_SHEETS.get(key) === entry) PRESET_SHEETS.delete(key); kick(); }, Math.min(30, 2*n)*1000);
      });
    return null;
  }
  // the cell's corner on the canvas pixel the server laid it from (turned already). Only that frame's cell is copied out
  // of the decoded sheet into a cell-sized canvas (FilmCraft graphic_clip: raster once, keep it, composite per frame)
  function cell(cv, sh, i, pos, bmp) {
    const [cx, cy] = presetPixel(pos), [W, H] = E.sh.canvas, cw = bmp.width, ch = bmp.height;
    if (cv.width !== cw || cv.height !== ch) { cv.width = cw; cv.height = ch; cv._bmp = null; }
    if (cv._bmp !== bmp) {
      const g = cv.getContext("2d");
      g.clearRect(0, 0, cw, ch); g.drawImage(bmp, 0, 0);
      cv._bmp = bmp;
    }
    const st = {left:100*(cx/W + sh.dx) + "%", top:100*(cy/H + sh.dy) + "%", width:100*sh.w + "%", height:100*sh.h + "%", visibility:""};
    for (const k in st) if (cv.style[k] !== st[k]) cv.style[k] = st[k];
  }
  function sync() {
    if (closed) return;
    const live = E.sh.texts_live || E.rawPlayback;   // an older render has its presets in the picture already
    const spans = live && !(E.endingPreview?.current() != null) ? presetSpans() : [];
    const t = E.player?.audioClock?.() ?? playTime(master), run = running(), keep = new Set();
    for (const sp of spans) {
      const still = sheet(sp.m, sp.dur, true, sp.pos), anim = sheet(sp.m, sp.dur, false, sp.pos);
      const picked = !run && E.sel?.kind === "motion" && E.sel.i === sp.i;
      const on = t >= sp.t0 && t < sp.t0 + sp.dur;
      const id = String(sp.i);
      let pair = els.get(id);
      if (!pair) { pair = [h("canvas", {class:"preset-mask"}), h("canvas", {class:"preset-color"})]; els.set(id, pair); box.append(...pair); }
      keep.add(id);
      let sh = null, i = 0;
      const alt = on && !anim?.n && !picked ? drawnAnim(sp.m, sp.pos) : null;
      if (picked && still?.n) sh = still;
      else if (on && anim?.n) { sh = anim; i = clamp(Math.floor((t - sp.t0)*anim.fps + 1e-6), 0, anim.n - 1); }
      else if (alt) { sh = alt; i = clamp(Math.floor((t - sp.t0)/sp.dur*alt.n), 0, alt.n - 1); }   // stretched to this length
      else if (on && still?.n) sh = still;
      const g = !run && E.sel?.kind === "motion" && E.sel.i === sp.i && document.querySelector(".ghost.preset-ghost");
      if (g) g.classList.toggle("loading", !sh && !still);   // the preset is still being drawn
      if (!sh) { pair.forEach(d => { if (d.style.visibility !== "hidden") d.style.visibility = "hidden"; }); continue; }
      cell(pair[0], sh, i, sp.pos, sh.cells[0][i]);
      cell(pair[1], sh, i, sp.pos, sh.cells[1][i]);
      if (g && picked) Object.assign(g.style, {width:100*sh.w + "%", height:100*sh.h + "%"});
    }
    for (const [id, pair] of els) if (!keep.has(id)) { pair.forEach(d => d.remove()); els.delete(id); }
  }
  function frame() { loop = 0; sync(); if (running() && !closed) loop = requestAnimationFrame(frame); }
  function kick() { sync(); if (!loop && running() && !closed) loop = requestAnimationFrame(frame); }
  const events = ["play","pause","seeked","timeupdate","loadeddata"];
  for (const ev of events) master.addEventListener(ev, kick);
  return {box, sync:kick, close() {
    closed = true; cancelAnimationFrame(loop); clearTimeout(timer);
    for (const ev of events) master.removeEventListener(ev, kick);
  }};
}
function musicPanel() {
  const on = musicOn(), db = musicDb();
  const number = h("input", {type:"number", min:-30, max:12, step:.1, value:db, "aria-label":"Music volume in dB", onchange:e => setChange("music_db", clamp(Number(e.target.value), -30, 12))});
  return h("div", {}, h("div", {class:"ph"}, h("h2", {}, "Music")), h("div", {class:"pb"},
    h("label", {class:"switch", style:"margin-top:6px"}, h("input", {type:"checkbox", checked:on, onchange:e => setChange("music", e.target.checked)}), "Music under the clip, dropping on the ending"),
    // pick the song: only this clip's style's songs (sclip/styles/<style> MUSIC), each with its own drop
    on && (E.songs || []).length ? [h("label", {class:"f"}, "Song"),
      h("select", {"aria-label":"Song", onchange:e => { const v = e.target.value; remember(); if (E.sh.music_cue || E.changes.music_cue) E.changes.music_cue = null;
          if (v === (E.punchline?.track ?? E.sh.music_used?.track)) { delete E.changes.music_track; editorRefresh(); } else setChange("music_track", v); }},
        E.songs.map(x => h("option", {value:x.track, selected:x.track === musicSong()}, `${x.track.replace(/\.[a-z0-9]+$/i, "")}  ·  drop ${clock(x.chorus)}`))),
      // type where the drop is IN the song (m:ss.s or seconds); it lands on the drop keyframe on the timeline
      h("label", {class:"f"}, "Drop at (in the song)"),
      h("div", {class:"row", style:"gap:8px;align-items:center"},
        h("input", {type:"text", inputmode:"decimal", value:clock(songDrop()), "aria-label":"Drop time in the song", style:"width:110px",
          placeholder:"1:27.5", onchange:e => { const t = parseClock(e.target.value);
            if (t == null || t < 0 || t > 1200) { toast("Type the drop like 1:27.5 or 87.5"); e.target.value = clock(songDrop()); return; }
            setChange("music_cue", Math.abs(t - songOwnDrop()) < .05 ? null : {track:musicSong(), at:+t.toFixed(2)}); }}),
        musicCue() ? h("button", {class:"btn", onclick:() => setChange("music_cue", null)}, `Back to ${clock(songOwnDrop())}`) : null)] : null,
    songChanged() || cueChanged() ? h("p", {class:"hint"}, `The preview plays the song with its ${clock(songDrop())} drop on the drop keyframe. Export mixes it in.`) : null,
    on ? h("label", {class:"audio-control"}, "Volume", h("span", {}, h("input", {type:"range", min:-30, max:12, step:.1, value:db, oninput:e => { number.value = e.target.value; },
      onchange:e => setChange("music_db", Number(e.target.value))}), number, "dB")) : null,
    h("p", {class:"hint"}, "The song is its own track, apart from the clip audio: it rises under the talking and its chorus drops where the Ending starts. Export renders it."),
    E.sh.audio_stems?.music ? null : h("p", {class:"hint"}, "This version was saved before the music had its own track, so its music is still inside the clip audio. Save once to split them.")));
}
function timelineRow(name, content, kind = "", action = null) {
  return h("div", {class:"timeline-row " + kind, role:"group", "aria-label":name + " track"},
    h("div", {class:"track-header"},
      TRACK_ICONS[name] ? h("span", {class:"track-symbol", title:name + " track"}, icon(TRACK_ICONS[name])) : null,
      h("div", {class:"track-actions"}, action)), content);
}
// CapCut-style toolbar actions on the AI edit plan (times = seconds from the clip start)
// FilmCraft captions.split: the caption under the playhead becomes two. A transcript line: the words before the
// playhead and the words after it each become a caption block of their own (a real page break on the video); your
// own caption: its words are shared out by time
function splitCaptionAtPlayhead() {
  const t = playTime(), sel = E.captionSel;
  if (sel.kind === "line") {
    const line = E.words.filter(w => sel.ids.includes(w.i)), left = line.filter(w => toOut(w.s) < t), right = line.filter(w => toOut(w.s) >= t);
    if (!left.length || !right.length) return toast("Move the playhead between two words of the caption");
    const text = ws => ws.map(w => captionText(w)).join(" ").replace(/\s+/g, " ").trim();
    remember(); lineToCue(left, text(left)); lineToCue(right, text(right)); editorRefresh(); return;
  }
  if (sel.kind !== "cue") return;
  const cues = captionCues(), c = cues[sel.index], a = toOut(c.s), b = toOut(c.e);
  if (!(t > a + .1 && t < b - .1)) return toast("Move the playhead inside the caption");
  const ws = c.w.split(/\s+/).filter(Boolean), m = (t - a)/(b - a), timed = c.at?.length === ws.length;
  const k = ws.length > 1 ? clamp(timed ? c.at.filter(([x]) => x < m).length : Math.round(ws.length*m), 1, ws.length - 1) : 0;
  const part = (m, lo, hi) => m ? Object.fromEntries(Object.entries(m).filter(([i]) => +i >= lo && +i < hi).map(([i, v]) => [+i - lo, v])) : undefined;
  const mid = fromOut(t), one = {...c, e: mid, w: k ? ws.slice(0, k).join(" ") : c.w}, two = {...c, s: mid, w: k ? ws.slice(k).join(" ") : c.w};
  if (k) for (const f of ["accent", "accent_you"]) if (c[f]) { one[f] = part(c[f], 0, k); two[f] = part(c[f], k, ws.length); }
  delete one.at; delete two.at;
  if (k && timed) {   // each half keeps its words where he says them
    one.at = c.at.slice(0, k).map(([x, y]) => [+clamp(x/m, 0, 1).toFixed(3), +clamp(y/m, 0, 1).toFixed(3)]);
    two.at = c.at.slice(k).map(([x, y]) => [+clamp((x - m)/(1 - m), 0, 1).toFixed(3), +clamp((y - m)/(1 - m), 0, 1).toFixed(3)]);
  }
  remember(); const next = [...cues]; next.splice(sel.index, 1, one, two);
  E.changes.caption_cues = next; E.captionSel = { kind: "cue", index: sel.index + 1 }; editorRefresh();
}
function playheadRel() { const v = document.getElementById("ev"); return Math.max(0, +outRel(playTime(v)).toFixed(2)); }
function splitAtPlayhead() {
  if (E.sel?.kind === "trackItem") return splitTrackItem();
  if (!E.sel && E.tool === "captions" && E.captionSel) return splitCaptionAtPlayhead();
  if (!E.sel || E.sel.kind === "footage") {
    const time = playTime(), margin = .04;
    if (E.punchline && time >= mainDuration()) return toast("Move the playhead inside a footage piece");
    const t = sourceRound(fromOut(time));
    const i = E.keptPieces.findIndex(([a,b]) => a+margin <= t && t <= b-margin);
    if (i < 0) return toast("Move the playhead inside a footage piece");
    const next = [...E.keptPieces], [a,b] = next[i];
    next.splice(i,1,[a,t],[t,b]); return commitFootage(next,i+1);
  }
  const p = curPlan(); if (!p) return;
  const t = playheadRel(), m = selItem();
  if (m && !["shots", "colors"].includes(E.sel.kind)) {
    const a = m.from ?? m.at, b = m.to ?? (m.at + m.dur);
    if (t > a + 0.15 && t < b - 0.15) return planEdit(q => {
      const list = q[E.sel.kind], o = list[E.sel.i], n = JSON.parse(JSON.stringify(o));
      if ("from" in o) { o.to = t; n.from = t; } else { o.dur = +(t - o.at).toFixed(2); n.at = t; n.dur = +(b - t).toFixed(2); }
      list.splice(E.sel.i + 1, 0, n); E.sel = { kind: E.sel.kind, i: E.sel.i + 1 };
    });
  }
  const i = p.shots.findIndex(s => t > s.from + 0.3 && t < s.to - 0.3);
  if (i < 0) return toast("Move the playhead inside a shot (or a selected block) first");
  planEdit(q => { const s = q.shots[i], n = { ...JSON.parse(JSON.stringify(s)), from: t }; s.to = t; q.shots.splice(i + 1, 0, n); E.sel = { kind: "shots", i: i + 1 }; });
}
function duplicateSel() {
  if (E.sel?.kind === "trackItem") return duplicateTrackItem();
  if (!selItem() || E.sel.kind === "shots") return toast("Select a text or effect block first");
  planEdit(q => {
    const list = q[E.sel.kind], n = JSON.parse(JSON.stringify(list[E.sel.i]));
    if (n.from != null) { const len = n.to - n.from; n.from = n.to; n.to = +(n.from + len).toFixed(2); }
    else n.at = +(n.at + Math.max(0.2, n.dur || 0.2)).toFixed(2);
    list.push(n); E.sel = { kind: E.sel.kind, i: list.length - 1 };
  });
}
function toolDivider() { return h("span", { class: "tool-divider", "aria-hidden": "true" }); }

// Removed intervals and split marks both use timestamps in the original recording.
function footagePieces(sh, cuts) {
  const marks = E.changes.footage_splits ?? sh.footage_splits ?? [];
  const pieces = [];
  let cursor = sh.start;
  function keep(a,b) {
    for (const t of marks) if (t > a && t < b) { pieces.push([a,t]); a = t; }
    if (b > a) pieces.push([a,b]);
  }
  for (const [a,b] of cuts) { keep(cursor, Math.min(sh.end,a)); cursor = Math.max(cursor,b); }
  keep(cursor,sh.end);
  return pieces;
}
function commitFootage(pieces, selected) {
  if (!pieces.length) return toast("Keep at least one piece of footage");
  let cursor = E.sh.start;
  const cuts = [], marks = [];
  pieces.forEach(([a,b], i) => {
    if (a > cursor) cuts.push([cursor,a]);
    else if (i) marks.push(a);
    cursor = b;
  });
  if (cursor < E.sh.end) cuts.push([cursor,E.sh.end]);
  remember();
  E.changes.cuts = cuts; E.changes.footage_splits = marks;
  E.del = new Set(E.words.filter(w => wordInCuts(w,cuts)).map(w => w.i));
  E.pcut = new Set(E.pauses.flatMap((p,i) => pauseInCuts(p,cuts) ? [i] : []));
  E.sel = selected == null ? null : {kind:"footage", i:selected};
  editorRefresh();
}
// Timeline thumbnails the way FilmCraft draws them (crates/ui-egui/src/panels/timeline/clips.rs thumbnail_tiles):
// each tile is as tall as the row and as wide as the picture's own shape, on a grid from the piece's start; a tile
// shows the frame at its left edge and the last one is cut off by the piece's edge. Never stretched: the old strip
// spread FILM_FRAMES frames over the whole width, so zooming in pulled every frame wide.
const FILM_FRAMES = 80;   // frames in one strip picture (server.FILM_FRAMES)
const filmShapes = new Map();   // strip url -> Promise of one frame's width / height
function filmShape(url) {
  if (!filmShapes.has(url)) filmShapes.set(url, new Promise(done => {
    const img = new Image();
    img.onload = () => done(img.naturalWidth && img.naturalHeight ? img.naturalWidth / FILM_FRAMES / img.naturalHeight : 0);
    img.onerror = () => { filmShapes.delete(url); done(0); };
    img.src = url;
  }));
  return filmShapes.get(url);
}
const filmObserver = new ResizeObserver(entries => {
  for (const en of entries) {
    if (!en.target.isConnected) { filmObserver.unobserve(en.target); continue; }   // removed by a refresh
    layoutFilm(en.target);
  }
});
async function layoutFilm(el) {
  const f = el._film, aspect = await filmShape(f.url);
  const w = el.clientWidth, ht = el.clientHeight;
  if (!aspect || !w || !ht || !el.isConnected) return;
  const key = `${w}x${ht}`;
  if (el._laid === key) return;
  el._laid = key;
  const tw = Math.max(6, ht * aspect), tiles = [];
  for (let k = 0, n = Math.min(256, Math.ceil(w / tw)); k < n; k++) {
    const t = f.a + (f.b - f.a) * (k * tw / w);   // the time at the tile's left edge
    const j = clamp(Math.round(t / Math.max(.001, f.span) * FILM_FRAMES), 0, FILM_FRAMES - 1);
    tiles.push(h("span", {class:"film-tile", style:`left:${k*tw}px;width:${tw}px;background-image:url('${f.url}');` +
      `background-size:${FILM_FRAMES*tw}px ${ht}px;background-position:${-j*tw}px 0`}));
  }
  el.replaceChildren(...tiles);
}
function filmSlice(url, a, b, span) {
  const el = h("span", {class:"footage-frames"});
  el._film = {url, a, b, span};
  filmObserver.observe(el);
  return el;
}
function stripSlice(url, a, b, span, wave) {
  if (!wave) return filmSlice(url, a, b, span);
  const length = Math.max(.001, b-a);
  const position = span > length ? 100*a/(span-length) : 0;
  const prop = wave ? "mask" : "background";
  return h("span", {class:wave ? "footage-wave" : "footage-frames",
    style:`${prop}-image:url('${url}');${prop}-size:${100*span/length}% 100%;${prop}-position:${position}% center`});
}
function footageTrack(sh, axis, query, wave = false) {
  const pieces = E.keptPieces, span = sh.end-sh.start;
  const original = E.source?.offset != null;
  const url = "/api/clip/" + (wave ? "waveform" : "filmstrip") + "?" + query + (original ? "&footage=1" : "");
  const lane = h("div", {class:"footage-pieces" + (wave ? " audio-pieces" : "")});
  pieces.forEach(([a,b], i) => {
    const begin = clamp(toOut(a),0,mainDuration());
    const end = i === pieces.length-1 ? mainDuration() : clamp(toOut(b),0,mainDuration());
    if (end <= begin) return;
    const el = h("div", {class:"footage-piece" + (E.sel?.kind === "footage" && E.sel.i === i ? " selected" : ""),
      style:`left:${100*begin/axis}%;width:${100*Math.max(0,end-begin)/axis}%`,
      title:`${sh.title || sh.file} · ${a.toFixed(2)}–${b.toFixed(2)} s in source`},
      h("span", {class:"footage-name"}, wave ? "Clip audio" : sh.title || sh.file, h("time",{}, (b-a).toFixed(2)+" s")),
      stripSlice(url, original ? a-sh.start : savedOut(a), original ? b-sh.start : savedOut(b), original ? span : sh.duration, wave));
    const linked=E.changes.av_linked ?? sh.av_linked ?? true;
    if(wave || linked) {
      const band=h("div",{class:"audio-band",title:"Clip audio",onclick:e=>{e.stopPropagation();E.sel={kind:"footage",i,audio:true};E.captionSel=null;E.tool="audio";editorRefresh();document.querySelector(".ed-body")?.classList.add("panel");}},
        wave ? el.querySelector(".footage-wave") : stripSlice(url.replace("/filmstrip?","/waveform?"),original?a-sh.start:savedOut(a),original?b-sh.start:savedOut(b),original?span:sh.duration,true),volumeLine(i));
      el.append(band);
      if(wave) el.onclick=e=>{e.stopPropagation();band.click();};
      else el.classList.add("combined-piece");
    }
    if (!wave) {
      el.onclick = e => {
        e.stopPropagation();
        const r = lane.getBoundingClientRect();
        seekTime(document.getElementById("ev"),axis*(e.clientX-r.left)/r.width);
        E.sel = {kind:"footage",i}; E.tool="audio"; editorRefresh();
      };
      for (const side of [0,1]) el.append(footageHandle(pieces,i,side,axis));
    }
    if (!wave) el.oncontextmenu=e=>{E.sel={kind:"footage",i,audio:wave}; E.captionSel=null; E.tool="fx"; editorRefresh(); textMenu(e,textTarget(),[["Audio settings",()=>{E.tool="audio";editorRefresh();}],["Unlink audio from video",()=>setChange("av_linked",false),"",!linked]]);};
    lane.append(el);
  });
  return lane;
}
function footageHandle(pieces, i, side, axis) {
  const [a,b] = pieces[i], initial = side ? b : a;
  const minPiece = Math.min(b-a, Math.max(.04,1/(E.sh.fps || 30)));
  const lo = side ? a+minPiece : (pieces[i-1]?.[1] ?? E.sh.start);
  const hi = side ? (pieces[i+1]?.[0] ?? E.sh.end) : b-minPiece;
  const label = (side ? "End" : "Start") + " of footage piece " + (i+1);
  const grip = h("button",{type:"button", class:"footage-grip " + (side ? "right" : "left"), role:"slider",
    "aria-label":label,"aria-valuemin":lo,"aria-valuemax":hi,"aria-valuenow":initial,title:label+" · drag to trim or restore footage"});
  const bound = value => clamp(sourceRound(value),lo,hi);
  function commit(t) {
    if (Math.abs(t-initial) < .0001) return;
    const next = pieces.map(p => [...p]); next[i][side] = t;
    commitFootage(next,i);
  }
  grip.onclick = e => e.stopPropagation();
  grip.onkeydown = e => {
    if (!["ArrowLeft","ArrowRight"].includes(e.key)) return;
    e.preventDefault(); e.stopPropagation();
    commit(bound(initial + (e.key === "ArrowRight" ? 1 : -1)*(e.shiftKey ? 1 : 1/(E.sh.fps || 30))));
    $main.querySelector(`[aria-label="${label}"]`)?.focus({preventScroll:true});
  };
  grip.onpointerdown = e => {
    if (e.button !== 0) return;
    e.stopPropagation(); e.preventDefault();
    const width = grip.closest(".footage-pieces").getBoundingClientRect().width, origin = e.clientX;
    const total = $main.querySelector(".tc-total"), oldTotal = total.textContent;
    const endingBlock = $main.querySelector(".punchline-block"), endingLeft = endingBlock?.style.left;
    const lane = grip.closest(".media-lane");
    const guide = h("span", {class:"footage-trim-guide", "aria-hidden":"true"});
    lane.append(guide);
    const originPercent = 100*(origin-lane.getBoundingClientRect().left)/width;
    guide.style.left = originPercent + "%";
    const nodes = [...$main.querySelectorAll(".footage-pieces")].map(row =>
      [...row.children].map(el => ({el,left:el.style.left,width:el.style.width})));
    let t = initial;
    // the end of a piece snaps by where it lands on the timeline; the pieces after it ride along, so not to them
    const edgeOut = side ? toOut(initial) : null, dur = editDuration();
    const targets = side ? dragTargets(null, dur, b => !!b.closest(".footage-pieces") || !!b.closest(".punchline-block")) : [];
    const thr = SNAP_PX*dur/Math.max(1, width);
    grip.setPointerCapture(e.pointerId);
    grip.onpointermove = ev => {
      t = bound(initial + (ev.clientX-origin)*axis/width);
      if (side && targets.length) {
        const hit = snapNear([edgeOut + (t - initial)], targets.filter(x => x > toOut(a) + .05), thr);
        if (hit) t = bound(t + hit[0]);
      }
      guide.style.left = clamp(originPercent + 100*(t-initial)/axis, 0, 100) + "%";
      const seconds = side ? t-initial : initial-t, delta = 100*seconds/axis;
      for (const row of nodes) row.forEach(({el,left,width}, n) => {
        if (n === i) el.style.width = Math.max(0,parseFloat(width)+delta) + "%";
        if (n > i) el.style.left = (parseFloat(left)+delta) + "%";
      });
      if (endingBlock) endingBlock.style.left = (parseFloat(endingLeft)+delta) + "%";
      total.textContent = " / " + (editDuration()+seconds).toFixed(1) + " s";
      grip.setAttribute("aria-valuenow",t);
    };
    grip.onpointerup = () => commit(t);
    grip.onlostpointercapture = () => {
      grip.onpointermove = grip.onpointerup = null;
      guide.remove();
      if (grip.isConnected) {
        if (endingBlock) endingBlock.style.left = endingLeft;
        total.textContent = oldTotal; grip.setAttribute("aria-valuenow",initial);
        for (const row of nodes) for (const it of row) { it.el.style.left=it.left; it.el.style.width=it.width; }
      }
    };
  };
  return grip;
}
function mediaTracks(sh, duration) {
  const linked = E.changes.av_linked ?? sh.av_linked ?? true;
  const offset = Number(E.changes.audio_offset ?? sh.audio_offset ?? 0);
  const query = new URLSearchParams({run:sh.run,name:sh.name});
  const picture = footageTrack(sh, duration, query);
  const offsetLabel = h("span", {class:"audio-position mono", hidden:!offset});
  const wave = h("div", {class:"media-clip audio-clip", title:linked ? "Audio mix" : "Drag to shift audio",
    tabindex:linked ? null : 0, "aria-label":"Audio mix"},
    footageTrack(sh, duration, query, true));
  const state = timelineButton("link", "Link video and audio", () => setChange("av_linked", !linked),
    {class:"timeline-icon link-tracks", "aria-pressed":String(linked), title:linked ? "Unlink video and audio" : "Relink video and audio"});
  const reset = !linked && offset ? timelineButton("undo", "Sync audio to video", () => setChange("audio_offset", 0)) : null;
  const mute = timelineButton(E.audioMuted ? "muted" : "speaker", "Mute audio preview", () => {
    E.audioMuted = !E.audioMuted;
    E.player.syncAudio(); E.endingPreview.syncMusic();
    mute.setAttribute("aria-pressed", String(E.audioMuted));
    mute.replaceChildren(icon(E.audioMuted ? "muted" : "speaker"));
    lane.classList.toggle("muted-track", !!E.audioMuted);
  }, {"aria-pressed":String(!!E.audioMuted)});
  const lane = h("div", {class:"media-lane audio-strip" + (E.audioMuted ? " muted-track" : "")}, wave, offsetLabel);
  lane.oncontextmenu = e => {
    e.preventDefault();
    e.stopPropagation();
    const actions = [
      [linked ? "Unlink audio from video" : "Link audio to video", () => state.click()],
      [E.audioMuted ? "Unmute audio preview" : "Mute audio preview", () => mute.click()]
    ];
    if (reset) actions.push(["Sync audio to video", () => reset.click()]);
    const piece = e.target.closest(".footage-piece");
    if (!piece) return menu(e.clientX,e.clientY,actions);
    E.sel = {kind:"footage", i:Array.from(piece.parentElement.children).indexOf(piece), audio:true};
    E.captionSel = null;
    E.tool = "fx";
    textMenu(e,textTarget(),actions);
  };
  function showOffset(value) {
    wave.style.left = 100 * value / duration + "%";
    offsetLabel.hidden = !value;
    offsetLabel.textContent = (value > 0 ? "+" : "") + value.toFixed(2) + " s";
  }
  function boundedOffset(value) {
    const limit = Math.max(0, Math.floor((editDuration() - .05) * 100) / 100);
    return Math.max(-limit, Math.min(limit, Math.round(value * 100) / 100));
  }
  showOffset(offset);
  wave.classList.toggle("movable", !linked);
  wave.onkeydown = e => {
    if (linked || !["ArrowLeft", "ArrowRight"].includes(e.key)) return;
    e.preventDefault();
    e.stopPropagation();
    const next = boundedOffset(offset + (e.key === "ArrowRight" ? 1 : -1) * (e.shiftKey ? .1 : .01));
    if (next !== offset) {
      setChange("audio_offset", next);
      $main.querySelector(".audio-clip")?.focus({preventScroll:true});
    }
  };
  wave.onpointerdown = e => {
    if (linked || e.button !== 0) return;
    e.stopPropagation();
    const origin = e.clientX, width = lane.offsetWidth;
    let next = offset;
    wave.setPointerCapture(e.pointerId);
    wave.onpointermove = ev => {
      const distance = ev.clientX - origin;
      if (Math.abs(distance) < 3 && next === offset) return;
      next = boundedOffset(offset + distance * duration / width);
      showOffset(next);
    };
    wave.onpointerup = () => { if (next !== offset) setChange("audio_offset", next); };
    wave.onlostpointercapture = () => {
      wave.onpointermove = wave.onpointerup = null;
      if (wave.isConnected) showOffset(offset);
    };
  };
  wave.onclick = e => { if (!linked) e.stopPropagation(); };
  return [
    timelineRow("Video", h("div", {class:"media-lane"}, picture), "video-track", linked ? [state,mute] : state),
    linked ? null : timelineRow("Audio", lane, "audio-track", [mute, reset])
  ];
}

function editorView(keepStage = null) {
  const sh = E.sh, look = L();
  const video = keepStage?.querySelector("#ev") || h("video", {id:"ev", src:media(sh, E.source?.transport), playsInline:true, preload:"auto",
    poster:!E.source?.transport && sh.cover ? media(sh, sh.cover) : null, onclick:() => E.endingPreview.toggle()});
  if (!keepStage) {
    E.player?.close();
    E.rawPlayback = false;
    video.addEventListener("error", () => {
      if (E.rawPlayback && video.isConnected) { E.rawFailed = true; editorRefresh(); }
    });
    const textures = draftTextures(video,E.source);
    const ending = E.endingPreview = punchlinePreview(video,textures);
    E.player = liveCaptionLayer(video,textures);
    const overlaysLive = trackOverlays(video);
    ending.base.append(video,E.player.composition,...textures.layers,overlaysLive.box);
    E.player.syncOverlays = overlaysLive.sync;
    const textsLive = presetTexts(video);   // over the captions, like motion.overlays in the render
    ending.picture.append(E.player.layer,textsLive.box,ending.layer);
    E.player.syncTexts = textsLive.sync;
    const audio = audioPreview(video,sh), closeCaptions = E.player.close;
    E.player.syncAudio = audio.sync; E.player.audioClock = audio.clock;
    E.player.close = () => { ending.close(); audio.close(); closeCaptions(); textures.close(); overlaysLive.close(); textsLive.close(); };
  }
  const draftCuts = buildCuts();
  E.keptPieces = footagePieces(sh, draftCuts);
  updateCutClock(video, draftCuts);
  E.player.update(); E.player.syncAudio(); E.endingPreview.syncMusic(); E.player.syncOverlays?.(); E.player.syncTexts?.(); syncLinePaint();
  if (!E.media) loadMedia().then(() => { if (tracksNow().some(t => t.kind === "audio")) editorRefresh(); });
  // preview toolbar
  const tools = h("div", { class: "tools" },
    layoutPicker(sh, look));
  const stage = keepStage || h("div", {class:"stage"}, h("div", {class:"vbox", style:"aspect-ratio:" + sh.canvas.join("/")}, E.endingPreview.picture));
  stage.querySelector(".ghost")?.remove();
  const handle = posHandle();
  if (handle) stage.querySelector(".vbox").append(handle);
  // the selected picture's move / resize box (redrawn once its size is known)
  E.player.syncHandle = () => {
    const vb = stage.querySelector(".vbox"); if (!vb) return;
    vb.querySelectorAll(".trk-handle, .trk-guide").forEach(x => x.remove());
    vb.append(...(trackItemHandle() || []));
  };
  E.player.syncHandle();
  // drop files from File Explorer onto the video: they go in at the playhead
  if (!keepStage) fileDropZone(stage, () => ({at:playTime()}));
  const prev = h("div", {class:"ed-prev"}, tools, keepStage ? null : stage, keepStage ? null : E.player.note);
  // right panel (opened from the timeline's Captions / AI edit buttons and by clicking blocks)
  if (!["fx", "captions", "audio", "music", "track"].includes(E.tool)) E.tool = "captions";
  const panel = h("div", { class: "ed-panel" },
    h("button", { class: "iconbtn panel-close", "aria-label": "Close panel", title: "Close", onclick: () => document.querySelector(".ed-body")?.classList.remove("panel") }, "×"),
    E.tool === "fx" ? fxPanel() : panelFor(E.tool, look));
  // top bar
  const top = h("div", { class: "ed-top" },
    h("a", { class: "iconbtn", href: "#p/" + E.run, "aria-label": "Back to project" }, icon("back")),
    h("span", { class: "t" }, sh.title || sh.hook),
    E.family.length > 1 ? h("select", { "aria-label": "Version", style: "width:auto;min-height:28px;padding:2px 26px 2px 8px", onchange: e => { location.hash = `#edit/${encodeURIComponent(E.run)}/${encodeURIComponent(e.target.value)}`; } },
      E.family.map(v => h("option", { value: v.name, selected: v.name === sh.name }, v.version > 1 ? `Version ${v.version}` : "Original"))) : null,
    h("span", { class: "score" + scoreCls(sh.score), style: "font-size:18px;margin:0 0 0 6px" }, sh.score ?? ""),
    h("div", { class: "grow" }),
    h("button", { class: "iconbtn", "aria-label": "Undo", title: "Undo (⌘Z)", disabled: !E.hist.length, onclick: undo }, icon("undo")),
    h("button", { class: "iconbtn", "aria-label": "Redo", title: "Redo (⇧⌘Z)", disabled: !E.fut.length, onclick: redo }, icon("redo")),
    dirty() || unsaved() ? h("span", {class:"hint", role:"status"},
      unsaved() ? (E.storageError ? "Unsaved (in memory only)" : "Unsaved changes") : "Saved", h("span", {id:"pre-status"}, dirty() ? preText() : "")) : null,
    h("button", {class:"btn" + (unsaved() ? " primary" : ""), disabled:!unsaved() || !!E.waitJob || E.sending || E.drafting, onclick:() => saveDraft()}, E.drafting ? "Saving…" : unsaved() ? "Save" : "Saved"),
    h("button",{class:"btn white",disabled:!!E.waitJob || E.sending,onclick:exportWindow}, E.waitJob || E.sending ? "Exporting…" : "Export"));
  // timeline
  const dur = Math.max(.1, sh.end - sh.start + (E.punchline?.duration || 0),editDuration());
  const ruler = h("div", {class:"ruler"});
  const hookMode = E.changes.hook_mode ?? sh.hook_mode ?? look.hook_mode;
  const hookEnd = hookMode === "intro" ? Math.min(4, editDuration()) : editDuration();
  const hook = sh.hook && hookMode !== "none" ? timelineRow("Hook", h("div", {class:"lane"},
    h("div", {class:"blk hookblk", style:`left:0;width:${hookEnd / dur * 100}%`}, sh.hook))) : null;
  const items = curPlan() ? planItems(curPlan()) : [];
  const planTrack = (kind, label) => {
    const clips = items.filter(item => item.lane === kind);
    if (kind === "sound") return soundTrack(dur, clips.map(item => planBlock(item, dur)));
    if (clips.length) return timelineRow(label, h("div", {class:"lane plane"}, clips.map(item => planBlock(item, dur))), "");
  };
  const savedShots = sh.segments?.length ? sh.segments : [{start:0,end:sh.duration,layout:sh.layout}];
  const shots = curPlan() ? planTrack("shots","Shots") : timelineRow("Shots",h("div",{class:"lane"},savedShots.map(sg => {
    const a = E.draftClock ? toOut(savedSource(sg.start)) : sg.start;
    const b = E.draftClock ? toOut(savedSource(sg.end)) : sg.end;
    return b > a ? h("div",{class:"blk seg-" + sg.layout,style:`left:${100*a/dur}%;width:${100*(b-a)/dur}%`,
      title:sg.layout}, {gameplay:"Split",stack:"Split",fill:"Fill",track:"Track",cam:"Cam",game:"Game"}[sg.layout] || sg.layout) : null;
  })));
  const punchAt = mainDuration();
  const punch = E.punchline && timelineRow("Punchline", h("div",{class:"lane"},
    h("button",{type:"button",class:"blk punchline-block" + (E.sel?.kind === "punchline" ? " sel" : ""),
      style:`left:${100*punchAt/dur}%;width:${100*(editDuration()-punchAt)/dur}%`,
      title:`Ending · ${E.punchline.duration.toFixed(2)} s · click to change the title`,
      onclick:e => {e.stopPropagation(); E.sel = {kind:"punchline"}; E.tool = "fx"; seekTime(video,punchAt+1); editorRefresh();
        document.querySelector(".ed-body")?.classList.add("panel"); document.querySelector(".insp")?.scrollIntoView({block:"nearest"});}},
      endingTitle()?.text || "Ending")));
  function blockMenu(e,selection) {
    E.sel=selection; E.captionSel=null; E.tool="fx"; editorRefresh(); textMenu(e,textTarget());
  }
  if(hook) hook.querySelector(".blk").oncontextmenu=e=>blockMenu(e,{kind:"hook"});
  if(punch) punch.querySelector(".blk").oncontextmenu=e=>blockMenu(e,{kind:"punchline"});
  if(!curPlan()) shots?.querySelectorAll(".blk").forEach(el=>{el.oncontextmenu=e=>blockMenu(e,{kind:"savedShot",item:{layout:el.title}});});
  const head = h("div", {class:"playhead", style:"left:0"});
  const track = h("div", {class:"track", onclick:e => {
    if (e.target.closest(".track-header")) return;
    const box = ruler.getBoundingClientRect();
    seekTime(video, dur * clamp((e.clientX - box.left) / box.width, 0, 1));
  }},
    timelineRow("Time", ruler, "timeline-ruler"),
    hook, timelineRow("Captions", captionLane(dur)),
    planTrack("text", "Text"), planTrack("fx", "Effects"),   // no Shots row; the layout still renders
    ...tracksNow().filter(t => t.kind === "video").reverse().map(t => trackRow(t, dur)),   // V3 over V2 over the footage
    mediaTracks(sh, dur), punch, E.punchline ? musicTrack(dur, punchAt) : null, planTrack("sound", "Sound effects"),
    ...tracksNow().filter(t => t.kind === "audio").map(t => trackRow(t, dur)),
    h("div", {class:"time-playhead", "aria-hidden":"true"}, head));
  const playBtn = h("button", { class: "iconbtn", "aria-label": "Play", onclick: () => E.endingPreview.toggle() }, icon("play"));
  const curEl = h("span", { class: "tc-now" }, "00:00.0");
  const timeEl = h("span", { class: "mono timecode" }, curEl, h("span", { class: "tc-total" }, " / " + editDuration().toFixed(1) + " s"));
  const viewport = h("div", {class:"time-viewport", tabindex:0, "aria-label":"Timeline tracks"}, track);
  const controls = timelineNavigation(viewport, track, ruler, video, dur);
  const canEditSel = !!selItem() || E.sel?.kind === "trackItem", footageSelected = E.sel?.kind === "footage";
  const tool = (sym, label, action, disabled = false) => timelineButton(sym, label, action, {class:"timeline-icon tool", disabled});
  const tl = h("div", { class: "ed-tl" },
    h("div", { class: "ctl" },
      h("div", { class: "left" },
        tool("cursor", "Select", () => { if (E.sel) { E.sel = null; editorRefresh(); } }),
        toolDivider(),
        tool("undo", "Undo (Ctrl+Z)", undo, !E.hist.length), tool("redo", "Redo (Ctrl+Shift+Z)", redo, !E.fut.length),
        toolDivider(),
        tool("split", "Split at playhead (Ctrl+B)", splitAtPlayhead),
        tool("trash", "Delete selected (Delete)", deleteSel, !(canEditSel || footageSelected && E.keptPieces.length > 1)),
        tool("copy", "Duplicate selected", duplicateSel, !canEditSel || E.sel?.kind === "shots"),
        timelineButton(SNAP.on ? "magnet" : "magnetOff", SNAP.on ? "Snapping on - click to move blocks freely (S)" : "Snapping off - click to snap blocks again (S)",
          toggleSnap, {class:"timeline-icon tool snap-toggle", "aria-pressed":String(SNAP.on)}),
        toolDivider(),
        tool("cc", "Edit captions", () => { E.tool = "captions"; editorRefresh(); document.querySelector(".ed-body").classList.add("panel"); }),
        tool("spark", "AI edit", () => { E.tool = "fx"; editorRefresh(); document.querySelector(".ed-body").classList.add("panel"); }),
        toolDivider(),
        tool("plus", "Add a track, an overlay, sound or your own file", addMenu)),
      h("div", { class: "transport" },
        h("button", { class: "iconbtn", "aria-label": "Back 5 seconds", onclick: () => { const v = document.getElementById("ev"); seekTime(v, playTime(v) - 5); } }, icon("prev")), playBtn,
        h("button", { class: "iconbtn", "aria-label": "Forward 5 seconds", onclick: () => { const v = document.getElementById("ev"); seekTime(v, playTime(v) + 5); } }, icon("next")), timeEl),
      h("div", { class: "right" }, h("span", { class: "tag" }, "9:16"),
        qc(sh) ? h("span", { class: "tag " + qc(sh), title: (sh.qc?.notes || []).join(" · ") }, qc(sh)) : null, controls)),
    viewport);
  // files dragged in from File Explorer land where you drop them: at that time, on that row when it fits
  fileDropZone(viewport, e => {
    const box = ruler.getBoundingClientRect();
    return {at:clamp(dur*(e.clientX - box.left)/Math.max(1, box.width), 0, editDuration()), track:e.target.closest?.(".trk-row")?.dataset.track || null};
  });
  video.ontimeupdate = () => {
    const t = playTime(video); head.style.left = (t / dur * 100) + "%"; curEl.textContent = fmtT(Math.floor(t)) + "." + Math.floor(t * 10) % 10;
    playBtn.replaceChildren(icon(video.paused && !E.endingPreview.playing() ? "play" : "pause"));
    const hd = document.querySelector(".trk-handle"), f = hd && findItem(tracksNow());
    if (f) { const [a, b] = itemSpan(f.it); hd.classList.toggle("away", !(t >= a && t < b)); }
  };
  video.onplay = () => playBtn.replaceChildren(icon("pause"));
  video.onpause = () => playBtn.replaceChildren(icon("play"));
  const body = h("div", {class:"ed-body"}, prev, paneDivider("inspector"), panel);
  const workspace = h("div", {class:"editor"}, top, body, paneDivider("timeline"), tl);
  for (const [pane, size] of Object.entries(paneSizes)) workspace.style.setProperty("--" + pane, size + "%");
  return workspace;
}
// the draft as Save sends it (the background export renders exactly this, so Save can reuse it)
function draftChanges() {
  const changes = { ...E.changes };
  // only send cuts when you changed which words/pauses are cut (otherwise the AI's exact cuts stay as they are)
  const touched = JSON.stringify([[...E.del].sort((a, b) => a - b), [...E.pcut].sort((a, b) => a - b)]) !== E.baseCuts;
  const cuts = buildCuts(); if (changes.cuts || (touched && JSON.stringify(cuts) !== JSON.stringify(E.savedCuts))) changes.cuts = cuts;
  if (changes.words_fix) changes.words_fix = Object.values(changes.words_fix);
  if (changes.start != null || changes.end != null) {   // a new range: keep only cuts that still fall inside it
    const st = changes.start ?? E.sh.start, en = changes.end ?? E.sh.end;
    changes.cuts = (changes.cuts || cuts).filter(([a, b]) => b > st && a < en);
  }
  return changes;
}
// CapCut's silent export: ~2 s after you stop editing, the draft renders in the background (low priority), so Save /
// Export only waits for what is left. Editing again cancels it and starts over with the new draft.
function scheduleExport() {
  const editor = E;
  clearTimeout(editor.preTimer);
  if (!editor.key || editor.waitJob || editor.sending) return;
  if (!dirty()) {
    if (editor.pre) { editor.pre = null; api("/api/clip/prerender", {run:editor.run, name:editor.name, cancel:true}).catch(() => {}); preStatus(); }
    return;
  }
  editor.preTimer = setTimeout(async () => {
    if (E !== editor || editor.waitJob || editor.sending || !dirty() || editor.changes.plan_redo) return;
    const changes = draftChanges(), sent = JSON.stringify(changes);
    if (editor.pre?.sent === sent) return;
    try {
      const r = await api("/api/clip/prerender", {run:editor.run, name:editor.name, changes});
      if (!r.key) return;
      editor.pre = {key:r.key, sent, status:r.status, progress:r.progress || 0};
      preStatus(); pollExport(editor);
    } catch { editor.pre = null; preStatus(); }
  }, 2000);
}
async function pollExport(editor) {
  clearTimeout(editor.prePoll);
  const pre = editor.pre;
  if (!pre || E !== editor || route().join("/") !== "edit/" + editor.key) return;
  try {
    const r = await api("/api/clip/prerender?" + new URLSearchParams({key:pre.key}));
    if (editor.pre !== pre) return;
    Object.assign(pre, {status:r.status, progress:r.progress || 0});
    preStatus();
    if (r.status === "running") editor.prePoll = setTimeout(() => pollExport(editor), 1500);
  } catch {}
}
function preText() {
  const pre = E.pre;
  return !pre ? "" : pre.status === "done" ? " · Export ready" : pre.status === "running" ? ` · Preparing export ${Math.round(100*pre.progress)}%` : pre.status === "skipped" ? " · the AI edit runs when you export" : "";
}
function preStatus() {
  const el = document.getElementById("pre-status");
  if (el) el.textContent = preText();
}
// Save = keep the edit, instantly (FilmCraft's Save Project: only the project file is written). The background export
// is lifted to full speed so Export is ready soon after; Export is what renders the new version.
async function saveDraft() {
  if (E.wordClick) { clearTimeout(E.wordTimer); E.wordClick(); }
  if (!unsaved() || E.waitJob || E.sending || E.drafting) return;
  const editor = E, state = snap(), clear = state === editor.base;
  editor.drafting = true;
  editorRefresh();
  try {
    const changes = clear ? {} : draftChanges();
    const r = await api("/api/clip/draft", {run:editor.run, name:editor.name, state, changes, clear});
    editor.saved = state;
    if (r.key) {
      clearTimeout(editor.preTimer);
      editor.pre = {key:r.key, sent:JSON.stringify(changes), status:r.status, progress:r.progress || 0};
      pollExport(editor);
    } else if (clear) editor.pre = null;
    toast(r.skipped ? "Saved · the AI re-edit runs when you export" : "Saved");
  } catch (e) { toast(e.message); }
  finally {
    editor.drafting = false;
    if (E === editor) editorRefresh();
  }
}
async function saveEdits(download = false) {
  if (E.wordClick) { clearTimeout(E.wordTimer); E.wordClick(); }
  if (!(dirty() || E.legacyPunchline || songStale()) || E.waitJob || E.sending) return;
  const editor = E, state = snap();
  clearTimeout(editor.preTimer); clearTimeout(editor.prePoll);
  const changes = draftChanges();
  const ready = editor.pre?.status === "done" && editor.pre.sent === JSON.stringify(changes);
  editor.pre = null;
  editor.sending = true;
  editorRefresh();
  try {
    const r = await api("/api/clip/save", {run:editor.run, name:editor.name, changes});
    editor.waitJob = r.job;
    editor.pending = {id:r.job, state, download};
    try { sessionStorage.setItem(draftKey(editor) + "/render", JSON.stringify(editor.pending)); } catch {}
    if (E === editor) pollJobs();
    toast(download ? (ready ? "Exporting" : "Finishing the export") : "Rendering a new version");
  } catch (e) { toast(e.message); }
  finally {
    editor.sending = false;
    if (E === editor) editorRefresh();
  }
}

// ======================================================= AI EDIT TIMELINE (what the clip-editor skill wrote)
// Every block Claude placed - shots, tints, zooms, blur, action captions, animated words/emoji, flashes, shakes,
// whips, push-ins, grades - can be moved, stretched, changed or deleted here. Export renders a new version with
// exactly this timeline (checked by the same rules as Claude's). Times in the plan = seconds from the clip start.
function planRaw(p, start, style) {
  if (!p) return null;
  const r = JSON.parse(JSON.stringify(p)); const rel = x => +(x - start).toFixed(2);
  ["shots", "tints", "punches", "blur", "beats", "colors", "cuts", "motion"].forEach(k => { r[k] = r[k] || []; });
  // Claude's own texts: keep exactly the ones the render draws (styles.allowed_plan) so they are timeline blocks you
  // can edit - Deagzzz's text presets were drawn on the video but had no block
  const u = (S.styles || []).find(st => st.id === (style === "auto" ? p.style : style))?.uses;
  const drawn = m => (m.look && PACK_TEXT.some(([x]) => x === m.look) && (u?.claude || ["pack_text"]).includes("pack_text"))
    || !!u?.claude.includes("text");
  if (!p.edited) r.motion = r.motion.filter(m => m.type !== "text" || drawn(m));
  r.beats.forEach(b => { b.at = rel(b.at); }); r.colors.forEach(c => { c.at = rel(c.at); });
  r.cuts = r.cuts.map(([a, b]) => [rel(a), rel(b)]);
  r.game_voice = (r.game_voice || []).map(([a, b]) => [rel(a), rel(b)]);
  r.motion.forEach(m => { if (m.at != null) m.at = rel(m.at); if (m.from != null) { m.from = rel(m.from); m.to = rel(m.to); } });
  delete r.range;
  return r;
}
function curPlan() { return E.changes.plan || E.planBase; }
function planEdit(fn) { remember(); const p = JSON.parse(JSON.stringify(curPlan())); fn(p); E.changes.plan = p; editorRefresh(); }
const relOut = r => toOut(E.sh.start + r);
const outRel = t => fromOut(t) - E.sh.start;
const MLABEL = { flash: "Flash", shake: "Shake", whip: "Whip", zoom: "Zoom", sound: "Library sound", grade: "Grade", payoff: "Payoff card" };
// the poori am pack in the engine (sclip/pack.py): its text presets, colour looks and payoff cards - only where the style lists them
const PACK_TEXT = [["orange_glow", "Orange glow"], ["pink_wave", "Pink wave"], ["gold_shine", "Gold shine"], ["lilac_type", "Lilac type"],
  ["pink_glow", "Pink glow"], ["red_burn", "Red burn"], ["blue_glow", "Blue glow"], ["red_neon", "Red neon"]];
function planItems(p) {
  const out = [];
  p.shots.forEach((s, i) => out.push({ lane: "shots", kind: "shots", i, t0: s.from, t1: s.to, label: { split: "Split", cam: "Cam big", game: "Game big" }[s.layout] || s.layout, cls: "seg-" + (s.layout === "split" ? "gameplay" : s.layout) }));
  p.tints.forEach((x, i) => out.push({ lane: "fx", kind: "tints", i, t0: x.at, t1: x.at + x.dur, label: "Tint", color: x.color }));
  p.punches.forEach((x, i) => out.push({ lane: "fx", kind: "punches", i, t0: x.at, t1: x.at + x.dur, label: "Zoom " + x.target }));
  p.blur.forEach((x, i) => out.push({ lane: "fx", kind: "blur", i, t0: x.from, t1: x.to, label: "Blur" }));
  // word accents (p.colors) are not timeline blocks: they show as coloured words in the Captions panel's Text box
  p.beats.forEach((x, i) => out.push({ lane: "text", kind: "beats", i, t0: x.at, t1: x.at + x.dur, label: x.text }));
  p.motion.forEach((m, i) => {
    const hit = E.punchline && p.music?.at;
    if (typeof hit === "number" && (m.at ?? m.from) >= hit-.8 &&
        (["whip","grade","fade","particles","glitch","shake"].includes(m.type) ||
         (["text","emoji"].includes(m.type) && (!m.out || m.out === "none")))) return;
    const [a, b] = m.from != null ? [m.from, m.to] : [m.at, m.at + m.dur];
    const txt = m.type === "text" || m.type === "emoji";
    out.push({ lane: txt ? "text" : m.type === "sound" ? "sound" : "fx", kind: "motion", i, t0: a, t1: b, label: m.type === "text" ? m.text : m.type === "emoji" ? m.emoji : ((m.type === "zoom" ? (m.direction === "pulse" ? "Reaction zoom" : m.direction === "out" ? "Pull-back" : "Push-in") : MLABEL[m.type] || m.type) + (m.text && m.type !== "flash" ? " " + m.text : "")), color: m.type === "flash" ? m.color : m.type === "text" ? m.color : null });
  });
  return out;
}
function setRange(p, it, t0, t1) {
  const o = p[it.kind][it.i]; t0 = Math.max(0, +t0.toFixed(2)); t1 = Math.max(t0 + 0.2, +t1.toFixed(2));
  if ("from" in o) { o.from = t0; o.to = t1; } else { o.at = t0; o.dur = +(t1 - t0).toFixed(2); }
}
function planBlock(it, dur) {
  const o0 = Math.max(0, relOut(it.t0)), o1 = Math.min(dur, Math.max(o0 + 0.15, relOut(it.t1)));
  const sel = E.sel && E.sel.kind === it.kind && E.sel.i === it.i;
  const el = h("div", { class: "blk pblk on-" + it.lane + " " + (it.cls || "k-" + it.kind) + (sel ? " sel" : ""), style: `left:${o0 / dur * 100}%;width:${Math.max(0.8, (o1 - o0) / dur * 100)}%` + (it.color ? `;box-shadow:inset 3px 0 0 #${it.color}` : ""), title: it.label + " - drag to move, drag the edges to change length" },
    it.kind === "colors" ? null : h("span", { class: "grip l" }), h("span", { class: "lb" }, it.label), ["shots", "colors"].includes(it.kind) ? null : h("span", { class: "grip r" }));
  el.addEventListener("pointerdown", e => blockDrag(e, el, it, dur));
  el.addEventListener("click", e => e.stopPropagation());
    el.addEventListener("contextmenu", e => { E.sel = { kind: it.kind, i: it.i }; E.captionSel = null; E.tool = "fx"; editorRefresh();
      document.querySelector(".ed-body")?.classList.add("panel"); textMenu(e, textTarget()); });
  return el;
}
function blockDrag(e, el, it, dur) {
  if (e.button !== 0) return;
  e.stopPropagation(); e.preventDefault();
  const tr = el.parentElement.getBoundingClientRect(); const perPx = dur / Math.max(1, tr.width);
  const g = e.target.closest(".grip");
  const mode = g ? (g.classList.contains("l") ? "start" : "end") : (it.kind === "shots" ? "select" : "move");
  const x0 = e.clientX, o0 = Math.max(0, relOut(it.t0)), o1 = relOut(it.t1); let moved = false, n0 = o0, n1 = o1;
  const laneEl = el.parentElement, targets = mode === "select" ? [] : dragTargets(el, dur), thr = SNAP_PX * perPx, room = laneRoom(el, dur, o0, o1);
  el.setPointerCapture(e.pointerId);
  const mv = ev => { if (Math.abs(ev.clientX - x0) > 3) moved = true; if (!moved || mode === "select") return; const d = (ev.clientX - x0) * perPx;
    if (mode === "move") { n0 = Math.max(0, Math.min(dur - (o1 - o0), o0 + d)); n1 = n0 + (o1 - o0); }
    else if (mode === "start") { n0 = Math.max(0, Math.min(o1 - 0.2, o0 + d)); n1 = o1; }
    else { n1 = Math.max(o0 + 0.2, Math.min(dur, o1 + d)); n0 = o0; }
    const m = mode === "move" ? "move" : mode === "start" ? "a" : "b";
    let at; [n0, n1, at] = snapSpan(m, n0, n1, targets, thr, 0, dur);
    const kept = keepRoom(m, n0, n1, room, .2);
    if (kept) [n0, n1] = kept; else [n0, n1] = [o0, o1];
    showSnap(laneEl, at != null && (Math.abs(n0 - at) < 1e-3 || Math.abs(n1 - at) < 1e-3) ? at : null, dur);
    el.style.left = (n0 / dur * 100) + "%"; el.style.width = ((n1 - n0) / dur * 100) + "%"; };
  const up = () => { el.removeEventListener("pointermove", mv); el.removeEventListener("pointerup", up); showSnap(laneEl, null);
    E.sel = { kind: it.kind, i: it.i }; E.tool = "fx";
    if (!moved || mode === "select") { const v = document.getElementById("ev"); if (v) seekTime(v, o0 + .03); editorRefresh(); document.querySelector(".ed-body").classList.add("panel"); return; }
    planEdit(p => { if (it.kind === "shots") { const s = p.shots[it.i]; s.from = +Math.max(0, outRel(n0)).toFixed(2); if (it.i > 0) p.shots[it.i - 1].to = s.from; } else setRange(p, it, outRel(n0), outRel(n1)); }); };
  el.addEventListener("pointermove", mv); el.addEventListener("pointerup", up);
}
function selItem() { const p = curPlan(); return p && E.sel && p[E.sel.kind] ? p[E.sel.kind][E.sel.i] : null; }
// the dot on the video for moving a word / emoji (and a ghost of it, so you see where it lands before Save)
function posHandle() {
  let m = selItem();
  if (m && E.sel.kind === "beats")   // action caption: a size preview on the caption line (render draws it there)
    return h("div", { class: "ghost", style: `left:50%;top:64%;width:95%;white-space:normal;text-align:center;transform:translate(-50%,-50%);cursor:default;color:#FFE14D;font-family:"SC Bebas";font-size:${7.5 * (+m.size || 1)}cqw`, title: "Size preview - Export renders it" }, m.text);
  const preset = m && E.sel.kind === "motion" && m.type === "text" && m.look ? presetSpans().find(s => s.i === E.sel.i) : null;
  if (preset) m = {...m, pos: preset.pos};   // where the render put it (presetTexts draws the preset itself under this box)
  if (!m || E.sel.kind !== "motion" || !m.pos) return null;
  const ghost = preset
    ? h("div", { class: "ghost preset-ghost", style: `left:${m.pos[0] * 100}%;top:${m.pos[1] * 100}%;width:60%;height:8%;transform:translate(-50%,-50%)`, title: "Drag to move" })
    : h("div", { class: "ghost", style: `left:${m.pos[0] * 100}%;top:${m.pos[1] * 100}%;transform:translate(-50%,-50%) rotate(${m.rot || 0}deg);` + (m.type === "text" ? `color:#${m.color};font-family:${{ anton: "SC Anton", bebas: "SC Bebas", montserrat: "SC Montserrat", impact: "Impact" }[m.font] || "SC Anton"};font-size:${m.size * 100 * 0.9}cqw` : `font-size:${m.size * 100 * 0.85}cqw`), title: "Drag to move" }, m.type === "text" ? m.text : m.emoji);
  const known = preset && PRESET_SHEETS.get(presetSheetKey(m, preset.dur, true, m.pos))?.ready;
  if (known?.n) Object.assign(ghost.style, {width: 100 * known.w + "%", height: 100 * known.h + "%"});
  ghost.addEventListener("pointerdown", e => { e.preventDefault(); const box = ghost.parentElement.getBoundingClientRect(); ghost.setPointerCapture(e.pointerId); let x = m.pos[0], y = m.pos[1];
    const mv = ev => { x = Math.max(0, Math.min(1, (ev.clientX - box.left) / box.width)); y = Math.max(0, Math.min(1, (ev.clientY - box.top) / box.height)); ghost.style.left = x * 100 + "%"; ghost.style.top = y * 100 + "%"; };
    const up = () => { ghost.removeEventListener("pointermove", mv); ghost.removeEventListener("pointerup", up); planEdit(p => { p.motion[E.sel.i].pos = [+x.toFixed(3), +y.toFixed(3)]; }); };
    ghost.addEventListener("pointermove", mv); ghost.addEventListener("pointerup", up); });
  return ghost;
}
const MCOLS = ["FFFFFF", "FFE14D", "FF3B3B", "7EFD03", "3FE0FF", "FF9A1F", "FF5FD2", "B04BFF", "3A7BFF", "111111"];
const TCOLS = ["E8383D", "3BE861", "3A7BFF", "FFFFFF", "B04BFF", "FFE14D"];
const EMOJIS = ["💀", "😭", "🤣", "🔥", "😱", "😳", "🗿", "❗", "😤", "🤯", "💯", "🫡"];
function fxPanel() {
  // nothing selected on the timeline: the panel stays empty (user asked)
  if (!(selItem() || (E.sel?.kind === "punchline" && E.punchline))) return h("div", {});
  const ph = (t, extra) => h("div", { class: "ph" }, h("h2", {}, t), extra || null);
  const p = curPlan();
  if (!p) return h("div", {}, ph("AI edit"), h("div", { class: "pb" },
    h("p", { class: "hint" }, "This clip was made before the AI editor. Claude can watch it and edit it like your references."),
    h("button", { class: "btn primary", disabled: !aiOn(), onclick: () => setChange("plan_redo", true) }, icon("spark"), "Edit with AI"),
    E.changes.plan_redo ? h("p", { class: "hint" }, "Press Export to run it.") : null,
    E.sel?.kind === "punchline" && E.punchline ? endingInspector() : null));
  const v = () => document.getElementById("ev");
  const now = () => Math.max(0, +outRel(playTime(v())).toFixed(2));
  const add = (kind, obj) => planEdit(q => { q[kind].push(obj); E.sel = { kind, i: q[kind].length - 1 }; });
  const adds = [   // [label, effect, add]: only the effects the clip's style can play (sclip/styles/<style>)
    ["Text", "text", () => add("motion", { type: "text", at: now(), dur: 1.4, text: "NO WAY", font: "anton", size: 0.16, color: "FFE14D", outline: true, pos: [0.5, 0.3], rot: -6, in: "pop", loop: "none", out: "pop" })],
    ["Emoji", "emoji", () => add("motion", { type: "emoji", at: now(), dur: 1.6, emoji: "💀", size: 0.2, pos: [0.5, 0.75], rot: 0, in: "pop", loop: "none", out: "pop" })],
    ["*Action*", "beat", () => add("beats", { at: now(), dur: 1.6, text: "*SHOCKED*" })],
    ["Tint", "tint", () => add("tints", { at: now(), color: "E8383D", dur: 0.4 })],
    ["Flash", "flash", () => add("motion", { type: "flash", at: now(), dur: 0.6, color: "FFFFFF", strength: 0.85, area: "full" })],
    ["Shake", "shake", () => add("motion", { type: "shake", at: now(), dur: 0.6, amount: 0.6 })],
    ["Zoom", "punch", () => add("punches", { at: now(), dur: 0.6, target: "cam", amount: 1.2 })],
    ["Push-in", "zoom", () => add("motion", { type: "zoom", from: now(), to: now() + 2, scale: 1.2, center: [0.5, 0.4] })],
    ["Pull-back", "zoom", () => add("motion", { type: "zoom", direction: "out", curve: "velocity", scope: "full", from: now(), to: now() + 0.75, scale: 1.53, center: [0.5, 0.5] })],
    ["Library sound", "sound", () => add("motion", { type: "sound", at: now(), dur: 0.5, name: styleSounds()[0] || "boom" })],
    ["Whip", "whip", () => add("motion", { type: "whip", at: now(), dur: 0.35, direction: "right" })],
    ["Grade", "grade", () => add("motion", { type: "grade", from: now(), to: now() + 2, look: "faded" })],
    ["Preset text", "pack_text", () => add("motion", { type: "text", at: now(), dur: 2.0, text: "NO WAY", look: "red_neon", font: "montserrat_xb", size: 0.12, color: "FFFFFF", pos: [0.5, 0.3], rot: 0, in: "none", loop: "none", out: "none" })],
    // a payoff card is a PUNCHLINE: it goes on the last 2 s of the footage, right before the ending, not at the playhead
    ["Payoff card", "payoff", () => add("motion", { type: "payoff", at: +Math.max(0, outRel(Math.max(0, (E.punchline ? mainDuration() : editDuration()) - 1.75))).toFixed(2), dur: 1.75, kind: "aura", text: "+999 AURA" })],
    ["Blur", "blur", () => add("blur", { from: now(), to: now() + 1.5 })]].filter(([, eff]) => styleCan(eff));
  return h("div", {}, ph("AI edit", p.style ? h("span", { class: "tag" }, "like " + p.style) : null), h("div", { class: "pb" },
    p.notes ? h("p", { class: "hint" }, p.notes) : null,
    h("label", { class: "f" }, "Add at the playhead"), h("div", { class: "row wrap" }, adds.map(([l, , fn]) => h("button", { class: "pill", onclick: fn }, l))),
    inspector(),
    h("p", { class: "hint", style: "margin-top:18px" }, "Click a block on the timeline to change it; drag it to move, drag its edges to change the length. Words and emoji: drag them on the video. Export renders a new version."),
    h("button", { class: "btn", style: "margin-top:6px", disabled: !aiOn(), onclick: () => { if (confirm("Throw away this edit and let Claude edit the clip again?")) setChange("plan_redo", true); } }, icon("spark"), "Let Claude re-edit")));
}
// What the clip's style can use (sclip/styles/<style>/__init__.py, sent as S.styles[].uses): the + menu, the text
// animations, fonts and sounds offer only those, so one style's effects never land in the other. Older looks: all.
function clipStyle() { return E.sh?.style === "auto" ? (curPlan()?.style || E.sh?.plan?.style) : E.sh?.style; }
function styleUses() { return (S.styles || []).find(st => st.id === clipStyle())?.uses || null; }
function styleCan(eff) { const u = styleUses(); return !u || u.effects.includes(eff); }
function styleText(key, all) { const u = styleUses(); return u ? all.filter(x => u.text[key].includes(x)) : all; }
function styleSounds() { const u = styleUses(); return u ? u.sounds : ["boom", "boing", "ding", "awkward", "typing"]; }
function endingInspector() {
  const tt = endingTitle();
  const put = (text, color) => setChange("punchline_title", { text, color });
  return h("div", { class: "insp" }, h("div", { class: "row", style: "justify-content:space-between;align-items:center;margin-top:16px" }, h("b", {}, "Ending"),
      h("span", { class: "mono hint" }, `${E.punchline.duration.toFixed(2)} s`)),
    h("p", { class: "hint" }, "White flash and jolt into the frozen payoff frame, the heart, this title and the music drop. Export renders it."),
    h("label", { class: "f" }, "Title"),
    h("input", { type: "text", maxlength: 40, value: tt?.text || "", placeholder: "No title", onchange: e => put(e.target.value.trim(), tt?.color) }),
    h("label", { class: "f" }, "Colour"),
    h("div", { class: "swatches" }, ["3FFF3A", ...MCOLS].map(c => h("button", { class: (tt?.color || "").toUpperCase() === c ? "on" : "", style: `background:#${c}`, "aria-label": "#" + c,
      disabled: !tt, onclick: () => put(tt.text, c) }))),
    E.changes.punchline_title ? h("button", { class: "btn", style: "margin-top:14px", onclick: () => { remember(); delete E.changes.punchline_title; editorRefresh(); } }, "Back to the saved title") : null);
}
function inspector() {
  if (E.sel?.kind === "punchline" && E.punchline) return endingInspector();
  const p = curPlan(), m = selItem(); if (!m) return h("p", { class: "hint", style: "margin-top:14px" }, "Nothing selected.");
  const k = E.sel.kind;
  const up = fn => planEdit(q => fn(q[k][E.sel.i], q));
  const range = (label, key, min, max, step, idx) => { const val = (idx != null ? m[key][idx] : m[key]) ?? 1;
    return [h("label", { class: "f" }, `${label} ${(+val).toFixed(2)}`), h("input", { type: "range", min, max, step, value: val, onchange: e => up(o => { if (idx != null) o[key][idx] = +e.target.value; else o[key] = +e.target.value; }) })]; };
  const sel = (label, key, opts) => [h("label", { class: "f" }, label), h("select", { onchange: e => up(o => { o[key] = e.target.value; }) }, opts.map(x => h("option", { value: x, selected: x === m[key] }, x)))];
  const seg = (label, key, opts) => [h("label", { class: "f" }, label), h("div", { class: "seg" }, opts.map(([x, l]) => h("button", { class: m[key] === x ? "on" : "", onclick: () => up(o => { o[key] = x; }) }, l)))];
  const text = (label, key, upper) => [h("label", { class: "f" }, label), h("input", { type: "text", value: m[key] || "", onchange: e => up(o => { o[key] = upper ? e.target.value.toUpperCase() : e.target.value; }) })];
  const cols = (label, key, list) => [h("label", { class: "f" }, label), h("div", { class: "swatches" }, list.map(c => h("button", { class: (m[key] || "").toUpperCase() === c ? "on" : "", style: `background:#${c}`, "aria-label": "#" + c, onclick: () => up(o => { o[key] = c; }) })))];
  const ANIM_IN = styleText("in", ["pop", "blur_in", "fade", "type", "none"]);
  const ANIM_OUT = styleText("out", ["fade", "pop", "blur", "none"]);
  const LOOPS = styleText("loop", ["none", "grow", "wave"]);   // wave = Premiere's Wave Warp
  let f = [];
  const t0 = m.from != null ? m.from : m.at;
  const title = k === "shots" ? "Shot" : k === "tints" ? "Tint" : k === "punches" ? "Zoom" : k === "blur" ? "Blur" : k === "beats" ? "Action caption" : k === "colors" ? "Word accent" : ({ text: "Animated text", emoji: "Emoji" }[m.type] || MLABEL[m.type]);
  if (k === "shots") f = [seg("Show", "layout", [["split", "Split"], ["cam", "Cam big"], ["game", "Game big"]]),
    m.focus ? [range("Look at x", "focus", 0, 1, 0.01, 0), range("Look at y", "focus", 0, 1, 0.01, 1)] : null, range("Game zoom", "zoom", 1, 2.2, 0.05),
    h("button", { class: "btn", style: "margin-top:10px", onclick: () => { const t = now(); if (t <= m.from + 0.5 || t >= m.to - 0.5) return toast("Move the playhead inside this shot first"); planEdit(q => { const s = q.shots[E.sel.i]; const n = { ...s, from: t, focus: s.focus ? [...s.focus] : null }; s.to = t; q.shots.splice(E.sel.i + 1, 0, n); }); } }, "Split shot at playhead")];
  else if (k === "tints") f = [cols("Colour", "color", TCOLS), range("Length", "dur", 0.25, 1, 0.05)];
  else if (k === "punches") f = [seg("On", "target", [["cam", "Face"], ["game", "Game"]]), range("Amount", "amount", 1.05, 1.35, 0.01), range("Length", "dur", 0.3, 1, 0.05)];
  else if (k === "blur") f = [h("p", { class: "hint" }, "The game blurs more and more until the end of this block (the payoff).")];
  else if (k === "colors") f = [cols("Word colour", "color", ["FFF000", ...COLORS])];
  else if (k === "beats") f = [text("Text", "text", true), range("Size", "size", 0.5, 2, 0.05), range("Length", "dur", 1, 2.2, 0.1)];
  else if (m.type === "text" && m.look) f = [text("Text", "text", true), sel("Look", "look", PACK_TEXT.map(([x]) => x)),
    [h("label", { class: "f" }, "Colour"), h("div", { class: "swatches" },
      h("button", { class: m.look_color ? "" : "on", style: "background:conic-gradient(#ff9a1f,#ff5fd2,#3a7bff,#3fff3a,#ff9a1f)", "aria-label": "The preset's own colour", title: "The preset's own colour", onclick: () => up(o => { delete o.look_color; }) }),
      ...MCOLS.filter(c => !["FFFFFF", "111111"].includes(c)).map(c => h("button", { class: (m.look_color || "").toUpperCase() === c ? "on" : "", style: `background:#${c}`, "aria-label": "#" + c, onclick: () => up(o => { o.look_color = c; }) })))],
    range("Size", "size", 0.025, 0.24, 0.005), range("Tilt", "rot", -45, 45, 1), range("Length", "dur", 0.5, 4, 0.1),
    h("p", { class: "hint" }, "The pack's preset: its own glow and animation; Colour turns the whole preset to that colour. Export renders it.")];
  else if (m.type === "payoff") f = [seg("Card", "kind", [["aura", "+999 Aura (cold face)"], ["heart", "W Speed (heart)"]]), text("Words", "text", true),
    h("p", { class: "hint" }, "The pack's punchline card for the payoff: drop flash, emoji pop, glowing words, snow and its colour look. Export renders it.")];
  else if (m.type === "text") f = [text("Text", "text"), seg("Font", "font", [["anton", "Anton"], ["bebas", "Bebas"], ["montserrat", "Montserrat"], ["impact", "Impact"]].filter(([x]) => styleText("fonts", [x]).length)), cols("Colour", "color", MCOLS),
    range("Size", "size", 0.04, 0.32, 0.01), range("Tilt", "rot", -45, 45, 1), range("Length", "dur", 0.2, 4, 0.1), sel("Comes in", "in", ANIM_IN), sel("While on screen", "loop", LOOPS), sel("Goes out", "out", ANIM_OUT),
    h("label", { class: "switch", style: "margin-top:10px" }, h("input", { type: "checkbox", checked: m.outline !== false, onchange: e => up(o => { o.outline = e.target.checked; }) }), "Black outline")];
  else if (m.type === "emoji") f = [h("label", { class: "f" }, "Emoji"), h("div", { class: "row wrap" }, EMOJIS.map(x => h("button", { class: "pill" + (m.emoji === x ? " on" : ""), style: "font-size:18px", onclick: () => up(o => { o.emoji = x; }) }, x))),
    range("Size", "size", 0.06, 0.4, 0.01), range("Tilt", "rot", -45, 45, 1), range("Length", "dur", 0.2, 4, 0.1), sel("Comes in", "in", ANIM_IN), sel("While on screen", "loop", LOOPS), sel("Goes out", "out", ANIM_OUT)];
  else if (m.type === "flash") f = [cols("Colour", "color", TCOLS), range("Strength", "strength", 0.3, 0.95, 0.05), seg("Covers", "area", [["full", "Everything"], ["game", "Game"], ["cam", "Face"]]), range("Length", "dur", 0.2, 2, 0.05)];
  else if (m.type === "shake") f = [range("Strength", "amount", 0.1, 1, 0.05), range("Length", "dur", 0.2, 1.5, 0.05)];
  else if (m.type === "whip") f = [seg("Direction", "direction", [["left", "←"], ["right", "→"], ["up", "↑"], ["down", "↓"]]), range("Length", "dur", 0.2, 0.6, 0.05)];
  else if (m.type === "sound") f = [sel("Library sound", "name", styleSounds())];
  else if (m.type === "zoom") f = [seg("Direction", "direction", [["in", "Push-in"], ["out", "Pull-back"], ["pulse", "In and back"]]), seg("Velocity", "curve", [["velocity", "Fast release"], ["smooth", "Smooth"]]), seg("Framing", "scope", [["panels", "Each panel"], ["full", "Whole frame"], ["cam", "Facecam"]]), range("Zoom", "scale", 1.02, 1.6, 0.01), range("Centre x", "center", 0, 1, 0.01, 0), range("Centre y", "center", 0, 1, 0.01, 1)];
  else if (m.type === "grade") f = [seg("Look", "look", [["faded", "Faded"], ["bw", "B&W"], ["dark", "Dark"], ["warm", "Warm"], ["cold", "Cold"],
    ...(styleCan("pack_look") ? [["teal_look", "Teal look"], ["warm_look", "Warm look"]] : [])])];
  return h("div", { class: "insp" }, h("div", { class: "row", style: "justify-content:space-between;align-items:center;margin-top:16px" }, h("b", {}, title), h("span", { class: "mono hint" }, `at ${(+t0).toFixed(2)} s`)),
    f.flat(3).filter(Boolean),
    h("button", { class: "btn", style: "margin-top:14px", onclick: () => deleteSel() }, k === "shots" ? "Merge into the shot before" : "Delete"));
}
function deleteSel() {
  if (E.sel?.kind === "trackItem") return deleteTrackItem();
  if (E.sel?.kind === "footage") return commitFootage(E.keptPieces.filter((_,i) => i !== E.sel.i), null);
  if (E.sel?.kind === "punchline") return;
  const p = curPlan(); if (!p || !E.sel) return;
  if (E.sel.kind === "shots") { if (E.sel.i === 0 || p.shots.length < 2) return toast("The first shot can't be removed"); planEdit(q => { q.shots[E.sel.i - 1].to = q.shots[E.sel.i].to; q.shots.splice(E.sel.i, 1); E.sel = null; }); return; }
  planEdit(q => { q[E.sel.kind].splice(E.sel.i, 1); E.sel = null; });
}

document.addEventListener("keydown", e => {
  const [p] = route();
  if (document.querySelector(".export-window[open]") || e.target.matches("input, textarea, select")) return;
  if (p === "edit") {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z") { e.preventDefault(); e.shiftKey ? redo() : undo(); }
    else if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "s") { e.preventDefault(); if (unsaved()) saveDraft(); }
    else if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "b") { e.preventDefault(); splitAtPlayhead(); }
    else if ((e.metaKey || e.ctrlKey) && ["c", "x", "v"].includes(e.key.toLowerCase()) && !window.getSelection()?.toString()) {
      const k = e.key.toLowerCase(), act = k === "c" ? (e.shiftKey ? "copyAttrs" : "copy") : k === "x" ? "cut" : (e.shiftKey ? "pasteAttrs" : "paste");
      if (act === "paste" ? CLIP.item : textTarget()) { e.preventDefault(); textAction(act); }
    }
    else if (e.key.toLowerCase() === "d" && !e.metaKey && !e.ctrlKey && !e.altKey && textTarget()) { e.preventDefault(); textAction("delete"); }
    else if (e.key.toLowerCase() === "s" && !e.metaKey && !e.ctrlKey && !e.altKey) { e.preventDefault(); toggleSnap(); }
    else if (["+", "=", "-", "\\"].includes(e.key) && !e.altKey) {
      e.preventDefault();
      const buttons = document.querySelector(".timeline-navigation")?.children;
      buttons?.[e.key === "-" ? 0 : e.key === "\\" ? 3 : 2]?.click();
    }
    else if (e.key === " ") { e.preventDefault(); const v = document.getElementById("ev"); if (v) E.endingPreview.toggle(); }
    // CapCut / FilmCraft: ← → one frame, with Shift one second; Home / End the start and end
    else if ((e.key === "ArrowLeft" || e.key === "ArrowRight") && !e.metaKey && !e.ctrlKey && !e.altKey && !e.defaultPrevented) {
      const v = document.getElementById("ev"); if (!v) return;
      e.preventDefault();
      seekTime(v, playTime(v) + (e.key === "ArrowRight" ? 1 : -1)*(e.shiftKey ? 1 : 1/(E.sh.fps || 30)));
    }
    else if ((e.key === "Home" || e.key === "End") && !e.metaKey && !e.ctrlKey) {
      const v = document.getElementById("ev"); if (!v) return;
      e.preventDefault(); seekTime(v, e.key === "Home" ? 0 : Math.max(0, editDuration() - 1/(E.sh.fps || 30)));
    }
    else if ((e.key === "Delete" || e.key === "Backspace") && E.sel) { e.preventDefault(); deleteSel(); }
    else if ((e.key === "Delete" || e.key === "Backspace") && textTarget()) { e.preventDefault(); textAction("delete"); }   // a caption, as in FilmCraft
    // FilmCraft: Escape only clears the selection (it used to leave the editor when nothing was selected)
    else if (e.key === "Escape") { if (E.sel || E.captionSel) { E.sel = null; E.captionSel = null; editorRefresh(); } }
    // Premiere / FilmCraft: ↑ ↓ jump the playhead to the previous / next edit (block edges, cuts, the ending)
    else if ((e.key === "ArrowUp" || e.key === "ArrowDown") && !e.metaKey && !e.ctrlKey && !e.altKey) {
      const v = document.getElementById("ev"); if (!v) return;
      e.preventDefault();
      const t = playTime(v), was = SNAP.on; SNAP.on = true;
      const pts = [...new Set(dragTargets(null, editDuration()).map(x => +x.toFixed(3)))].filter(x => x >= 0 && x <= editDuration()).sort((x, y) => x - y);
      SNAP.on = was;
      const to = e.key === "ArrowDown" ? pts.find(x => x > t + .02) : [...pts].reverse().find(x => x < t - .02);
      if (to != null) seekTime(v, to);
    }
  } else if (p === "review" || (p === "p" && route()[2] === "review")) {
    const k = e.key.toLowerCase(); const c = R.list[R.i];
    if (k === "a") rDecide("approved"); else if (k === "x") rDecide("rejected");
    else if (e.key === "ArrowRight") rMove(1); else if (e.key === "ArrowLeft") rMove(-1);
    else if (k === "e" && c) location.hash = `#edit/${encodeURIComponent(c.run)}/${encodeURIComponent(c.name)}`;
    else if (e.key === "Escape") history.back();
    else if (e.key === " ") { e.preventDefault(); const v = $main.querySelector("video"); if (v) v.paused ? v.play() : v.pause(); }
  } else if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { const s = $main.querySelector(".search input"); if (s) { e.preventDefault(); s.focus(); } }
});

// ---------- editor panels
const PRESETS = [
  ["pop", "Pop", d => h("div", { class: "demo" }, "TO GET ", h("span", { style: `color:#${d.hi}` }, "STARTED"))],
  ["karaoke", "Karaoke", d => h("div", { class: "demo" }, h("span", { style: `color:#${d.hi}` }, "TO GET"), " STARTED")],
  ["boxed", "Boxed", d => h("div", { class: "demo", style: "background:#000;padding:4px 8px;border-radius:6px" }, "TO GET ", h("span", { style: `color:#${d.hi}` }, "STARTED"))],
  ["bold", "Bold", d => h("div", { class: "demo", style: "font-size:19px" }, "TO GET ", h("span", { style: `color:#${d.hi}` }, "STARTED"))],
  ["neon", "Neon", d => h("div", { class: "demo", style: `text-shadow:0 0 8px #${d.hi},0 0 16px #3dffb0` }, "TO GET STARTED")],
  ["outline", "Outline", () => h("div", { class: "demo", style: "-webkit-text-stroke:2px #000;paint-order:stroke" }, "TO GET STARTED")],
  ["clean", "Clean", () => h("div", { class: "demo", style: "font:600 14px var(--font);text-shadow:0 2px 4px #000" }, "to get started")],
  ["minimal", "Minimal", () => h("div", { class: "demo", style: "font:600 13px var(--font);text-shadow:0 1px 3px #000" }, "started")],
];
const COLORS = ["FFE14D", "4DFF88", "E4F222", "FF5C5C", "5CC8FF", "B57BFF", "FFFFFF"];
function captionEditor(look, set, clip = false) {
  const d = { hi: look.highlight_color || "FFE14D" };
  return h("div", {},
    h("div", { class: "presets labeled" }, PRESETS.map(([k, l, demo]) => h("button", { class: "preset" + ((look.caption_style || "pop") === k ? " on" : ""), onclick: () => set("caption_style", k), "aria-label": l + " captions" }, demo(d), h("small", {}, l)))),
    h("label", { class: "f" }, "Highlight colour"), h("div", { class: "swatches" }, COLORS.map(c => h("button", { class: (look.highlight_color || "FFE14D").toUpperCase() === c ? "on" : "", style: `background:#${c}`, "aria-label": "#" + c, onclick: () => set("highlight_color", c) }))),
    h("label", { class: "f", for: "csz" }, `Size ${Math.round((+look.caption_size || 1) * 100)}%`), h("input", { type: "range", id: "csz", min: .7, max: 1.6, step: .05, value: +look.caption_size || 1, onchange: e => set("caption_size", +e.target.value) }),
    h("label", { class: "f", for: "cfont" }, "Font"), h("select", { id: "cfont", onchange: e => set("font", e.target.value) }, S.fonts.map(f => h("option", { value: f, selected: f === (look.font || "Impact") }, f))),
    h("label", { class: "f" }, "Words on screen at once"), h("div", { class: "seg" }, (clip ? [0,1,2,3] : [1,2,3]).map(n => h("button", { class: +(look.words_per_page ?? 3) === n ? "on" : "", onclick: () => set("words_per_page", n) }, n ? String(n) : "Style default"))));
}
function panelFor(tool, look) {
  if (tool === "music") return musicPanel();
  if (tool === "track") return trackItemPanel();
  if(tool==="audio") return audioPanel();
  const sh = E.sh;
  const ph = (t, extra) => h("div", { class: "ph" }, h("h2", {}, t), extra || null);
  if (tool === "style") return h("div", {}, ph("Editing style"), h("div", { class: "pb" },
    h("p", { class: "hint" }, "The whole look in one click: layout split, captions, hook and effects. Save makes a new version."),
    stylePicker(E.changes.style ?? sh.style, id => { remember(); E.changes.style = id; delete E.changes.caption_style; editorRefresh(); })));
  if (tool === "captions") return h("div", {}, h("div", { class: "pb" }, captionControls()));
  if (tool === "hook") return h("div", {}, ph("Hook"), h("div", { class: "pb" },
    h("label", { class: "f", for: "hk" }, "Text on screen (max ~6 words)"), h("input", { type: "text", id: "hk", value: E.changes.hook ?? sh.hook, onchange: e => setChange("hook", e.target.value.toUpperCase()) }),
    h("label", { class: "f" }, "Show it"), h("div", { class: "seg" }, [["always", "Whole clip"], ["intro", "First 4 s"]].map(([k, l]) => h("button", { class: (look.hook_mode || "always") === k ? "on" : "", onclick: () => setChange("hook_mode", k) }, l))),
    h("label", { class: "f" }, "Colours"), h("div", { class: "row" },
      [["FFFFFF", "000000", "White on black"], ["000000", "FFFFFF", "Black on white"], ["08090A", "E4F222", "Dark on lime"], ["FFFFFF", "C2541D", "White on orange"]].map(([fg, bg, l]) =>
        h("button", { class: "pill" + ((look.hook_bg || "000000").toUpperCase() === bg ? " on" : ""), style: `background:#${bg};color:#${fg};border-color:#${bg}`, onclick: () => { remember(); E.changes.hook_color = fg; E.changes.hook_bg = bg; editorRefresh(); } }, l))),
    aiOn() ? h("button", { class: "btn", style: "margin-top:16px", onclick: () => aiEdit("write a stronger hook (max 6 words) for the first 3 seconds") }, icon("spark"), "Ask AI for a better hook") : null));
  if (tool === "ai") {
    const ta = h("textarea", { placeholder: "e.g. end it right after he crashes, make the hook funnier", "aria-label": "What to change" });
    return h("div", {}, ph("Ask AI", h("span", { class: "tag" }, aiLabel())), h("div", { class: "pb" },
      aiOn() ? null : h("p", { class: "hint" }, "AI is off. Turn it on in ", h("a", { href: "#settings", style: "color:var(--paper)" }, "Settings"), "."),
      h("p", { class: "hint" }, "Say what you want in plain words. It suggests the change; a new version is rendered and the original is kept."), ta,
      h("div", { class: "row", style: "margin:10px 0" }, ["End 2 s earlier", "Start on the reaction", "Funnier hook", "Shorter, only the best part", "Bigger captions"].map(c =>
        h("button", { class: "pill", onclick: () => { ta.value = (ta.value ? ta.value + ", " : "") + c.toLowerCase(); ta.focus(); } }, c))),
      h("button", { class: "btn primary", disabled: !aiOn(), onclick: () => { if (!ta.value.trim()) return toast("Say what to change"); aiEdit(ta.value.trim()); } }, icon("spark"), "Make new version"),
      h("div", { class: "lbl hint", style: "margin-top:24px" }, "Why this clip was picked"),
      h("div", { class: "grades", style: "margin:8px 0" }, ["hook", "flow", "value", "trend"].flatMap(k => [h("b", { class: gradeCls((sh.grades || {})[k] || "") }, (sh.grades || {})[k] || "–"), h("span", {}, k)])),
      h("p", { style: "color:var(--mist);font-size:13px" }, sh.analysis || "")));
  }
  if (tool === "voice") return h("div", {}, ph("Your voice"), h("div", { class: "pb" }, voiceTool(sh)));
  return h("div", {}, ph("Post"), h("div", { class: "pb" },
    h("label", { class: "f", for: "pt" }, "Title"), h("input", { type: "text", id: "pt", value: E.changes.title ?? sh.title, onchange: e => setChange("title", e.target.value) }),
    h("label", { class: "f", for: "px" }, "Hashtags"), h("input", { type: "text", id: "px", value: E.changes.hashtags ?? sh.hashtags, onchange: e => setChange("hashtags", e.target.value) }),
    h("div", { class: "row", style: "margin-top:14px" }, h("button", { class: "btn", onclick: () => copy(postText(sh), "Post text copied") }, icon("copy"), "Copy post text"),
      h("button", { class: "btn", onclick: async () => { await act(() => api("/api/posted", { key: sh.key, posted: !sh.posted }), sh.posted ? "Marked not posted" : "Marked posted"); sh.posted = !sh.posted; editorRefresh(); } }, sh.posted ? "Mark not posted" : "Mark as posted")),
    h("p", { class: "hint", style: "margin-top:18px" }, "Nothing is ever posted for you. Download the video, paste the text, upload it yourself.")));
}
async function aiEdit(ask) {
  try { const r = await api("/api/edit", { run: E.run, name: E.name, ask }); E.waitJob = r.job; editorRefresh(); pollJobs(); } catch (e) { toast(e.message); }
}
let recorder = null;
function voiceTool(sh) {
  let dataUrl = null; const st = h("span", { class: "hint" }, "Record one line. The game ducks under it.");
  const at = h("input", { type: "number", step: .5, min: 0, value: Math.max(0, Math.round((sh.duration || 10) * .7)), style: "width:90px" });
  const preview = h("audio", { controls: true, style: "display:none;width:100%;margin-top:10px" });
  const recBtn = h("button", { class: "btn", onclick: async () => {
    if (recorder && recorder.state === "recording") { recorder.stop(); return; }
    try { const stream = await navigator.mediaDevices.getUserMedia({ audio: true }); const chunks = []; recorder = new MediaRecorder(stream);
      recorder.ondataavailable = e => chunks.push(e.data);
      recorder.onstop = () => { stream.getTracks().forEach(t => t.stop()); const blob = new Blob(chunks, { type: recorder.mimeType }); preview.src = URL.createObjectURL(blob); preview.style.display = "block";
        const fr = new FileReader(); fr.onload = () => { dataUrl = fr.result; }; fr.readAsDataURL(blob); recBtn.replaceChildren(h("span", { class: "rec" }), "Record again"); st.textContent = "Listen back, then add it."; };
      recorder.start(); recBtn.replaceChildren(h("span", { class: "rec live" }), "Stop"); st.textContent = "Recording…";
    } catch (e) { toast("Microphone not allowed: " + e.message); } } }, h("span", { class: "rec" }), "Record");
  return h("div", {}, h("div", { class: "row" }, recBtn, st), preview,
    h("label", { class: "f" }, "Start at (seconds into the clip)"), h("div", { class: "row" }, at, h("button", { class: "btn sm", onclick: () => { at.value = playTime().toFixed(1); } }, "Use playhead")),
    h("button", { class: "btn primary", style: "margin-top:14px", onclick: async () => { if (!dataUrl) return toast("Record a line first"); try { const r = await api("/api/voice", { run: E.run, name: E.name, audio: dataUrl, at: +at.value }); E.waitJob = r.job; pollJobs(); toast("Adding your voice…"); } catch (e) { toast(e.message); } } }, "Add my voice"));
}

// ======================================================= STREAMERS
function streamersPage() {
  const list = S.settings.streamers.map(x => ({ ...x }));
  const save = async () => { const r = await act(() => api("/api/streamers", { streamers: list }), "Saved"); S.settings.streamers = r.streamers; await loadBase(); refresh(); };
  const perm = { yes: "Allows clipping", ask: "Ask first", unknown: "Not checked", no: "Said no" };
  const hIn = h("input", { type: "text", placeholder: "handle, e.g. xqc", "aria-label": "Handle" }), nIn = h("input", { type: "text", placeholder: "Name for credits", "aria-label": "Name" });
  const pIn = h("select", { "aria-label": "Platform", style: "width:auto" }, ["twitch", "youtube", "kick"].map(p => h("option", { value: p }, p)));
  return h("div", {}, h("div", { class: "topbar" }, h("div", { class: "crumbs" }, h("b", {}, "Streamers"))),
    h("div", { class: "page", style: "max-width:900px" },
      h("p", { class: "hint", style: "margin:0 0 16px" }, "The streamers to look for when a project searches for new videos. Only clip streamers who allow it."),
      h("div", { class: "card" }, list.length ? list.map((x, i) => {
        return h("div", { class: "list-row" }, h("span", { class: "dot" }),
          h("span", { class: "t" }, h("b", { style: "color:var(--paper);font-weight:510" }, x.name), " ", h("span", { class: "faint" }, `${x.platform}/${x.handle}`)),
          h("select", { "aria-label": "Permission", style: "width:auto", onchange: e => { x.permission = e.target.value; save(); } }, Object.entries(perm).map(([k, l]) => h("option", { value: k, selected: x.permission === k }, l))),
          h("button", { class: "iconbtn", "aria-label": "Remove " + x.name, onclick: () => { list.splice(i, 1); save(); } }, "✕"));
      }) : h("p", { class: "hint", style: "margin:0" }, "No streamers yet. Without any, new projects search YouTube.")),
      h("div", { class: "card" }, h("h2", { style: "margin-bottom:12px" }, "Add a streamer"), h("div", { class: "row", style: "flex-wrap:nowrap" }, pIn, hIn, nIn,
        h("button", { class: "btn white", onclick: () => { const hd = hIn.value.trim().replace(/^@/, ""); if (!hd) return toast("Type a handle"); list.push({ platform: pIn.value, handle: hd, name: nIn.value.trim() || hd, permission: "unknown" }); save(); } }, "Add")))));
}

// ======================================================= CALENDAR
let schedPlan = null;
async function schedulePage() {
  const sh = (await api("/api/shorts")).shorts;
  const s = S.settings.schedule;
  const every = h("input", { type: "number", min: 15, step: 15, value: s.every_minutes, style: "width:90px" }), start = h("input", { type: "time", value: s.start, style: "width:120px" });
  const planned = sh.filter(x => x.scheduled).sort((a, b) => a.scheduled.localeCompare(b.scheduled));
  const approved = sh.filter(x => x.decision === "approved" && !x.scheduled && !x.posted);
  const ap = S.summary.autopilot; const t = h("input", { type: "time", value: ap.time || "09:00", style: "width:120px" }), c = h("input", { type: "number", min: 1, max: 30, value: ap.count || 10, style: "width:80px" });
  return h("div", {}, h("div", { class: "topbar" }, h("div", { class: "crumbs" }, h("b", {}, "Calendar"))),
    h("div", { class: "page", style: "max-width:900px" },
      h("div", { class: "card" }, h("h2", {}, `Plan ${approved.length} liked clip${approved.length === 1 ? "" : "s"}`), h("p", { class: "hint" }, "A posting plan only. Nothing is posted for you."),
        h("div", { class: "row" }, h("span", { class: "hint" }, "First at"), start, h("span", { class: "hint" }, "then every"), every, h("span", { class: "hint" }, "minutes"),
          h("button", { class: "btn", onclick: async () => { schedPlan = (await act(() => api("/api/schedule/preview", { every_minutes: +every.value, start: start.value }))).plan; S.settings.schedule = { every_minutes: +every.value, start: start.value }; refresh(); } }, "Preview")),
        schedPlan ? h("div", { style: "margin-top:12px" }, h("table", { class: "plain" }, schedPlan.map(p => h("tr", {}, h("td", { class: "mono" }, p.at), h("td", {}, p.hook)))),
          h("div", { class: "row", style: "margin-top:12px" }, h("button", { class: "btn primary", disabled: !schedPlan.length, onclick: async () => { await act(() => api("/api/schedule/apply", { plan: schedPlan }), "Plan saved"); schedPlan = null; refresh(); } }, "Use this plan"), h("button", { class: "btn ghost", onclick: () => { schedPlan = null; refresh(); } }, "Cancel"))) : null),
      h("div", { class: "card" }, h("h2", { style: "margin-bottom:8px" }, "Planned"), planned.length ? planned.map(x => h("div", { class: "list-row" },
        h("span", { class: "mono", style: "min-width:130px" }, x.scheduled), h("a", { class: "t", href: `#edit/${encodeURIComponent(x.run)}/${encodeURIComponent(x.name)}`, style: "color:var(--paper)" }, x.title || x.hook),
        x.posted ? h("span", { class: "tag PASS" }, "posted") : null,
        h("button", { class: "btn sm", onclick: () => copy(postText(x), "Post text copied") }, "Copy text"), h("a", { class: "btn sm", href: media(x), download: x.file }, "Video"),
        h("button", { class: "btn sm", onclick: async () => { await act(() => api("/api/posted", { key: x.key, posted: !x.posted })); refresh(); } }, x.posted ? "Undo posted" : "Mark posted"),
        h("button", { class: "btn sm ghost", onclick: async () => { await act(() => api("/api/schedule/clear", { key: x.key })); refresh(); } }, "Unplan"))) : h("p", { class: "hint", style: "margin:0" }, "Nothing planned yet.")),
      h("div", { class: "card" }, h("h2", {}, "Every day"), h("p", { class: "hint" }, "Your Mac makes new clips at this time each day while it's on and you're logged in. Turning it on adds a background job; turning it off removes it."),
        h("div", { class: "row" }, h("span", { class: "hint" }, "At"), t, h("span", { class: "hint" }, "make"), c, h("span", { class: "hint" }, "clips"),
          h("label", { class: "switch", style: "margin-left:8px" }, h("input", { type: "checkbox", checked: ap.enabled, onchange: async e => { await act(() => api("/api/autopilot", { enabled: e.target.checked, time: t.value, count: +c.value }), e.target.checked ? `On: every day at ${t.value}` : "Off"); await loadBase(); refresh(); } }), ap.enabled ? "On" : "Off")))));
}

// ======================================================= CONNECT CLAUDE
// Status comes from `claude auth status` (free, no request to Claude). "Connect" opens Claude Code's own sign-in:
// you sign in on Anthropic's page, Claude Code keeps the login; this app never sees your password.
let C = { st: null, waiting: false, since: 0, test: null, timer: null };
async function claudeRefresh(force) {
  try { C.st = await api("/api/claude/status" + (force ? "?force=1" : "")); } catch (e) { C.st = { installed: false, loggedIn: false, error: e.message }; }
  if (S.summary) S.summary.claude = C.st;
  badges();
  return C.st;
}
async function claudeConnect() {
  try { await api("/api/claude/login", {}); } catch (e) { toast(e.message); return; }
  C.waiting = true; C.since = Date.now(); C.test = null; refreshClaudeCards();
  clearInterval(C.timer);
  C.timer = setInterval(async () => {
    const st = await claudeRefresh(true);
    if (st.loggedIn) {
      clearInterval(C.timer); C.waiting = false; refreshClaudeCards();
      toast("Claude is connected"); claudeTest();
    } else if (Date.now() - C.since > 5 * 60 * 1000) { clearInterval(C.timer); C.waiting = false; refreshClaudeCards(); toast("Still not signed in. Try Connect Claude again."); }
    else refreshClaudeCards();
  }, 3000);
}
async function claudeTest() {
  C.test = { busy: true }; refreshClaudeCards(); setTimeout(pollJobs, 400);
  try { const r = await api("/api/ai/test", {}); C.test = r.ok ? { ok: true, text: `Answered in ${r.seconds}s · ${r.model || "Claude"} · tools it can use: ${r.tools || "none"}` } : { ok: false, text: r.detail || "no answer" }; }
  catch (e) { C.test = { ok: false, text: e.message }; }
  await claudeRefresh(true); refreshClaudeCards();
}
function refreshClaudeCards() { document.querySelectorAll("[data-claude-card]").forEach(el => el.replaceWith(claudeCard(el.dataset.claudeCard))); }
function claudeCard(mode) {
  const st = C.st || (S.summary && S.summary.claude);
  if (!st) { claudeRefresh().then(refreshClaudeCards); }
  const using = S.settings.ai === "claude";
  const ok = st && st.loggedIn;
  const pillTxt = !st ? "Checking…" : !st.installed ? "Not installed" : ok ? "Connected" : "Not connected";
  const pill = h("span", { class: "tag " + (!st ? "" : ok ? "PASS" : "FAIL"), style: "height:22px;padding:0 9px;font-size:12px" }, ok ? "● " : "", pillTxt);
  const head = h("div", { class: "row", style: "gap:12px;flex-wrap:nowrap" },
    h("span", { style: "width:36px;height:36px;border-radius:10px;background:var(--claude);display:grid;place-items:center;flex:none" }, icon("spark", null, "width:19px;height:19px;fill:#fff;stroke:none")),
    h("div", { style: "flex:1;min-width:0" }, h("h2", {}, "Claude"), h("div", { class: "hint" }, ok ? (st.email ? `Signed in as ${st.email}` : "Signed in with your Claude account") + (st.subscription ? ` · ${st.subscription}` : "") : "Reads your transcripts and picks the clips")),
    pill);
  let body;
  if (!st) body = h("p", { class: "hint" }, h("span", { class: "spin" }), " Checking your Claude connection…");
  else if (!st.installed) body = h("div", {}, h("p", { class: "hint" }, "Claude Code isn't installed on this Mac. Install it, then come back and press Check again."),
    h("div", { class: "row" }, h("a", { class: "btn white", href: "https://claude.com/claude-code", target: "_blank", rel: "noopener" }, "Get Claude Code"), h("button", { class: "btn", onclick: () => claudeRefresh(true).then(refreshClaudeCards) }, "Check again")));
  else if (C.waiting) body = h("div", {},
    h("ol", { class: "steps", style: "margin:4px 0 10px" },
      h("li", { class: "done" }, h("i"), "A Terminal window opened with Claude's sign-in"),
      h("li", { class: "now" }, h("i"), "Sign in on the page that opened in your browser"),
      h("li", {}, h("i"), "Come back here — this turns green by itself")),
    h("div", { class: "row" }, h("span", { class: "hint" }, `Waiting for you to sign in… ${Math.round((Date.now() - C.since) / 1000)}s`),
      h("button", { class: "btn sm", onclick: claudeConnect }, "Open sign-in again"), h("button", { class: "btn sm ghost", onclick: () => { clearInterval(C.timer); C.waiting = false; refreshClaudeCards(); } }, "Cancel")),
    h("p", { class: "hint", style: "margin-top:10px" }, "No Terminal window? Open Terminal yourself and run ", h("code", { class: "mono" }, "claude auth login"), "."));
  else if (!ok) body = h("div", {},
    h("p", { style: "color:var(--mist);margin:8px 0 12px" }, "Connect your Claude account so it can read your streams and pick the best clips. You sign in on Anthropic's own page; this app never sees your password."),
    h("div", { class: "row" }, h("button", { class: "btn primary lg", onclick: claudeConnect }, "Connect Claude"), h("button", { class: "btn", onclick: () => claudeRefresh(true).then(refreshClaudeCards) }, "Check again")));
  else body = h("div", {},
    !using ? h("div", { class: "row", style: "margin:10px 0" }, h("span", { class: "hint" }, "Connected, but clips are picked without AI right now."),
      h("button", { class: "btn primary", onclick: async () => { S.settings.ai = "claude"; await saveSettings(S.settings); toast("Claude now picks your clips"); refresh(); } }, "Use Claude for clips")) : null,
    h("div", { class: "row", style: "margin-top:10px" },
      h("button", { class: "btn", disabled: C.test && C.test.busy, onclick: claudeTest }, C.test && C.test.busy ? h("span", { class: "spin" }) : icon("check"), "Test connection"),
      h("button", { class: "btn ghost", onclick: claudeConnect }, "Reconnect"),
      h("div", { class: "grow" }),
      h("button", { class: "btn ghost danger", onclick: claudeDisconnect }, "Disconnect")),
    C.test && !C.test.busy ? h("p", { style: `margin:10px 0 0;font-size:13px;color:${C.test.ok ? "#5fd47a" : "#ff8a8a"}` }, (C.test.ok ? "✓ " : "✕ ") + C.test.text) : null,
    h("p", { class: "hint", style: "margin-top:10px" }, "Claude only answers with text here: no tools, no access to your files or connected accounts."));
  return h("div", { class: "card", "data-claude-card": mode || "settings", style: ok ? "" : "box-shadow:rgba(217,119,87,.45) 0 0 0 1px inset" }, head, body,
    st && st.installed && mode !== "setup" ? claudePrefs() : null);
}
const MODELS = [["", "Default", "Whatever Claude Code uses by default"], ["opus", "Opus", "Best picks and hooks. Slower, uses more of your plan"],
  ["sonnet", "Sonnet", "Fast and very good. A great everyday choice"], ["haiku", "Haiku", "Fastest and lightest. Simpler picks"], ["fable", "Fable", "Claude's newest model family"]];
const EFFORTS = [["", "Default"], ["low", "Low"], ["medium", "Medium"], ["high", "High"], ["xhigh", "X-High"], ["max", "Max"]];
function claudePrefs() {
  const s = S.settings;
  const known = MODELS.some(([k]) => k === (s.claude_model || ""));
  const model = s.claude_model || "";
  const desc = (MODELS.find(([k]) => k === model) || [0, 0, "A specific model name"])[2];
  const save = async (k, v) => { const r = await act(() => api("/api/settings", { settings: { [k]: v } }), "Saved"); S.settings = r.settings; C.test = null; refreshClaudeCards(); };
  return h("div", { style: "margin-top:18px;padding-top:16px;border-top:var(--hair)" },
    h("div", { class: "two" },
      h("div", {}, h("label", { class: "f", for: "cm", style: "margin-top:0" }, "Model"),
        h("select", { id: "cm", onchange: e => { if (e.target.value === "__other") { const m = prompt("Model name (for example claude-opus-5-5)", known ? "" : model); if (m && m.trim()) save("claude_model", m.trim()); else refreshClaudeCards(); } else save("claude_model", e.target.value); } },
          MODELS.map(([k, l]) => h("option", { value: k, selected: k === model }, l)),
          !known ? h("option", { value: model, selected: true }, model) : null,
          h("option", { value: "__other" }, "Other model name…")),
        h("div", { class: "hint", style: "margin-top:6px" }, desc)),
      h("div", {}, h("label", { class: "f", style: "margin-top:0" }, "Effort"),
        h("div", { class: "seg", role: "radiogroup", "aria-label": "Effort" }, EFFORTS.map(([k, l]) => h("button", { class: (s.claude_effort || "") === k ? "on" : "", role: "radio", "aria-checked": String((s.claude_effort || "") === k), onclick: () => save("claude_effort", k) }, l))),
        h("div", { class: "hint", style: "margin-top:6px" }, "Higher effort thinks longer: better picks, slower, and uses more of your plan."))),
    h("label", { class: "f", for: "cem" }, "Editing model"),
    h("select", { id: "cem", onchange: e => save("claude_edit_model", e.target.value) },
      EDIT_MODELS.map(([k, l]) => h("option", { value: k, selected: k === (s.claude_edit_model || "") }, l)),
      !EDIT_MODELS.some(([k]) => k === (s.claude_edit_model || "")) ? h("option", { value: s.claude_edit_model, selected: true }, s.claude_edit_model) : null),
    h("div", { class: "hint", style: "margin-top:6px" }, "The model that watches each clip and plans its edit. Sonnet is much quicker than Opus; picking clips still uses the model above."));
}
const EDIT_MODELS = [["sonnet", "Sonnet (faster)"], ["", "Same as above"], ["opus", "Opus"], ["haiku", "Haiku"]];
async function claudeDisconnect() {
  if (!confirm("Disconnect Claude?\n\nThis signs Claude Code out on this Mac, including the claude command in Terminal. Clips will be picked by loudness and chat until you connect again.")) return;
  try { C.st = await api("/api/claude/logout", {}); C.test = null; if (S.summary) S.summary.claude = C.st; badges(); refreshClaudeCards(); toast("Claude disconnected"); }
  catch (e) { toast(e.message); }
}

// ======================================================= SETTINGS
function settingsPage() {
  const s = JSON.parse(JSON.stringify(S.settings));
  const field = (label, key, type = "text") => h("div", {}, h("label", { class: "f", for: "s_" + key }, label), h("input", { type, id: "s_" + key, value: s[key] ?? "", oninput: e => { s[key] = type === "number" ? +e.target.value : e.target.value; } }));
  const out = h("span", { class: "hint", "aria-live": "polite" }, "Asks the AI one tiny question.");
  const test = h("button", { class: "btn", onclick: async () => { test.disabled = true; out.replaceChildren(h("span", { class: "spin" }), ` Asking ${aiLabel()}…`); setTimeout(pollJobs, 400);
    try { const r = await api("/api/ai/test", {}); out.replaceChildren(r.ok ? h("span", { style: "color:#5fd47a" }, `✓ Connected · ${r.seconds}s · ${r.model || ""} · tools it can use: ${r.tools || "?"}`) : h("span", { style: "color:#ff8a8a" }, "✕ " + (r.detail || "no answer"))); }
    catch (e) { out.replaceChildren(h("span", { style: "color:#ff8a8a" }, "✕ " + e.message)); } test.disabled = false; } }, "Test connection");
  return h("div", {}, h("div", { class: "topbar" }, h("div", { class: "crumbs" }, h("b", {}, "Settings"))),
    h("div", { class: "page", style: "max-width:820px" },
      claudeCard("settings"),
      h("div", { class: "card" }, h("h2", {}, "AI that finds the clips"),
        h("p", { class: "hint" }, "It reads the transcript and answers with text only: no tools, no access to your files or connected accounts. Stream text is treated as data."),
        h("div", { class: "row", style: "margin:12px 0" }, Object.entries(S.ai).map(([k, v]) => h("button", { class: "pill" + (s.ai === k ? " on" : ""), disabled: !v.installed, title: v.installed ? "" : "Not installed",
          onclick: async () => { s.ai = k; await saveSettings(s); refresh(); } }, v.label + (v.installed ? "" : " (not installed)")))),
        s.ai === "custom" ? field("Command (prompt arrives on standard input)", "ai_custom_cmd") : null, s.ai === "ollama" ? field("Ollama model", "ollama_model") : null,
        s.ai !== "none" && s.ai !== "claude" ? h("div", { class: "row" }, test, out) : null),
      h("div", { class: "card" }, h("h2", {}, "Finding videos"), h("div", { class: "two" },
        field("Search YouTube for", "query"), field("Titles must match (regular expression)", "title_filter"),
        field("Clips per project", "shorts_per_run", "number"), field("Max clips per video (searches)", "max_per_source", "number"),
        field("Longest video to process (hours)", "max_source_hours", "number"), field("Speech language (en, es… empty = detect)", "language")),
        h("label", { class: "switch", style: "margin-top:16px" }, h("input", { type: "checkbox", checked: s.youtube_transcript !== false, onchange: e => { s.youtube_transcript = e.target.checked; } }),
          "Use YouTube's own transcript when there is one"),
        h("label", { class: "switch", style: "margin-top:12px" }, h("input", { type: "checkbox", checked: s.ai_editor !== false, onchange: e => { s.ai_editor = e.target.checked; } }),
          "AI editor: Claude watches each clip and edits it"),
        h("p", { class: "hint", style: "margin:6px 0 0" }, "Claude looks at frames of every clip and decides the shots (cam big, game big, split), where to look in the game, colour hits, zooms, action captions and coloured words. Adds about a minute per clip. Claude only answers; it gets no tools."),
        h("p", { class: "hint", style: "margin:6px 0 0" }, "Much faster: words + loudness first (seconds to minutes even for a 24-hour stream), then only the chosen moments are downloaded as video and re-transcribed for exact captions. Videos without one are transcribed on this Mac.")),
      h("div", { class: "card" }, h("h2", {}, "This Mac"), h("div", { class: "two" },
        h("div", {}, h("label", { class: "f", for: "s_wm" }, "Speech model"), h("select", { id: "s_wm", onchange: e => { s.whisper_model = e.target.value; } },
          [["", "Automatic"], ["tiny", "tiny (fastest)"], ["base", "base"], ["small", "small (better)"], ["medium", "medium (slow)"]].map(([k, l]) => h("option", { value: k, selected: s.whisper_model === k }, l)))),
        field("Clips rendered at once (0 = automatic)", "workers", "number")),
        h("div", { class: "row", style: "margin-top:16px" }, h("button", { class: "btn", onclick: async () => { const r = await act(() => api("/api/cleanup", {})); toast(`Freed ${r.freed_gb} GB (downloads only, clips stay)`); } }, "Delete downloads"),
          h("span", { class: "hint" }, `${S.summary.disk_free_gb} GB free` + (S.summary.light_mode ? " · light mode (8 GB RAM): one clip at a time" : "")))),
      h("div", { class: "row" }, h("button", { class: "btn primary", onclick: () => saveSettings(s).then(() => toast("Saved")) }, "Save settings"), h("button", { class: "btn ghost", onclick: () => { S.settings.setup_done = false; location.hash = "#setup"; } }, "Run setup again")),
      h("p", { class: "hint", style: "margin-top:24px" }, "No auto-updater. Never signs in to YouTube, Twitch or any account. Nothing is sent anywhere on its own; it only downloads public videos you point it at.")));
}
async function saveSettings(s) { const r = await act(() => api("/api/settings", { settings: s })); S.settings = r.settings; badges(); return r; }

// ======================================================= SETUP
let setupStep = 0;
function setupPage() {
  const s = S.settings;
  const steps = [
    () => h("div", {}, h("h2", {}, "Which language are the streams in?"), h("div", { class: "row", style: "margin-top:14px" }, [["en", "English"], ["es", "Spanish"], ["pt", "Portuguese"], ["fr", "French"], ["de", "German"], ["", "Detect"]].map(([k, l]) => h("button", { class: "pill" + (s.language === k ? " on" : ""), onclick: () => { s.language = k; refresh(); } }, l)))),
    () => h("div", {}, h("h2", {}, "Which AI finds the clips?"), h("p", { class: "hint" }, "It reads the transcript and answers with text only. 'No AI' is free and picks by loudness and chat."),
      h("div", { class: "row", style: "margin-top:14px" }, Object.entries(S.ai).map(([k, v]) => h("button", { class: "pill" + (s.ai === k ? " on" : ""), disabled: !v.installed, onclick: () => { s.ai = k; S.settings.ai = k; refresh(); } }, v.label))),
      s.ai === "claude" ? h("div", { style: "margin-top:16px" }, claudeCard("setup")) : null),
    () => h("div", {}, h("h2", {}, "What do you clip?"), h("label", { class: "f", for: "sq" }, "Search YouTube for (when you don't paste a link)"), h("input", { type: "text", id: "sq", value: s.query, oninput: e => { s.query = e.target.value; } })),
  ];
  return h("div", { class: "page", style: "max-width:560px;padding-top:80px" }, h("h1", {}, "Welcome to Framova"), h("p", { class: "hint" }, `Step ${setupStep + 1} of ${steps.length}`),
    h("div", { class: "card", style: "margin:16px 0" }, steps[setupStep]()),
    h("div", { class: "row" }, setupStep ? h("button", { class: "btn", onclick: () => { setupStep--; refresh(); } }, "Back") : null,
      setupStep < steps.length - 1 ? h("button", { class: "btn primary", onclick: () => { setupStep++; refresh(); } }, "Next")
        : h("button", { class: "btn primary", onclick: async () => { s.setup_done = true; await saveSettings(s); location.hash = "#home"; } }, "Finish setup")));
}

// ---------- start
(async () => {
  try { await loadBase(); } catch (e) { $main.replaceChildren(h("div", { class: "page" }, h("div", { class: "empty" }, "Could not reach the app: " + e.message))); return; }
  await render(); pollJobs();
  setInterval(async () => { const [p] = route(); if (p === "home" || p === "projects") { try { await loadBase(); refresh(true); } catch {} } }, 8000);
})();
