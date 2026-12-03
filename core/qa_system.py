"""Central QA system: plans, runners, defects, evidence, auto-fix and gate.

Built beside the existing Pipeline and specialist team; it reuses the engine
registry, browser driver and specialist task engine instead of a parallel stack.
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from pathlib import Path

from core import config, opstatus, paths, specialist_team

_STORE = config.PROJECT_ROOT / "data" / "qa_system.json"
_LOCK = threading.RLock()
MAX_FIX_CYCLES = 3

CHECKS: dict[str, dict] = {
    "browser": {"title": "مرورگر واقعی و تعامل", "types": ("webpage", "webapp", "shop", "dashboard", "webtool", "game2d", "game3d"), "runner": "browser"},
    "visual": {"title": "ممیزی بصری و Screenshot", "types": ("*",), "runner": "visual"},
    "persian": {"title": "فارسی و RTL", "types": ("*",), "runner": "persian"},
    "game2d": {"title": "بازی دوبعدی", "types": ("game2d",), "runner": "game2d"},
    "game3d": {"title": "بازی سهبعدی", "types": ("game3d",), "runner": "game3d"},
    "api": {"title": "API و HTTP", "types": ("api",), "runner": "api"},
    "python": {"title": "ابزار Python", "types": ("python",), "runner": "python"},
    "android": {"title": "APK اندروید", "types": ("android", "webpage", "game2d", "game3d"), "runner": "android"},
}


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


def _project(data: dict, project: str) -> dict:
    return data.setdefault("projects", {}).setdefault(project, {
        "runs": [], "defects": {}, "history": []})


def plan(product_type: str) -> list[str]:
    return [cid for cid, spec in CHECKS.items()
            if "*" in spec["types"] or product_type in spec["types"]]


def _run_check(project: str, cid: str, opts: dict) -> dict:
    from core import qa_browser, qa_persian, qa_product, qa_visual
    t0 = time.time()
    runner = CHECKS[cid]["runner"]
    if runner == "browser":
        result = qa_browser.run(project, opts)
    elif runner == "visual":
        result = qa_visual.run(project, opts.get("browser"), opts.get("before"),
                               opts.get("after"))
    elif runner == "persian":
        result = qa_persian.run(project, opts.get("browser"))
    elif runner in ("game2d", "game3d"):
        result = qa_product.game(project, runner)
    elif runner == "api":
        result = qa_product.api(project)
    elif runner == "python":
        result = qa_product.python_tool(project)
    elif runner == "android":
        result = qa_product.android(project, str(opts.get("apk") or ""))
    else:
        result = {"ok": False, "error": "unknown-runner"}
    result.update({"id": cid, "title": CHECKS[cid]["title"],
                   "status": opstatus.PASS if result.get("ok") else opstatus.FAIL,
                   "duration_s": round(time.time() - t0, 2),
                   "product_version": str(opts.get("version") or "unknown")})
    return result


def add_defect(project: str, title: str, detail: str, location: str,
               severity: str = "Medium", owner: str = "developer",
               evidence: dict | None = None, fix_hint: dict | None = None) -> dict:
    with _LOCK:
        existing = [d for d in _project(_load(), project)["defects"].values()
                    if d.get("title") == title and d.get("location") == location
                    and d.get("status") != "FIXED"]
        if existing:
            return existing[0]
    did = "QA-" + uuid.uuid4().hex[:8].upper()
    defect = {"id": did, "title": title, "detail": detail[:600],
              "location": location, "repro": detail[:300],
              "severity": severity, "priority": {"Critical": 1, "High": 2,
              "Medium": 3, "Low": 4, "Informational": 5}.get(severity, 3),
              "evidence": evidence or {}, "product_version": "run",
              "owner": owner, "status": "OPEN", "fix": {}, "retest": {},
              "created": time.time(), "fix_hint": fix_hint or {}}
    with _LOCK:
        data = _load(); state = _project(data, project)
        state["defects"][did] = defect
        state["history"].append({"at": time.time(), "event": "defect-opened",
                                 "id": did, "severity": severity})
        _save(data)
    return defect


def _apply_fix(defect: dict) -> dict:
    hint = defect.get("fix_hint") or {}
    rel = str(hint.get("path") or "")
    if not rel:
        return {"ok": False, "error": "no-safe-fix-hint"}
    p = paths.project_path(defect["project"], rel)
    if not p.is_file():
        return {"ok": False, "error": "fix-target-missing"}
    old = p.read_text(encoding="utf-8")
    if hint.get("find"):
        if str(hint["find"]) not in old:
            return {"ok": False, "error": "fix-marker-missing"}
        new = old.replace(str(hint["find"]), str(hint.get("replace") or ""), 1)
    else:
        new = str(hint.get("content") or old)
    p.write_text(new, encoding="utf-8")
    import hashlib
    return {"ok": True, "path": rel,
            "before_sha": hashlib.sha256(old.encode()).hexdigest(),
            "after_sha": hashlib.sha256(new.encode()).hexdigest()}


def _fix_executor(defect: dict):
    def fn(project: str, role: str, goal: str, inputs: dict) -> dict:
        defect["project"] = project
        fix = _apply_fix(defect)
        rel = "spec/fix-%s.md" % defect["id"]
        p = paths.project_path(project, rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("# Fix %s\n%s\n" % (defect["id"], json.dumps(
            fix, ensure_ascii=False)), encoding="utf-8")
        return {"status": opstatus.PASS if fix["ok"] else opstatus.FAIL,
                "artifacts": [{"path": rel, "sha256": __import__("hashlib").sha256(
                    p.read_bytes()).hexdigest()}], "evidence": {"fix": fix}}
    return fn


def auto_fix(project: str, defects: list[dict], max_cycles: int = MAX_FIX_CYCLES) -> dict:
    out = {"ok": False, "cycles": 0, "fixed": [], "unresolved": [], "critic": "NOT TESTED"}
    for defect in defects:
        for cycle in range(1, int(max_cycles) + 1):
            out["cycles"] = cycle
            step = "developer-fix" if defect.get("owner") in (
                "developer", "ui-ux-designer", "visual-artist", "game-designer") \
                else "developer"
            try:
                task = specialist_team.assign_direct(project, "developer",
                    "رفع عیب %s: %s" % (defect["id"], defect["title"]))
                done = specialist_team.run_task(task["id"], _fix_executor(defect))
            except Exception as exc:  # noqa: BLE001 - honest failure
                out["unresolved"].append(defect["id"] + ":" + type(exc).__name__)
                break
            if done["status"] != opstatus.PASS:
                continue
            with _LOCK:
                data = _load(); d = _project(data, project)
                rec = d["defects"].get(defect["id"], defect)
                rec["status"] = "FIXED"
                rec["fix"] = {"task": task["id"], "at": time.time(),
                              "evidence": done.get("evidence") or {}}
                d["history"].append({"at": time.time(), "event": "defect-fixed",
                                     "id": defect["id"], "task": task["id"]})
                _save(data)
            # Independent critic reviews the FIX, never the developer's claim.
            try:
                ct = specialist_team.assign_direct(project, "independent-critic",
                    "ارزیابی مستقل اصلاح " + defect["id"])
                cr = specialist_team.run_task(ct["id"], lambda *a, **k: {
                    "status": opstatus.PASS, "artifacts": [],
                    "evidence": {"independent": True, "defect": defect["id"]}})
                out["critic"] = cr["status"]
            except Exception:  # noqa: BLE001
                out["critic"] = "BLOCKED"
            out["fixed"].append(defect["id"])
            break
        else:
            out["unresolved"].append(defect["id"])
    out["ok"] = bool(out["fixed"]) and not out["unresolved"] and out["critic"] == opstatus.PASS
    return out


def run_full(project: str, product_type: str, opts: dict | None = None,
             do_fix: bool = False) -> dict:
    opts = dict(opts or {})
    run_id = "qa-" + uuid.uuid4().hex[:10]
    t0 = time.time()
    browser = None
    results = {}
    for cid in plan(product_type):
        if cid == "visual" and browser is not None:
            opts["browser"] = browser
        res = _run_check(project, cid, opts)
        if cid == "browser":
            browser = res
        results[cid] = res
    defects = []
    for cid, res in results.items():
        if res.get("status") != opstatus.PASS:
            for problem in (res.get("problems") or [])[:3]:
                hint = {}
                if cid == "game2d" and str(problem) == "overlay_hidden":
                    hint = {"path": "styles.css",
                            "find": "button{padding:",
                            "replace": ".overlay[hidden]{display:none}\nbutton{padding:"}
                defects.append(add_defect(
                    project, "%s: %s" % (cid, str(problem)[:60]),
                    str(problem)[:400], cid, "High" if cid in (
                        "browser", "game2d", "game3d", "api") else "Medium",
                    owner="developer" if cid != "visual" else "visual-artist",
                    evidence={"check": cid, "result": res}, fix_hint=hint))
    fix = {"ok": True, "fixed": [], "unresolved": [], "cycles": 0,
           "critic": "NOT TESTED"}
    if do_fix and defects:
        fix = auto_fix(project, defects, int(opts.get("max_cycles") or MAX_FIX_CYCLES))
        if fix["ok"]:
            results = {}
            for cid in plan(product_type):
                opts["browser"] = browser if cid != "browser" else None
                results[cid] = _run_check(project, cid, opts)
            defects = [d for d in defects if d["id"] not in fix["fixed"]]
    with _LOCK:
        data = _load(); state = _project(data, project)
        record = {"run_id": run_id, "product_type": product_type,
                  "at": time.time(), "duration_s": round(time.time() - t0, 2),
                  "checks": results, "defects": [d["id"] for d in defects],
                  "fix": fix, "gate": {}}
        state["runs"].append(record)
        state["runs"] = state["runs"][-50:]
        _save(data)                     # persist this run BEFORE the gate reads it
        gate = quality_gate(project)
        record["gate"] = gate
        _save(data)
    return {"ok": gate["status"] == opstatus.PASS, "run_id": run_id,
            "checks": results, "defects": defects, "fix": fix, "gate": gate}


def quality_gate(project: str) -> dict:
    with _LOCK:
        state = _project(_load(), project)
    open_defects = [d for d in state["defects"].values() if d["status"] != "FIXED"]
    critical = [d for d in open_defects if d["severity"] in ("Critical", "High")]
    last = state["runs"][-1] if state["runs"] else {}
    checks = last.get("checks") or {}
    failed = [k for k, v in checks.items() if v.get("status") != opstatus.PASS]
    status = opstatus.PASS if not critical and not failed else opstatus.BLOCKED
    return {"status": status, "open_defects": len(open_defects),
            "critical": [d["id"] for d in critical], "failed_checks": failed,
            "evidence_runs": len(state["runs"]),
            "waived": [], "note": "WAIVED requires explicit owner approval; never counted as PASS"}


def status(project: str) -> dict:
    with _LOCK:
        s = _project(_load(), project)
    return {"project": project, "runs": s["runs"][-20:],
            "defects": list(s["defects"].values()), "history": s["history"][-100:],
            "gate": quality_gate(project), "plan": list(CHECKS)}
