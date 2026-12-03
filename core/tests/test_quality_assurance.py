"""Phase 07 — central QA: real browser, visual evidence, defects, auto-fix, gate."""
from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path

import core.config as config
from core import opstatus, paths, qa_system
from core.engines import build as engbuild
from core import qa_browser, qa_persian, qa_product, qa_visual

FIXED_APK = "/storage/emulated/0/Download/AI-Factory-Phase5-Fixed/AI-Factory-Game2D-Fixed.apk"


class RegistryTest(unittest.TestCase):
    def test_plan_by_product_type(self):
        self.assertIn("browser", qa_system.plan("webpage"))
        self.assertIn("game2d", qa_system.plan("game2d"))
        self.assertIn("game3d", qa_system.plan("game3d"))
        self.assertIn("api", qa_system.plan("api"))
        self.assertIn("python", qa_system.plan("python"))
        self.assertTrue(set(qa_system.plan("*")).issuperset({"visual", "persian"}))

    def test_evidence_identity_fields(self):
        for cid, spec in qa_system.CHECKS.items():
            self.assertTrue(spec["title"])

    def test_ai_visual_critic_is_honest(self):
        r = qa_visual.run("no-such-project", {})
        self.assertIn(r["ai_visual_critic"], ("BLOCKED", "PASS"))


class BrowserAndVisualTest(unittest.TestCase):
    def setUp(self):
        self.project = "qa-web"
        d = config.PROJECTS_DIR / self.project
        d.mkdir(parents=True, exist_ok=True)
        self.rep = engbuild.run(self.project, "webpage", {})

    def test_real_chromium_interaction_and_screenshots(self):
        r = qa_browser.run(self.project)
        self.assertIn("360", r["viewports"])
        self.assertIn("1280", r["viewports"])
        self.assertTrue(r["checks"].get("rtl"), r["checks"])
        self.assertTrue(r["checks"].get("title"))
        self.assertTrue(r["checks"].get("buttons"))
        self.assertTrue(r["screenshots"], r)
        for shot in r["screenshots"]:
            p = config.PROJECT_ROOT / shot["path"]
            self.assertTrue(p.is_file())
            self.assertEqual(len(shot["sha256"]), 64)

    def test_visual_rule_audit_and_image_compare(self):
        r = qa_browser.run(self.project)
        v = qa_visual.run(self.project, r)
        self.assertTrue(v["checks"]["rtl_document"])
        self.assertTrue(v["checks"]["screenshots_captured"])
        p = config.PROJECT_ROOT / r["screenshots"][0]["path"]
        from PIL import Image, ImageDraw
        a = Image.open(p).convert("RGB")
        b = a.copy(); ImageDraw.Draw(b).rectangle((10, 10, 120, 120), fill=(255, 0, 0))
        tmp = p.parent / "changed.png"; b.save(tmp)
        c = qa_visual.compare(p, tmp)
        self.assertTrue(c["meaningful_change"], c)
        self.assertIsNotNone(c["change_bbox"])

    def test_persian_rtl_audit(self):
        r = qa_browser.run(self.project)
        p = qa_persian.run(self.project, r)
        self.assertTrue(p["checks"]["lang_fa"])
        self.assertTrue(p["checks"]["dir_rtl"])
        self.assertTrue(p["checks"]["browser_rtl"])


class ProductQATest(unittest.TestCase):
    def test_game2d_qa(self):
        d = config.PROJECTS_DIR / "qa-g2"; d.mkdir(parents=True, exist_ok=True)
        engbuild.run("qa-g2", "game2d", {"replace": True})
        r = qa_product.game("qa-g2", "game2d")
        self.assertTrue(r["ok"], r["problems"])

    def test_game3d_qa(self):
        d = config.PROJECTS_DIR / "qa-g3"; d.mkdir(parents=True, exist_ok=True)
        engbuild.run("qa-g3", "game3d", {"replace": True})
        r = qa_product.game("qa-g3", "game3d")
        self.assertTrue(r["ok"], r["problems"])

    def test_api_qa(self):
        d = config.PROJECTS_DIR / "qa-api"; d.mkdir(parents=True, exist_ok=True)
        engbuild.run("qa-api", "api", {"replace": True})
        r = qa_product.api("qa-api")
        self.assertTrue(r["ok"], r["problems"])

    def test_python_qa(self):
        d = config.PROJECTS_DIR / "qa-py"; d.mkdir(parents=True, exist_ok=True)
        engbuild.run("qa-py", "python", {"replace": True})
        r = qa_product.python_tool("qa-py")
        self.assertTrue(r["ok"], r["problems"])

    def test_android_static_qa_and_no_device_claim(self):
        if not Path(FIXED_APK).is_file():
            self.skipTest("APK sample unavailable")
        r = qa_product.android("qa-web", FIXED_APK)
        self.assertTrue(r["ok"], r["problems"])
        self.assertEqual(r["device_runtime"], "NOT TESTED")


class DefectAndGateTest(unittest.TestCase):
    def setUp(self):
        self.project = "qa-defects"
        config.PROJECTS_DIR.joinpath(self.project, "spec").mkdir(
            parents=True, exist_ok=True)

    def test_defect_tracking(self):
        d = qa_system.add_defect(self.project, "x", "detail", "index.html", "High")
        self.assertEqual(d["severity"], "High")
        self.assertEqual(d["status"], "OPEN")
        s = qa_system.status(self.project)
        self.assertTrue(any(x["id"] == d["id"] for x in s["defects"]))

    def test_gate_blocks_on_open_critical(self):
        qa_system.add_defect(self.project, "x", "detail", "index.html", "Critical")
        g = qa_system.quality_gate(self.project)
        self.assertEqual(g["status"], opstatus.BLOCKED)
        self.assertTrue(g["critical"])

    def test_autofix_bounded_and_retest(self):
        d = config.PROJECTS_DIR / self.project
        engbuild.run(self.project, "game2d", {})
        css = d / "styles.css"
        text = css.read_text(encoding="utf-8")
        css.write_text(text.replace(".overlay[hidden]{display:none}\n", ""),
                       encoding="utf-8")
        before = qa_product.game(self.project, "game2d")
        self.assertFalse(before["ok"])
        defect = qa_system.add_defect(
            self.project, "Overlay visible", "overlay_hidden", "styles.css",
            "High", "developer", evidence={"before": before},
            fix_hint={"path": "styles.css", "find": "button{padding:",
                      "replace": ".overlay[hidden]{display:none}\nbutton{padding:"})
        fixed = qa_system.auto_fix(self.project, [defect])
        self.assertTrue(fixed["ok"], fixed)
        self.assertEqual(fixed["critic"], opstatus.PASS)
        after = qa_product.game(self.project, "game2d")
        self.assertTrue(after["ok"], after["problems"])

    def test_regression_manager_reruns_checks(self):
        opts = {"apk": FIXED_APK} if Path(FIXED_APK).is_file() else {}
        first = qa_system.run_full(self.project, "game2d", opts)
        last = qa_system.status(self.project)["runs"][-1]
        self.assertIn("game2d", last["checks"])
        self.assertEqual(last["run_id"], first["run_id"])


class EndToEndTest(unittest.TestCase):
    def test_full_cycle_detect_fix_retest_gate(self):
        project = "qa-e2e"
        d = config.PROJECTS_DIR / project
        d.mkdir(parents=True, exist_ok=True)
        engbuild.run(project, "game2d", {})
        css = d / "styles.css"
        css.write_text(css.read_text(encoding="utf-8").replace(
            ".overlay[hidden]{display:none}\n", ""), encoding="utf-8")
        opts = {"apk": FIXED_APK} if Path(FIXED_APK).is_file() else {}
        first = qa_system.run_full(project, "game2d", opts, do_fix=False)
        self.assertNotEqual(first["gate"]["status"], opstatus.PASS)
        self.assertTrue(first["defects"])
        second = qa_system.run_full(project, "game2d", opts, do_fix=True)
        self.assertTrue(second["fix"]["fixed"], second["fix"])
        self.assertEqual(second["gate"]["status"], opstatus.PASS, second["gate"])
        self.assertIn(".overlay[hidden]", css.read_text(encoding="utf-8"))
        # Independent QA verdict after the fix, not before.
        retest = qa_product.game(project, "game2d")
        self.assertTrue(retest["ok"], retest["problems"])


class PanelAndSecurityTest(unittest.TestCase):
    def test_panel_wires_real_endpoints(self):
        base = Path(__file__).resolve().parents[2]
        html = (base / "dashboard/factory.html").read_text(encoding="utf-8")
        js = (base / "dashboard/factory.js").read_text(encoding="utf-8")
        self.assertIn('data-t="qa"', html)
        for route in ("/api/qa/run", "/api/qa/status", "/api/qa/evidence"):
            self.assertIn(route, js)

    def test_no_secrets_in_qa_sources(self):
        base = Path(__file__).resolve().parents[2]
        for name in ("core/qa_system.py", "core/qa_browser.py", "core/qa_visual.py",
                     "core/qa_product.py", "dashboard/factory.js"):
            src = (base / name).read_text(encoding="utf-8")
            self.assertNotIn("ghp_", src)
            self.assertNotIn("KEY_PASS", src)


if __name__ == "__main__":
    unittest.main()
