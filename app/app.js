"use strict";
/* Higgsfield Connector UI. Talks to app/server.py JSON endpoints when served
   over http; inside the Android APK it uses window.EMBEDDED (catalog +
   playbook baked in at build time by android/build-apk.sh) and validates
   dry-runs locally with the same catalog rules. Secrets are never asked
   for, sent, or stored — key form is metadata only. */
const $ = (s) => document.querySelector(s);
let catalog = null, chapters = [], chapterText = {}, online = false;
const LTX = new Set(["ltx-2.5-fast", "ltx-2.5-pro"]);

async function loadData() {
  try {
    const [c, p] = await Promise.all([
      fetch("/api/catalog").then(r => { if (!r.ok) throw 0; return r.json(); }),
      fetch("/api/playbook").then(r => { if (!r.ok) throw 0; return r.json(); })]);
    catalog = c; chapters = p.chapters; online = true;
  } catch (e) {
    if (window.EMBEDDED) {
      catalog = window.EMBEDDED.catalog;
      chapters = window.EMBEDDED.chapters;
      chapterText = window.EMBEDDED.chapterText || {};
    }
  }
  if (!catalog) {
    $("#status").textContent = "Catalog unavailable: start app/server.py " +
      "(python3 app/server.py) and open http://127.0.0.1:8765/ — no fake data shown.";
    return;
  }
  $("#status").textContent = `${catalog.models.length} Higgsfield models · ` +
    `${chapters.length} playbook chapters · ${online ? "local server" : "offline embedded data"} · dry-run only`;
  $("#catalog-count").textContent = `(${catalog.models.length} models)`;
  renderModels(); renderChapters(); fillDryModels();
}

function renderModels() {
  const kind = $("#kind-filter").value, q = $("#model-search").value.toLowerCase();
  $("#model-list").innerHTML = catalog.models
    .filter(m => (!kind || m.kind === kind) &&
                 (m.id + m.name).toLowerCase().includes(q))
    .map(m => `<div class="model" data-id="${m.id}"><b>${m.name}</b>
      <small>${m.id} · ${m.kind} · media: ${
        Object.entries(m.media_roles || {}).map(([r, c]) => `${r}≤${c}`).join(", ") || "prompt-only"
      }<br>paths: ${Object.values(m.platform_paths || {}).join(" · ")}</small></div>`)
    .join("") || "<p>No model matches.</p>";
  document.querySelectorAll(".model").forEach(el =>
    el.onclick = () => { $("#dry-model").value = el.dataset.id; renderDryFields();
                         $("#dry-form").scrollIntoView({behavior: "smooth"}); });
}

function renderChapters() {
  $("#chapter-list").innerHTML = chapters.map(c =>
    `<button data-id="${c.id}">${c.title}</button>`).join("");
  document.querySelectorAll("#chapter-list button").forEach(b =>
    b.onclick = async () => {
      if (chapterText[b.dataset.id]) { $("#chapter-view").textContent = chapterText[b.dataset.id]; return; }
      const r = await fetch("/api/playbook/" + b.dataset.id).then(r => r.json());
      $("#chapter-view").textContent = r.markdown || r.error || "unavailable";
    });
}

function currentModel() {
  return catalog.models.find(m => m.id === $("#dry-model").value);
}
function fillDryModels() {
  $("#dry-model").innerHTML = catalog.models.map(m =>
    `<option value="${m.id}">${m.name} (${m.kind})</option>`).join("");
  renderDryFields();
}
function renderDryFields() {
  const m = currentModel(); if (!m) return;
  $("#dry-settings").innerHTML = Object.entries(m.settings || {}).map(([name, s]) => {
    if (s.type === "enum") return `<label>${name}<select data-setting="${name}">${
      s.values.map(v => `<option ${String(v) === String(s.default) ? "selected" : ""}>${v}</option>`).join("")}</select></label>`;
    if (s.type === "range") return `<label>${name} (${s.min}–${s.max})<input data-setting="${name}" type="number" min="${s.min}" max="${s.max}" value="${s.default}"></label>`;
    if (s.type === "boolean") return `<label>${name}<select data-setting="${name}"><option value="false">false</option><option value="true">true</option></select></label>`;
    return "";
  }).join("");
  $("#dry-media").innerHTML = Object.entries(m.media_roles || {}).map(([role, cap]) =>
    `<label>${role} count (max ${cap})<input data-media="${role}" type="number" min="0" max="${cap}" value="0"></label>`).join("")
    || "<p><small>Prompt-only model in this catalog.</small></p>";
}

/* Offline mirror of server.validate_dry_run (same catalog rules). */
function validateLocal(p) {
  const errors = [], warnings = [];
  if (!["game", "anime"].includes(p.scope))
    errors.push("scope lock: this connector only does game + anime");
  const m = catalog.models.find(x => x.id === p.model_id);
  if (!m) return {ok: false, dry_run: true, would_submit: false,
                  errors: [`unknown model_id '${p.model_id}'`], warnings};
  if (!p.prompt.trim()) errors.push("prompt is required");
  for (const [name, s] of Object.entries(m.settings || {})) {
    const v = p.settings[name]; if (v === undefined) continue;
    if (s.type === "enum" && !s.values.map(String).includes(String(v)))
      errors.push(`setting ${name}=${v} not in allow-list ${s.values}`);
    if (s.type === "range" && (Number(v) < s.min || Number(v) > s.max))
      errors.push(`setting ${name}=${v} outside ${s.min}..${s.max}`);
  }
  for (const [role, count] of Object.entries(p.media_counts)) {
    const cap = (m.media_roles || {})[role];
    if (cap === undefined) errors.push(`media role '${role}' not declared for ${m.id}`);
    else if (count > cap) errors.push(`media ${role}=${count} exceeds cap ${cap}`);
  }
  if (LTX.has(m.id) && p.media_counts.start)
    errors.push("LTX quirk: start frame would be silently dropped — blocked");
  if (!errors.length) warnings.push("DRY RUN ONLY: nothing was submitted, no credits spent.");
  return {ok: !errors.length, dry_run: true, would_submit: false,
          model_id: m.id, model_name: m.name, kind: m.kind, scope: p.scope,
          settings: p.settings, media_counts: p.media_counts,
          platform_paths: m.platform_paths, errors, warnings};
}

$("#kind-filter").onchange = renderModels;
$("#model-search").oninput = renderModels;
$("#dry-model").onchange = renderDryFields;

$("#key-form").onsubmit = async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const payload = Object.fromEntries(fd.entries());  // metadata only, by design
  let out;
  if (online) {
    out = await fetch("/api/keys", {method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload)}).then(r => r.json());
  } else {
    out = {ok: true, record: {...payload, verified: false,
      note: "offline: shown locally only, not stored anywhere; real key belongs in Android Keystore / secure storage"}};
  }
  $("#key-result").textContent = JSON.stringify(out, null, 2);
  if (out.ok) $("#key-list").innerHTML +=
    `<li>${out.record.provider} · ${out.record.label} · ${out.record.purpose} · verified: no (metadata only)</li>`;
};

$("#dry-form").onsubmit = async (e) => {
  e.preventDefault();
  const m = currentModel(), settings = {}, media = {};
  document.querySelectorAll("[data-setting]").forEach(el => {
    const spec = m.settings[el.dataset.setting];
    settings[el.dataset.setting] = spec.type === "boolean" ? el.value === "true"
      : spec.type === "range" ? Number(el.value) : el.value;
  });
  document.querySelectorAll("[data-media]").forEach(el => {
    if (Number(el.value) > 0) media[el.dataset.media] = Number(el.value);
  });
  const payload = {scope: e.target.scope.value, model_id: m.id,
                   prompt: e.target.prompt.value, settings, media_counts: media};
  const out = online
    ? await fetch("/api/dry-run", {method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload)}).then(r => r.json())
    : validateLocal(payload);
  $("#dry-result").textContent = JSON.stringify(out, null, 2);
};

loadData();
