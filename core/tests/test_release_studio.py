"""Phase 08 — release studio: versions, builds, artifacts, QA gate, rollback."""
from __future__ import annotations

import unittest
from pathlib import Path

import core.config as config
from core import opstatus, qa_system, release_studio as studio
from core.engines import build as engbuild

FIXED_APK = "/storage/emulated/0/Download/AI-Factory-Phase5-Fixed/AI-Factory-Game2D-Fixed.apk"


class VersioningTest(unittest.TestCase):
    def test_semver_parse_and_bump(self):
        self.assertEqual(studio.parse_version("1.2.3")["minor"], 2)
        self.assertEqual(studio.suggest_bump("1.2.3", "major"), "2.0.0")
        self.assertEqual(studio.suggest_bump("1.2.3", "feature"), "1.3.0")
        self.assertEqual(studio.suggest_bump("1.2.3", "patch"), "1.2.4")
        self.assertEqual(studio.suggest_bump("2.0.0-rc.1", "patch"), "2.0.0")

    def test_version_requires_reason_and_prevents_duplicates(self):
        p = "rel-ver"
        r = studio.set_version(p, "1.0.0", "first release", "feature")
        self.assertEqual(r["version"], "1.0.0")
        self.assertTrue(r["git_sha"] == "unknown" or len(r["git_sha"]) == 40)
        with self.assertRaises(ValueError):
            studio.set_version(p, "1.0.0", "duplicate")
        with self.assertRaises(ValueError):
            studio.set_version(p, "1.0.1", "")

    def test_each_product_has_independent_version(self):
        studio.set_version("rel-a", "3.0.0", "a")
        studio.set_version("rel-b", "0.5.0", "b")
        self.assertEqual(studio.status("rel-a")["version"], "3.0.0")
        self.assertEqual(studio.status("rel-b")["version"], "0.5.0")


class ArtifactTest(unittest.TestCase):
    def setUp(self):
        self.product = "rel-art"
        d = config.PROJECTS_DIR / self.product
        d.mkdir(parents=True, exist_ok=True)

    def test_build_and_register_with_sha(self):
        b = studio.build(self.product, "webpage", "1.0.0", {})
        self.assertTrue(b["ok"], b["errors"])
        a = studio.register_artifact(self.product, "1.0.0", "index.html",
                                     "webpage", "web-static")
        self.assertEqual(len(a["sha256"]), 64)
        self.assertEqual(a["validation"], "PASS")
        p = config.PROJECT_ROOT / a["storage"]
        self.assertTrue(p.is_file())

    def test_duplicate_registration_reuses_same_artifact(self):
        studio.build(self.product, "webpage", "1.0.0", {})
        a = studio.register_artifact(self.product, "1.0.0", "index.html",
                                     "webpage", "web-static")
        b = studio.register_artifact(self.product, "1.0.0", "index.html",
                                     "webpage", "web-static")
        self.assertEqual(a["id"], b["id"])

    def test_compare_and_no_deletion(self):
        studio.build(self.product, "webpage", "1.0.0", {})
        a = studio.register_artifact(self.product, "1.0.0", "index.html",
                                     "webpage", "web-static")
        c = studio.compare_artifacts(self.product, "1.0.0", "1.0.1")
        self.assertEqual(c["count_a"], 1)
        self.assertEqual(c["count_b"], 0)
        self.assertTrue((config.PROJECT_ROOT / a["storage"]).is_file())


class DocTest(unittest.TestCase):
    def test_changelog_categories_and_persian_notes(self):
        doc = studio.changelog("p", "1.1.0", {"Added": ["قابلیتreal"],
                                               "Fixed": ["رفع:irاد"],
                                               "Limitations": ["NOT TESTED"]})
        self.assertIn("Added", doc["sections"])
        self.assertIn("Known Issues", doc["sections"])
        notes = studio.release_notes("p", "1.1.0", {"Added": ["x"]},
                                     ["مدلreal متصل نیست"])
        self.assertIn("یادداشت انتشار", notes["markdown"])
        self.assertIn("مدلreal متصل نیست", notes["markdown"])
        self.assertIn("git_sha" if False else "commit", notes["markdown"])

    def test_external_publish_is_blocked(self):
        r = studio.external_publish("rel-x")
        self.assertEqual(r["status"], "BLOCKED")


class ReleaseGateTest(unittest.TestCase):
    def test_rc_requires_qa_and_critic(self):
        with self.assertRaises(ValueError):
            studio.create_rc("no-qa-product", "1.0.0")

    def test_stable_requires_explicit_approval(self):
        with self.assertRaises(ValueError):
            studio.approve_stable("nope", "", "")


class EndToEndTest(unittest.TestCase):
    def test_sixteen_step_release_cycle(self):
        product = "rel-e2e"
        d = config.PROJECTS_DIR / product
        d.mkdir(parents=True, exist_ok=True)
        # 1 define product (isolated project dir), 2 version
        studio.set_version(product, "1.0.0", "isolated product", "feature")
        # 3 build, 4 validate/register artifacts
        b = studio.build(product, "game2d", "1.0.0", {})
        self.assertTrue(b["ok"], b["errors"])
        ids = [studio.register_artifact(product, "1.0.0", "index.html",
                                        "game2d", "game2d-web")["id"],
               studio.register_artifact(product, "1.0.0", "game.js",
                                        "game2d", "game2d-web")["id"]]
        for aid in ids:
            self.assertEqual(studio.status(product)["artifacts"][
                next(i for i, x in enumerate(studio.status(product)["artifacts"])
                     if x["id"] == aid)]["validation"], "PASS")
        # inject a real reproducible defect only in the isolated sample
        css = d / "styles.css"
        css.write_text(css.read_text(encoding="utf-8").replace(
            ".overlay[hidden]{display:none}\n", ""), encoding="utf-8")
        # 5 QA with bounded auto-fix, 6 evidence
        opts = {"apk": FIXED_APK} if Path(FIXED_APK).is_file() else {}
        qa = qa_system.run_full(product, "game2d", opts, do_fix=True)
        self.assertTrue(qa["fix"]["ok"], qa["fix"])
        self.assertEqual(qa["gate"]["status"], opstatus.PASS)
        # 7 changelog, 8 RC, 9 independent critic, 10 gate
        rc = studio.create_rc(product, "1.0.0", {"Added": ["بازی دوبعدیreal"]},
                              ["AIreal متصل نیست"], ids)
        self.assertEqual(rc["critic"], "PASS")
        self.assertEqual(qa_system.quality_gate(product)["status"], opstatus.PASS)
        # 11 stable (explicit approval), 12 sha/manifest
        st = studio.approve_stable(rc["id"], "isolated acceptance", "test-owner")
        self.assertEqual(st["channel"], "stable")
        self.assertEqual(len(st["release_notes"]) > 100, True)
        # 13 rollback scenario: second release then back to first
        rc2 = studio.create_rc(product, "1.0.1", {"Fixed": ["sample"]}, [], ids)
        rb = studio.rollback(rc2["id"], rc["id"], "isolated rollback test")
        self.assertTrue(rb["ok"], rb)
        self.assertTrue(all(x["ok"] for x in rb["restored"]))
        self.assertFalse(rb["destructive"])
        # 15 regression after recovery
        again = qa_system.run_full(product, "game2d", opts)
        self.assertEqual(again["gate"]["status"], opstatus.PASS)
        # 16 report state
        state = studio.status(product)
        self.assertEqual(state["lifecycle"], "released")
        self.assertTrue(state["history"])


class PanelAndSecurityTest(unittest.TestCase):
    def test_panel_and_api_wiring(self):
        base = Path(__file__).resolve().parents[2]
        html = (base / "dashboard/factory.html").read_text(encoding="utf-8")
        js = (base / "dashboard/factory.js").read_text(encoding="utf-8")
        server = (base / "core/server.py").read_text(encoding="utf-8")
        self.assertIn('data-t="release"', html)
        for route in ("/api/release/version", "/api/release/build",
                      "/api/release/rc", "/api/release/stable",
                      "/api/release/rollback", "/api/release/publish"):
            self.assertIn(route, js)
            self.assertIn('route == "%s"' % route, server)

    def test_no_secret_patterns_in_release_sources(self):
        base = Path(__file__).resolve().parents[2]
        for name in ("core/release_studio.py", "dashboard/factory.js",
                     "core/server.py"):
            src = (base / name).read_text(encoding="utf-8")
            self.assertNotIn("ghp_", src)
            self.assertNotIn("KEY_PASS", src)

    def test_lifecycle_and_channels(self):
        self.assertIn("released", studio.LIFECYCLE)
        self.assertIn("stable", studio.CHANNELS)
        self.assertIn("archived", studio.LIFECYCLE)


if __name__ == "__main__":
    unittest.main()
