"use strict";

// Precedent web UI. No dependencies and no external assets. Every string from the API is
// rendered as text, never as HTML, because record contents are untrusted data.

const ROLES = ["External", "Staff", "Manager"];
const STATUS_LABEL = {
  answered: "In force",
  no_approved_decision: "No decision yet",
  conflict: "Conflicting decisions",
  access_denied: "Access denied",
  no_records: "No records yet",
  unknown_project: "Unknown project",
  not_understood: "Not understood",
};
const ACT = {
  decision: { letter: "D", label: "Decision", lane: 0 },
  revision: { letter: "R", label: "Revision", lane: 0 },
  confirmation: { letter: "M", label: "Meeting confirmation", lane: 0 },
  proposal: { letter: "P", label: "Proposal", lane: 0 },
  alternative: { letter: "A", label: "Unapproved alternative", lane: 1 },
  stale: { letter: "S", label: "Outdated repeat", lane: 1 },
  question: { letter: "?", label: "Question", lane: 2 },
  pointer: { letter: "→", label: "Pointer to evidence", lane: 2 },
};
const LANES = ["Decided", "Noise", "Asked"];
const STANDING = {
  in_force: { label: "The decision in force", newest: "is the decision itself" },
  agrees: { label: "Agrees with it", newest: "agrees with it" },
  superseded: { label: "Approved, later replaced", newest: "is a replaced decision" },
  outdated: { label: "Repeats a replaced value", newest: "repeats a replaced value" },
  unapproved: { label: "States a value nobody approved", newest: "states a value nobody approved" },
  disputed: { label: "Approved, but contradicted", newest: "is a disputed approval" },
  unresolved: { label: "Nothing approved to compare with", newest: "is not an approval" },
};
const STANDING_ORDER = ["in_force", "agrees", "superseded", "outdated", "unapproved", "disputed", "unresolved"];
const HIT_LABEL = {
  in_force: "In force",
  agrees: "Agrees",
  superseded: "Replaced decision",
  outdated: "Outdated",
  unapproved: "Never approved",
  disputed: "Disputed",
  unresolved: "Not decided yet",
};
const CHANGE_LABEL = {
  decided: "New decision",
  changed: "Changed",
  reapproved: "Re-approved",
  conflict: "Conflict",
  opened: "Under discussion",
};

const ui = {
  role: "Staff", asOf: "", project: null, projects: [], events: [], accessible: false,
  view: "decisions", person: null, pinned: false, since: "", back: "", span: null,
};

// ---------------------------------------------------------------- helpers

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false || c === "") continue;
    node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return node;
}
const $ = (sel) => document.querySelector(sel);

async function api(path, options) {
  const res = await fetch(path, options);
  let body = {};
  try { body = await res.json(); } catch { /* non-JSON error page */ }
  if (!res.ok) {
    const detail = Array.isArray(body.detail) ? body.detail.map((d) => d.msg).join("; ") : body.detail;
    const err = new Error(typeof detail === "string" && detail ? detail : res.statusText);
    err.status = res.status;
    throw err;
  }
  return body;
}

const query = (params) =>
  new URLSearchParams(Object.entries(params).filter(([, v]) => v !== null && v !== undefined && v !== "")).toString();

function toLocalInput(date) {
  const p = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())}T${p(date.getHours())}:${p(date.getMinutes())}`;
}
const DAY = new Intl.DateTimeFormat("en-GB", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
const SHORT = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short" });
const CLOCK = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", hour12: false });
const when = (iso) => (iso ? `${DAY.format(new Date(iso))}, ${CLOCK.format(new Date(iso))}` : "");
const day = (iso) => (iso ? SHORT.format(new Date(iso)) : "");
const clock = (iso) => (iso ? CLOCK.format(new Date(iso)) : "");
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
function later(hours) {
  if (hours < 1) return `${Math.max(1, Math.round(hours * 60))} min later`;
  if (hours < 24) return `${Math.round(hours)} h later`;
  const d = Math.floor(hours / 24);
  const h = Math.round(hours - d * 24);
  return h ? `${d} d ${h} h later` : `${d} d later`;
}
function debounce(fn, ms) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}
function showError(target, err) {
  target.replaceChildren(el("p", { class: "empty" }, `Could not load: ${err.message}`));
}
function chip(id, cls = "") {
  return el("button", { type: "button", class: `chip ${cls}`, onclick: () => openRecord(id), title: "Open record" }, id);
}

// ---------------------------------------------------------------- controls

// Tabs and radio groups follow the ARIA pattern: one tab stop, arrow keys move and select.
function arrowKeys(container, selector, pick) {
  container.addEventListener("keydown", (e) => {
    const keys = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1, Home: "first", End: "last" };
    if (!(e.key in keys)) return;
    const items = [...container.querySelectorAll(selector)];
    const at = items.indexOf(document.activeElement);
    if (at < 0) return;
    e.preventDefault();
    const step = keys[e.key];
    const next = step === "first" ? 0 : step === "last" ? items.length - 1 : (at + step + items.length) % items.length;
    pick(items[next]);
    // The pick may re-render the group; focus whatever now carries the selection.
    const now = [...container.querySelectorAll(selector)][next];
    if (now) now.focus();
  });
}

function renderRoles() {
  $("#roles").replaceChildren(
    ...ROLES.map((r) =>
      el("button", {
        type: "button", role: "radio", "aria-checked": String(r === ui.role),
        tabindex: r === ui.role ? "0" : "-1",  // one tab stop; arrows move within the group
        onclick: () => setRole(r),
      }, r)),
  );
}

async function setRole(role) {
  ui.pinned = false;
  ui.role = role;
  renderRoles();
  await loadProjects();
  if (ui.project) await selectProject(ui.project, { keepTime: true });
  if (ui.person) await selectPerson(ui.person);
  if (ui.view === "catchup") await openCatchUp();
}

function setAsOf(value, { fromSlider = false } = {}) {
  ui.pinned = false;
  ui.asOf = value;
  $("#asof").value = value;
  if (!fromSlider) renderTimeline();
  refreshState();
  if (ui.view === "handover" && ui.person) selectPerson(ui.person);
}

function setView(view) {
  ui.view = view;
  for (const v of ["decisions", "catchup", "handover"]) {
    $(`#tab-${v}`).setAttribute("aria-selected", String(view === v));
    $(`#tab-${v}`).tabIndex = view === v ? 0 : -1;
    $(`#nav-${v}`).hidden = view !== v;
    $(`#view-${v}`).hidden = view !== v;
  }
  // Catch-up has its own window; the header's single moment does not apply there.
  $("#asof-field").hidden = view === "catchup";
  if (view === "handover" && !$("#people").children.length) loadPeople();
  if (view === "catchup") openCatchUp();
}

// ---------------------------------------------------------------- register

async function loadProjects() {
  const list = $("#projects");
  try {
    ui.projects = await api(`/api/v1/projects?${query({ role: ui.role })}`);
  } catch (err) {
    showError(list, err);
    return;
  }
  const open = ui.projects.filter((p) => p.accessible).length;
  $("#project-count").textContent = `${open}/${ui.projects.length} open`;
  list.replaceChildren(
    ...ui.projects.map((p) =>
      el("li", {},
        el("button", {
          type: "button", class: p.accessible ? "" : "locked",
          "aria-current": String(p.project_id === ui.project),
          onclick: () => { ui.pinned = false; selectProject(p.project_id); },
        },
        el("span", { class: "pname" }, p.name, p.accessible ? null : el("span", { class: "restricted-tag" }, "Restricted")),
        el("span", { class: "pid" }, p.project_id),
        el("span", { class: "pattr" }, p.accessible ? p.attributes.join(", ") : `not open to ${ui.role}`)),
      )),
  );
}

async function selectProject(projectId, { keepTime = false } = {}) {
  if (projectId !== ui.project) {
    // Never leave the previous project's answer on screen while the new one loads.
    $("#answer").replaceChildren(el("p", { class: "empty" }, "Loading…"));
    $("#compare").replaceChildren();
    hideInsights();
  }
  ui.project = projectId;
  for (const b of document.querySelectorAll("#projects button")) {
    b.setAttribute("aria-current", String(b.querySelector(".pid")?.textContent === projectId));
  }
  try {
    const data = await api(`/api/v1/projects/${encodeURIComponent(projectId)}/events?${query({ role: ui.role })}`);
    ui.events = data.accessible ? data.events : [];
    ui.accessible = data.accessible;
  } catch {
    ui.events = [];
    ui.accessible = false;
  }
  if (!keepTime) ui.asOf = $("#asof").value;
  $("#timeline-card").hidden = false;
  $("#compare-card").hidden = false;
  renderTimeline();
  await refreshState();
}

// ---------------------------------------------------------------- the answer

// Only the newest request may render. While the slider is dragged, responses can arrive
// out of order; an older answer must never overwrite a newer one.
let latestRequest = 0;

const refreshState = debounce(async () => {
  if (!ui.project) return;
  const seq = ++latestRequest;
  try {
    const s = await api(
      `/api/v1/projects/${encodeURIComponent(ui.project)}/state?${query({ role: ui.role, as_of: ui.asOf })}`,
    );
    if (seq !== latestRequest) return;
    // An answer the user just asked for (possibly with a verified rewrite) stays on screen
    // until they change project, role or time; background refreshes must not replace it.
    if (!ui.pinned) renderAnswer(s, s.answer);
  } catch (err) {
    if (seq === latestRequest && !ui.pinned) { showError($("#answer"), err); hideInsights(); }
  }
  renderCompare(seq);
}, 90);

function fact(label, ...content) {
  const items = content.flat().filter((c) => c !== null && c !== undefined && c !== false && c !== "");
  if (!items.length) return [];
  return [el("dt", {}, label), el("dd", {}, ...items)];
}

function renderAnswer(s, prose, rewrite) {
  const target = $("#answer");
  const status = s.status || "not_understood";
  const head = el("div", { class: "ruling-head" },
    el("p", { class: "eyebrow meta" },
      [s.project_name, s.project_id, s.attribute].filter(Boolean).join(" · ") || "Your question"),
    el("p", { class: "context" },
      [s.as_of && `as of ${when(s.as_of)}`, s.role && `reading as ${s.role}`].filter(Boolean).join(" · ")));
  const stamp = el("span", { class: `badge ${status}` }, STATUS_LABEL[status] || status);
  const parts = [head];
  const facts = [];
  target.classList.toggle("dim", status !== "answered");

  if (status === "answered") {
    const decided = (s.history || []).find((h) => h.record_id === s.sources[0]);
    parts.push(el("div", { class: "ruling-main" },
      stamp,
      el("div", { class: "value" }, s.value),
      el("p", { class: "since" }, `In force since ${when(s.decided_at)}, set by`, chip(s.sources[0], "primary"),
        decided?.title || null)));
    const replaced = (s.history || []).filter((h) => h.superseded_by).reverse();
    facts.push(
      ...fact("Why", s.rationale ? el("span", { class: "why" }, s.rationale) : null,
        ...(s.rationale_sources || []).slice(0, 2).map((id) => chip(id))),
      ...fact("Replaced", ...replaced.flatMap((h) => [
        el("s", { class: "old" }, h.value), el("span", { class: "reasons" }, `approved ${day(h.decided_at)}`), chip(h.record_id, "old")])),
      ...fact("Confirmed", ...s.sources.slice(1).map((id) => chip(id, "primary"))),
      ...fact("Open items",
        s.open_tasks.length + s.open_questions.length
          ? el("span", { class: "reasons" }, [s.open_tasks.length && plural(s.open_tasks.length, "task", "tasks"),
            s.open_questions.length && plural(s.open_questions.length, "question", "questions")].filter(Boolean).join(", "))
          : null,
        ...s.open_tasks.map((id) => chip(id)), ...s.open_questions.slice(0, 6).map((id) => chip(id))),
      ...fact("Confidence",
        el("span", {}, `${Math.round((s.confidence || 0) * 100)}%`),
        el("span", { class: `meter ${s.confidence < 0.6 ? "low" : ""}` }, el("span", { style: `width:${Math.round((s.confidence || 0) * 100)}%` })),
        el("span", { class: "reasons" }, (s.confidence_reasons || []).join(" · "))),
    );
  } else if (status === "no_approved_decision") {
    parts.push(el("div", { class: "ruling-main" }, stamp, el("div", { class: "value" }, "Nothing approved yet")));
    facts.push(
      ...fact("Proposed", ...(s.proposals || []).flatMap((m) => [el("span", {}, m.value), ...m.record_ids.map((id) => chip(id))])),
      ...fact("Suggested", ...(s.alternatives || []).flatMap((m) => [el("span", {}, m.value), ...m.record_ids.slice(0, 4).map((id) => chip(id))])),
      ...fact("Note", el("span", { class: "reasons" }, "Proposals and suggestions are not decisions. Precedent will not guess.")),
    );
  } else if (status === "conflict") {
    parts.push(el("div", { class: "ruling-main" }, stamp, el("div", { class: "value" }, "Approved records disagree")));
    facts.push(...fact("Approved", ...s.conflicts.flatMap((c) => [el("span", {}, c.value), el("span", { class: "reasons" }, day(c.decided_at)), chip(c.record_id)])),
      ...fact("Note", el("span", { class: "reasons" }, "Neither approval replaces the other. Ask the decision owner which stands.")));
  } else if (status === "access_denied") {
    parts.push(el("div", { class: "ruling-main" }, stamp, el("div", { class: "value" }, "Restricted")));
    facts.push(...fact("Note", el("span", { class: "reasons" },
      `${s.project_name || "This project"} is not open to ${s.role}. Nothing from it is shown, not even whether a decision exists.`)));
  } else if (status === "no_records") {
    parts.push(el("div", { class: "ruling-main" }, stamp, el("div", { class: "value" }, "Nothing on record")));
    facts.push(...fact("Note", el("span", { class: "reasons" }, `No record about ${s.project_name} existed on ${when(s.as_of)}.`)));
  } else {
    parts.push(el("div", { class: "ruling-main" }, stamp, el("div", { class: "value" }, "No answer")));
  }
  if (facts.length) parts.push(el("dl", { class: "facts" }, ...facts));

  const words = [];
  if (rewrite && rewrite.verified) {
    words.push(el("blockquote", { class: "prose rewritten" }, rewrite.text),
      el("p", { class: "verify ok" }, `Verified: every sentence was checked against the cited records (${rewrite.verifier}). Written by ${rewrite.model}.`));
  } else {
    if (prose) words.push(el("blockquote", { class: "prose" }, prose));
    if (rewrite) words.push(el("p", { class: "verify rejected" }, `Plain-English version withheld: ${rewrite.reason}. This is the cited answer.`));
  }
  if (words.length) parts.push(el("div", { class: "prose-wrap" }, ...words));
  target.replaceChildren(...parts);

  renderEvidence(s);
  renderDrift(s);
}

// ---------------------------------------------------------------- evidence profile

function hideInsights() {
  $("#evidence-card").hidden = true;
  $("#drift-card").hidden = true;
}

function renderEvidence(s) {
  const card = $("#evidence-card");
  const ev = s.evidence;
  if (!ev || !ev.total) { card.hidden = true; $("#evidence").replaceChildren(); return; }
  card.hidden = false;
  const topic = s.attribute || "value";
  const newest = ev.items[ev.items.length - 1];
  let sentence;
  if (s.status === "answered") {
    sentence = [`Of ${ev.total} records that state a ${topic}, `, el("b", {}, `only ${ev.reliable}`),
      ` ${ev.reliable === 1 ? "matches" : "match"} the decision in force. A search would have returned all ${ev.total}; the newest one ${STANDING[newest.standing].newest}.`];
  } else if (s.status === "conflict") {
    sentence = [`Of ${ev.total} records that state a ${topic}, none can be relied on alone: two approvals disagree.`];
  } else {
    sentence = [`Of ${ev.total} records that state a ${topic}, none is an approved decision. Nothing can be relied on yet.`];
  }
  const figure = el("div", { class: "ev-figure", "aria-hidden": "true" },
    el("span", { class: "num" }, String(ev.reliable)), el("span", { class: "den" }, `/ ${ev.total}`));
  const strip = el("ol", { class: "ev-strip", "aria-label": "Records that state a value, oldest first" },
    ...ev.items.map((i) => el("li", {},
      el("button", {
        type: "button", class: `ev st-${i.standing}`,
        title: `${i.record_id} · ${STANDING[i.standing].label} · ${i.value} · ${when(i.at)} · ${i.author_name}`,
        "aria-label": `${i.record_id}, ${STANDING[i.standing].label}: ${i.value}, ${when(i.at)}`,
        onclick: () => openRecord(i.record_id),
      },
      el("span", { class: "ev-id" }, `${i.record_id} · ${i.kind}`),
      el("span", { class: "ev-val" }, i.value),
      el("span", { class: "ev-when" }, `${day(i.at)} · ${i.author_name}`)))));
  const legend = el("ul", { class: "ev-legend" },
    ...STANDING_ORDER.filter((k) => ev.counts[k]).map((k) =>
      el("li", {}, el("i", { class: `sw st-${k}`, "aria-hidden": "true" }), el("span", {}, STANDING[k].label), el("b", {}, ev.counts[k]))));
  $("#evidence").replaceChildren(
    el("div", { class: "ev-lead" }, figure, el("p", {}, ...sentence)),
    strip, legend);
}

// ---------------------------------------------------------------- drift

function noticeText(s) {
  const replaced = [...new Set((s.history || []).filter((h) => h.superseded_by).map((h) => h.value))]
    .filter((v) => v !== s.value);
  const unapproved = [...new Set((s.drift || []).filter((d) => d.kind === "contradicts").map((d) => d.value))];
  let text = `${s.project_name}: the approved ${s.attribute} is ${s.value} (${s.sources[0]}, ${when(s.decided_at)})`;
  if (replaced.length) text += `, replacing ${replaced.join(" and ")}`;
  text += ".";
  if (s.rationale && !s.rationale.startsWith("initial approval")) text += ` Reason: ${s.rationale}.`;
  if (unapproved.length) text += ` ${unapproved.join(" and ")} ${unapproved.length === 1 ? "was" : "were"} never approved.`;
  return text;
}

function renderDrift(s) {
  const card = $("#drift-card");
  const items = s.drift || [];
  if (s.status !== "answered" || !items.length) { card.hidden = true; $("#drift").replaceChildren(); return; }
  card.hidden = false;
  const people = [...new Set(items.map((d) => d.author_name))];
  const lead = el("p", { class: "lead" },
    "After it was decided, ", el("b", {}, plural(people.length, "person", "people")), " wrote ",
    el("b", {}, plural(items.length, "record", "records")), " that still say something else.");
  const table = el("table", { class: "ledger" },
    el("thead", {}, el("tr", {}, el("th", {}, "Who"), el("th", {}, "Said"), el("th", {}, "When"), el("th", {}, "Record"))),
    el("tbody", {}, ...items.map((d) => el("tr", {},
      el("td", { class: "who" }, d.author_name),
      el("td", {},
        el("span", { class: d.kind === "repeats_replaced" ? "said-old" : "said-unapproved" }, d.value),
        el("span", { class: "tag" }, d.kind === "repeats_replaced" ? "replaced value" : "never approved")),
      el("td", {}, `${day(d.at)}, ${clock(d.at)}`, " ", el("span", { class: "gap" }, later(d.hours_after))),
      el("td", {}, chip(d.record_id))))));
  const text = noticeText(s);
  const copy = el("button", { type: "button", class: "ghost", onclick: async (e) => {
    const btn = e.currentTarget;
    try { await navigator.clipboard.writeText(text); btn.textContent = "Copied"; } catch { btn.textContent = "Select the text to copy"; }
    setTimeout(() => { btn.textContent = "Copy notice"; }, 1800);
  } }, "Copy notice");
  const notice = el("div", { class: "notice" },
    el("span", { class: "label" }, "Correction notice, generated from the record"),
    el("p", { class: "notice-text" }, text), copy,
    el("p", { class: "notice-to" }, `Send to: ${people.join(", ")}`));
  $("#drift").replaceChildren(lead, table, notice);
}

// ---------------------------------------------------------------- timeline

function renderTimeline() {
  const box = $("#timeline");
  if (!ui.accessible) {
    box.replaceChildren(el("p", { class: "locked-msg" }, `${ui.role} may not open this project, so no records are shown.`));
    return;
  }
  if (!ui.events.length) {
    box.replaceChildren(el("p", { class: "empty" }, "No dated records."));
    return;
  }
  const times = ui.events.map((e) => new Date(e.timestamp).getTime());
  const pad = 12 * 3600e3;
  const t0 = Math.min(...times) - pad;
  const t1 = Math.max(...times) + pad;
  const now = ui.asOf ? new Date(ui.asOf).getTime() : t1;
  const pct = (t) => `${(((t - t0) / (t1 - t0)) * 100).toFixed(3)}%`;

  // Markers closer than ~2% of the axis would overlap; nudge each one right of the last.
  const minGap = 0.022 * (t1 - t0);
  const lanes = LANES.map((label, i) => {
    const track = el("div", { class: "track" });
    let lastT = -Infinity;
    let nudge = 0;
    for (const e of ui.events) {
      const meta = ACT[e.act];
      if (!meta || meta.lane !== i) continue;
      const t = new Date(e.timestamp).getTime();
      nudge = t - lastT < minGap ? nudge + 23 : 0;
      lastT = t;
      track.append(el("button", {
        type: "button",
        class: `marker act-${e.act} ${t > now ? "future" : ""}`,
        style: `left:calc(${pct(t)} + ${nudge}px)`,
        title: `${e.record_id} · ${meta.label}${e.value ? ": " + e.value : ""} · ${when(e.timestamp)}`,
        "aria-label": `${e.record_id}, ${meta.label}, ${when(e.timestamp)}`,
        onclick: () => setAsOf(e.timestamp),
      }, meta.letter));
    }
    return el("div", { class: "lane" }, el("span", { class: "lane-label" }, label), track);
  });
  const cursorTrack = el("div", { class: "track cursor-track" },
    el("div", { class: "cursor", style: `left:${pct(Math.min(now, t1))}` }));
  const lanesBox = el("div", { class: "lanes" }, ...lanes, cursorTrack);

  const minutes = Math.round((t1 - t0) / 60e3);
  const slider = el("input", {
    type: "range", min: "0", max: String(minutes), step: "30",
    value: String(Math.round((Math.min(now, t1) - t0) / 60e3)),
    "aria-label": "As-of time",
  });
  slider.addEventListener("input", () => {
    ui.pinned = false;
    const t = new Date(t0 + Number(slider.value) * 60e3);
    const value = toLocalInput(t);
    ui.asOf = value;
    $("#asof").value = value;
    cursorTrack.firstChild.style.left = pct(t.getTime());
    for (const m of lanesBox.querySelectorAll(".marker")) {
      const id = m.getAttribute("aria-label").split(",")[0];
      const ev = ui.events.find((x) => x.record_id === id);
      m.classList.toggle("future", new Date(ev.timestamp).getTime() > t.getTime());
    }
    refreshState();
  });

  // Day ticks, thinned so labels never collide.
  const days = [];
  const first = new Date(t0); first.setHours(0, 0, 0, 0); first.setDate(first.getDate() + 1);
  for (let d = first; d.getTime() < t1; d = new Date(d.getTime() + 86400e3)) days.push(d.getTime());
  const room = Math.max(2, Math.floor(((box.clientWidth || 900) - 110) / 64));
  const every = Math.max(1, Math.ceil(days.length / room));
  const axis = el("div", { class: "axis", "aria-hidden": "true" },
    ...days.filter((_, i) => i % every === 0).map((t) => el("span", { style: `left:${pct(t)}` }, SHORT.format(new Date(t)))));

  const legend = el("div", { class: "legend" },
    ...Object.entries(ACT).map(([act, m]) => el("span", {}, el("i", { class: `act-${act}` }, m.letter), m.label)));

  box.replaceChildren(lanesBox, el("div", { class: "slider-row" }, slider), axis, legend);
}

// ---------------------------------------------------------------- compare roles

async function renderCompare(seq) {
  const box = $("#compare");
  if (!ui.project) return;
  if (seq !== undefined && seq !== latestRequest) return;
  // Only roles with equal or narrower access than the viewer: never show what a
  // more privileged role would see.
  let comparable = [];
  try {
    comparable = (await api(`/api/v1/roles?${query({ role: ui.role })}`)).map((r) => r.role);
  } catch { /* nothing to compare */ }
  const cards = await Promise.all(comparable.map(async (role) => {
    try {
      const s = await api(`/api/v1/projects/${encodeURIComponent(ui.project)}/state?${query({ role, as_of: ui.asOf })}`);
      return el("div", { class: "mini" },
        el("div", { class: "role" }, role === ui.role ? `${role} (you)` : role),
        el("span", { class: `badge ${s.status}` }, STATUS_LABEL[s.status] || s.status),
        el("div", { class: "mvalue" }, s.value || "No value"),
        el("div", { class: "meta" }, s.sources?.length ? `Sources: ${s.sources.join(", ")}` : "No sources shared"));
    } catch (err) {
      return el("div", { class: "mini" }, el("div", { class: "role" }, role), el("p", { class: "meta" }, err.message));
    }
  }));
  if (seq === undefined || seq === latestRequest) box.replaceChildren(...cards);
}

// ---------------------------------------------------------------- records

async function openRecord(id) {
  const body = $("#record-body");
  try {
    const r = await api(`/api/v1/records/${encodeURIComponent(id)}?${query({ role: ui.role })}`);
    body.replaceChildren(
      el("div", {}, el("p", { class: "record-id" }, `${r.record_id} · ${r.kind}`),
        el("h2", { class: "record-title" }, r.title || `${r.kind[0].toUpperCase()}${r.kind.slice(1)} ${r.record_id}`)),
      el("p", { class: "record-text" }, r.text),
      el("dl", { class: "kv" },
        ...[["Project", r.project_id], ["Time", when(r.timestamp)], ["Author", r.author_id],
          ["Status", r.status || "none"], ["Visibility", r.visibility]].flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)])),
    );
  } catch (err) {
    body.replaceChildren(el("p", { class: "record-id" }, id),
      el("p", { class: "empty" }, err.status === 404 ? `Not available to ${ui.role}.` : err.message));
  }
  $("#record-dialog").showModal();
}

// ---------------------------------------------------------------- ask

async function onAsk(event) {
  event.preventDefault();
  const question = $("#question").value.trim();
  if (!question) return;
  const note = $("#parse-note");
  const button = $("#ask-form button[type=submit]");
  button.disabled = true;
  try {
    const res = await api("/api/v1/ask", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ question, role: ui.role, as_of: ui.asOf || null, rewrite: $("#rewrite").checked }),
    });
    note.hidden = !(res.parsed?.notes?.length);
    note.textContent = (res.parsed?.notes || []).join(" · ");
    if (res.state) {
      if (res.parsed?.as_of && !ui.asOf) { ui.asOf = res.parsed.as_of; $("#asof").value = ui.asOf; }
      ui.pinned = false;
      await selectProject(res.state.project_id, { keepTime: true });
      ui.pinned = true;
      renderAnswer(res.state, res.answer, res.rewrite);
    } else {
      // Not a question about one decision: fall back to honest search over the same words.
      hideInsights();
      renderAnswer({ status: res.status }, res.answer);
      await runSearch(question, { fallback: true });
    }
  } catch (err) {
    showError($("#answer"), err);
  } finally {
    button.disabled = false;
  }
}

// ---------------------------------------------------------------- honest search

let latestSearch = 0;

async function runSearch(text, { fallback = false } = {}) {
  const q = (text ?? $("#question").value).trim();
  if (!q) return;
  const seq = ++latestSearch;
  try {
    const r = await api(`/api/v1/search?${query({ q, role: ui.role, as_of: ui.asOf, limit: 12 })}`);
    if (seq !== latestSearch) return;
    ui.pinned = true;  // keep results on screen until project, role or time changes
    renderSearch(r, fallback);
  } catch (err) {
    if (seq === latestSearch) showError($("#answer"), err);
  }
}

function hitRow(h) {
  const label = h.standing ? HIT_LABEL[h.standing] : "Context";
  return el("li", { class: `hit h-${h.standing || "none"}` },
    el("span", { class: `hit-label h-${h.standing || "none"}` }, label),
    el("div", { class: "hit-main" },
      el("p", { class: "hit-meta" }, chip(h.record_id), `${h.kind} · ${h.project_name} · ${when(h.timestamp)}${h.author_name ? " · " + h.author_name : ""}`),
      h.value ? el("p", { class: "hit-value" }, h.value) : null,
      el("p", { class: "hit-text" }, h.text)));
}

function renderSearch(r, fallback) {
  hideInsights();
  const target = $("#answer");
  target.classList.add("dim");
  const parts = fallback ? [...target.children] : [];
  if (!fallback) {
    parts.push(el("div", { class: "ruling-head" },
      el("p", { class: "eyebrow meta" }, `Search · ${r.query}`),
      el("p", { class: "context" }, `as of ${when(r.as_of)} · reading as ${r.role}`)));
  }
  const box = el("section", { class: "search" });
  if (!r.hits.length) {
    box.append(el("p", { class: "lead" }, `No record you may read matches “${r.query}”.`));
  } else {
    box.append(el("p", { class: "lead" },
      fallback ? "Closest records you may read. " : "",
      `${plural(r.hits.length, "record matches", "records match")}; `,
      el("b", {}, `${r.reliable} can be relied on`), "."));
    if (r.decisions.length) {
      box.append(el("ul", { class: "in-force" }, ...r.decisions.map((d) => el("li", {},
        el("span", { class: "eyebrow" }, `${d.project_name} · ${d.attribute}`),
        d.value ? el("b", {}, d.value) : el("span", { class: "reasons" }, STATUS_LABEL[d.status] || d.status),
        d.record_id ? chip(d.record_id, "primary") : null,
        el("button", { type: "button", class: "link", onclick: () => { ui.pinned = false; selectProject(d.project_id, { keepTime: true }); } }, "Open decision")))));
    }
    box.append(el("ol", { class: "hits" }, ...r.hits.map(hitRow)));
  }
  parts.push(box);
  target.replaceChildren(...parts);
}

// ---------------------------------------------------------------- catch up

let latestCatchUp = 0;

async function openCatchUp() {
  if (!ui.since) {
    try { ui.span = await api(`/api/v1/span?${query({ role: ui.role })}`); } catch { ui.span = null; }
    if (ui.span?.first) {
      // A default absence: from three days after the first record, for five days.
      const from = new Date(ui.span.first); from.setHours(0, 0, 0, 0); from.setDate(from.getDate() + 3);
      const back = new Date(from); back.setDate(back.getDate() + 5);
      ui.since = toLocalInput(from);
      ui.back = toLocalInput(back);
      $("#since").value = ui.since;
      $("#back").value = ui.back;
    }
  }
  await loadCatchUp();
}

async function loadCatchUp() {
  const box = $("#catchup");
  if (!ui.since) {
    box.replaceChildren(el("p", { class: "empty" }, `${ui.role} may not read any records, so there is nothing to catch up on.`));
    return;
  }
  const seq = ++latestCatchUp;
  try {
    const c = await api(`/api/v1/changes?${query({ role: ui.role, since: ui.since, until: ui.back })}`);
    if (seq === latestCatchUp) renderCatchUp(c);
  } catch (err) {
    if (seq === latestCatchUp) showError(box, err);
  }
}

async function openProjectAt(projectId, asOf) {
  ui.asOf = asOf || "";
  $("#asof").value = ui.asOf;
  ui.pinned = false;
  setView("decisions");
  await selectProject(projectId, { keepTime: true });
}

function cuEntry(x, until) {
  const none = (st) => ({ no_records: "no records yet", conflict: "conflicting approvals" }[st] || "nothing approved");
  const before = x.before.value ? el("s", { class: "was" }, x.before.value) : el("span", { class: "was none" }, none(x.before.status));
  const after = x.after.value ? el("b", { class: "now" }, x.after.value) : el("span", { class: "now none" }, none(x.after.status));
  const steps = x.steps.length > 1
    ? el("p", { class: "cu-steps" }, "Approved meanwhile:",
      ...x.steps.flatMap((st, i) => [i ? "then" : null, el("span", {}, st.value), chip(st.record_id)]))
    : null;
  const why = x.after.rationale && x.after.value && !x.after.rationale.startsWith("initial approval")
    ? el("p", { class: "cu-why" }, `Why: ${x.after.rationale}`, ...(x.after.rationale_sources || []).slice(0, 1).map((id) => chip(id)))
    : null;
  const people = new Set(x.drift.map((d) => d.author_name));
  const flags = [
    x.drift.length && `${plural(x.drift.length, "later record", "later records")} from ${plural(people.size, "person", "people")} still contradict it`,
    x.new_questions.length && plural(x.new_questions.length, "new question", "new questions"),
  ].filter(Boolean);
  return el("li", { class: `cu-entry k-${x.kind}` },
    el("div", { class: "cu-when" }, x.at ? [el("span", {}, day(x.at)), el("span", {}, clock(x.at))] : el("span", {}, "ongoing")),
    el("div", { class: "cu-main" },
      el("h3", {},
        el("button", { type: "button", class: "link", onclick: () => openProjectAt(x.project_id, until) }, x.project_name),
        el("span", { class: "cu-attr" }, `${x.project_id} · ${x.attribute}`)),
      el("p", { class: "cu-change" }, before, el("span", { class: "arrow", "aria-hidden": "true" }, "→"), after,
        el("span", { class: `badge k-${x.kind}` }, CHANGE_LABEL[x.kind] || x.kind)),
      steps, why,
      flags.length ? el("p", { class: "cu-flags" }, flags.join(" · ")) : null));
}

function renderCatchUp(c) {
  const until = ui.back || "";
  const parts = [
    el("header", { class: "sheet-head" },
      el("h2", {}, "While you were away"),
      el("p", { class: "hint" }, `${when(c.since)} to ${ui.back ? when(c.until) : "now"} · reading as ${c.role}`)),
    el("p", { class: "cu-summary" },
      el("span", {}, el("b", {}, String(c.changes.length)), c.changes.length === 1 ? "decision changed or made" : "decisions changed or made"),
      el("span", {}, el("b", {}, String(c.unchanged.length)), "unchanged"),
      c.not_visible ? el("span", {}, el("b", {}, String(c.not_visible)), c.not_visible === 1 ? "project you cannot open" : "projects you cannot open") : null),
  ];
  if (c.changes.length) {
    parts.push(el("ol", { class: "cu-list" }, ...c.changes.map((x) => cuEntry(x, until))));
  } else {
    parts.push(el("p", { class: "empty" }, c.unchanged.length
      ? "Nothing changed in the decisions you can read."
      : `${c.role} may not open any project, so there is nothing to compare.`));
  }
  if (c.unchanged.length) {
    parts.push(el("details", { class: "unchanged" },
      el("summary", {}, `Unchanged (${c.unchanged.length})`),
      el("ul", {}, ...c.unchanged.map((u) => el("li", {}, `${u.project_name}, ${u.attribute}: `, el("b", {}, u.value || STATUS_LABEL[u.status]))))));
  }
  $("#catchup").replaceChildren(...parts);
}

// ---------------------------------------------------------------- handover

async function loadPeople() {
  const list = $("#people");
  try {
    const people = await api(`/api/v1/people?${query({ role: ui.role })}`);
    list.replaceChildren(...people.map((p) =>
      el("li", {}, el("button", {
        type: "button", "aria-current": String(p.person_id === ui.person),
        onclick: () => selectPerson(p.person_id),
      },
      el("span", { class: "pname" }, p.name),
      el("span", { class: "pid" }, p.person_id),
      el("span", { class: "pattr" }, `${p.team} · ${p.role}`)))));
  } catch (err) {
    showError(list, err);
  }
}

let latestHandover = 0;

async function selectPerson(personId) {
  ui.person = personId;
  for (const b of document.querySelectorAll("#people button")) {
    b.setAttribute("aria-current", String(b.querySelector(".pid")?.textContent === personId));
  }
  const seq = ++latestHandover;
  const box = $("#handover");
  try {
    const h = await api(`/api/v1/people/${encodeURIComponent(personId)}/handover?${query({ role: ui.role, as_of: ui.asOf })}`);
    if (seq === latestHandover) renderHandover(h);
  } catch (err) {
    if (seq === latestHandover) showError(box, err);
  }
}

function hoSection(title, items, stateFor) {
  if (!items.length) return null;
  return el("div", { class: "ho-section" }, el("h3", {}, `${title} (${items.length})`),
    ...items.map((i) => el("div", { class: "ho-row" },
      chip(i.record_id),
      el("div", {}, i.summary, el("div", { class: "proj" }, `${i.project_name} (${i.project_id})${i.timestamp ? " · " + when(i.timestamp) : ""}`)),
      stateFor ? stateFor(i) : null)));
}

function renderHandover(h) {
  const openQ = h.questions.filter((q) => q.status === "open").length;
  const parts = [
    el("div", { class: "ho-head" },
      el("div", {},
        el("p", { class: "eyebrow" }, `Handover pack · ${h.team} · ${h.role}`),
        el("div", { class: "ho-name" }, `${h.person_name} (${h.person_id})`),
        el("p", { class: "ho-sub" }, `as of ${when(h.as_of)} · reading as ${h.viewer_role} · only records you may read are included`))),
    el("div", { class: "ho-stats" },
      el("div", { class: `stat ${h.attention_count ? "attn" : ""}` }, el("b", {}, h.attention_count), "need attention"),
      el("div", { class: "stat" }, el("b", {}, h.decisions.length), "decisions made"),
      el("div", { class: "stat" }, el("b", {}, h.open_tasks.length), "open tasks"),
      el("div", { class: "stat" }, el("b", {}, openQ), "open questions")),
  ];
  if (h.sole_decision_owner_of.length) {
    parts.push(el("div", { class: "ho-alert" },
      el("h3", {}, "Knowledge that leaves with them"),
      el("p", {}, `Authored every approved decision on: ${h.sole_decision_owner_of.join(", ")}. Brief a successor on these first.`)));
  }
  parts.push(
    hoSection("Open tasks to reassign", h.open_tasks, (i) => el("span", { class: "state warn" }, i.status)),
    hoSection("Decisions they made", h.decisions, (i) => el("span", { class: `state ${i.status === "in force" ? "good" : ""}` }, i.status)),
    hoSection("Questions they asked", h.questions, (i) => el("span", { class: `state ${i.status === "open" ? "warn" : "good"}` }, i.status)),
    hoSection("Ideas never approved (do not treat as decided)", h.unapproved_ideas, null),
    hoSection("Outdated values they repeated", h.outdated_repeats, null),
    hoSection("Meetings they chaired", h.meetings_chaired, null),
  );
  if (!h.decisions.length && !h.open_tasks.length && !h.questions.length && !h.unapproved_ideas.length) {
    parts.push(el("p", { class: "empty" }, "Nothing from this person is visible to your role."));
  }
  $("#handover").replaceChildren(...parts.filter(Boolean));
}

// ---------------------------------------------------------------- start

// The entry screen's matrix: every record in the released dataset that states a decision
// value, one column per project, oldest first, as measured by the ledger (Manager view, now).
// F = the decision in force, a = agrees, r = contradicted the decision after it was made,
// x/o/u = replaced, outdated, never approved. Counts: 40 right, 80 drift, 240 in all.
const MATRIX = [
  "oxouFarrrrrr", "oxuuoooFarrr", "ooxouoFarrrr", "oxuooFarrrrr", "ouxoooFarrrr",
  "ouxuoouFarrr", "ooxoouuFrarr", "oxouuuFarrrr", "ouxouoFarrrr", "ouxoFarrrrrr",
  "oouxooouFarr", "oouxooFarrrr", "oooxouuFarrr", "ouoxoFarrrrr", "ouxouoFarrrr",
  "oxoouFarrrrr", "oxouuFarrrrr", "ooxoouFarrrr", "ouxouoFarrrr", "ouxuooouFarr",
];

function renderMatrix() {
  const kind = { F: "k-now", a: "k-right", r: "k-drift" };
  $("#matrix").replaceChildren(...MATRIX.map((col, c) =>
    el("div", { class: "mcol" }, ...[...col].map((k, r) =>
      el("span", { class: `cell ${kind[k] || "k-noise"}`, style: `animation-delay:${(c * 45 + r * 30) / 1000}s` })))));
}

// ---------------------------------------------------------------- the workbook on the entry screen

// Row counts of the released workbook (public facts about the dataset, also on the slides).
// Rows themselves always come from the API, through the reader's access view.
const RELEASED = { Documents: 100, Messages: 500, Meetings: 20, Tasks: 50 };
const wb = { role: "Staff", sheet: "Documents", project: "", find: "", cache: {} };

async function loadWorkbook() {
  if (!wb.cache[wb.role]) {
    try {
      wb.cache[wb.role] = await api(`/api/v1/workbook?${query({ role: wb.role })}`);
    } catch (err) {
      $("#wb-status").textContent = `Could not load the workbook: ${err.message}`;
      return;
    }
  }
  renderWorkbook();
}

function renderWorkbook() {
  const data = wb.cache[wb.role];
  if (!data) return;
  $("#wb-roles").replaceChildren(...ROLES.map((r) =>
    el("button", { type: "button", role: "radio", "aria-checked": String(r === wb.role), tabindex: r === wb.role ? "0" : "-1", onclick: () => { wb.role = r; loadWorkbook(); } }, r)));
  $("#wb-tabs").replaceChildren(...data.sheets.map((s) =>
    el("button", { type: "button", role: "tab", "aria-selected": String(s.name === wb.sheet), tabindex: s.name === wb.sheet ? "0" : "-1", "aria-controls": "wb-sheet", onclick: () => { wb.sheet = s.name; renderWorkbook(); } },
      s.name.replace("_", " "), el("span", { class: "wb-n" }, s.rows.length))));
  const projects = data.sheets.find((s) => s.name === "Projects").rows;
  const select = $("#wb-project");
  if (select.options.length === 1) {
    for (const [pid, name] of projects) select.append(el("option", { value: pid }, `${pid} · ${name}`));
  }
  select.value = wb.project;

  const sheet = data.sheets.find((s) => s.name === wb.sheet);
  const pcol = sheet.columns.indexOf("project_id");
  const needle = wb.find.trim().toLowerCase();
  const rows = sheet.rows.filter((row) =>
    (!wb.project || pcol < 0 || row[pcol] === wb.project) &&
    (!needle || row.some((v) => String(v ?? "").toLowerCase().includes(needle))));
  const wide = new Set(["body", "transcript_excerpt"]);
  $("#wb-table thead").replaceChildren(el("tr", {}, ...sheet.columns.map((c) => el("th", { scope: "col" }, c))));
  $("#wb-table tbody").replaceChildren(...rows.map((row) => el("tr", {}, ...row.map((v, i) => {
    const col = sheet.columns[i];
    const text = v ?? "";
    const cls = wide.has(col) ? "wide"
      : col === "status" || col === "visibility" || col === "can_open" ? `tag t-${String(text).toLowerCase().replace(/[^a-z]/g, "")}` : "";
    return el("td", { class: cls }, text);
  }))));
  if (!rows.length) {
    $("#wb-table tbody").append(el("tr", {}, el("td", { class: "wb-empty", colspan: sheet.columns.length },
      sheet.rows.length ? "No rows match the filter." : `${data.role} may read no rows on this sheet.`)));
  }
  $("#wb-sheet").scrollTop = 0;

  const total = RELEASED[sheet.name];
  const parts = [`${data.role} · ${sheet.name.replace("_", " ")}`];
  parts.push(total ? `${sheet.rows.length} of the ${total} rows in the released workbook` : `${sheet.rows.length} rows`);
  if (total && sheet.rows.length < total) parts.push(`the other ${total - sheet.rows.length} are outside what ${data.role} may read`);
  if (rows.length !== sheet.rows.length) parts.push(`${rows.length} match the filter`);
  $("#wb-status").textContent = parts.join(" · ");
}

// Export what is on screen: the current reader's rows for this sheet, as CSV.
function exportSheet() {
  const data = wb.cache[wb.role];
  if (!data) return;
  const sheet = data.sheets.find((s) => s.name === wb.sheet);
  const cell = (v) => `"${String(v ?? "").replaceAll('"', '""')}"`;
  const csv = [sheet.columns, ...sheet.rows].map((row) => row.map(cell).join(",")).join("\r\n");
  // A byte-order mark so Excel opens the UTF-8 file with the right characters.
  const url = URL.createObjectURL(new Blob(["\uFEFF" + csv], { type: "text/csv;charset=utf-8" }));
  const a = el("a", { href: url, download: `PS01_${sheet.name}_${data.role}.csv` });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function initWorkbook() {
  $("#wb-export").addEventListener("click", exportSheet);
  $("#wb-project").addEventListener("change", (e) => { wb.project = e.target.value; renderWorkbook(); });
  $("#wb-find").addEventListener("input", debounce((e) => { wb.find = e.target.value; renderWorkbook(); }, 150));
  $("#wb-atlas").addEventListener("click", () => {
    Object.assign(wb, { role: "Staff", sheet: "Documents", project: "P001", find: "" });
    $("#wb-find").value = "";
    loadWorkbook();
  });
  arrowKeys($("#wb-roles"), "[role=radio]", (b) => { wb.role = b.textContent; loadWorkbook(); });
  arrowKeys($("#wb-tabs"), "[role=tab]", (b) => { wb.sheet = b.firstChild.textContent.replace(" ", "_"); renderWorkbook(); });
  loadWorkbook();
}

function storedRole() {
  try {
    const fromUrl = new URLSearchParams(location.search).get("role");
    const r = fromUrl || sessionStorage.getItem("precedent.role");
    return ROLES.find((x) => x.toLowerCase() === (r || "").toLowerCase()) || null;
  } catch { return null; }
}

function showGate() {
  $("#gate").hidden = false;
  $("#app").setAttribute("aria-hidden", "true");
  $("#gate .role-card")?.focus({ preventScroll: true });
}

async function enter(role) {
  try { sessionStorage.setItem("precedent.role", role); } catch { /* private mode: fine */ }
  $("#gate").hidden = true;
  $("#app").removeAttribute("aria-hidden");
  ui.project = null;
  await setRole(role);
  const first = ui.projects.find((p) => p.accessible) || ui.projects[0];
  if (first) await selectProject(first.project_id);
}

// Hosted without the models (e.g. a serverless deployment): say so, and do not offer a rewrite
// that would always be withheld.
async function describeMode() {
  try {
    const r = await api("/ready");
    const models = r.question_parser === "ready" && r.answer_verifier === "ready";
    $("#mode-note").textContent =
      `${r.backend === "postgres" ? "PostgreSQL · row-level security" : "Workbook backend · access enforced in the app"}` +
      ` · ${models ? "models loaded" : "rules only (models run in the local build)"}`;
    if (r.answer_verifier !== "ready" && r.answer_verifier !== "loading") {
      // Still clickable: the answer then says exactly why the rewrite was withheld.
      $("#rewrite-toggle").classList.add("off");
      $("#rewrite-toggle").title = "The verified rewrite needs the local models (HHEM-2.1 and Qwen3); this deployment runs without them.";
    }
  } catch { /* informational only */ }
}

document.addEventListener("DOMContentLoaded", async () => {
  renderMatrix();
  initWorkbook();
  renderRoles();
  for (const b of document.querySelectorAll("#gate .role-card")) b.addEventListener("click", () => enter(b.dataset.role));
  $("#home").addEventListener("click", showGate);
  describeMode();
  $("#asof").addEventListener("change", (e) => setAsOf(e.target.value));
  $("#asof-now").addEventListener("click", () => setAsOf(""));
  $("#ask-form").addEventListener("submit", onAsk);
  $("#search-btn").addEventListener("click", () => runSearch());
  for (const v of ["decisions", "catchup", "handover"]) $(`#tab-${v}`).addEventListener("click", () => setView(v));
  arrowKeys($(".views"), "[role=tab]", (b) => setView(b.id.slice(4)));
  arrowKeys($("#roles"), "[role=radio]", (b) => setRole(b.textContent));
  $("#since").addEventListener("change", (e) => { ui.since = e.target.value; loadCatchUp(); });
  $("#back").addEventListener("change", (e) => { ui.back = e.target.value; loadCatchUp(); });
  $("#catchup-form").addEventListener("submit", (e) => e.preventDefault());
  const role = storedRole();
  if (role) await enter(role);
  else showGate();
});
