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
