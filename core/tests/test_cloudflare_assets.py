"""Cloudflare image service inside the REAL build path + safe CLI contract."""
from __future__ import annotations

import base64
import io
import json
import os
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import core.config as config
import core.factory as factory
import core.workflow as wf
from core import cloudflare, cloudflare_assets as assets, image_assets, opstatus, workflow_executor

ACCOUNT = "0123456789abcdef0123456789abcdef"
TOKEN = "cli-test-token-0123456789abcdefghijkl"


def _jpeg() -> bytes:
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (10, 8), (120, 40, 200)).save(b, format="JPEG")
    return b.getvalue()


def _fake_http(*a, **k):
    return (200, json.dumps({"success": True, "errors": [], "messages": [],
                             "result": {"image": base64.b64encode(
                                 _jpeg()).decode("ascii")}}).encode())


class RequirementsTest(unittest.TestCase):
    def setUp(self):
        self.project = "cf-assets-spec"
        d = config.PROJECTS_DIR / self.project / "spec"
        d.mkdir(parents=True, exist_ok=True)
        (d / "product-brief.md").write_text(
            "# سفارش چای منطقهای\n## صفحهٔ اصلی\nhero image for the main page\n"
            "uild a modern flat visual with a banner image\n"
            "also a banner image for the main page\n", encoding="utf-8")

    def test_extracts_deduplicates_and_uses_identity(self):
        reqs = assets.requirements(self.project, "web app", product_type="webpage")
        self.assertTrue(reqs)
        self.assertLessEqual(len(reqs), assets.MAX_IMAGES)
        self.assertEqual(len({r["slug"] for r in reqs}), len(reqs))
        joined = " ".join(r["prompt"] for r in reqs)
        self.assertIn(self.project, joined)
        self.assertIn("modern", joined)
        self.assertIn("RTL", joined)
        self.assertIn("no text", joined)


class GenerateForProjectTest(unittest.TestCase):
    def setUp(self):
        self.project = "cf-assets-build"
        config.PROJECTS_DIR.joinpath(self.project, "spec").mkdir(
            parents=True, exist_ok=True)
        (config.PROJECTS_DIR / self.project / "spec" / "design.md").write_text(
            "# صفحهٔ اصلی\nbanner image, minimal flat\n", encoding="utf-8")
        self.cred = Path(config.PROJECT_ROOT) / "data" / "cf_assets_token.json"
        self.cred.unlink(missing_ok=True)
        self.addCleanup(setattr, cloudflare, "CRED_FILE", cloudflare.CRED_FILE)
        cloudflare.CRED_FILE = self.cred

    def test_without_credentials_build_is_not_blocked_by_network(self):
        with mock.patch.object(cloudflare, "_http",
                               side_effect=AssertionError("NETWORK")):
            r = assets.generate_for_project(self.project, "build app")
        self.assertEqual(r["status"], opstatus.BLOCKED)
        self.assertEqual(r["images"], [])
        self.assertIn("cloudflare-credentials-not-configured", r["errors"])

    def test_real_model_response_saved_in_project_assets(self):
        cloudflare.save(ACCOUNT, TOKEN)
        with mock.patch.object(cloudflare, "_http", _fake_http):
            r = assets.generate_for_project(self.project, "build app",
                                            product_type="webpage")
        self.assertEqual(r["status"], opstatus.PASS, r)
        self.assertTrue(r["images"])
        rel = r["images"][0]["path"]
        self.assertTrue(rel.startswith("assets/generated/"))
        p = config.PROJECTS_DIR / self.project / rel
        self.assertTrue(p.is_file())
        info = image_assets.validate_png(p.read_bytes())
        self.assertEqual(info["sha256"], r["images"][0]["sha256"])
        self.assertEqual(info["mode"], "RGB")
        self.assertNotIn(TOKEN, json.dumps(r))

    def test_duplicate_call_skips_existing_valid_png(self):
        cloudflare.save(ACCOUNT, TOKEN)
        with mock.patch.object(cloudflare, "_http", _fake_http):
            first = assets.generate_for_project(self.project, "build app")
            with mock.patch.object(cloudflare, "_http",
                                   side_effect=AssertionError("NETWORK")):
                second = assets.generate_for_project(self.project, "build app")
        self.assertEqual([x["path"] for x in first["images"]],
                         [x["path"] for x in second["images"]])
        self.assertTrue(all("skipped" in x.get("note", "") for x in second["images"]))

    def test_workflow_cloudflare_stage_returns_real_artifact(self):
        cloudflare.save(ACCOUNT, TOKEN)
        stage = {"id": "s03-images", "role": "image-assets",
                 "kind": "image", "tool": "cloudflare", "deps": ["s03-ui"]}
        with mock.patch.object(cloudflare, "_http", _fake_http):
            r = workflow_executor.run(self.project, stage, "build app")
        self.assertEqual(r["status"], opstatus.PASS, r)
        self.assertTrue(r["artifacts"])
        self.assertTrue(r["artifacts"][0]["sha256"])
        self.assertTrue((config.PROJECTS_DIR / self.project /
                         r["artifacts"][0]["path"]).is_file())

    def test_workflow_dags_include_image_stage_but_game_unchanged(self):
        from core import workflow_roles as roles
        for ptype in ("webpage", "android", "ai-tool"):
            ids = roles.stage_ids(roles.dag_for(ptype))
            self.assertTrue(any("images" in i for i in ids), (ptype, ids))
        self.assertEqual(len(roles.GAME), 13)


class FactoryBuildHookTest(unittest.TestCase):
    def setUp(self):
        self.project = "cf-factory-hook"
        config.PROJECTS_DIR.joinpath(self.project, "spec").mkdir(
            parents=True, exist_ok=True)
        (config.PROJECTS_DIR / self.project / "spec" / "design.md").write_text(
            "# Home\nbanner image, flat\n", encoding="utf-8")
        self.cred = Path(config.PROJECT_ROOT) / "data" / "cf_factory_token.json"
        self.cred.unlink(missing_ok=True)
        self.addCleanup(setattr, cloudflare, "CRED_FILE", cloudflare.CRED_FILE)
        cloudflare.CRED_FILE = self.cred

    def test_generate_reports_images_and_hands_paths_to_model(self):
        cloudflare.save(ACCOUNT, TOKEN)
        seen = {}

        def fake_prompt(project, sid, instruction, **kw):
            seen["instruction"] = instruction
            return {"message_id": "m-1"}

        with mock.patch.object(factory, "create_session",
                               return_value={"id": "ses-cf"}), \
             mock.patch.object(factory, "prompt", fake_prompt), \
             mock.patch.object(cloudflare, "_http", _fake_http):
            out = factory.generate(self.project, "build landing page")
        self.assertIn("images", out)
        self.assertEqual(out["images"]["status"], opstatus.PASS)
        self.assertIn("assets/generated/", seen["instruction"])
        hist = factory.history_of(self.project)
        self.assertTrue(any(h.get("action") == "image-assets" for h in hist))
        self.assertNotIn(TOKEN, json.dumps(out))


class CLISafetyTest(unittest.TestCase):
    def setUp(self):
        self.cred = Path(config.PROJECT_ROOT) / "data" / "cf_cli_token.json"
        self.cred.unlink(missing_ok=True)
        self.addCleanup(setattr, cloudflare, "CRED_FILE", cloudflare.CRED_FILE)
        cloudflare.CRED_FILE = self.cred
        self.script = Path(__file__).resolve().parents[2] / "scripts" / "cloudflare-setup"

    def test_hidden_input_and_no_token_in_output(self):
        src = self.script.read_text(encoding="utf-8")
        self.assertIn("read -rs", src)
        self.assertNotIn("set -x", src)
        p = subprocess.run(["bash", str(self.script), "setup"],
                           input=("bad-account\n" + TOKEN + "\n").encode(),
                           capture_output=True, cwd=self.script.parent.parent,
                           env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": "/tmp",
                                "AI_FACTORY_TEST_ROOT": str(config.PROJECT_ROOT)})
        self.assertNotIn(TOKEN, p.stdout.decode("utf-8", "replace"))
        self.assertNotIn(TOKEN, p.stderr.decode("utf-8", "replace"))
        self.assertNotEqual(p.returncode, 0)

    def test_status_and_delete_work_without_credential(self):
        for cmd in ("status", "delete"):
            p = subprocess.run(["bash", str(self.script), cmd],
                               capture_output=True, cwd=self.script.parent.parent,
                               env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": "/tmp",
                                    "AI_FACTORY_TEST_ROOT": str(config.PROJECT_ROOT)})
            self.assertEqual(p.returncode, 0, (cmd, p.stderr[:200]))
            self.assertNotIn(TOKEN, p.stdout.decode("utf-8", "replace"))


class IndependenceTest(unittest.TestCase):
    def test_cloudflare_services_do_not_import_opencode(self):
        for name in ("core/cloudflare.py", "core/cloudflare_assets.py"):
            src = (Path(__file__).resolve().parents[2] / name).read_text(encoding="utf-8")
            self.assertNotIn("opencode_bridge", src)
            self.assertNotIn("model_gateway", src)
            self.assertNotIn("oc_state", src)


if __name__ == "__main__":
    unittest.main()
