"""Product-type QA adapters using the real existing engines."""
from __future__ import annotations

import zipfile
from pathlib import Path

from core import config, paths
from core.engines import common, get_engine


def game(project: str, ptype: str) -> dict:
    eng = get_engine(ptype)
    d = paths.project_dir(project)
    val = eng.validate(d)
    if not val["ok"]:
        return {"ok": False, "checks": {}, "problems": val["problems"],
                "note": "engine-validate-failed"}
    ex = eng.run(project, {}, common.RunLog())
    checks = ex.get("checks") or {}
    required = (("menu_start", "input_move", "jump", "coin_score", "level2",
                 "level3", "win", "lose", "save", "overlay_hidden")
                if ptype == "game2d" else
                ("webgl", "renderer", "scene", "camera_interaction",
                 "glb_loaded", "animation", "responsive"))
    failed = [k for k in required if checks.get(k) is not True]
    return {"ok": not failed, "checks": checks, "problems": failed,
            "evidence": {"artifacts": [str(p.relative_to(d)) for p in d.rglob("*")
                                       if p.is_file()][:40]}}


def api(project: str) -> dict:
    eng = get_engine("api")
    d = paths.project_dir(project)
    val = eng.validate(d)
    if not val["ok"]:
        return {"ok": False, "problems": val["problems"]}
    ex = eng.run(project, {}, common.RunLog())
    checks = ex.get("checks") or {}
    failed = [k for k in ("health", "empty", "create", "read", "update",
                          "delete", "gone", "invalid") if not checks.get(k)]
    return {"ok": not failed, "checks": checks, "problems": failed}


def python_tool(project: str) -> dict:
    eng = get_engine("python")
    d = paths.project_dir(project)
    val = eng.validate(d)
    if not val["ok"]:
        return {"ok": False, "problems": val["problems"]}
    ex = eng.run(project, {}, common.RunLog())
    checks = ex.get("checks") or {}
    failed = [k for k in ("exit_zero", "valid_json", "hash_64", "unittest")
              if not checks.get(k)]
    return {"ok": not failed, "checks": checks, "problems": failed}


def android(project: str, apk: str = "") -> dict:
    """Static APK verification. Device install/runtime stays NOT TESTED."""
    p = Path(apk) if apk else None
    if p is None or not p.is_file():
        candidates = sorted(config.PROJECT_ROOT.glob(
            "exports/android-builds/**/app-release.apk"))
        p = candidates[-1] if candidates else None
    if p is None or not p.is_file():
        return {"ok": False, "status": "NOT TESTED",
                "problems": ["apk-missing"], "device_runtime": "NOT TESTED"}
    checks = {"apk_exists": True, "sha256_len": len(common.sha256(p)) == 64}
    v = common.run([common.tool("apksigner"), "verify", "--print-certs", str(p)],
                   timeout=60)
    checks["signature"] = v["ok"]
    b = common.run([common.tool("aapt2"), "dump", "badging", str(p)], timeout=60)
    checks["badging"] = b["ok"] and "package:" in b["stdout"]
    with zipfile.ZipFile(p) as z:
        names = z.namelist()
    checks["classes_dex"] = "classes.dex" in names
    checks["local_assets"] = any(n.startswith("assets/") for n in names)
    manifest = config.PROJECT_ROOT / "projects" / project / "AndroidManifest.xml"
    checks["no_internet_permission"] = (not manifest.is_file() or
                                        "uses-permission" not in manifest.read_text(
                                            encoding="utf-8"))
    failed = [k for k, v in checks.items() if not v]
    return {"ok": not failed, "checks": checks, "problems": failed,
            "sha256": common.sha256(p), "apk": str(p),
            "device_runtime": "NOT TESTED"}
