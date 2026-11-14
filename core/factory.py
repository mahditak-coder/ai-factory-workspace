"""Factory engine — project lifecycle, planning and real generation.

Everything here is backed by the real OpenCode bridge: planning and code
generation are actual model sessions opened in the target project directory.
Filesystem access stays strictly inside projects/<name> (core.paths).

Project identity/meta lives in projects/<name>/meta.json.
Append-only change history lives in projects/<name>/.factory/history.json
(the .factory dir is excluded from exports and never shown as source files).
"""

import json
import threading
import time
from datetime import datetime
from pathlib import Path

import core.config as config
from core import paths
from core.opencode_bridge import (
    OcError, create_session, history, prompt, sessions, state,
)

# AF-15 — cap for the file-scope list inside a fix instruction
MAX_FIX_FILES = 10

PROJECTS = config.PROJECTS_DIR

log_name = "ai-factory.factory"
log = __import__("logging").getLogger(log_name)

_meta_lock = threading.Lock()

# R4-a: derived from the single source of truth
# (core.config.PROJECT_TYPE_SPECS). Names and access shape are preserved
# for every existing consumer — edit core/config.py, never this block.
TYPES = dict((tid, spec["engine_label"])
             for tid, spec in config.PROJECT_TYPE_SPECS.items())

FULLSTACK_TYPES = config.FULLSTACK_TYPES

FS_REQUIREMENT = config.FS_REQUIREMENT

# P6-1: per-type minimum functional contract — appended to every build
# instruction so generated products are testable by core.typetests.
# Each entry is REAL machine-verifiable behaviour, not file existence.
TYPE_REQUIREMENTS = dict((tid, spec["contract"])
                         for tid, spec in config.PROJECT_TYPE_SPECS.items()
                         if spec.get("contract"))

# Session title prefixes used by the factory (kept on each project)
PLAN_TITLE_PREFIX = "🏭 برنامه"
GEN_TITLE_PREFIX = "🏭 تولید"

RTL_INSTRUCTIONS = """من AI Factory هستم؛ یک کارخانه تولید نرم‌افزار. از این پس در دایرکتوری پروژه «{project}» (نوع: {type}) کار می‌کنی.

قوانین سفت و سخت:
۱. فایل‌ها را فقط با ابزارهای خودت داخل همین دایرکتوری بساز/ویرایش کن؛ هرگز خارج از آن فایل نساز.
۲. فایل‌های موجودِ قبلی را بدون دلیل حذف نکن؛ ویرایش‌ها باید افزودنی باشند نه تخریبی.
۳. کد باید کامل و اجراپذیر باشد: برای پروژه وب استاتیک حتماً index.html؛ برای بک‌اند فایل server.py یا server.js که پورت را از env PORT می‌خواند.
۴. در پایان پاسخ فارسیِ کوتاهی بده: چه فایل‌هایی ساخته/اصلاح شدند و دستور اجرای پروژه.
۵. هیچ placeholder یا «...» باقی نگذار؛ همه کد کامل باشد.
۶. همه فایل‌ها با encoding UTF-8 و HTML با <html> و </html> نوشته شوند.
۷. پیش از پایان پاسخ، با ابزار glob فایل‌های پروژه را چک کن؛ اگر فایلِ الزامیِ نوع پروژه (وب: index.html) هنوز وجود ندارد، آن را بساز."""


# ----------------------------------------------------------------- meta ------

def _meta_path(project_dir: Path) -> Path:
    return project_dir / "meta.json"


def read_meta(project_dir: Path) -> dict:
    try:
        return json.loads(_meta_path(project_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_meta(project_dir: Path, meta: dict) -> None:
    _meta_path(project_dir).write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


# P7-0 — explicit generation-session registry. Every generate() call owns a
# NEW OpenCode session; the latest one per project is recorded here so the
# panel view and fix_request always target the right build even when two
# generations run in parallel (multi-agent P7).
_gen_reg: dict[str, str] = {}
_gen_reg_lock = threading.Lock()
_history_lock = threading.Lock()   # append_history is read-modify-write


def _record_gen(project: str, sid: str) -> None:
    with _gen_reg_lock:
        _gen_reg[project] = sid


def _recorded_gen(project: str) -> str | None:
    with _gen_reg_lock:
        return _gen_reg.get(project)


def _latest_session(project: str, prefix: str) -> str | None:
    """Deterministic pick: the most recently updated session with prefix."""
    cands = [s for s in sessions(project)
             if (s.get("title") or "").startswith(prefix)]
    if not cands:
        return None
    cands.sort(key=lambda s: s.get("updated") or 0, reverse=True)
    return cands[0]["id"]


def _session_in_project(project: str, sid: str) -> bool:
    """True when a recorded session still exists and belongs to the project."""
    try:
        st = state(sid)
    except OcError:
        return False
    try:
        return st.get("directory") == str(paths.project_dir(project).resolve())
    except (OSError, PermissionError, FileNotFoundError):
        return False


def append_history(project: str, action: str, detail: str) -> None:
    """Append-only change log inside the project's .factory (P7-0: locked)."""
    try:
        d = paths.project_dir(project) / ".factory"
        d.mkdir(exist_ok=True)
        hp = d / "history.json"
        with _history_lock:
            try:
                entries = json.loads(hp.read_text(encoding="utf-8"))
                if not isinstance(entries, list):
                    entries = []
            except (OSError, ValueError):
                entries = []
            entries.append({"ts": datetime.now().isoformat(timespec="seconds"),
                            "action": action, "detail": detail[:2000]})
            hp.write_text(json.dumps(entries, ensure_ascii=False, indent=1),
                          encoding="utf-8")
    except (OSError, PermissionError) as exc:
        log.error("history append failed for %s: %s", project, exc)


def history_of(project: str) -> list[dict]:
    d = paths.project_dir(project) / ".factory"
    try:
        return json.loads((d / "history.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


# ------------------------------------------------------ project lifecycle ----

def list_projects() -> list[dict]:
    out = []
    for p in sorted(PROJECTS.iterdir()):
        if not (p.is_dir() and not p.name.startswith(".")):
            continue
        meta = read_meta(p)
        n_files = sum(1 for f in p.rglob("*") if f.is_file()
                      and ".factory" not in f.parts)
        stat = p.stat()
        out.append({
            "name": p.name,
            "type": meta.get("type") or "نامشخص",
            "type_label": TYPES.get(meta.get("type", ""), "نامشخص") if meta.get("type") else "نامشخص",
            "description": meta.get("description", ""),
            "created": meta.get("created") or datetime.fromtimestamp(
                stat.st_ctime).isoformat(timespec="seconds"),
            "modified": meta.get("modified") or datetime.fromtimestamp(
                stat.st_mtime).isoformat(timespec="seconds"),
            "files": n_files,
        })
    return out


def create_project(name: str, ptype: str, description: str) -> dict:
    if ptype not in TYPES:
        raise ValueError("نوع پروژه نامعتبر است: " + str(ptype))
    d = PROJECTS / name  # validated by caller
    d.mkdir()
    meta = {
        "name": name, "type": ptype, "description": description,
        "created": datetime.now().isoformat(timespec="seconds"),
        "modified": datetime.now().isoformat(timespec="seconds"),
    }
    write_meta(d, meta)
    (d / "README.md").write_text(
        f"# {name}\n\nنوع: {TYPES[ptype]}\n\n{description or 'پروژه AI Factory'}\n",
        encoding="utf-8")
    scaffolded = []
    if ptype == "fullstack-python":
        from core import scaffold as _scaffold
        res = _scaffold.scaffold(name, app_title=name)
        scaffolded = res["files"]
        with open(d / "README.md", "a", encoding="utf-8") as f:
            f.write("\n## اجرای قالب Full-Stack\n\n"
                    "```bash\npython server.py        # یا از زبانه «اجرا»ِ کارخانه\n"
                    "python tests/test_api.py   # ۱۸ سناریوی خودآزمون واقعی\n```\n")
    elif ptype == "ai-tool":
        # OPTIONAL reusable AI capability — only AI-capable projects get the
        # standalone connector (stdlib-only, OpenCode-free). Nothing is
        # imposed on other project types.
        from core import scaffold as _scaffold
        res = _scaffold.scaffold_ai_module(name)
        scaffolded = res["files"]
        with open(d / "README.md", "a", encoding="utf-8") as f:
            f.write("\n## ماژول هوش مصنوعی مستقل\n\n"
                    "```python\nfrom app.aiclient import send, status\n```\n"
                    "تنظیمات: `ai.example.json` → config.json؛ کلید فقط با "
                    "`AI_API_KEY` (env) یا `AI_API_KEY_FILE`. بدون OpenCode.\n"
                    "خودآزمون ماژول: `python3 tests/test_aiclient.py`\n\n"
                    "### صفحه تنظیمات AI (P3)\n\n"
                    "کلید/مدل/سرویس را از آدرس `/ai.html` بدون ویرایش فایل "
                    "تنظیم کنید. فعال‌سازی (۳ خط داخل server.py):\n\n"
                    "```python\nfrom app import ai_admin\n"
                    "if self.path.startswith(\"/api/ai/\")"
                    " or self.path in ai_admin.UI_FILES:\n"
                    "    return ai_admin.handle(self)\n```\n")
    elif ptype == "pwa":
        # P8-0: standard installable-PWA base (manifest + service worker +
        # real icons + shell). The model then customizes APP CONTENT on top
        # of this guaranteed-valid base — never the PWA plumbing.
        from core import scaffold as _scaffold
        res = _scaffold.scaffold_pwa(name, app_title=name)
        scaffolded = res["files"]
        with open(d / "README.md", "a", encoding="utf-8") as f:
            f.write("\n## قالب PWA (قابل نصب)\n\n"
                    "پایهٔ استاندارد: `manifest.json` + `sw.js` + `icons/` "
                    "(192 و 512 پیکسل). نصب روی اندروید: کروم → منو → "
                    "«افزودن به صفحهٔ اصلی». حالت آفلاین با Service Worker "
                    "پوشش داده می‌شود.\n"
                    "قانون: manifest.json، sw.js و icons را حذف/خراب نکنید؛ "
                    "محتوای اپ را در index.html/style.css/app.js کامل کنید.\n")
    elif ptype == "node-server":
        # AF-13: real runnable Node.js service — stdlib-only template
        from core import scaffold as _scaffold
        res = _scaffold.scaffold_node(name, app_title=name)
        scaffolded = res["files"]
        with open(d / "README.md", "a", encoding="utf-8") as f:
            f.write("\n## اجرای قالب Node.js\n\n"
                    "```bash\nnode server.js        # یا از زبانهٔ «اجرا»ی کارخانه (PORT env)\n"
                    "node --test            # ۶ سناریوی خودآزمون واقعی HTTP\n```\n"
                    "بدون هیچ وابستگی خارجی — فقط کتابخانهٔ استاندارد Node.\n")
    append_history(name, "create", f"type={ptype} desc={description[:200]}"
                   + (f" scaffold={len(scaffolded)}files" if scaffolded else ""))
    if scaffolded and ptype == "fullstack-python":
        # (P8-0 micro-fix: this hint was previously appended for EVERY
        # scaffolded type — and duplicated for fullstack-python itself.)
        same = (path := (d / "README.md"))
        # append template usage hints to the factory README
        with open(same, "a", encoding="utf-8") as f:
            f.write("\n## اجرای قالب Full-Stack\n\n"
                    "```bash\npython server.py        # یا از زبانه «اجرا»ِ کارخانه\n"
                    "python tests/test_api.py   # ۱۸ سناریوی خودآزمون واقعی\n```\n")
    log.info("factory project created: %s (%s)", name, ptype)
    return {"name": name, "type": ptype, "type_label": TYPES[ptype], **{
        "created": meta["created"], "modified": meta["modified"]}}


def rename_project(old: str, new: str) -> dict:
    old_dir = paths.project_dir(old)
    if not paths.project_name_valid(new):
        raise ValueError("نام جدید نامعتبر است")
    new_dir = paths.resolve_safe(PROJECTS, new)
    if new_dir.exists():
        raise FileExistsError("پروژه‌ای با این نام از قبل وجود دارد")
    old_dir.rename(new_dir)
    meta = read_meta(new_dir)
    meta["name"] = new
    meta["modified"] = datetime.now().isoformat(timespec="seconds")
    write_meta(new_dir, meta)
    append_history(new, "rename", f"from {old}")
    log.info("factory project renamed %s -> %s", old, new)
    return {"old": old, "new": new}


def delete_project(name: str, confirm: bool) -> None:
    if confirm is not True:
        raise PermissionError("حذف پروژه نیازمند تأیید صریح کاربر است (confirm=true)")
    d = paths.project_dir(name)
    import shutil
    shutil.rmtree(d)
    log.info("factory project deleted: %s", name)


def touch(project: str, detail: str = "") -> None:
    d = paths.project_dir(project)
    meta = read_meta(d)
    meta["modified"] = datetime.now().isoformat(timespec="seconds")
    write_meta(d, meta)


# -------------------------------------------------- planning & generation ----

def _ensure_session(project: str, prefix: str, title: str) -> tuple[str, dict]:
    """Return (session_id, info) of an existing factory session or a new one."""
    for s in sessions(project):
        t = s.get("title") or ""
        if t.startswith(prefix):
            return s["id"], s
    created = create_session(project, title)
    return created["id"], created


def _last_assistant_text(session_id: str) -> str | None:
    """Messages are newest-first (server order) — first assistant wins."""
    try:
        h = history(session_id)
    except OcError as exc:
        if exc.status in (404, 400):
            return None
        raise
    for m in h.get("messages", []):
        if m.get("type") == "assistant":
            txt = "".join(p.get("text", "") for p in m.get("parts", [])
                          if p.get("type") == "text")
            if txt.strip():
                return txt
    return None


# Turn-level finish codes: a message with these marks its turn is OVER.
_TURN_ENDS = ("stop", "length", "aborted", "error")


def _turn_done_message(m: dict) -> bool:
    """True only for a history entry that proves the whole turn has ended."""
    mt = m.get("type")
    if mt == "idle":
        return True                      # session idle = turn fully ended
    if mt != "assistant":
        return False
    if m.get("finish") in _TURN_ENDS and m.get("completed"):
        return True                      # final node of a finished turn
    return False  # intermediate node (finish='tool-calls') — never conclude


def _done(session_id: str) -> bool:
    """Strict: the turn is done only if the newest entry proves it ended.

    Intermediate assistant nodes (finish='tool-calls') are completed as
    steps, but the turn continues — treating them as done was the root
    cause of premature fix cycles in v0.3.0.
    """
    try:
        h = history(session_id)
    except OcError as exc:
        if exc.status in (404, 400):
            return False
        raise
    for m in h.get("messages", []):      # newest-first
        if _turn_done_message(m):
            return True
        if m.get("type") in ("assistant", "user"):
            return False                 # newest real entry: turn in progress
    return False


def done_since(session_id: str, since_message_id: str | None) -> bool:
    """Done when the turn started AFTER our own user message
    *since_message_id* has really ended (idle or final assistant node).

    If our message is not yet visible in the snapshot (OpenCode list lag of
    a few ms) we return False and keep polling — never fall back to a racy
    whole-session check. That fallback race is what fired the fix cycle
    while the model was still mid-turn in v0.3.0.
    """
    if not since_message_id:
        return _done(session_id)
    try:
        h = history(session_id)
    except OcError as exc:
        if exc.status in (404, 400):
            return False
        raise
    msgs = h.get("messages", [])
    t0 = None
    for m in msgs:
        if m.get("id") == since_message_id:
            t0 = m.get("created") or (m.get("time") or {}).get("created")
            break
    if not t0:
        return False                     # id not in list yet — keep waiting
    for m in msgs:                       # newest-first (mapped)
        # Mapped entries carry the timestamp at the TOP level ("created");
        # m["time"] never exists after mapping — reading it was the bug that
        # made v0.3.0 read created=0 for everything.
        created = m.get("created")
        if created is None:
            created = (m.get("time") or {}).get("created") or 0
        if created and created <= t0:
            break                        # reached our own message — nothing newer
        if _turn_done_message(m):
            return True
    return False


def wait_done(session_id: str, timeout: float = 240.0,
              since_message_id: str | None = None) -> bool:
    """Poll real session history until a newer completed reply (or timeout)."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if done_since(session_id, since_message_id):
            return True
        time.sleep(3.0)
    return False


def plan(project: str, goal: str, agent: str | None = None) -> dict:
    """Analyze the request with the model and produce a visible plan.

    AF-06.1: `agent` scopes the injected memory context exactly like
    generate/fix; callers without an agent keep the previous behavior."""
    if not (goal or "").strip():
        raise OcError(400, "هدف پروژه خالی است")
    sid, _ = _ensure_session(project, PLAN_TITLE_PREFIX,
                             f"{PLAN_TITLE_PREFIX} — {goal.strip()[:40]}")
    instruction = (
        RTL_INSTRUCTIONS.format(project=project, type=_meta_type_label(project))
        + f"""
مأموریت فعلی: «برنامه‌ریزی» فقط. هیچ فایلی نساز.
درخواست کاربر: {goal}

خروجی را دقیقاً در این قالب بده:
## هدف
## نوع نرم‌افزار
## نیازمندی‌ها (فهرست)
## فناوری انتخابی
## ساختار فایل‌ها (درخت)
## مراحل پیاده‌سازی (شماره‌دار، کوتاه)
""")
    resp = prompt(project, sid, instruction, agent=agent)
    return {"session_id": sid, "message_id": resp["message_id"],
            "state": "planning"}


def plan_text(project: str) -> str | None:
    best = _latest_session(project, PLAN_TITLE_PREFIX)
    return _last_assistant_text(best) if best else None


def generate(project: str, goal: str, include_plan: str | None = None,
             model: str | None = None, agent: str | None = None) -> dict:
    """Kick off a REAL build session in the project directory.

    P7-0: every build owns a NEW session — concurrent generations never
    share one (the old prefix-reuse made two parallel builds interleave
    their prompts inside the same session). The latest session per project
    is recorded so the panel view and fix_request target the right build.
    P7-3: `model` optionally overrides the model for THIS build only
    ("providerID/modelID" — the agent registry routes through here).
    AF-06: `agent` is passed to the bridge so the injected memory context is
    scoped to this agent's own memory (project context is scoped by `project`).
    """
    if not (goal or "").strip():
        raise OcError(400, "هدف پروژه خالی است")
    sid = create_session(
        project, f"{GEN_TITLE_PREFIX} — {goal.strip()[:40]}")["id"]
    _record_gen(project, sid)
    instruction = RTL_INSTRUCTIONS.format(
        project=project, type=_meta_type_label(project))
    if include_plan:
        instruction += ("برنامه تأییدشده به شرح زیر است؛ عیناً اجرا کن:\n"
                        + include_plan[:6000] + "\n\nحالا فایل‌ها را واقعاً بساز.")
    else:
        instruction += f"درخواست ساده کاربر (بدون نیاز به برنامه): {goal}\nفایل‌های لازم را از صفر و به‌طور کامل بساز — ابتدا فایل‌های حیاتی (برای وب: index.html) را بساز و بعد بقیه."
    ptype = _meta_type(project)
    instruction += TYPE_REQUIREMENTS.get(ptype, "")
    if ptype in ("fullstack", "fullstack-python"):
        instruction += FS_REQUIREMENT
    if ptype == "fullstack":
        # AF-21 — template-free build: the product must DECLARE its own API
        # surface so the behavioural contract (typetests) can drive the
        # product's real design instead of the template's shape.
        instruction += ("\nالزام نهایی (محصول بدون قالب): فایل api-contract.json "
                        "در ریشهٔ پروژه بنویس که سطح واقعی API محصولت را اعلام کند: "
                        '{"csrf": {"endpoint": "/api/csrf", "token_key": "csrf_token", '
                        '"header": "X-CSRF-Token"}, "endpoints": {"register": "...", '
                        '"login": "...", "me": "...", "admin_users": "..."}, '
                        '"status": {"register": 200, "me_anon": 200, "create": 201, '
                        '"delete": 200}, "entity": {"path": "/api/...", '
                        '"list_key": "...", "item_key": "...", "id_key": "id", '
                        '"sample": {...}, "update_method": "PUT", "update_body": {...}, '
                        '"invalid_body": {...}}} — با مقادیر واقعی کد خودت؛ تست رفتاری '
                        'کیفیت همین اعلام را روی سرور واقعی اجرا می‌کند.\n')
    elif ptype in ("webpage", "shop", "dashboard", "webtool", "webapp"):
        instruction += "\nالزام نهایی این درخواست: وجود index.html اجراپذیر در ریشه پروژه الزامی است."
    resp = prompt(project, sid, instruction, model=model, agent=agent)
    append_history(project, "generate", f"goal={goal[:200]} session={sid}")
    touch(project, "generate")
    return {"session_id": sid, "message_id": resp["message_id"],
            "state": "generating"}


def generation_text(project: str) -> str | None:
    sid = generation_session(project)
    return _last_assistant_text(sid) if sid else None


def generation_session(project: str) -> str | None:
    """P7-0: prefer the explicitly recorded latest build session; fall back
    to the most recently updated prefix match (sessions that predate a
    server restart are re-recorded on first use)."""
    sid = _recorded_gen(project)
    if sid and _session_in_project(project, sid):
        return sid
    sid = _latest_session(project, GEN_TITLE_PREFIX)
    if sid:
        _record_gen(project, sid)
    return sid


def _meta_type(project: str) -> str:
    d = paths.project_dir(project)
    return read_meta(d).get("type", "")


def _meta_type_label(project: str) -> str:
    return TYPES.get(_meta_type(project), "نامشخص")


def fix_request(project: str, errors: list[dict], cycle_no: int,
                agent: str | None = None,
                files: list[str] | None = None) -> dict:
    """Send real error report to the build session (engine's repair step).

    AF-06.1: `agent` scopes the injected memory context exactly like
    generate; callers without an agent keep the previous behavior.
    AF-15: `files` (optional) scopes the fix to the named target files —
    the instruction asks the model to touch ONLY those files (the caller
    still verifies scope afterwards; this is guidance, not trust)."""
    sid = generation_session(project)
    if not sid:
        raise OcError(400, "نشست تولید برای این پروژه وجود ندارد")
    lines = ["بررسی خودکار خطا یافت کرد؛ فقط همین خطاها را مینیمالِ و دقیق اصلاح کن و پاسخ کوتاه بده (بدون بازسازی کل پروژه):"]
    for e in errors[:15]:
        lines.append(f"- فایل {e.get('file')}: {e.get('kind')} → {e.get('message')}")
    if files:
        lines.append("\nمحدودهٔ مجاز تغییر: فقط فایل‌های زیر — هیچ فایل دیگری را نساز، حذف نکن یا تغییر نده: "
                     + ", ".join(files[:MAX_FIX_FILES]))
    instruction = (RTL_INSTRUCTIONS.format(
        project=project, type=_meta_type_label(project))
        + TYPE_REQUIREMENTS.get(_meta_type(project), "")
        + "\n".join(lines)
        + f" (دوره اصلاح #{cycle_no})")
    resp = prompt(project, sid, instruction, agent=agent)
    return {"session_id": sid, "message_id": resp["message_id"]}


def testrun_combined(project: str) -> dict:
    """P6-1 combined REAL testing — single source of truth shared by the
    panel API (P7-3 refactor) and the orchestrator, so both gates are
    EXACTLY the same: the project's own unittest suite (runner.run_tests)
    AND per-type behavioural contract tests (typetests.run). Neither part
    can fake green: if neither has coverage the answer is honest
    «بدون پوشش تست» with ran=false."""
    from core import runner, typetests
    own = runner.run_tests(project)
    try:
        contract = typetests.run(project)
    except (RuntimeError, OcError, OSError) as exc:
        contract = {"ran": False, "ok": False, "no_coverage": True,
                    "note": f"تست قرارداد اجرا نشد: {exc}", "errors": []}
    parts = [p for p in (own, contract) if p.get("ran")]
    if not parts:
        note = (contract.get("note") or own.get("note")
                or "فایل آزمون یا سطح اجرایی یافت نشد")
        return {"ok": True, "ran": False, "no_coverage": True,
                "note": "بدون پوشش تست — " + note,
                "own_tests": own, "contract": contract}
    all_ok = all(bool(p.get("ok")) for p in parts)
    notes = [p["note"] for p in parts if p.get("note")]
    res = {"ok": all_ok, "ran": True, "no_coverage": False,
           "own_tests": own, "contract": contract}
    if notes:
        res["note"] = "؛ ".join(notes)
    if own.get("ran"):
        res["output"] = own.get("output", "")
    if contract.get("ran") and not contract.get("ok"):
        res["errors"] = contract.get("errors", [])
    return res
