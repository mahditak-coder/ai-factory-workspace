"""Interactive Production Studio — real discovery, versions, approvals, engines."""
from __future__ import annotations

import base64
import json
import unittest
import wave
from pathlib import Path

import core.config as config
from core import (agent_registry, audio_studio, coding_engines, discovery,
                  model_providers, open_source_registry as osr, opencode_bridge,
                  specialists, studio)


def setUpModule():
    """The real gateway must answer before provider/engine status can be PASS."""
    opencode_bridge.ensure_running()


class AgentRegistryTest(unittest.TestCase):
    def test_single_registry_includes_all_roles(self):
        self.assertEqual(len(specialists._ALL), len(specialists._BY_ID))
        self.assertGreaterEqual(len(specialists._ALL), 70)
        for rid in ("factory-director", "interview-agent", "build-engineer",
                    "visual-qa", "license-ip-reviewer"):
            self.assertIsNotNone(specialists.get(rid))

    def test_for_product_and_parallel_groups_use_all_roles(self):
        rows = specialists.for_product("game3d")
        self.assertGreater(len(rows), 50)
        self.assertTrue(any(r.id == "build-engineer" for r in rows))
        groups = specialists.parallel_groups("game3d")
        self.assertTrue(groups)
        self.assertTrue(all(isinstance(g, list) for g in groups))

    def test_contract_metadata(self):
        rows = agent_registry.profiles()
        self.assertGreaterEqual(len(rows), 70)
        for r in rows:
            for key in ("inputs", "outputs", "tools", "dependencies",
                        "acceptance", "limits", "status"):
                self.assertIn(key, r)


class DiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.p = "disc-test"
        discovery.start(self.p, "بازی فانتزی آفلاین اندروید")

    def test_questions_do_not_repeat(self):
        qs = []
        for _ in range(10):
            q = discovery.next_question(self.p)
            if q: qs.append(q["field"])
        self.assertEqual(len(qs), len(set(qs)))

    def test_contradiction_and_approval_gate(self):
        for k, v in discovery.QUESTION_BANK.items():
            discovery.answer(self.p, k, "پاسخreal")
        discovery.answer(self.p, "budget", "رایگان ولی پولی")
        s = discovery.spec(self.p)
        self.assertTrue(s["complete"])
        self.assertTrue(s["risks"])
        with self.assertRaises(ValueError):
            discovery.approve(self.p, "user")
        discovery.answer(self.p, "budget", "رایگان")
        discovery.spec(self.p)
        ap = discovery.approve(self.p, "user", "approved")
        self.assertEqual(ap["spec_sha256"], discovery.spec(self.p)["sha256"])
        self.assertTrue(discovery.is_approved(self.p, ap["spec_sha256"]))
        discovery.revoke(self.p, "changed")
        self.assertFalse(discovery.is_approved(self.p))


class StudioTest(unittest.TestCase):
    def setUp(self):
        self.p = "studio-test"
        discovery.start(self.p, "طرح اولیه")
        for k in discovery.QUESTION_BANK:
            discovery.answer(self.p, k, "v")
        self.sha = discovery.spec(self.p)["sha256"]
        discovery.approve(self.p, "user")

    def test_versions_preview_feedback_and_approval(self):
        from PIL import Image
        import io
        def png(color):
            b = io.BytesIO(); Image.new("RGB", (16, 16), color).save(b, "PNG")
            return b.getvalue()
        a = studio.add_artifact(self.p, "design", "a.png", png("red"), "tester")
        b = studio.add_artifact(self.p, "design", "a.png", png("blue"), "tester")
        self.assertEqual((a["version"], b["version"]), (1, 2))
        prev = studio.preview(self.p, b["id"])
        self.assertEqual(prev["mime"], "image/png")
        studio.feedback(self.p, b["id"], "رنگ آبی بهتر است")
        studio.select_variant(self.p, a["id"])
        ap = studio.approve(self.p, a["id"], "user")
        self.assertEqual(ap["spec_sha256"], self.sha)
        self.assertTrue(studio.is_approved(self.p, a["id"]))
        cmp = studio.compare(self.p, a["id"], b["id"])
        self.assertGreater(cmp["changed_ratio"], 0)
        inv = studio.invalidate(self.p, a["id"], "user changed file")
        self.assertIn(a["id"], inv["affected"])
        self.assertFalse(studio.is_approved(self.p, a["id"]))
        rb = studio.rollback(self.p, "design")
        self.assertEqual(rb["id"], a["id"])

    def test_approval_requires_discovery(self):
        p2 = "studio-no-disc"
        a = studio.add_artifact(p2, "design", "x.txt", b"hello")
        with self.assertRaises(ValueError):
            studio.approve(p2, a["id"], "user")


class EnginesTest(unittest.TestCase):
    def test_local_patch_real(self):
        r = coding_engines.run_local_patch("code-test", "tool.py",
                                          "def ok():\n    return 1\n", "python")
        self.assertEqual(r["status"], "PASS")
        self.assertTrue(r["changed"])
        self.assertEqual(len(r["sha256"]), 64)

    def test_engine_status_honest(self):
        st = coding_engines.status()
        self.assertEqual(st["opencode"]["status"], "PASS")
        self.assertEqual(st["local-patch"]["status"], "PASS")
        self.assertEqual(st["aider"]["status"], "BLOCKED")
        self.assertEqual(st["codex"]["status"], "BLOCKED")
        self.assertEqual(st["claude"]["status"], "NOT TESTED")

    def test_paid_provider_blocked_without_approval(self):
        r = model_providers.assert_allowed("openrouter", False)
        self.assertEqual(r["status"], "BLOCKED")
        self.assertEqual(model_providers.assert_allowed("opencode")["status"], "PASS")


class AudioArsenalTest(unittest.TestCase):
    def test_real_audio_files(self):
        s = audio_studio.sfx("hit"); m = audio_studio.music("calm")
        for row in (s, m):
            self.assertEqual(row["status"], "PASS")
            p = config.PROJECT_ROOT / row["path"]
            with wave.open(str(p), "rb") as w:
                self.assertGreater(w.getnframes(), 0)

    def test_tts_and_arsenal_honest(self):
        self.assertIn(audio_studio.tts("x")["status"], ("BLOCKED", "NOT TESTED"))
        rows = osr.profiles()
        self.assertTrue(any(r["id"] == "threejs" and r["installed"] for r in rows))
        self.assertTrue(any(r["id"] == "aider" and not r["installed"] for r in rows))


class PanelTest(unittest.TestCase):
    def test_ui_wiring(self):
        base = Path(__file__).resolve().parents[2]
        html = (base / "dashboard/factory.html").read_text(encoding="utf-8")
        js = (base / "dashboard/factory.js").read_text(encoding="utf-8")
        srv = (base / "core/server.py").read_text(encoding="utf-8")
        self.assertIn('data-t="studio"', html)
        for route in ("/api/discovery/start", "/api/discovery/approve",
                      "/api/studio/artifact", "/api/studio/approve",
                      "/api/studio/preview", "/api/agents/registry"):
            self.assertIn(route, js)
            self.assertIn('route == "%s"' % route, srv)


if __name__ == "__main__":
    unittest.main()
