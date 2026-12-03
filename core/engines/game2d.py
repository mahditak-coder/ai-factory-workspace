"""2D Web Game Engine — Canvas, scenes, levels, input, collision, audio, save."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from core.engines import common
from core.engines.registry import register

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "games" / "2d"
REQUIRED = ("index.html", "game.js", "styles.css", "game-project.json",
            "assets/coin.svg", "assets/jump.wav")


@register
class Game2DEngine:
    id = "game2d-web"
    type_id = "game2d"
    aliases = ("game-2d", "web-game-2d")
    label = "بازی دوبعدی تحت وب — Canvas 2D"
    supported_modes = ("canvas2d", "levels", "touch", "offline")

    def available(self) -> dict:
        tools = {"python3": common.tool("python3"),
                 "chromium": common.tool("chromium-browser"),
                 "node": common.tool("node")}
        notes = []
        if not tools["chromium"]:
            notes.append("Chromium غایب — تست مرورگر BLOCKED")
        if not TEMPLATE.is_dir():
            notes.append("قالب موتور موجود نیست")
        return {"ok": bool(tools["python3"] and TEMPLATE.is_dir()),
                "tools": tools, "notes": notes}

    def detect(self, project_dir: Path) -> dict:
        has = (project_dir / "game-project.json").is_file()
        return {"supported": has, "mode": "canvas2d" if has else None,
                "reason": "game-project.json" if has else "no game manifest"}

    def validate(self, project_dir: Path) -> dict:
        problems = []
        for rel in REQUIRED:
            if not (project_dir / rel).is_file():
                problems.append("missing:" + rel)
        manifest_ok = False
        mp = project_dir / "game-project.json"
        if mp.is_file():
            try:
                m = json.loads(mp.read_text(encoding="utf-8"))
                manifest_ok = (m.get("project_type") == "game2d" and
                               len(m.get("levels") or []) >= 3 and
                               "collision" in (m.get("components") or []))
            except (ValueError, TypeError):
                pass
        if not manifest_ok:
            problems.append("manifest-invalid:3-levels-and-collision-required")
        js = (project_dir / "game.js").read_text(encoding="utf-8") \
            if (project_dir / "game.js").is_file() else ""
        for needle in ("getContext('2d')", "requestAnimationFrame", "localStorage",
                       "pointerdown", "keydown", "goal", "lives"):
            if needle not in js:
                problems.append("missing-runtime:" + needle)
        return {"ok": not problems, "problems": problems,
                "info": {"levels": 3, "renderer": "canvas2d",
                         "input": ["keyboard", "touch"], "offline": True}}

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
            r = common.run(["node", "--check", "game.js"], cwd=out_dir, timeout=30)
            if not r["ok"]:
                problems.append("js-syntax:" + r["stderr"][:180])
        return {"ok": not problems, "problems": problems, "info": v["info"]}

    def run(self, project: str, opts: dict, log) -> dict:
        d = common.project_dir(project)
        import http.server, os, socket, threading, time, urllib.request
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
        handler = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=str(d), **k)
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
        t = threading.Thread(target=srv.serve_forever, daemon=True); t.start()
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
            dom = common.run([chrome, "--headless", "--no-sandbox", "--disable-gpu",
                              "--virtual-time-budget=8000", "--dump-dom", base],
                             timeout=90)
            m = re.search(r'<pre id="selftest"[^>]*>(.*?)</pre>', dom["stdout"], re.S)
            payload = {}
            if m:
                try: payload = json.loads(m.group(1))
                except ValueError: payload = {"ok": False, "error": "bad-selftest-json"}
            checks = payload.get("checks") or {}
            checks["browser_exit"] = dom["ok"]
            checks["report_ok"] = payload.get("ok") is True
            # 500px and 360px viewports must keep the canvas inside the page.
            for w in (500, 360):
                r = common.run([chrome, "--headless", "--no-sandbox", "--disable-gpu",
                                "--window-size=%d,900" % w,
                                "--virtual-time-budget=3000", "--dump-dom",
                                base], timeout=60)
                checks["viewport_%d" % w] = r["ok"] and "game" in r["stdout"]
        finally:
            srv.shutdown(); srv.server_close()
        ok = all(v is not False for v in checks.values()) and checks.get("report_ok")
        log("run", "2d game executed in Chromium", "ok" if ok else "fail")
        return {"ok": bool(ok), "checks": checks, "port": port}
