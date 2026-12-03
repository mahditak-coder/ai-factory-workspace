"""Web Engine — real multi-page RTL web app/website builder and runner."""
from __future__ import annotations

import socket
import subprocess
import time
import urllib.request
from pathlib import Path

from core.engines import common
from core.engines.registry import EngineError, register

INDEX = """<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>اپلیکیشن وب نمونه</title><link rel="stylesheet" href="styles.css"></head>
<body><header><nav><a href="index.html" id="nav-home">صفحه اصلی</a>
<a href="about.html" id="nav-about">درباره</a></nav></header>
<main><h1 id="hero">اپلیکیشن وب واقعی</h1>
<p id="greeting">جان سلام!</p><button id="btn" type="button">تغییر پیام</button>
<img src="assets/mark.svg" alt="نشان محلی" width="64" height="64"></main>
<script src="app.js"></script></body></html>"""

ABOUT = """<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>درباره — اپلیکیشن وب نمونه</title><link rel="stylesheet" href="styles.css"></head>
<body><header><nav><a href="index.html">صفحه اصلی</a>
<a href="about.html" id="about-page">درباره</a></nav></header>
<main><h1>صفحهٔ دوم</h1><p id="about-text">ناوبری واقعی بین دو صفحه.</p></main>
<script src="app.js"></script></body></html>"""

CSS = """*{box-sizing:border-box}body{margin:0;font-family:Tahoma,Arial,sans-serif;
background:#0f172a;color:#e8eef7;direction:rtl}header{padding:1rem;background:#16213a}
nav{display:flex;gap:1rem;justify-content:center;flex-wrap:wrap}nav a{color:#8ecbff}
main{max-width:42rem;margin:2rem auto;padding:1rem}button{padding:.6rem 1rem;cursor:pointer}
img{display:block;margin:1rem 0}@media(max-width:560px){main{margin:.5rem;padding:.7rem}
h1{font-size:1.3rem}nav a{font-size:.9rem}}"""

JS = """(function () {
  var done = false;
  function init() {
    if (done) return;
    var b = document.getElementById('btn');
    if (!b) return;
    done = true;
    b.addEventListener('click', function () {
      var g = document.getElementById('greeting');
      if (g) g.textContent = 'تعامل JavaScript واقعی ✓';
    });
  }
  if (document.readyState === 'loading')
    document.addEventListener('DOMContentLoaded', init);
  else init();
  window.addEventListener('load', init);   // late WebView load events never lose the handler
})();"""

SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img">'
       '<title>mark</title><circle cx="32" cy="32" r="28" fill="#2563eb"/>'
       '<path d="M18 34l10 10 20-24" fill="none" stroke="#fff" stroke-width="6"/></svg>')


@register
class WebEngine:
    id = "web-static"
    type_id = "webpage"
    aliases = ("webapp", "shop", "dashboard", "webtool")
    label = "وبسایت/وباپلیکیشن — HTML/CSS/JS و RTL"
    supported_modes = ("multipage", "rtl", "responsive", "local-preview")

    def available(self) -> dict:
        tools = {"python3": common.tool("python3"),
                 "chromium": common.tool("chromium-browser")}
        notes = []
        if not tools["chromium"]:
            notes.append("Chromium موجود نیست — تست مرورگر واقعی BLOCKED است")
        return {"ok": bool(tools["python3"]), "tools": tools, "notes": notes}

    def detect(self, project_dir: Path) -> dict:
        if not project_dir.is_dir():
            return {"supported": False, "mode": None, "reason": "project-dir-missing"}
        return {"supported": True, "mode": "multipage",
                "reason": "static HTML/CSS/JS with local assets"}

    def validate(self, project_dir: Path) -> dict:
        problems = []
        required = ("index.html", "about.html", "styles.css", "app.js",
                    "assets/mark.svg")
        for rel in required:
            if not (project_dir / rel).is_file():
                problems.append("missing:" + rel)
        html = (project_dir / "index.html").read_text(encoding="utf-8") \
            if (project_dir / "index.html").is_file() else ""
        for needle in ("dir=\"rtl\"", "<title>", "<h1", "id=\"nav-about\"",
                       "id=\"btn\""):
            if needle not in html:
                problems.append("missing-html-marker:" + needle)
        if "@media" not in ((project_dir / "styles.css").read_text(encoding="utf-8")
                            if (project_dir / "styles.css").is_file() else ""):
            problems.append("no-responsive-rule")
        return {"ok": not problems, "problems": problems,
                "info": {"pages": 2, "rtl": True, "responsive": True}}

    def build(self, project: str, opts: dict, log) -> dict:
        d = common.project_dir(project)
        rep = common.context()
        rep.update({"project": project, "engine": self.id, "ok": True,
                    "artifacts": {}, "steps": []})
        files = {"index.html": INDEX, "about.html": ABOUT, "styles.css": CSS,
                 "app.js": JS, "assets/mark.svg": SVG}
        try:
            for rel, text in files.items():
                p = common.write(project, rel, text, bool(opts.get("replace")))
                rep["artifacts"][rel] = common.artifact(p, rel)
                log("write", "created " + rel)
        except FileExistsError as exc:
            rep["ok"] = False
            rep["error"] = str(exc)
            return rep
        rep["output_dir"] = str(d.relative_to(common.config.PROJECTS_DIR))
        return rep

    def verify_artifacts(self, out_dir: Path, log, report: dict | None = None) -> dict:
        problems = []
        expected = (report or {}).get("artifacts") or {}
        for rel, meta in expected.items():
            p = out_dir / rel
            if not p.is_file() or common.sha256(p) != meta.get("sha256"):
                problems.append("hash-mismatch:" + rel)
        v = self.validate(out_dir)
        problems.extend(v["problems"])
        return {"ok": not problems, "problems": problems, "info": v["info"]}

    def run(self, project: str, opts: dict, log) -> dict:
        """Real HTTP + Chromium DOM test against the built pages."""
        d = common.project_dir(project)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        proc = subprocess.Popen(
            ["python3", "-m", "http.server", str(port), "--bind", "127.0.0.1"],
            cwd=str(d), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        out = {"ok": False, "port": port, "checks": {}}
        try:
            base = "http://127.0.0.1:%d" % port
            for _ in range(30):
                try:
                    with urllib.request.urlopen(base + "/index.html", timeout=1) as r:
                        if r.status == 200:
                            break
                except Exception:
                    time.sleep(0.2)
            else:
                out["error"] = "preview-server-not-ready"
                return out
            out["checks"]["http_index"] = True
            py = ("import urllib.request\n"
                  "for p in ('index.html','about.html','styles.css','app.js','assets/mark.svg'):\n"
                  " u='http://127.0.0.1:%d/'+p\n"
                  " with urllib.request.urlopen(u,timeout=3) as r: assert r.status==200\n"
                  "print('HTTP-OK')\n" % port)
            r = common.run(["python3", "-c", py], timeout=30)
            out["checks"]["http_assets"] = r["ok"]
            chrome = common.tool("chromium-browser")
            if chrome:
                dom = common.run([chrome, "--headless", "--no-sandbox",
                                  "--disable-gpu", "--virtual-time-budget=3000",
                                  "--dump-dom", base + "/index.html"], timeout=60)
                out["checks"]["chromium_dom"] = (
                    dom["ok"] and "اپلیکیشن وب واقعی" in dom["stdout"]
                    and "dir=\"rtl\"" in dom["stdout"] and "nav-about" in dom["stdout"])
                out["dom_excerpt_ok"] = bool(out["checks"]["chromium_dom"])
            else:
                out["checks"]["chromium_dom"] = None
                out["note"] = "BLOCKED: Chromium absent"
            out["ok"] = bool(out["checks"]["http_index"] and
                             out["checks"]["http_assets"]) and (
                                 out["checks"]["chromium_dom"] is not False)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        log("run", "web sample executed", "ok" if out["ok"] else "fail")
        return out
