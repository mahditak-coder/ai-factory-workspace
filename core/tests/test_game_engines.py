"""Phase 04 — real 2D/3D web game engines and Python panel binding."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import core.config as config
import core.factory as factory
from core import paths
from core.engines import build as engbuild
from core.engines import list_engines
from core.engines.registry import EngineError, get_engine, select_engine


class RegistryAndPanelTest(unittest.TestCase):
    def test_six_engines_registered(self):
        ids = {r["type_id"] for r in list_engines()}
        self.assertTrue({"android", "webpage", "api", "python",
                         "game2d", "game3d"}.issubset(ids), ids)

    def test_game_availability_is_real(self):
        for t in ("game2d", "game3d"):
            eng, av = select_engine(t)
            self.assertTrue(av["ok"], (t, av))
            for m in ("available", "build", "verify_artifacts", "run"):
                self.assertTrue(callable(getattr(eng, m, None)), (t, m))

    def test_android_still_available_and_intact(self):
        eng = get_engine("android")
        self.assertTrue(eng.available()["ok"])
        for m in ("sign_and_finalize", "verify_artifacts"):
            self.assertTrue(callable(getattr(eng, m, None)), m)

    def test_python_type_bound_to_panel_and_engine(self):
        self.assertIn("python", config.PROJECT_TYPES)
        self.assertIn("python", factory.TYPES)
        self.assertEqual(get_engine("python").id, "python-cli")
        ui = (Path(__file__).resolve().parents[2] / "dashboard" / "factory.js") \
            .read_text(encoding="utf-8")
        self.assertIn("/api/factory/types", ui)
        self.assertNotIn('value="python"', ui)  # no hardcoded duplicate catalog

    def test_no_shell_true_and_no_cdn_runtime(self):
        base = Path(__file__).resolve().parents[2]
        for name in ("core/engines/game2d.py", "core/engines/game3d.py",
                     "core/assets/games/2d/game.js", "core/assets/games/3d/game3d.js"):
            self.assertNotIn("shell=True", (base / name).read_text(encoding="utf-8"))
        page = (base / "core/assets/games/3d/index.html").read_text(encoding="utf-8")
        self.assertNotIn("https://", page)
        self.assertNotIn("http://", page)
        self.assertIn("vendor/three/three.module.js", page)


class GameBuildTest(unittest.TestCase):
    def setUp(self):
        self.created = []

    def tearDown(self):
        import shutil
        for d in self.created:
            shutil.rmtree(d, ignore_errors=True)

    def _new(self, name):
        d = config.PROJECTS_DIR / name
        d.mkdir(parents=True, exist_ok=True)
        self.created.append(d)
        return d

    def _report(self, name, ptype):
        rep = engbuild.run(name, ptype, {})
        self.assertTrue(rep["ok"], rep.get("error") or rep)
        self.assertEqual(len(rep["git_sha"]), 40) if rep["git_sha"] != "unknown" else None
        self.assertTrue(rep["run_id"].startswith("eng-"))
        self.assertTrue(rep["verification"]["ok"])
        self.assertTrue(rep["execution"]["ok"], rep["execution"])
        for meta in rep["artifacts"].values():
            self.assertEqual(len(meta["sha256"]), 64)
        return rep

    def test_game2d_three_levels_real_play(self):
        d = self._new("gg2d")
        rep = self._report("gg2d", "game2d")
        c = rep["execution"]["checks"]
        for key in ("menu_start", "input_move", "jump", "coin_score", "level2",
                    "level3", "win", "lose", "save", "restart", "pause",
                    "asset_svg", "asset_audio", "viewport_500", "viewport_360"):
            self.assertTrue(c[key], (key, c))
        self.assertEqual(json.loads((d / "game-project.json").read_text())[
            "project_type"], "game2d")
        self.assertEqual(len(json.loads((d / "game-project.json").read_text())[
            "levels"]), 3)

    def test_game3d_webgl_glb_camera_animation(self):
        d = self._new("gg3d")
        rep = self._report("gg3d", "game3d")
        c = rep["execution"]["checks"]
        for key in ("webgl", "renderer", "scene", "camera_perspective", "lights",
                    "meshes", "shadows", "glb_loaded", "glb_in_scene",
                    "camera_interaction", "animation", "responsive",
                    "viewport_500", "viewport_360", "no_model_error"):
            self.assertTrue(c[key], (key, c))
        self.assertEqual((d / "assets/models/box.glb").read_bytes()[:4], b"glTF")

    def test_existing_game_is_not_replaced(self):
        d = self._new("ggsafe")
        (d / "index.html").write_text("MY GAME", encoding="utf-8")
        rep = engbuild.run("ggsafe", "game2d", {})
        self.assertFalse(rep["ok"])
        self.assertIn("not-replaced", str(rep["error"]))
        self.assertEqual((d / "index.html").read_text(encoding="utf-8"), "MY GAME")

    def test_unknown_project_and_path_containment(self):
        with self.assertRaises((EngineError, FileNotFoundError)):
            engbuild.run("missing-game-project", "game2d", {})
        with self.assertRaises((PermissionError, FileNotFoundError)):
            paths.project_path("gg2d", "../../escape")


if __name__ == "__main__":
    unittest.main()
