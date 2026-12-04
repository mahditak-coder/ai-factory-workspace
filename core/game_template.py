"""Reusable 3D action-game template: scaffold, run, QA and WebAPK packaging."""
from __future__ import annotations

import json
import re
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

from core import config, paths
from core import game_asset_pipeline as assets
from core.engines import common
from core.engines.android import AndroidEngine

TEMPLATE = Path(__file__).resolve().parents[0] / "assets" / "games" / "action3d"
VENDOR = Path(__file__).resolve().parents[0] / "assets" / "games" / "3d" / "vendor" / "three"
PROFILE = {
    "device": "Poco X3 Pro", "android": "12", "arch": "ARM64",
    "quality_levels": {"low": {"particles": 30, "shadows": False, "pixel_ratio": 1},
                       "medium": {"particles": 70, "shadows": True, "pixel_ratio": 1},
                       "high": {"particles": 120, "shadows": True, "pixel_ratio": 2}},
    "target_fps": 60, "min_fps": 30, "budget_mb": 40,
}


def create(project: str, opts: dict | None = None) -> dict:
    opts = dict(opts or {})
    d = paths.project_dir(project)
    if not TEMPLATE.is_dir() or not VENDOR.is_dir():
        raise FileNotFoundError("action3d-template-missing")
    replace = bool(opts.get("replace"))
    copied = []
    def put(src: Path, rel: str):
        dst = d / rel
        if dst.exists() and not replace:
            raise FileExistsError("existing-product-file-not-replaced:" + rel)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        copied.append(rel)
    for src in sorted(TEMPLATE.rglob("*")):
        if src.is_file():
            put(src, src.relative_to(TEMPLATE).as_posix())
    for src in sorted(VENDOR.rglob("*")):
        if src.is_file():
            put(src, "vendor/three/" + src.relative_to(VENDOR).as_posix())
    (d / "meta.json").write_text(json.dumps({
        "name": project, "type": "game3d", "version": str(opts.get("version") or "1.0.0"),
        "engine": "threejs-r180", "template": "action3d"}, ensure_ascii=False),
        encoding="utf-8")
    rec = assets.register(project, "assets/models/hero_animated.glb",
                          "AI-Factory procedural GLB", "generated-by-factory",
                          "model")
    return {"ok": True, "project": project, "files": copied,
            "asset": rec, "profile": PROFILE}


def run(project: str, opts: dict | None = None) -> dict:
    """Real Chromium run with in-page interaction and combat self-test."""
    opts = dict(opts or {})
    d = paths.project_dir(project)
    chrome = common.tool("chromium-browser")
    if not chrome:
        return {"ok": False, "error": "chromium-missing", "checks": {}}
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    handler = lambda *a, **k: SimpleHTTPRequestHandler(*a, directory=str(d), **k)
    srv = ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    out = {"ok": False, "checks": {}, "screenshots": [], "port": port}
    try:
        base = "http://127.0.0.1:%d/index.html?selftest=1&quality=%s" % (
            port, str(opts.get("quality") or "high"))
        for _ in range(30):
            try:
                urllib = __import__("urllib.request", fromlist=["urlopen"])
                urllib.urlopen(base.replace("?selftest=1", ""), timeout=1)
                break
            except Exception:
                time.sleep(.15)
        r = common.run([chrome] + ["--headless", "--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader-webgl", "--enable-unsafe-swiftshader"]
                        + ["--virtual-time-budget=6000", "--dump-dom", base],
                       timeout=90)
        m = re.search(r'<pre id="selftest"[^>]*>(.*?)</pre>', (r.get("stdout") or ""), re.S)
        payload = {}
        if m:
            try: payload = json.loads(m.group(1))
            except ValueError: payload = {"error": "bad-selftest-json"}
        out["checks"] = payload.get("checks") or {}
        out["detail"] = {"combat": payload.get("combat"), "vfx": payload.get("vfx")}
        shot = config.PROJECT_ROOT / "WORKDIR" / "game-qa" / (project + ".png")
        shot.parent.mkdir(parents=True, exist_ok=True)
        sr = common.run([chrome] + ["--headless", "--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader-webgl", "--enable-unsafe-swiftshader"]
                         + ["--window-size=1024,640", "--virtual-time-budget=2500",
                         "--screenshot=" + str(shot), base], timeout=90)
        if sr["ok"] and shot.is_file():
            out["screenshots"].append({"path": str(shot.relative_to(
                config.PROJECT_ROOT)), "sha256": common.sha256(shot),
                "bytes": shot.stat().st_size})
        out["ok"] = bool(payload.get("ok"))
        out["webgl_status"] = ("PASS" if payload.get("checks", {}).get("webgl")
                               else "BLOCKED: context lost in headless Chromium")
    finally:
        srv.shutdown(); srv.server_close()
    return out


def apk(project: str, wrapper: str, version: str = "1.0.0") -> dict:
    """Sign with the existing TEST key only; never create or change a key."""
    from core.engines import webapk
    (config.PROJECTS_DIR / wrapper).mkdir(parents=True, exist_ok=True)
    eng = webapk.WebApkEngine()
    rep = eng.build(wrapper, {
        "source_project": project, "product_type": "game3d-web",
        "package": "com.aifactory.test.action3d", "label": "Factory Action 3D",
        "version": version, "replace": True}, common.RunLog())
    if not rep.get("ok"):
        return rep
    ver = AndroidEngine().verify_artifacts(
        Path(rep["output_dir"]), common.RunLog(), rep)
    return {"ok": ver["ok"], "apk": rep["apk"], "sha256": rep["sha256"],
            "badging": rep["badging"], "verification": ver,
            "device_runtime": "NOT TESTED"}


def run_full(project: str, wrapper: str, opts: dict | None = None) -> dict:
    opts = dict(opts or {})
    made = create(project, opts)
    played = run(project, opts)
    out = {"ok": made["ok"] and played["ok"], "scaffold": made,
           "runtime": played, "apk": None}
    if out["ok"] and opts.get("apk") is True:
        out["apk"] = apk(project, wrapper, str(opts.get("version") or "1.0.0"))
        out["ok"] = bool(out["apk"].get("ok"))
    return out
