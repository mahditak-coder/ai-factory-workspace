/* AI Factory dashboard logic — vanilla JS, no dependencies */
"use strict";

const $ = (sel) => document.querySelector(sel);
const api = async (url, options) => {
  const r = await fetch(url, options);
  let data = null;
  try { data = await r.json(); } catch { /* ignore */ }
  if (!r.ok || (data && data.ok === false)) {
    throw new Error((data && data.error) || ("HTTP " + r.status));
  }
  return data;
};

let currentProject = null;
let openFilePath = null;

/* ---------------- status ---------------- */
async function loadStatus() {
  const el = $("#status");
  try {
    const { status } = await api("/api/status");
    const mb = (v) => (v == null ? "—" : v + " MB");
    el.innerHTML =
      `<div class="kv"><span>نسخه</span><span>${esc(status.app)} ${esc(status.version)}</span></div>` +
      `<div class="kv"><span>زمان کارکرد سرور</span><span>${fmtUptime(status.server_uptime_seconds)}</span></div>` +
      `<div class="kv"><span>Python</span><span dir="ltr">${esc(status.python_version)}</span></div>` +
      `<div class="kv"><span>Node.js</span><span dir="ltr">${esc(status.node_version) || "—"}</span></div>` +
      `<div class="kv"><span>OpenCode</span><span dir="ltr">${esc(status.opencode_version) || "—"}</span></div>` +
      `<div class="kv"><span>حافظه</span><span>${mb(status.memory.available_mb)} آزاد از ${mb(status.memory.total_mb)}</span></div>`;
    renderServices(status.services);
  } catch (e) {
    el.textContent = "خطا در دریافت وضعیت: " + e.message;
  }
}

function renderServices(svc) {
  const label = {
    dashboard: "سرور پنل", code_server: "Code Server",
    nginx: "Nginx", opencode: "OpenCode",
  };
  $("#services").innerHTML = Object.entries(svc).map(([k, v]) =>
    `<div class="kv"><span>${label[k] || k}</span>` +
    `<span class="badge ${v ? "b-ok" : "b-bad"}">${v ? "فعال" : "غیرفعال"}</span></div>`
  ).join("");
}

function fmtUptime(s) {
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  return h + ":" + String(m).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
}

/* ---------------- model ---------------- */
async function loadModel() {
  const el = $("#model");
  try {
    const { model } = await api("/api/model");
    const a = model && model.active;
    if (!a) { el.textContent = "مدلی تنظیم نشده است"; return; }
    el.innerHTML =
      `<div class="kv"><span>ارائه‌دهنده</span><span>${esc(a.provider)}</span></div>` +
      `<div class="kv"><span>مدل</span><span dir="ltr">${esc(a.model)}</span></div>` +
      `<div class="kv"><span>موتور</span><span dir="ltr">${esc(a.engine)}</span></div>`;
  } catch (e) {
    el.textContent = "خطا: " + e.message;
  }
}

/* ---------------- projects ---------------- */
async function loadProjects() {
  const el = $("#projects");
  try {
    const { projects } = await api("/api/projects");
    if (!projects.length) { el.textContent = "هیچ پروژه‌ای وجود ندارد — از فرم بالا بسازید."; return; }
    el.innerHTML = `<ul class="list">` + projects.map(p =>
      `<li><a href="#" class="open" data-name="${esc(p.name)}">${esc(p.name)}</a>` +
      `<span class="muted">${p.files} فایل · ${esc(p.modified)}</span></li>`
    ).join("") + `</ul>`;
    el.querySelectorAll("a.open").forEach((a) =>
      a.addEventListener("click", (ev) => {
        ev.preventDefault();
        openProject(a.dataset.name);
      })
    );
  } catch (e) {
    el.textContent = "خطا: " + e.message;
  }
}

async function createProject(ev) {
  ev.preventDefault();
  const name = $("#projectName").value.trim();
  try {
    await api("/api/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    });
    $("#projectName").value = "";
    loadProjects();
  } catch (e) {
    $("#projects").textContent = "خطا: " + e.message;
  }
}

/* ---------------- files ---------------- */
async function openProject(name) {
  currentProject = name;
  $("#filesCard").hidden = false;
  $("#currentProject").textContent = "(" + name + ")";
  $("#editorWrap").hidden = true;
  const el = $("#files");
  try {
    const { files } = await api("/api/files?project=" + encodeURIComponent(name));
    if (!files.length) { el.textContent = "پروژه خالی است."; return; }
    el.innerHTML = `<ul class="list">` + files.map(f =>
      `<li><button class="filebtn" data-path="${esc(f.path)}" data-edit="${f.editable}">📄 ${esc(f.path)}</button>` +
      `<span class="muted">${f.size_bytes} بایت${f.editable ? "" : " · فقط‌خواندنی"}</span></li>`
    ).join("") + `</ul>`;
    el.querySelectorAll("button.filebtn").forEach((b) =>
      b.addEventListener("click", () => viewFile(b.dataset.path, b.dataset.edit === "true"))
    );
  } catch (e) {
    el.textContent = "خطا: " + e.message;
  }
}

async function viewFile(path, editable) {
  openFilePath = path;
  try {
    const { content } = await api(
      "/api/file?project=" + encodeURIComponent(currentProject) +
      "&path=" + encodeURIComponent(path)
    );
    $("#editorWrap").hidden = !editable;
    $("#openFile").textContent = path;
    $("#editor").value = content || "";
    msg("", "ok");
  } catch (e) { msg("خطا: " + e.message, "err"); }
}

async function saveFile() {
  try {
    await api("/api/file", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        project: currentProject, path: openFilePath, content: $("#editor").value,
      }),
    });
    msg("ذخیره شد ✓", "ok");
    openProject(currentProject);
  } catch (e) { msg("خطا در ذخیره: " + e.message, "err"); }
}

async function deleteFile() {
  if (!confirm("فایل «" + openFilePath + "» حذف شود؟")) return;
  try {
    await api("/api/file?project=" + encodeURIComponent(currentProject) +
      "&path=" + encodeURIComponent(openFilePath), { method: "DELETE" });
    msg("حذف شد", "ok");
    $("#editorWrap").hidden = true;
    openProject(currentProject);
  } catch (e) { msg("خطا در حذف: " + e.message, "err"); }
}

async function viewLogs() {
  const el = $("#logs");
  try {
    const which = $("#logWhich").value;
    const { logs } = await api("/api/logs?which=" + which + "&lines=60");
    el.textContent = logs || "خالی";
  } catch (e) { el.textContent = "خطا: " + e.message; }
}

/* ---------------- helpers ---------------- */
function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}
function msg(text, cls) {
  const el = $("#editorMsg");
  el.textContent = text;
  el.className = "msg " + cls;
}

/* ---------------- P7-5: agents & tasks ---------------- */
const TASK_LABEL = {
  queued: "در صف", running: "در حال اجرا", done: "انجام شد",
  failed: "ناموفق", cancelled: "لغوشده",
};
const TASK_CLS = {
  queued: "b-wait", running: "b-wait", done: "b-ok",
  failed: "b-bad", cancelled: "b-bad",
};

async function loadAgents() {
  const el = $("#agents");
  try {
    const [{ agents }, { perf }] = await Promise.all([
      api("/api/agents"), api("/api/memory/agents"),
    ]);
    if (!agents.length) { el.textContent = "هیچ عاملی ثبت نشده است."; return; }
    el.innerHTML = `<ul class="list">` + agents.map((a) => {
      const p = perf[a.name] || {};
      const stat = p.total
        ? `${p.done} موفق · ${p.failed} ناموفق` +
          (p.avg_duration_s ? ` · میانگین ${p.avg_duration_s}s` : "")
        : "بدون اجرا";
      const lastErr = (p.errors && p.errors[0])
        ? `<div class="muted" style="font-size:.8rem;">آخرین خطا: ${esc(p.errors[0].error)}</div>`
        : "";
      return `<li>` +
        `<span class="badge ${a.enabled ? "b-ok" : "b-bad"}">${a.enabled ? "فعال" : "غیرفعال"}</span> ` +
        `<strong>${esc(a.name)}</strong> — ${esc(a.role)} ` +
        `<span class="muted" dir="ltr">[${esc(a.model || "مدل پنل")}]</span>` +
        `<div class="muted" style="font-size:.85rem;">${stat}</div>${lastErr}` +
        `</li>`;
    }).join("") + `</ul>`;
  } catch (e) {
    el.textContent = "خطا: " + e.message;
  }
}

async function loadOrchestrator() {
  const el = $("#orchStatus");
  try {
    const { orchestrator: o } = await api("/api/orchestrator");
    const q = o.queue || {};
    const workers = (o.workers || []).map((w) =>
      `${w.id}${w.alive ? "" : " (مرده)"}`).join("، ") || "—";
    el.innerHTML =
      `<div class="kv"><span>orchestrator</span>` +
      `<span class="badge ${o.running ? "b-ok" : "b-bad"}">${o.running ? "در حال اجرا" : "متوقف"}</span></div>` +
      `<div class="kv"><span>کارگرها</span><span>${esc(workers)}</span></div>` +
      `<div class="kv"><span>صف</span><span>` +
      `در صف ${q.queued || 0} · اجرا ${q.running || 0} · موفق ${q.done || 0} · ناموفق ${q.failed || 0}` +
      `</span></div>` +
      `<div class="kv"><span>حافظهٔ آزاد</span><span>` +
      (o.memory_available_mb != null
        ? `${o.memory_available_mb} MB (حداقل ${o.min_required_mb})`
        : "نامشخص") + `</span></div>`;
  } catch (e) {
    el.textContent = "خطا: " + e.message;
  }
}

async function loadTasks() {
  const el = $("#tasks");
  try {
    const { tasks } = await api("/api/tasks");
    const recent = tasks.slice(0, 12);
    if (!recent.length) { el.textContent = "هنوز وظیفه‌ای ثبت نشده است."; return; }
    el.innerHTML = `<ul class="list">` + recent.map((t) =>
      `<li>` +
      `<span class="badge ${TASK_CLS[t.state] || "b-wait"}">${TASK_LABEL[t.state] || t.state}</span> ` +
      `<strong>${esc(t.project)}</strong> <span class="muted">با ${esc(t.agent)}</span>` +
      `<div class="muted" style="font-size:.85rem;">${esc((t.goal || "").slice(0, 90))}</div>` +
      (t.error ? `<div class="muted" style="font-size:.8rem;color:var(--bad);">${esc(t.error)}</div>` : "") +
      `</li>`).join("") + `</ul>`;
  } catch (e) {
    el.textContent = "خطا: " + e.message;
  }
}

async function fillTaskForm() {
  try {
    const [{ projects }, { agents }] = await Promise.all([
      api("/api/projects"), api("/api/agents"),
    ]);
    $("#taskProject").innerHTML = projects.map((p) =>
      `<option value="${esc(p.name)}">${esc(p.name)}</option>`).join("");
    $("#taskAgent").innerHTML = agents.filter((a) => a.enabled).map((a) =>
      `<option value="${esc(a.name)}">${esc(a.name)}</option>`).join("")
      || `<option value="builder">builder</option>`;
  } catch (e) { /* form stays as-is */ }
}

async function createTask(ev) {
  ev.preventDefault();
  const tmsg = $("#taskMsg");
  try {
    await api("/api/tasks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        project: $("#taskProject").value,
        agent: $("#taskAgent").value,
        goal: $("#taskGoal").value.trim(),
      }),
    });
    $("#taskGoal").value = "";
    tmsg.textContent = "وظیفه ثبت شد و به صف رفت ✓";
    tmsg.className = "msg ok";
    loadTasks(); loadOrchestrator();
  } catch (e) {
    tmsg.textContent = "خطا: " + e.message;
    tmsg.className = "msg err";
  }
}

async function orchStart(n) {
  await api("/api/orchestrator/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ workers: n }),
  });
  loadOrchestrator();
}
async function orchStop() {
  await api("/api/orchestrator/stop", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  });
  loadOrchestrator();
}

/* ---------------- init ---------------- */
$("#newProjectForm").addEventListener("submit", createProject);
$("#btnSave").addEventListener("click", saveFile);
$("#btnDelete").addEventListener("click", deleteFile);
$("#btnLogs").addEventListener("click", viewLogs);
$("#btnRefresh").addEventListener("click", () => {
  loadStatus(); loadModel(); loadProjects();
  loadAgents(); loadOrchestrator(); loadTasks(); fillTaskForm();
});
$("#newTaskForm").addEventListener("submit", createTask);
$("#btnOrchStart1").addEventListener("click", () => orchStart(1).catch(
  (e) => msg("خطا: " + e.message, "err")));
$("#btnOrchStart2").addEventListener("click", () => orchStart(2).catch(
  (e) => msg("خطا: " + e.message, "err")));
$("#btnOrchStop").addEventListener("click", () => orchStop().catch(
  (e) => msg("خطا: " + e.message, "err")));

loadStatus();
loadModel();
loadProjects();
loadAgents();
loadOrchestrator();
loadTasks();
fillTaskForm();
setInterval(() => { loadOrchestrator(); loadTasks(); }, 5000);
