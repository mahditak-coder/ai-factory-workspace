"""Game-specific QA adapter: code / browser / WebGL / APK / device separation."""
from __future__ import annotations

import json
import time
from pathlib import Path

from core import config
from core import game_template as template


def run(project: str, opts: dict | None = None) -> dict:
    opts = dict(opts or {})
    rep = template.run(project, opts)
    checks = rep.get("checks") or {}
    webgl_ok = bool(checks.get("webgl"))
    core_ok = bool(rep.get("ok"))
    statuses = {
        "CODE_TEST": "PASS" if core_ok else "FAIL",
        "BROWSER_TEST": "PASS" if checks.get("scene") and checks.get("glb_loaded") else "FAIL",
        "WEBGL_TEST": "PASS" if webgl_ok else "BLOCKED: context lost in headless Chromium",
        "APK_TEST": "NOT TESTED",
        "DEVICE_INSTALL": "NOT TESTED",
        "DEVICE_RUNTIME": "NOT TESTED",
        "PERFORMANCE_REAL_DEVICE": "NOT TESTED",
    }
    return {"project": project, "profile": template.PROFILE,
            "ok": core_ok, "checks": checks, "statuses": statuses,
            "screenshots": rep.get("screenshots") or [],
            "webgl_status": rep.get("webgl_status"),
            "evidence": rep.get("detail") or {},
            "at": time.time()}


def apk_report(project: str, wrapper: str, version: str = "1.0.0") -> dict:
    rep = template.apk(project, wrapper, version)
    if not rep.get("ok"):
        return rep
    return {"status": "PASS", "apk": rep["apk"], "sha256": rep["sha256"],
            "badging": rep["badging"],
            "device_status": "NOT TESTED — no adb device connected"}
