"""Single build dispatcher: project type → engine selection → build → verify → run.

This uses the existing Engine Registry; it does not create a second registry or
a parallel pipeline.  Every report carries run identity and artifact SHA-256.
"""
from __future__ import annotations

from pathlib import Path

from core import paths
from core.engines import common, select_engine
from core.engines.registry import EngineError


def run(project: str, product_type: str, opts: dict | None = None) -> dict:
    opts = dict(opts or {})
    d = paths.project_dir(project)          # containment, never another project
    eng, available = select_engine(product_type)
    log = common.RunLog()
    report = {"ok": False, "project": project, "product_type": product_type,
              "engine": eng.id, "available": available, "steps": [],
              "run_id": None, "git_sha": None}
    try:
        built = eng.build(project, opts, log)
        report["build"] = built
        report["run_id"] = built.get("run_id")
        report["git_sha"] = built.get("git_sha")
        if not built.get("ok") or not built.get("output_dir"):
            report["error"] = built.get("error") or "engine-build-failed"
            report["steps"] = log.steps
            return report
        out_dir = Path(built["output_dir"])
        if not out_dir.is_absolute():
            out_dir = common.config.PROJECTS_DIR / out_dir
        verified = eng.verify_artifacts(out_dir, log, built)
        report["verification"] = verified
        if not built.get("ok") or not verified.get("ok"):
            report["error"] = built.get("error") or verified.get("problems")
            report["steps"] = log.steps
            return report
        if opts.get("run", True) and hasattr(eng, "run"):
            report["execution"] = eng.run(project, opts, log)
        report["ok"] = bool(report.get("execution", {"ok": True}).get("ok"))
        report["artifacts"] = built.get("artifacts") or {}
    except EngineError as exc:
        report["error"] = exc.message
        report["status_code"] = exc.status
    except Exception as exc:  # noqa: BLE001 — honest failure, never fake PASS
        report["error"] = type(exc).__name__ + ": " + str(exc)[:300]
    report["steps"] = log.steps
    return report


def run_apk_pipeline(source_project: str, wrapper_project: str,
                     product_type: str, opts: dict | None = None) -> dict:
    """Single ordered Web/Game → signed APK path using the existing registry.

    Stages: selection → planning → build/package/sign → verify → runtime.
    A failed stage stops the chain; runtime device status is never faked.
    """
    opts = dict(opts or {})
    log = common.RunLog()
    stages: list[dict] = []
    report = {"ok": False, "project": source_project, "wrapper": wrapper_project,
              "product_type": product_type, "stages": stages, "run_id": None,
              "git_sha": None, "sha256": None, "apk": None}

    def stage(name, fn):
        try:
            result = fn()
            stages.append({"stage": name, "status": "PASS", "result": result})
            return result
        except Exception as exc:  # noqa: BLE001 - honest per-stage failure
            stages.append({"stage": name, "status": "FAIL",
                           "error": type(exc).__name__ + ": " + str(exc)[:300]})
            raise

    try:
        eng = stage("engine-selection", lambda: __import__(
            "core.engines.registry", fromlist=["get_engine"]).get_engine("web-apk"))
        av = stage("environment-availability", eng.available)
        if not av.get("ok"):
            stages.append({"stage": "environment-availability",
                           "status": "BLOCKED", "error": av.get("notes")})
            return report
        stage("planning", lambda: paths.project_dir(source_project))
        stage("wrapper-init", lambda: (common.config.PROJECTS_DIR /
                                       wrapper_project).mkdir(parents=True, exist_ok=True))
        opts.update({"source_project": source_project,
                     "product_type": product_type})
        built = stage("build-package-sign", lambda: eng.build(
            wrapper_project, opts, log))
        report["run_id"] = built.get("run_id")
        report["git_sha"] = built.get("git_sha")
        report["apk"] = built.get("apk")
        report["sha256"] = built.get("sha256")
        verified = stage("artifact-verification", lambda: eng.verify_artifacts(
            Path(built["output_dir"]), log, built))
        if not verified.get("ok"):
            stages.append({"stage": "artifact-verification", "status": "FAIL",
                           "error": verified.get("problems")})
            return report
        runtime = stage("install-runtime-verification", lambda: eng.run(
            wrapper_project, {"report": built}, log))
        stages.append({"stage": "device-runtime",
                       "status": runtime.get("status", "NOT TESTED"),
                       "reason": runtime.get("reason", "")})
        report["runtime"] = runtime
        report["ok"] = bool(built.get("ok") and verified.get("ok"))
    except Exception:
        pass
    report["steps"] = log.steps
    return report
