"use strict";

// Precedent web UI. No dependencies. Every string from the API is rendered as text,
// never as HTML, because record contents are untrusted data.

const ROLES = ["External", "Staff", "Manager"];
const STATUS_LABEL = {
  answered: "Approved decision",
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
  stale: { letter: "S", label: "Stale echo", lane: 1 },
  question: { letter: "?", label: "Question", lane: 2 },
  pointer: { letter: "→", label: "Evidence pointer", lane: 2 },
};
const LANES = ["Decisions", "Noise", "Questions"];

const ui = { role: "Staff", asOf: "", project: null, projects: [], events: [], view: "decisions", person: null };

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
    if (c === null || c === undefined || c === false) continue;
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
    const err = new Error(typeof body.detail === "string" ? body.detail : res.statusText);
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
const fmt = (iso) => (iso ? iso.replace("T", " ") : "");
function debounce(fn, ms) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

function showError(target, err) {
  target.replaceChildren(el("p", { class: "empty" }, `Could not load: ${err.message}`));
}

// ---------------------------------------------------------------- controls

function renderRoles() {
  const box = $("#roles");
  box.replaceChildren(
    ...ROLES.map((r) =>
      el("button", {
        type: "button", role: "radio", "aria-checked": String(r === ui.role),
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
}

function setAsOf(value, { fromSlider = false } = {}) {
  ui.pinned = false;
  ui.asOf = value;
  $("#asof").value = value;
  if (!fromSlider) renderTimeline();
  refreshState();
  if (ui.view === "handover" && ui.person) selectPerson(ui.person);
}

// ---------------------------------------------------------------- projects

async function loadProjects() {
  const list = $("#projects");
  try {
    ui.projects = await api(`/api/v1/projects?${query({ role: ui.role })}`);
  } catch (err) {
    showError(list, err);
    return;
  }
  list.replaceChildren(
    ...ui.projects.map((p) =>
      el("li", {},
        el("button", {
          type: "button", class: p.accessible ? "" : "locked",
          "aria-current": String(p.project_id === ui.project),
          onclick: () => { ui.pinned = false; selectProject(p.project_id); },
        },
        el("span", { class: "pname" }, p.accessible ? "" : "🔒 ", p.name),
        el("span", { class: "pid" }, p.project_id),
        el("span", { class: "pattr" }, p.accessible ? p.attributes.join(", ") : "no access as " + ui.role)),
      )),
  );
}

async function selectProject(projectId, { keepTime = false } = {}) {
  if (projectId !== ui.project) {
    // Never leave the previous project's answer on screen while the new one loads.
    $("#answer").replaceChildren(el("p", { class: "empty" }, "Loading…"));
    $("#compare").replaceChildren();
  }
  ui.project = projectId;
  for (const b of document.querySelectorAll(".project-list button")) {
    b.setAttribute("aria-current", String(b.querySelector(".pid")?.textContent === projectId));
  }
  try {
    const data = await api(`/api/v1/projects/${encodeURIComponent(projectId)}/events?${query({ role: ui.role })}`);
    ui.events = data.accessible ? data.events : [];
    ui.accessible = data.accessible;
  } catch (err) {
    ui.events = [];
    ui.accessible = false;
  }
  if (!keepTime) ui.asOf = $("#asof").value;
  $("#timeline-card").hidden = false;
  $("#compare-card").hidden = false;
  renderTimeline();
  await refreshState();
}

// ---------------------------------------------------------------- answer

// Only the newest request may render. While the slider is dragged, responses can arrive
// out of order; an older answer must never overwrite a newer one.
let latestRequest = 0;

const refreshState = debounce(async () => {
  if (!ui.project) return;
  const seq = ++latestRequest;
  const target = $("#answer");
  try {
    const s = await api(
      `/api/v1/projects/${encodeURIComponent(ui.project)}/state?${query({ role: ui.role, as_of: ui.asOf })}`,
    );
    if (seq !== latestRequest) return;
    // An answer the user just asked for (possibly with a verified rewrite) stays on screen
    // until they change project, role or time; background refreshes must not replace it.
    if (!ui.pinned) renderAnswer(s, s.answer);
  } catch (err) {
    if (seq === latestRequest && !ui.pinned) showError(target, err);
  }
  renderCompare(seq);
}, 90);

function chip(id, cls = "") {
  return el("button", { type: "button", class: `chip ${cls}`, onclick: () => openRecord(id), title: "Open record" }, id);
}

function mentionBlock(title, items, cls) {
  if (!items || !items.length) return null;
  return el("div", {},
    el("h3", {}, title),
    ...items.map((m) =>
      el("div", { class: `mention ${cls}` },
        el("div", { class: "mval" }, m.value),
        el("div", { class: "chips" }, ...m.record_ids.map((id) => chip(id))))),
  );
}

function renderAnswer(s, prose, rewrite) {
  const target = $("#answer");
  const status = s.status || "not_understood";
  const head = el("div", { class: "answer-head" },
    el("span", { class: `badge ${status}` }, STATUS_LABEL[status] || status),
    el("span", { class: "meta" },
      [s.project_name && `${s.project_name} (${s.project_id})`, s.as_of && `as of ${fmt(s.as_of)}`, s.role && `viewing as ${s.role}`]
        .filter(Boolean).join(" · ")));

  const body = [];
  if (status === "answered") {
    body.push(
      el("div", { class: "attr" }, `Approved ${s.attribute}`),
      el("div", { class: "value" }, s.value),
      el("div", { class: "meta" }, `Decided ${fmt(s.decided_at)}`),
    );
    if (s.rationale) body.push(el("p", { class: "rationale" }, el("strong", {}, "Why: "), s.rationale));
  } else if (status === "conflict") {
    body.push(el("div", { class: "value" }, "Records disagree"));
    body.push(el("div", { class: "chips" }, ...s.conflicts.map((c) => chip(c.record_id))));
  } else if (status === "no_approved_decision") {
    body.push(el("div", { class: "value" }, "Nothing approved yet"));
  }
  if (rewrite && rewrite.verified) {
    body.push(el("p", { class: "prose" }, rewrite.text));
    body.push(el("p", { class: "verify ok" },
      `✓ Every sentence verified against the sources (${rewrite.verifier}). `,
      el("span", { class: "meta" }, `Rewritten by ${rewrite.model}.`)));
  } else {
    if (prose) body.push(el("p", { class: "prose" }, prose));
    if (rewrite) {
      body.push(el("p", { class: "verify rejected" },
        `Plain-English rewrite not shown: ${rewrite.reason}. This is the cited answer.`));
    }
  }

  const evidence = [];
  if (s.sources?.length) {
    evidence.push(el("div", {}, el("h3", {}, "Sources"),
      el("div", { class: "chips" }, ...s.sources.map((id) => chip(id, "primary")))));
  }
  if (s.superseded_sources?.length) {
    evidence.push(el("div", {}, el("h3", {}, "Superseded"),
      el("div", { class: "chips" }, ...s.superseded_sources.map((id) => chip(id, "old")))));
  }
  evidence.push(mentionBlock("Not approved, do not act on", s.alternatives, "alt"));
  evidence.push(mentionBlock("Outdated values still repeated", s.stale, "stale"));
  evidence.push(mentionBlock("Pending proposals", s.proposals, ""));
  if (s.open_tasks?.length || s.open_questions?.length) {
    evidence.push(el("div", {}, el("h3", {}, "Still needs attention"),
      el("div", { class: "chips" }, ...s.open_tasks.map((id) => chip(id)), ...s.open_questions.slice(0, 6).map((id) => chip(id)))));
  }
  const ev = evidence.filter(Boolean);

  const conf = status === "answered" || status === "conflict"
    ? el("div", { class: "confidence" },
        el("span", { class: "meta" }, `Confidence ${Math.round((s.confidence || 0) * 100)}%`),
        el("span", { class: `meter ${s.confidence < 0.6 ? "low" : ""}` },
          el("span", { style: `width:${Math.round((s.confidence || 0) * 100)}%` })),
        el("span", { class: "meta" }, (s.confidence_reasons || []).join(" · ")))
    : null;

  const parts = [head, ...body, ev.length ? el("div", { class: "evidence" }, ...ev) : null, conf];
  target.replaceChildren(...parts.filter(Boolean)); // replaceChildren would print "null"
}

// ---------------------------------------------------------------- timeline

function renderTimeline() {
  const box = $("#timeline");
  if (!ui.accessible) {
    box.replaceChildren(el("p", { class: "locked-msg" }, `🔒 ${ui.role} may not open this project, so no records are shown.`));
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
      nudge = t - lastT < minGap ? nudge + 24 : 0;
      lastT = t;
      track.append(el("button", {
        type: "button",
        class: `marker act-${e.act} ${t > now ? "future" : ""}`,
        style: `left:calc(${pct(t)} + ${nudge}px)`,
        title: `${e.record_id} · ${meta.label}${e.value ? ": " + e.value : ""} · ${fmt(e.timestamp)}`,
        "aria-label": `${e.record_id}, ${meta.label}, ${fmt(e.timestamp)}`,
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

  const legend = el("div", { class: "legend" },
    ...Object.entries(ACT).map(([act, m]) => el("span", {}, el("i", { class: `act-${act}` }, m.letter), m.label)));

  box.replaceChildren(
    lanesBox,
    el("div", { class: "slider-row" }, slider),
    el("div", { class: "axis" }, el("span", {}, fmt(toLocalInput(new Date(t0)))), el("span", {}, fmt(toLocalInput(new Date(t1))))),
    legend,
  );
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
  } catch { /* fall through with nothing to compare */ }
  const cards = await Promise.all(comparable.map(async (role) => {
    try {
      const s = await api(`/api/v1/projects/${encodeURIComponent(ui.project)}/state?${query({ role, as_of: ui.asOf })}`);
      return el("div", { class: "mini" },
        el("div", { class: "role" }, role),
        el("span", { class: `badge ${s.status}` }, STATUS_LABEL[s.status] || s.status),
        el("div", { class: "mvalue" }, s.value || "—"),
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
      el("h2", { class: "card-title" }, `${r.record_id}${r.title ? " · " + r.title : ""}`),
      el("p", { class: "record-text" }, r.text),
      el("dl", { class: "kv" },
        ...[["Kind", r.kind], ["Project", r.project_id], ["Time", fmt(r.timestamp)], ["Author", r.author_id],
          ["Status", r.status || "—"], ["Visibility", r.visibility]].flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)])),
    );
  } catch (err) {
    body.replaceChildren(el("h2", { class: "card-title" }, id),
      el("p", { class: "meta" }, err.status === 404 ? `Not available to ${ui.role}.` : err.message));
  }
  $("#record-dialog").showModal();
}

// ---------------------------------------------------------------- ask

async function onAsk(event) {
  event.preventDefault();
  const question = $("#question").value.trim();
  if (!question) return;
  const note = $("#parse-note");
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
      renderAnswer({ status: res.status }, res.answer);
    }
  } catch (err) {
    showError($("#answer"), err);
  }
}

// ---------------------------------------------------------------- handover

function setView(view) {
  ui.view = view;
  $("#tab-decisions").setAttribute("aria-selected", String(view === "decisions"));
  $("#tab-handover").setAttribute("aria-selected", String(view === "handover"));
  $("#nav-decisions").hidden = view !== "decisions";
  $("#nav-handover").hidden = view !== "handover";
  $("#view-decisions").hidden = view !== "decisions";
  $("#view-handover").hidden = view !== "handover";
  if (view === "handover" && !$("#people").children.length) loadPeople();
}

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

function hoSection(title, items, tagFor) {
  if (!items.length) return null;
  return el("div", { class: "ho-section" }, el("h3", {}, `${title} (${items.length})`),
    ...items.map((i) => el("div", { class: "ho-row" },
      chip(i.record_id),
      el("div", {}, i.summary, el("div", { class: "proj" }, `${i.project_name} (${i.project_id})${i.timestamp ? " · " + fmt(i.timestamp) : ""}`)),
      tagFor ? tagFor(i) : null)));
}

function renderHandover(h) {
  const openQ = h.questions.filter((q) => q.status === "open").length;
  const box = $("#handover");
  const parts = [
    el("div", { class: "ho-head" },
      el("div", {},
        el("div", { class: "meta" }, `Handover pack · ${h.team} · ${h.role}`),
        el("div", { class: "ho-name" }, `${h.person_name} (${h.person_id})`),
        el("div", { class: "meta" }, `as of ${fmt(h.as_of)} · viewing as ${h.viewer_role} · only records you may read are included`))),
    el("div", { class: "ho-stats" },
      el("div", { class: `stat ${h.attention_count ? "attn" : ""}` }, el("b", {}, h.attention_count), "need attention"),
      el("div", { class: "stat" }, el("b", {}, h.decisions.length), "decisions made"),
      el("div", { class: "stat" }, el("b", {}, h.open_tasks.length), "open tasks"),
      el("div", { class: "stat" }, el("b", {}, openQ), "open questions")),
  ];
  if (h.sole_decision_owner_of.length) {
    parts.push(el("div", { class: "ho-section" },
      el("h3", {}, "Knowledge that leaves with them"),
      el("p", {}, `Authored every approved decision on: ${h.sole_decision_owner_of.join(", ")}. Brief a successor on these first.`)));
  }
  parts.push(
    hoSection("Open tasks to reassign", h.open_tasks, (i) => el("span", { class: "tag warn" }, i.status)),
    hoSection("Decisions they made", h.decisions, (i) => el("span", { class: `tag ${i.status === "in force" ? "good" : ""}` }, i.status)),
    hoSection("Questions they asked", h.questions, (i) => el("span", { class: `tag ${i.status === "open" ? "warn" : "good"}` }, i.status)),
    hoSection("Ideas never approved (do not treat as decided)", h.unapproved_ideas, null),
    hoSection("Outdated values they repeated", h.outdated_repeats, null),
    hoSection("Meetings they chaired", h.meetings_chaired, null),
  );
  if (!h.decisions.length && !h.open_tasks.length && !h.questions.length && !h.unapproved_ideas.length) {
    parts.push(el("p", { class: "empty" }, "Nothing from this person is visible to your role."));
  }
  box.replaceChildren(...parts.filter(Boolean));
}

// ---------------------------------------------------------------- start

document.addEventListener("DOMContentLoaded", async () => {
  renderRoles();
  $("#asof").addEventListener("change", (e) => setAsOf(e.target.value));
  $("#asof-now").addEventListener("click", () => setAsOf(""));
  $("#ask-form").addEventListener("submit", onAsk);
  $("#tab-decisions").addEventListener("click", () => setView("decisions"));
  $("#tab-handover").addEventListener("click", () => setView("handover"));
  await loadProjects();
  const first = ui.projects.find((p) => p.accessible);
  if (first) await selectProject(first.project_id);
});
