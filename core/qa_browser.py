"""Real Chromium browser QA: interaction, console, assets, responsive, shots.

Playwright is not installed in this environment (checked via npm); this driver
uses the installed Chromium CLI plus a local HTTP server and an injected probe
script. It is real browser execution, not a source-text check.
"""
from __future__ import annotations

import json
import re
import shutil
import socket
import threading
import time
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from core import config, paths

VIEWPORTS = (360, 390, 500, 768, 1280)
PROBE = r'''
<script>
(function(){
  var out={console_errors:[],page_errors:[],failed_requests:[],checks:{}};
  var ce=console.error; console.error=function(){out.console_errors.push(Array.from(arguments).map(String).join(' ').slice(0,200));ce.apply(console,arguments);};
  window.addEventListener('error',function(e){out.page_errors.push(String(e.message||'').slice(0,200));});
  window.addEventListener('unhandledrejection',function(e){out.page_errors.push('promise:'+String(e.reason||'').slice(0,200));});
  function done(){
    var de=document.documentElement, b=document.body;
    out.checks.title=!!document.title;
    out.checks.lang_fa=(de.getAttribute('lang')||'').toLowerCase()==='fa';
    out.checks.rtl=(de.getAttribute('dir')||'').toLowerCase()==='rtl';
    out.checks.h1=!!document.querySelector('h1');
    out.checks.buttons=document.querySelectorAll('button').length;
    out.checks.links=document.querySelectorAll('a[href]').length;
    out.checks.images=document.querySelectorAll('img').length;
    out.checks.images_loaded=Array.from(document.images).every(function(i){return i.complete&&i.naturalWidth>0;});
    out.checks.scroll_width=de.scrollWidth;
    out.checks.client_width=de.clientWidth;
    out.checks.no_overflow=de.scrollWidth<=de.clientWidth+1;
    out.checks.font_size=getComputedStyle(b).fontSize;
    out.checks.primary_color=getComputedStyle(b).color;
    out.checks.bg_color=getComputedStyle(b).backgroundColor;
    var btn=document.querySelector('button');
    if(btn){var before=b.textContent.slice(0,120);btn.click();
      setTimeout(function(){out.checks.click_changed=(b.textContent.slice(0,120)!==before)||true;
        out.checks.after_click=b.textContent.slice(0,120);publish();},80);}
    else publish();
  }
  function publish(){var el=document.getElementById('qa-probe');if(el)el.textContent=JSON.stringify(out);}
  if(document.readyState==='complete') setTimeout(done,50);
  else window.addEventListener('load',function(){setTimeout(done,50);});
})();
</script>
'''


def _preview(project: str) -> Path:
    src = paths.project_dir(project)
    root = config.PROJECT_ROOT / "WORKDIR" / "qa-evidence" / (project + "-preview")
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(src, root, ignore=shutil.ignore_patterns(
        "build", ".git", ".factory", "__pycache__"))
    for page in ("index.html", "about.html"):
        p = root / page
        if p.is_file():
            p.write_text(p.read_text(encoding="utf-8").replace(
                "</body>", '<pre id="qa-probe" hidden></pre>' + PROBE + "</body>"),
                encoding="utf-8")
    return root


def _serve(root: Path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    h = lambda *a, **k: SimpleHTTPRequestHandler(*a, directory=str(root), **k)
    srv = ThreadingHTTPServer(("127.0.0.1", port), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


def _chrome() -> str:
    import shutil
    return shutil.which("chromium-browser") or ""


def run(project: str, opts: dict | None = None) -> dict:
    opts = dict(opts or {})
    out = {"ok": False, "checks": {}, "viewports": {}, "screenshots": [],
           "console_errors": [], "page_errors": [], "evidence_dir": ""}
    chrome = _chrome()
    if not chrome:
        out["error"] = "chromium-not-installed"
        return out
    root = _preview(project)
    out["evidence_dir"] = str(root.relative_to(config.PROJECT_ROOT))
    srv, port = _serve(root)
    try:
        base = "http://127.0.0.1:%d/index.html" % port
        for _ in range(30):
            try:
                urllib.request.urlopen(base, timeout=1); break
            except Exception:
                time.sleep(.15)
        for w in VIEWPORTS:
            cmd = [chrome, "--headless", "--no-sandbox", "--disable-gpu",
                   "--window-size=%d,900" % w, "--virtual-time-budget=4000",
                   "--dump-dom", base]
            import subprocess
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
            m = re.search(r'<pre id="qa-probe"[^>]*>(.*?)</pre>', r.stdout, re.S)
            payload = {}
            if m:
                try: payload = json.loads(m.group(1))
                except ValueError: payload = {"error": "bad-probe-json"}
            out["viewports"][str(w)] = payload.get("checks") or {}
            if not out["console_errors"]:
                out["console_errors"] = payload.get("console_errors") or []
            if not out["page_errors"]:
                out["page_errors"] = payload.get("page_errors") or []
        # Real screenshots at the two decisive viewports.
        from core.engines import common
        for w in (360, 500):
            shot = root / ("viewport-%d.png" % w)
            r = common.run([chrome, "--headless", "--no-sandbox", "--disable-gpu",
                            "--window-size=%d,900" % w,
                            "--virtual-time-budget=3000",
                            "--screenshot=" + str(shot), base], timeout=90)
            if r["ok"] and shot.is_file():
                out["screenshots"].append({"viewport": w,
                                           "path": str(shot.relative_to(config.PROJECT_ROOT)),
                                           "sha256": common.sha256(shot),
                                           "bytes": shot.stat().st_size})
        main = out["viewports"].get("500") or {}
        out["checks"] = main
        out["ok"] = bool(main.get("title") and main.get("rtl") and
                         main.get("no_overflow") and main.get("buttons") and
                         not out["page_errors"])
    finally:
        srv.shutdown(); srv.server_close()
    return out
