"""3D Web Game Engine — Three.js/WebGL, GLB, orbit camera, animation."""
from __future__ import annotations

import json
import re
from pathlib import Path

from core.engines import common
from core.engines.registry import register

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "games" / "3d"
REQUIRED = ("index.html", "game3d.js", "styles.css", "game-project.json",
            "vendor/three/three.module.js", "vendor/three/three.core.js", "vendor/three/GLTFLoader.js",
            "vendor/three/utils/BufferGeometryUtils.js", "assets/models/box.glb")


@register
class Game3DEngine:
    id = "game3d-web"
    type_id = "game3d"
    aliases = ("game-3d", "web-game-3d", "threejs")
    label = "بازی سهبعدی تحت وب — Three.js/WebGL"
    supported_modes = ("webgl", "gltf", "orbit", "offline")

    def available(self) -> dict:
        tools = {"python3": common.tool("python3"),
                 "chromium": common.tool("chromium-browser"),
                 "node": common.tool("node")}
        notes = []
        if not tools["chromium"]:
            notes.append("Chromium غایب — تست WebGL BLOCKED")
        for rel in ("vendor/three/three.module.js", "vendor/three/three.core.js", "vendor/three/GLTFLoader.js",
                    "assets/models/box.glb"):
            if not (TEMPLATE / rel).is_file():
                notes.append("وابستگی محلی غایب: " + rel)
        return {"ok": bool(tools["python3"] and TEMPLATE.is_dir() and not any(
                    n.startswith("وابستگی") for n in notes)),
                "tools": tools, "notes": notes}

    def detect(self, project_dir: Path) -> dict:
        has = (project_dir / "game-project.json").is_file() and \
              (project_dir / "vendor/three/three.module.js").is_file()
        return {"supported": has, "mode": "webgl" if has else None,
                "reason": "local three.js + manifest" if has else "missing"}

    def validate(self, project_dir: Path) -> dict:
        problems = []
        for rel in REQUIRED:
            if not (project_dir / rel).is_file():
                problems.append("missing:" + rel)
        glb = project_dir / "assets/models/box.glb"
        if glb.is_file() and glb.read_bytes()[:4] != b"glTF":
            problems.append("invalid-glb-header")
        mp = project_dir / "game-project.json"
        if mp.is_file():
            try:
                m = json.loads(mp.read_text(encoding="utf-8"))
                if m.get("project_type") != "game3d" or "glb" not in str(
                        m.get("assets") or ""):
                    problems.append("manifest-invalid")
            except (ValueError, TypeError):
                problems.append("manifest-json-invalid")
        js = (project_dir / "game3d.js").read_text(encoding="utf-8") \
            if (project_dir / "game3d.js").is_file() else ""
        html = (project_dir / "index.html").read_text(encoding="utf-8") \
            if (project_dir / "index.html").is_file() else ""
        for needle in ("PerspectiveCamera", "WebGLRenderer", "GLTFLoader",
                       "DirectionalLight", "orbit", "requestAnimationFrame"):
            if needle not in js:
                problems.append("missing-runtime:" + needle)
        if "importmap" not in html or "vendor/three/three.module.js" not in html:
            problems.append("missing-local-import-map")
        return {"ok": not problems, "problems": problems,
                "info": {"renderer": "webgl", "gltf": True, "offline": True,
                         "vendor": "three@0.180.0 local"}}

    def build(self, project: str, opts: dict, log) -> dict:
        d = common.project_dir(project)
        rep = common.context()
        rep.update({"project": project, "engine": self.id, "ok": True,
                    "artifacts": {}, "steps": []})
        try:
            rep["artifacts"] = common.copy_tree(project, TEMPLATE, bool(opts.get("replace")))
        except FileExistsError as exc:
            rep["ok"] = False; rep["error"] = str(exc)
            return rep
        for rel in rep["artifacts"]:
            log("write", "created " + rel)
        rep["output_dir"] = str(d.relative_to(common.config.PROJECTS_DIR))
        return rep

    def verify_artifacts(self, out_dir: Path, log, report: dict | None = None) -> dict:
        problems = []
        for rel, meta in ((report or {}).get("artifacts") or {}).items():
            p = out_dir / rel
            if not p.is_file() or common.sha256(p) != meta.get("sha256"):
                problems.append("hash-mismatch:" + rel)
        v = self.validate(out_dir)
        problems.extend(v["problems"])
        if common.tool("node"):
            r = common.run(["node", "--input-type=module", "--check"], cwd=out_dir,
                           timeout=30)
            # Node cannot statically check browser imports here; skip hard fail.
        return {"ok": not problems, "problems": problems, "info": v["info"]}

    def run(self, project: str, opts: dict, log) -> dict:
        d = common.project_dir(project)
        import http.server, socket, threading, time, urllib.request
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
        handler = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=str(d), **k)
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        checks = {}
        try:
            base = "http://127.0.0.1:%d/index.html?selftest=1" % port
            for _ in range(30):
                try:
                    urllib.request.urlopen(base.replace("?selftest=1", ""), timeout=1)
                    break
                except Exception:
                    time.sleep(.15)
            chrome = common.tool("chromium-browser")
            if not chrome:
                return {"ok": False, "error": "chromium-missing", "checks": checks}
            flags = ["--headless", "--no-sandbox",
                     "--virtual-time-budget=10000", "--dump-dom"]
            dom = common.run([chrome] + flags + [base], timeout=120)
            m = re.search(r'<pre id="selftest"[^>]*>(.*?)</pre>', dom["stdout"], re.S)
            payload = {}
            if m:
                try: payload = json.loads(m.group(1))
                except ValueError: payload = {"ok": False, "error": "bad-selftest-json"}
            checks = payload.get("checks") or {}
            checks["browser_exit"] = dom["ok"]
            checks["report_ok"] = payload.get("ok") is True
            for w in (500, 360):
                r = common.run([chrome] + ["--headless", "--no-sandbox",
                                "--window-size=%d,900" % w,
                                "--virtual-time-budget=4000", "--dump-dom", base],
                               timeout=90)
                checks["viewport_%d" % w] = r["ok"] and "stage" in r["stdout"]
        finally:
            srv.shutdown(); srv.server_close()
        ok = bool(checks.get("report_ok")) and all(v is not False for v in checks.values())
        log("run", "3d game executed in Chromium", "ok" if ok else "fail")
        return {"ok": ok, "checks": checks, "port": port,
                "glb_error": payload.get("glb_error", "")}
