"""Game-action workspace upgrade: roles, assets, combat, VFX, APK."""
from __future__ import annotations

import base64
import json
import unittest
from pathlib import Path
from unittest import mock

import core.config as config
from core import game_asset_pipeline as assets
from core import game_qa, game_template, specialist_team as team
from core import cloudflare

ROLES = {"game-director", "game-designer", "combat-designer", "art-director",
         "character-artist", "technical-artist", "animator", "environment-artist",
         "vfx-artist", "ai-programmer", "gameplay-programmer", "threejs-engineer",
         "android-engineer", "performance-specialist", "qa-engineer",
         "audio-designer", "release-engineer"}


class RolesTest(unittest.TestCase):
    def test_all_roles_in_real_workflow(self):
        used = {s["role"] for s in team.WORKFLOW}
        self.assertTrue(ROLES.issubset(used), sorted(ROLES - used))
        self.assertEqual(len(team.ROLE_STATUSES), 7)

    def test_dependency_order(self):
        by_id = {s["id"]: s for s in team.WORKFLOW}
        for step in team.WORKFLOW:
            for dep in step["deps"]:
                self.assertIn(dep, by_id, (step["id"], dep))
                self.assertLess(by_id[dep]["group"], step["group"],
                                (dep, step["id"]))

    def test_reviewers_and_contracts(self):
        contract = team.role_contract("game-roles-test")
        for role in ROLES:
            self.assertIn(role, contract)
            self.assertTrue(contract[role]["reviewer"])
            self.assertIn(contract[role]["status"], team.ROLE_STATUSES)

    def test_no_parallel_duplicate_registry(self):
        self.assertEqual(team.VERSION, "1.0.0")
        self.assertTrue(all("group" in s and "deps" in s for s in team.WORKFLOW))


class AssetPipelineTest(unittest.TestCase):
    def setUp(self):
        self.out = Path(config.PROJECT_ROOT) / "WORKDIR" / "af-game-test.glb"
        assets.make_animated_glb(self.out)

    def test_glb_real_structure(self):
        info = assets.inspect_glb(self.out)
        self.assertTrue(info["ok"], info)
        self.assertEqual(info["meshes"], 1)
        self.assertEqual(info["animations"], 1)
        self.assertIn("IdleSpin", info["animation_clips"])
        self.assertFalse(info["skeleton"])
        self.assertIn("no-skeleton-not-animation-ready", info["problems"])

    def test_bad_glb_rejected(self):
        bad = Path(config.PROJECT_ROOT) / "WORKDIR" / "bad.glb"
        bad.parent.mkdir(parents=True, exist_ok=True)
        bad.write_bytes(b"not-a-glb")
        self.assertFalse(assets.inspect_glb(bad)["ok"])

    def test_image_validation(self):
        self.out.parent.mkdir(parents=True, exist_ok=True)
        from PIL import Image
        p = self.out.parent / "test.png"
        Image.new("RGB", (8, 8), (255, 0, 0)).save(p)
        info = assets.inspect_image(p)
        self.assertTrue(info["ok"], info)
        self.assertEqual((info["width"], info["height"]), (8, 8))

    def test_concept_art_writes_project_asset(self):
        p = "game-art-test"
        (config.PROJECTS_DIR / p / "assets").mkdir(parents=True, exist_ok=True)
        png = (Path(__file__).resolve().parents[2] / "core/assets/models/box.glb")
        # Use a real PNG fixture from the template sample area.
        sample = Path(__file__).resolve().parents[2] / \
            "docs/test-reports/image-generation/samples/TEST_PATTERN_cutout.png"
        raw = sample.read_bytes()
        with mock.patch.object(cloudflare, "status",
                               return_value={"configured": True}), \
             mock.patch.object(cloudflare, "generate_image", return_value={
                "image_base64": base64.b64encode(raw).decode(),
                "model": "@cf/black-forest-labs/flux-1-schnell",
                "elapsed_ms": 1}):
            rep = assets.generate_concept_art(p, "concept", "hero")
        self.assertTrue(rep["ok"], rep)
        target = config.PROJECTS_DIR / p / rep["asset"]["path"]
        self.assertTrue(target.is_file())
        self.assertEqual(len(rep["sha256"]), 64)


class RuntimeTest(unittest.TestCase):
    def setUp(self):
        self.project = "game-action-test"
        self.wrapper = "game-action-apk"
        d = config.PROJECTS_DIR / self.project
        d.mkdir(parents=True, exist_ok=True)

    def test_template_scaffold(self):
        rep = game_template.create(self.project, {"replace": True})
        self.assertTrue(rep["ok"], rep)
        self.assertIn("index.html", rep["files"])
        self.assertIn("js/combat.js", rep["files"])
        self.assertIn("vendor/three/three.module.js", rep["files"])
        self.assertTrue((config.PROJECTS_DIR / self.project /
                         "assets/models/hero_animated.glb").is_file())

    def test_real_browser_gameplay(self):
        game_template.create(self.project, {"replace": True})
        qa = game_qa.run(self.project, {"quality": "high"})
        c = qa["checks"]
        for key in ("scene", "glb_loaded", "animation_clip", "animation_played",
                    "isometric_camera", "touch_input", "enemy_present",
                    "attack_damage", "hit_reaction", "vfx_particles", "save",
                    "combat_report", "webgl_render"):
            self.assertTrue(c[key], (key, c))
        self.assertEqual(qa["statuses"]["DEVICE_RUNTIME"], "NOT TESTED")
        self.assertTrue(qa["screenshots"])

    def test_signed_apk(self):
        game_template.create(self.project, {"replace": True})
        rep = game_qa.apk_report(self.project, self.wrapper, "1.0.0")
        self.assertEqual(rep["status"], "PASS")
        self.assertEqual(len(rep["sha256"]), 64)
        self.assertTrue(Path(rep["apk"]).is_file())


class PanelTest(unittest.TestCase):
    def test_ui_and_api_wiring(self):
        base = Path(__file__).resolve().parents[2]
        html = (base / "dashboard/factory.html").read_text(encoding="utf-8")
        js = (base / "dashboard/factory.js").read_text(encoding="utf-8")
        server = (base / "core/server.py").read_text(encoding="utf-8")
        self.assertIn('data-t="game"', html)
        for route in ("/api/game/create", "/api/game/run", "/api/game/apk",
                      "/api/game/art", "/api/game/status"):
            self.assertIn(route, js)
            self.assertIn('route == "%s"' % route, server)

    def test_profile_target_device(self):
        p = game_template.PROFILE
        self.assertEqual(p["device"], "Poco X3 Pro")
        self.assertEqual(p["android"], "12")
        self.assertEqual(p["arch"], "ARM64")
        self.assertIn("low", p["quality_levels"])


if __name__ == "__main__":
    unittest.main()
