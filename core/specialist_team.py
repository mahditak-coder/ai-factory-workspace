"""Phase 06 — real specialist team engine built on the existing contracts.

Roles live in ``core.specialists``; model execution goes through
``core.agent_collaboration.run_specialist``.  This module only adds task
assignment, dependency/artifact handoff, independent critique, bounded fix
loops and durable history — no second role registry or parallel pipeline.
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import core.config as config
from core import opstatus, specialists

_STORE = config.PROJECT_ROOT / "data" / "specialist_team.json"
_LOCK = threading.RLock()
VERSION = "1.0.0"
MAX_FIX_CYCLES = 2

# Ordered collaboration graph. Roles in one `group` are independent and may
# run in parallel. A task id is unique so `developer` can be called twice
# (build, then bounded fix) without mixing histories.
WORKFLOW: tuple[dict, ...] = (
    {"id": "game-director", "role": "game-director", "deps": (), "group": 0},
    {"id": "product-architect", "role": "product-architect", "deps": (), "group": 0},
    {"id": "game-designer", "role": "game-designer", "deps": ("game-director", "product-architect"), "group": 1},
    {"id": "market-research", "role": "market-researcher", "deps": ("game-director",), "group": 1},
    {"id": "software-architect", "role": "software-architect", "deps": ("game-designer",), "group": 2},
    {"id": "combat-design", "role": "combat-designer", "deps": ("game-designer",), "group": 2},
    {"id": "art-direction", "role": "art-director", "deps": ("game-designer",), "group": 2},
    {"id": "ui-ux", "role": "ui-ux-designer", "deps": ("software-architect",), "group": 3},
    {"id": "visual-artist", "role": "visual-artist", "deps": ("art-direction",), "group": 3},
    {"id": "character-artist", "role": "character-artist", "deps": ("art-direction",), "group": 3},
    {"id": "environment-artist", "role": "environment-artist", "deps": ("art-direction",), "group": 3},
    {"id": "technical-artist", "role": "technical-artist", "deps": ("art-direction", "software-architect"), "group": 3},
    {"id": "sound-designer", "role": "audio-designer", "deps": ("game-designer",), "group": 3},
    {"id": "animator", "role": "animator", "deps": ("character-artist",), "group": 4},
    {"id": "vfx-artist", "role": "vfx-artist", "deps": ("combat-design", "technical-artist"), "group": 4},
    {"id": "ai-programmer", "role": "ai-programmer", "deps": ("combat-design", "environment-artist"), "group": 4},
    {"id": "gameplay-programmer", "role": "gameplay-programmer", "deps": ("animator", "ai-programmer", "vfx-artist"), "group": 5},
    {"id": "developer", "role": "developer", "deps": ("ui-ux", "visual-artist", "sound-designer"), "group": 5},
    {"id": "threejs-engineer", "role": "threejs-engineer", "deps": ("gameplay-programmer", "developer", "technical-artist"), "group": 6},
    {"id": "android-engineer", "role": "android-engineer", "deps": ("threejs-engineer",), "group": 7},
    {"id": "performance-specialist", "role": "performance-specialist", "deps": ("threejs-engineer", "vfx-artist"), "group": 7},
    {"id": "critic", "role": "independent-critic", "deps": ("developer", "threejs-engineer"), "independent": True, "group": 8},
    {"id": "developer-fix", "role": "developer", "deps": ("critic",), "group": 9, "conditional": "issues"},
    {"id": "qa", "role": "qa-engineer", "deps": ("android-engineer", "performance-specialist", "developer", "developer-fix"), "group": 10},
    {"id": "final-review", "role": "independent-critic", "deps": ("qa",), "independent": True, "group": 11},
    {"id": "release", "role": "release-engineer", "deps": ("final-review",), "group": 12},
)

# Explicit reviewer + acceptance contract for every workflow role.
REVIEWERS = {
    "game-director": "independent-critic", "product-architect": "game-director",
    "game-designer": "game-director", "market-researcher": "game-director",
    "software-architect": "game-director", "combat-designer": "game-director",
    "art-director": "game-director", "ui-ux-designer": "art-director",
    "visual-artist": "art-director", "character-artist": "art-director",
    "environment-artist": "art-director", "technical-artist": "software-architect",
    "audio-designer": "game-director", "animator": "game-director",
    "vfx-artist": "technical-artist", "ai-programmer": "combat-designer",
    "gameplay-programmer": "qa-engineer", "developer": "independent-critic",
    "threejs-engineer": "qa-engineer", "android-engineer": "qa-engineer",
    "performance-specialist": "qa-engineer", "qa-engineer": "independent-critic",
    "independent-critic": "game-director", "release-engineer": "independent-critic",
}
ROLE_STATUSES = ("DEFINED", "SCHEDULED", "RUNNING", "COMPLETED",
                 "FAILED", "BLOCKED", "NOT_TESTED")



def _load() -> dict:
    try:
        d = json.loads(_STORE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(data: dict) -> None:
    _STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = _STORE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(_STORE)


def provider_status() -> dict:
    """READ-ONLY availability of real models/providers; never exposes keys."""
    out = {"ok": False, "connection": opstatus.BLOCKED,
           "models": [], "cost_data": False, "note": ""}
    try:
        from core.model_gateway import gateway
        st = gateway().status()
        models = gateway().list_models() or []
        out["models"] = [str((m or {}).get("id") or m.get("name") or "")[:80]
                         for m in models[:30] if isinstance(m, dict)]
        out["ok"] = bool(st.get("running") or st.get("ok") or models)
        out["connection"] = opstatus.PASS if out["ok"] else opstatus.BLOCKED
        out["note"] = ("مدلها از Registry واقعی Factory شناسایی شدند" if out["ok"]
                       else "هیچ Provider/model در دسترس نیست")
    except Exception as exc:  # noqa: BLE001 - honest, never fake a connection
        out["note"] = "provider-unavailable:" + type(exc).__name__
    return out


def profiles() -> list[dict]:
    prov = provider_status()
    ids = {step["role"] for step in WORKFLOW}
    out = []
    for rid in sorted(ids):
        r = specialists.get(rid)
        if r is None:
            continue
        out.append({
            "id": r.id, "title": r.title, "version": VERSION,
            "purpose": r.purpose, "responsibilities": list(r.responsibilities),
            "inputs": list(r.inputs), "outputs": [a.path for a in r.artifacts],
            "tools": list(r.allowed_scopes),
            "acceptance": list(r.acceptance),
            "dependencies": list(r.depends_on),
            "provider_required": rid not in ("market-researcher", "level-designer"),
            "connection": prov["connection"],
        })
    return out


def workflow() -> list[dict]:
    return [dict(s) for s in WORKFLOW]


def _project_state(data: dict, project: str) -> dict:
    return data.setdefault("projects", {}).setdefault(project, {
        "tasks": {}, "by_step": {}, "artifacts": {}, "history": [], "cycles": 0,
        "violations": [], "release": {"status": opstatus.NOT_TESTED}})


def _handoff(state: dict, step: dict) -> dict:
    out = {}
    for dep in step["deps"]:
        task = state["tasks"].get(state.get("by_step", {}).get(dep, ""))
        if task and task.get("artifacts"):
            out[dep] = task["artifacts"]
    return out


def assign(project: str, step_id: str, goal: str,
           inputs: dict | None = None) -> dict:
    step = next((s for s in WORKFLOW if s["id"] == step_id), None)
    if step is None:
        raise KeyError("unknown-step:" + step_id)
    with _LOCK:
        data = _load(); state = _project_state(data, project)
        for dep in step["deps"]:
            t = state["tasks"].get(state.get("by_step", {}).get(dep, ""))
            if not t or t.get("status") != opstatus.PASS:
                raise ValueError("dependency-not-satisfied:" + dep)
        tid = "sp-%s-%s" % (step_id, uuid.uuid4().hex[:8])
        task = {"id": tid, "step": step_id, "role": step["role"],
                "project": project, "goal": str(goal)[:2000],
                "inputs": inputs or {}, "handoff": _handoff(state, step),
                "status": opstatus.NOT_TESTED, "attempts": 0,
                "artifacts": [], "error": "", "created": time.time(),
                "started": 0, "finished": 0, "independent": bool(
                    step.get("independent"))}
        state["tasks"][tid] = task
        state.setdefault("by_step", {})[step_id] = tid
        state["history"].append({"at": time.time(), "event": "assigned",
                                 "task": tid, "role": step["role"]})
        _save(data)
        return task


def assign_direct(project: str, role: str, goal: str) -> dict:
    """QA-driven fix task: explicit specialist, no upstream DAG prerequisite."""
    if specialists.get(role) is None:
        raise KeyError("unknown-role:" + role)
    with _LOCK:
        data = _load(); state = _project_state(data, project)
        tid = "sp-qafix-" + uuid.uuid4().hex[:8]
        task = {"id": tid, "step": "qa-fix", "role": role, "project": project,
                "goal": str(goal)[:2000], "inputs": {}, "handoff": {},
                "status": opstatus.NOT_TESTED, "attempts": 0, "artifacts": [],
                "error": "", "created": time.time(), "started": 0, "finished": 0,
                "independent": False, "qa_driven": True}
        state["tasks"][tid] = task
        state["history"].append({"at": time.time(), "event": "assigned",
                                 "task": tid, "role": role, "qa_driven": True})
        _save(data)
        return task


def _default_executor(project: str, role: str, goal: str, inputs: dict) -> dict:
    prov = provider_status()
    if not prov["ok"]:
        return {"status": opstatus.BLOCKED,
                "error": "no-real-provider-connected", "artifacts": []}
    from core import agent_collaboration as ac
    return ac.run_specialist(project, role, goal)


def run_task(task_id: str, executor=None, **kwargs) -> dict:
    with _LOCK:
        data = _load()
        state = next((s for s in data.get("projects", {}).values()
                      if any(t["id"] == task_id for t in s["tasks"].values())), None)
        if state is None:
            raise KeyError("task-not-found:" + task_id)
        task = state["tasks"][task_id]
    fn = executor or _default_executor
    task["attempts"] += 1
    task["started"] = time.time()
    task["status"] = "RUNNING"
    try:
        result = fn(task["project"], task["role"], task["goal"],
                    {"inputs": task["inputs"], "handoff": task["handoff"],
                     "step": task["step"], **kwargs})
        if not isinstance(result, dict):
            raise TypeError("executor-result-not-dict")
        task["status"] = result.get("status", opstatus.FAIL)
        task["artifacts"] = list(result.get("artifacts") or [])
        task["error"] = str(result.get("error") or "")[:400]
        task["evidence"] = result.get("evidence") or {}
        if task["status"] == opstatus.PASS and task["artifacts"]:
            state["artifacts"][task["id"]] = task["artifacts"]
    except Exception as exc:  # noqa: BLE001 - retryable failure, never fake PASS
        task["status"] = opstatus.FAIL
        task["error"] = type(exc).__name__ + ": " + str(exc)[:300]
    task["finished"] = time.time()
    with _LOCK:
        # Reload before writing: parallel specialists must not overwrite each
        # other's durable results with a stale copy of the store.
        data = _load()
        state = data.get("projects", {}).get(task["project"])
        if state is not None and task_id in state["tasks"]:
            state["tasks"][task_id].update({
                "status": task["status"], "attempts": task["attempts"],
                "artifacts": task["artifacts"], "error": task["error"],
                "evidence": task.get("evidence") or {},
                "started": task["started"], "finished": task["finished"]})
            if task["status"] == opstatus.PASS and task["artifacts"]:
                state["artifacts"][task_id] = task["artifacts"]
            state["history"].append({"at": time.time(), "event": "finished",
                                     "task": task_id, "role": task["role"],
                                     "status": task["status"]})
            _save(data)
    return dict(task)


def _run_group(project: str, goal: str, steps: list[dict], executor) -> dict:
    tasks = {}
    for st in steps:
        t = assign(project, st["id"], goal)
        tasks[st["id"]] = t
    if len(steps) == 1:
        return {steps[0]["id"]: run_task(tasks[steps[0]["id"]]["id"], executor)}
    with ThreadPoolExecutor(max_workers=min(4, len(steps))) as pool:
        futures = {sid: pool.submit(run_task, t["id"], executor)
                   for sid, t in tasks.items()}
        return {sid: f.result() for sid, f in futures.items()}


def run_workflow(project: str, goal: str, executor=None,
                 max_fix_cycles: int = MAX_FIX_CYCLES) -> dict:
    """One connected collaboration run; fix loop is bounded and audited."""
    report = {"ok": False, "project": project, "goal": str(goal)[:2000],
              "tasks": [], "cycles": 0, "issues": [],
              "release": {"status": opstatus.BLOCKED}, "violations": []}
    for rid in ("product-architect", "developer", "independent-critic",
                "qa-engineer"):
        if specialists.get(rid) is None:
            report["violations"].append("missing-role:" + rid)
            return report
    # Independent critic must never be executed by the developer identity.
    report["critic_independent"] = (
        next(s for s in WORKFLOW if s["id"] == "critic")["role"] != "developer"
        and next(s for s in WORKFLOW if s["id"] == "final-review").get("independent") is True)

    by_group: dict[int, list[dict]] = {}
    for step in WORKFLOW:
        by_group.setdefault(step["group"], []).append(step)
    fix_step = next((x for x in WORKFLOW if x.get("conditional") == "issues"), None)
    qa_step = next((x for x in WORKFLOW if x["id"] == "qa"), None)
    final_step = next((x for x in WORKFLOW if x["id"] == "final-review"), None)

    cycle = 0
    try:
        for group in sorted(by_group):
            steps = by_group[group]
            if fix_step and group == fix_step["group"]:  # bounded fix loop
                for cycle in range(1, int(max_fix_cycles) + 1):
                    review = _run_group(project, goal, [
                        s for s in WORKFLOW if s["id"] == "critic"], executor)
                    report["tasks"].extend(review.values())
                    issues = list(review["critic"].get("evidence", {}).get("issues") or [])
                    report["issues"] = issues
                    if not issues:
                        break
                    fix = _run_group(project, goal, [
                        s for s in WORKFLOW if s["id"] == "developer-fix"], executor)
                    report["tasks"].extend(fix.values())
                    if fix["developer-fix"]["status"] == opstatus.PASS:
                        report["issues"] = []      # fix claims resolution
                    qa = _run_group(project, goal, [
                        s for s in WORKFLOW if s["id"] == "qa"], executor)
                    report["tasks"].extend(qa.values())
                    if qa["qa"]["status"] == opstatus.PASS and not report["issues"]:
                        break
                report["cycles"] = cycle
                continue
            if qa_step and group == qa_step["group"] and any(
                    t["step"] == "qa" for t in report["tasks"]):
                continue
            results = _run_group(project, goal, steps, executor)
            report["tasks"].extend(results.values())
            if final_step and group == final_step["group"]:
                late = results["final-review"].get("evidence", {}).get("issues") or []
                if late:
                    report["issues"] = late
    except Exception as exc:  # noqa: BLE001
        report["violations"].append("workflow-error:" + type(exc).__name__)
    with _LOCK:
        data = _load(); state = _project_state(data, project)
        state["cycles"] = report["cycles"]
        state["violations"] = report["violations"]
        failed = [t for t in report["tasks"] if t["status"] != opstatus.PASS]
        release_ok = not failed and report["critic_independent"] and not report["issues"]
        state["release"] = {"status": opstatus.PASS if release_ok else opstatus.BLOCKED,
                            "reason": "" if release_ok else "unresolved-issues-or-failed-task"}
        report["release"] = state["release"]
        report["ok"] = release_ok
        report["history"] = state["history"][-200:]
        _save(data)
    return report


def _role_status(role: str, tasks) -> str:
    if specialists.get(role) is None:
        return "NOT_TESTED"
    rows = [t for t in tasks if t.get("role") == role]
    if not rows:
        return "DEFINED"
    row = max(rows, key=lambda t: float(t.get("created") or 0))
    st = row.get("status")
    if st == "RUNNING":
        return "RUNNING"
    if st == opstatus.PASS:
        return "COMPLETED"
    if st == opstatus.FAIL:
        return "BLOCKED" if "BLOCKED" in str(row.get("error") or "") else "FAILED"
    if st == opstatus.BLOCKED:
        return "BLOCKED"
    if st == opstatus.NOT_TESTED:
        return "SCHEDULED"
    return "NOT_TESTED"


def role_contract(project: str) -> dict:
    """Defined vs actually executed status for every workflow role."""
    with _LOCK:
        state = _project_state(_load(), project)
    tasks = list(state["tasks"].values())
    out = {}
    for role in sorted({s["role"] for s in WORKFLOW}):
        r = specialists.get(role)
        out[role] = {
            "status": _role_status(role, tasks),
            "reviewer": REVIEWERS.get(role, "independent-critic"),
            "acceptance": list(r.acceptance) if r else [],
            "outputs": [a.path for a in r.artifacts] if r else [],
            "responsibilities": list(r.responsibilities) if r else [],
        }
    return out


def status(project: str) -> dict:
    with _LOCK:
        state = _project_state(_load(), project)
    return {"project": project, "tasks": list(state["tasks"].values()),
            "artifacts": state["artifacts"], "history": state["history"][-200:],
            "cycles": state["cycles"], "release": state["release"],
            "violations": state["violations"], "provider": provider_status(),
            "roles": role_contract(project)}
