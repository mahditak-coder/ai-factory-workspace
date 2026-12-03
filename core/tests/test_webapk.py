"""Phase 05 — Web/Game → signed Android APK acceptance tests."""
from __future__ import annotations

import re
import unittest
import zipfile
from pathlib import Path

import core.config as config
from core.engines import build as engbuild
from core.engines import webapk
from core.engines.registry import get_engine, select_engine

_GH = rb"gh" + rb"p_"
_SK = rb"s" + rb"k-"
PAT_SECRET = re.compile(_GH + rb"[A-Za-z0-9]{20,}|" + _SK +
                        rb"[A-Za-z0-9]{20,}|BEGIN (RSA|OPENSSH|EC|DSA) PRIVATE " + rb"KEY")


class WebApkRegistryTest(unittest.TestCase):
    def test_registered_and_available(self):
        eng, av = select_engine("web-apk")
        self.assertEqual(eng.id, "web-view-apk")
        self.assertTrue(av["ok"], av)
        for alias in ("webpage-apk", "game2d-web", "game3d-web"):
            self.assertEqual(get_engine(alias).id, "web-view-apk")

    def test_android_regression(self):
        eng = get_engine("android")
        self.assertTrue(eng.available()["ok"])
        for m in ("build", "sign_and_finalize", "verify_artifacts"):
            self.assertTrue(callable(getattr(eng, m, None)), m)

    def test_native_webview_security_contract(self):
        src = Path(__file__).resolve().parents[1] / "assets/android-webview"
        java = (src / "java/MainWebActivity.java.tpl").read_text(encoding="utf-8")
        for token in ("shouldInterceptRequest", "setAllowFileAccess(false)",
                      "setAllowContentAccess(false)", "setAllowUniversalAccessFromFileURLs(false)",
                      "MIXED_CONTENT_NEVER_ALLOW", "model/gltf-binary",
                      "model/gltf+json", "application/javascript",
                      "shouldOverrideUrlLoading", "onDestroy"):
            self.assertIn(token, java, token)
        manifest = (src / "AndroidManifest.xml.tpl").read_text(encoding="utf-8")
        self.assertNotIn("uses-permission", manifest)
        self.assertNotIn("androidx", java.lower())

    def test_no_shell_or_secret_patterns_in_engine(self):
        p = Path(webapk.__file__)
        src = p.read_text(encoding="utf-8")
        self.assertNotIn("shell=True", src)
        self.assertFalse(PAT_SECRET.search(src.encode()))


class WebApkBuildTest(unittest.TestCase):
    def setUp(self):
        self.created = []

    def tearDown(self):
        import shutil
        for d in self.created:
            shutil.rmtree(d, ignore_errors=True)

    def _build(self, source, wrapper, engine_type, ptype):
        for name in (source, wrapper):
            d = config.PROJECTS_DIR / name
            d.mkdir(parents=True, exist_ok=True)
            self.created.append(d)
        src_rep = engbuild.run(source, engine_type, {})
        self.assertTrue(src_rep["ok"], src_rep.get("error"))
        rep = engbuild.run_apk_pipeline(source, wrapper, ptype, {})
        self.assertTrue(rep["ok"], [(s["stage"], s.get("error")) for s in rep["stages"]])
        self.assertEqual(rep["sha256"], rep["sha256"].lower())
        self.assertEqual(len(rep["sha256"]), 64)
        apk = Path(rep["apk"])
        self.assertTrue(apk.is_file())
        self.assertEqual(apk.read_bytes()[:2], b"PK")
        return rep, apk

    def _assert_common(self, rep, apk):
        stages = {s["stage"]: s["status"] for s in rep["stages"]}
        for name in ("engine-selection", "environment-availability",
                     "build-package-sign", "artifact-verification",
                     "install-runtime-verification"):
            self.assertEqual(stages.get(name), "PASS", (name, stages))
        self.assertEqual(stages.get("device-runtime"), "NOT TESTED")
        self.assertEqual(rep["runtime"]["checks"]["apksigner_verify"], True)
        self.assertEqual(rep["runtime"]["checks"]["badging"], True)
        self.assertEqual(rep["runtime"]["checks"]["classes_dex"], True)
        self.assertEqual(rep["runtime"]["checks"]["local_assets"], True)
        with zipfile.ZipFile(apk) as z:
            names = z.namelist()
            self.assertIn("classes.dex", names)
            self.assertIn("assets/index.html", names)
            for n in names:
                if n.endswith((".js", ".html", ".json", ".css", ".java")):
                    self.assertFalse(PAT_SECRET.search(z.read(n)), n)

    def test_web_app_apk(self):
        rep, apk = self._build("ap Src".replace(" ", ""), "apkw", "webpage", "webpage")
        self._assert_common(rep, apk)
        with zipfile.ZipFile(apk) as z:
            self.assertIn("assets/app.js", z.namelist())

    def test_game2d_apk(self):
        rep, apk = self._build("apg2", "apkg2", "game2d", "game2d")
        self._assert_common(rep, apk)
        with zipfile.ZipFile(apk) as z:
            self.assertIn("assets/game.js", z.namelist())
            self.assertIn("assets/assets/jump.wav", z.namelist())

    def test_game3d_apk(self):
        rep, apk = self._build("apg3", "apkg3", "game3d", "game3d")
        self._assert_common(rep, apk)
        with zipfile.ZipFile(apk) as z:
            names = z.namelist()
            self.assertIn("assets/game3d.js", names)
            self.assertIn("assets/assets/models/box.glb", names)
            self.assertIn("assets/vendor/three/three.module.js", names)

    def test_failure_stops_pipeline(self):
        d = config.PROJECTS_DIR / "apkfail"
        d.mkdir(parents=True, exist_ok=True)
        self.created.append(d)
        rep = engbuild.run_apk_pipeline("does-not-exist", "apkfailw", "webpage", {})
        self.assertFalse(rep["ok"])
        statuses = [s["status"] for s in rep["stages"]]
        self.assertIn("FAIL", statuses)
        self.assertNotIn("device-runtime", [s["stage"] for s in rep["stages"]])


if __name__ == "__main__":
    unittest.main()
