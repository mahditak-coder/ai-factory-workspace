"""Phase 03 — real execution engines: registry, build, run, verify, isolation."""
from __future__ import annotations

import unittest
from pathlib import Path

import core.config as config
from core import paths
from core.engines import build as engbuild
from core.engines import common, list_engines
from core.engines.registry import EngineError, get_engine, resolve_type, select_engine


class RegistryTest(unittest.TestCase):
    def test_four_engines_registered_and_available(self):
        rows = list_engines()
        ids = {r["type_id"] for r in rows}
        self.assertTrue({"android", "webpage", "api", "python"}.issubset(ids), ids)
        for r in rows:
            if r["type_id"] in ("android", "webpage", "api", "python"):
                self.assertTrue(r["available"], r)

    def test_aliases_and_selection(self):
        self.assertEqual(resolve_type("webapp"), "webpage")
        self.assertIsInstance(get_engine("shop"), type(get_engine("webpage")))
        eng, av = select_engine("api")
        self.assertTrue(av["ok"])
        self.assertEqual(eng.id, "api-stdlib")

    def test_unknown_engine_fails_closed(self):
        with self.assertRaises(EngineError):
            get_engine("no-such-product")

    def test_android_contract_methods_untouched(self):
        eng = get_engine("android")
        for m in ("available", "detect", "validate", "preflight", "build",
                  "sign_and_finalize", "verify_artifacts"):
            self.assertTrue(callable(getattr(eng, m, None)), m)
        self.assertTrue(eng.available()["ok"])

    def test_no_shell_true_in_new_engines(self):
        base = Path(__file__).resolve().parents[1] / "engines"
        for name in ("web.py", "api.py", "python_engine.py", "common.py", "build.py"):
            src = (base / name).read_text(encoding="utf-8")
            self.assertNotIn("shell=True", src, name)


class EngineBuildTest(unittest.TestCase):
    def setUp(self):
        self.projects = []

    def tearDown(self):
        import shutil
        for p in self.projects:
            shutil.rmtree(p, ignore_errors=True)

    def _project(self, name: str) -> Path:
        d = config.PROJECTS_DIR / name
        d.mkdir(parents=True, exist_ok=True)
        self.projects.append(d)
        return d

    def _assert_report(self, rep, engine_id: str):
        self.assertTrue(rep["ok"], rep.get("error") or rep)
        self.assertEqual(rep["engine"], engine_id)
        self.assertIsNotNone(rep["run_id"])
        self.assertTrue(rep["git_sha"] == "unknown" or len(rep["git_sha"]) == 40)
        self.assertTrue(rep["artifacts"])
        for meta in rep["artifacts"].values():
            self.assertEqual(len(meta["sha256"]), 64)
            self.assertGreater(meta["bytes"], 0)
        self.assertTrue(rep["verification"]["ok"], rep["verification"])

    def test_web_engine_builds_and_runs_real_pages(self):
        d = self._project("eng-web")
        rep = engbuild.run("eng-web", "webpage", {})
        self._assert_report(rep, "web-static")
        for rel in ("index.html", "about.html", "styles.css", "app.js",
                    "assets/mark.svg"):
            self.assertTrue((d / rel).is_file(), rel)
        ex = rep["execution"]
        self.assertTrue(ex["checks"]["http_index"], ex)
        self.assertTrue(ex["checks"]["http_assets"], ex)
        self.assertIsNot(ex["checks"]["chromium_dom"], False, ex)

    def test_api_engine_builds_and_exercises_endpoints(self):
        d = self._project("eng-api")
        rep = engbuild.run("eng-api", "api", {})
        self._assert_report(rep, "api-stdlib")
        self.assertTrue((d / "server.py").is_file())
        self.assertTrue((d / "tests/test_api.py").is_file())
        checks = rep["execution"]["checks"]
        for name in ("health", "empty", "create", "read", "update",
                     "delete", "gone", "invalid"):
            self.assertTrue(checks[name], (name, checks))

    def test_python_engine_builds_and_runs_tool(self):
        d = self._project("eng-py")
        rep = engbuild.run("eng-py", "python", {})
        self._assert_report(rep, "python-cli")
        self.assertTrue((d / "tool.py").is_file())
        checks = rep["execution"]["checks"]
        for name in ("exit_zero", "valid_json", "hash_64", "unittest"):
            self.assertTrue(checks[name], (name, checks))

    def test_existing_product_is_never_replaced(self):
        d = self._project("eng-safe")
        (d / "index.html").write_text("USER PRODUCT", encoding="utf-8")
        rep = engbuild.run("eng-safe", "webpage", {})
        self.assertFalse(rep["ok"])
        self.assertIn("not-replaced", str(rep["error"]))
        self.assertEqual((d / "index.html").read_text(encoding="utf-8"),
                         "USER PRODUCT")

    def test_path_containment(self):
        with self.assertRaises((PermissionError, FileNotFoundError)):
            paths.project_path("eng-web", "../../outside")
        with self.assertRaises((EngineError, FileNotFoundError)):
            engbuild.run("missing-project", "webpage", {})

    def test_timeout_is_bounded(self):
        r = common.run(["python3", "-c", "import time; time.sleep(5)"],
                       timeout=1)
        self.assertFalse(r["ok"])
        self.assertEqual(r["code"], 124)
        self.assertLess(r["seconds"], 3)
