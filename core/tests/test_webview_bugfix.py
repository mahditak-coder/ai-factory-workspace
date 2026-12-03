"""Phase 05 bugfix — real root causes: WebView 404/error split + 2D overlay."""
from __future__ import annotations

import json
import re
import shutil
import threading
import time
import unittest
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import core.config as config
from core import paths
from core.engines import build as engbuild
from core.engines import webapk


class StaticContractTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1] / "assets"

    def test_webview_missing_local_asset_returns_404_not_network(self):
        src = (self.root / "android-webview/java/MainWebActivity.java.tpl").read_text()
        self.assertIn('"UTF-8", 404,', src)
        self.assertIn('"Not Found"', src)
        self.assertNotIn("return null;", src)
        self.assertIn("recordDiagnostic(\"missing-local-asset: \" + path)", src)

    def test_webview_main_and_subresource_errors_are_separated(self):
        src = (self.root / "android-webview/java/MainWebActivity.java.tpl").read_text()
        self.assertIn("r.isForMainFrame()", src)
        self.assertIn("subresource-error:", src)
        self.assertIn("onReceivedHttpError", src)
        self.assertIn("subresource-http-", src)
        self.assertIn("Log.w(TAG, message)", src)

    def test_webview_security_and_mime_not_weakened(self):
        src = (self.root / "android-webview/java/MainWebActivity.java.tpl").read_text()
        for token in ("setAllowFileAccess(false)", "setAllowContentAccess(false)",
                      "setAllowUniversalAccessFromFileURLs(false)",
                      "MIXED_CONTENT_NEVER_ALLOW", "shouldOverrideUrlLoading",
                      "model/gltf-binary", "model/gltf+json", "application/wasm",
                      "application/javascript", "font/ttf"):
            self.assertIn(token, src, token)
        mf = (self.root / "android-webview/AndroidManifest.xml.tpl").read_text()
        self.assertNotIn("uses-permission", mf)

    def test_2d_overlay_hidden_rule_exists(self):
        css = (self.root / "games/2d/styles.css").read_text()
        self.assertIn(".overlay[hidden]{display:none}", css)
        js = (self.root / "games/2d/game.js").read_text()
        self.assertIn("overlay_hidden", js)
        self.assertIn("'WON'", js)
        self.assertIn("'LOST'", js)


class RuntimeBehaviorTest(unittest.TestCase):
    def setUp(self):
        self.created = []

    def tearDown(self):
        for d in self.created:
            shutil.rmtree(d, ignore_errors=True)

    def _project(self, name, engine_type):
        d = config.PROJECTS_DIR / name
        d.mkdir(parents=True, exist_ok=True)
        self.created.append(d)
        rep = engbuild.run(name, engine_type, {})
        self.assertTrue(rep["ok"], rep.get("error"))
        return d

    def test_web_app_click_changes_main_message(self):
        d = self._project("bf-web", "webpage")
        # A real browser click probe appended to the built product.
        src = (d / "index.html").read_text(encoding="utf-8")
        probe = ('<pre id="probe">PENDING</pre><script>window.addEventListener("load",'
                 'function(){var b=document.getElementById("btn"),g=document.getElementById("greeting");'
                 'var before=g.textContent;b.click();setTimeout(function(){document.getElementById("probe")'
                 '.textContent=JSON.stringify({before:before,after:g.textContent,changed:g.textContent!==before});},100);});</script>')
        (d / "probe.html").write_text(src.replace("</body>", probe + "</body>"),
                                      encoding="utf-8")
        import http.server, socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
        h = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=str(d), **k)
        srv = ThreadingHTTPServer(("127.0.0.1", port), h)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            import subprocess
            r = subprocess.run(["chromium-browser", "--headless", "--no-sandbox",
                                "--disable-gpu", "--virtual-time-budget=3000",
                                "--dump-dom", "http://127.0.0.1:%d/probe.html" % port],
                               capture_output=True, text=True, timeout=60)
            m = re.search(r'<pre id="probe">([^<]*)</pre>', r.stdout)
            self.assertTrue(m, r.stdout[:300])
            self.assertTrue(json.loads(m.group(1))["changed"], m.group(1))
        finally:
            srv.shutdown(); srv.server_close()

    def test_2d_overlay_is_really_hidden_after_start(self):
        d = self._project("bf-g2", "game2d")
        rep = engbuild.run("bf-g2", "game2d", {"replace": True})
        checks = rep["execution"]["checks"]
        self.assertTrue(checks["overlay_hidden"], checks)
        self.assertTrue(checks["menu_start"], checks)

    def test_3d_regression_still_green(self):
        self._project("bf-g3", "game3d")
        rep = engbuild.run("bf-g3", "game3d", {"replace": True})
        for key in ("webgl", "glb_loaded", "camera_interaction", "animation"):
            self.assertTrue(rep["execution"]["checks"][key], (key, rep["execution"]))

    def test_runtime_statuses_are_separated(self):
        self._project("bf-rt", "game3d")
        rep = engbuild.run_apk_pipeline("bf-rt", "apk-bf-rt", "game3d", {})
        statuses = (rep.get("runtime") or {}).get("statuses") or {}
        for key in ("DEVICE_CONNECTED", "APK_INSTALLED", "ACTIVITY_LAUNCHED",
                    "WEBVIEW_PAGE_LOADED", "JS_EXECUTED", "INTERACTION_VERIFIED"):
            self.assertIn(key, statuses)
        self.assertEqual(rep["runtime"]["status"], "NOT TESTED")
        self.assertTrue(all(v == "NOT TESTED" for v in statuses.values()), statuses)


if __name__ == "__main__":
    unittest.main()
