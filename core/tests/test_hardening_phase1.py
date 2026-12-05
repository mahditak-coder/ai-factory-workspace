"""Hardening Phase 1 — independent regression tests for the studio core."""
from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import core.config as config
from core import (agent_registry, audio_studio, coding_engines, discovery,
                  model_gateway, model_providers, specialists, studio)


def _role(rid, deps=(), products=("*",)):
    return specialists.SpecialistRole(
        rid, rid, "test", ("goal",), ("out",), ("project:read",),
        (specialists.ArtifactSpec("spec/x.md", "md"),), ("ok",),
        tuple(deps), tuple(products))


class DagValidationTest(unittest.TestCase):
    def test_valid_dependency(self):
        roles = [_role("a"), _role("b", ("a",))]
        depths = specialists.validate_dag(roles)
        self.assertEqual(depths["a"], 0)
        self.assertEqual(depths["b"], 1)
        self.assertGreater(depths["b"], depths["a"])

    def test_unknown_dependency_is_hard_error(self):
        with mock.patch.object(specialists, "_BY_ID",
                               {"a": _role("a", ("ghost",))}):
            with self.assertRaises(specialists.DagError) as cm:
                specialists.validate_dag()
        msg = str(cm.exception)
        self.assertIn("a", msg)
        self.assertIn("ghost", msg)

    def test_two_member_cycle_is_hard_error(self):
        roles = [_role("a", ("b",)), _role("b", ("a",))]
        with self.assertRaises(specialists.DagError) as cm:
            specialists.validate_dag(roles)
        self.assertIn("a", str(cm.exception))
        self.assertIn("b", str(cm.exception))

    def test_multi_member_cycle_is_hard_error(self):
        roles = [_role("a", ("b",)), _role("b", ("c",)), _role("c", ("a",))]
        with self.assertRaises(specialists.DagError) as cm:
            specialists.validate_dag(roles)
        self.assertIn("a -> b -> c -> a", str(cm.exception))

    def test_self_dependency_is_cycle(self):
        with self.assertRaises(specialists.DagError) as cm:
            specialists.validate_dag([_role("a", ("a",))])
        self.assertIn("a -> a", str(cm.exception))

    def test_role_without_dependencies(self):
        self.assertEqual(specialists.validate_dag([_role("solo")])["solo"], 0)

    def test_multi_level_dag(self):
        roles = [_role("l0"), _role("l1", ("l0",)), _role("l2", ("l1",)),
                 _role("l3", ("l2",))]
        depths = specialists.validate_dag(roles)
        self.assertEqual([depths["l%d" % i] for i in range(4)], [0, 1, 2, 3])

    def test_parallel_grouping_keeps_independent_roles_together(self):
        roles = [_role("a"), _role("b"), _role("c", ("a",))]
        with mock.patch.object(specialists, "_BY_ID", {r.id: r for r in roles}), \
             mock.patch.object(specialists, "_ALL", {r.id: r for r in roles}):
            groups = specialists.parallel_groups()
        self.assertEqual(groups, [["a", "b"], ["c"]])

    def test_all_74_roles_reachable_from_single_registry(self):
        self.assertEqual(len(specialists._ALL), 74)
        self.assertEqual(specialists._BY_ID, specialists._ALL)
        for rid in specialists._ALL:
            self.assertIs(specialists.get(rid), specialists._BY_ID[rid])

    def test_existing_valid_dag_order_unchanged(self):
        ids = [x for group in specialists.parallel_groups("webapp") for x in group]
        core_ids = {r.id for r in specialists.ROLES}
        self.assertEqual([i for i in ids if i in core_ids], [
            "product-architect", "software-architect", "ui-ux-designer",
            "game-designer", "visual-artist", "audio-designer", "developer",
            "qa-engineer", "security-reviewer"])

    def test_dependent_role_never_precedes_its_dependency(self):
        for product in ("", "webapp", "game2d", "game3d"):
            ids = [x for group in specialists.parallel_groups(product) for x in group]
            pos = {rid: i for i, rid in enumerate(ids)}
            for role in specialists.for_product(product):
                for dep in role.depends_on:
                    if dep in pos and role.id in pos:
                        self.assertLess(pos[dep], pos[role.id], (product, dep, role.id))


class AgentRegistryTest(unittest.TestCase):
    def test_base_and_extra_roles_detected_by_id(self):
        rows = {r["id"]: r for r in agent_registry.profiles()}
        self.assertEqual(sum(1 for r in rows.values()
                             if r["source"] == "core.specialists.ROLES"), 9)
        self.assertEqual(sum(1 for r in rows.values()
                             if r["source"] == "core.specialists.EXTRA_ROLES"), 65)
        self.assertEqual(rows["product-architect"]["source"],
                         "core.specialists.ROLES")
        self.assertEqual(rows["factory-director"]["source"],
                         "core.specialists.EXTRA_ROLES")

    def test_status_derived_from_real_provider_state(self):
        with mock.patch.object(agent_registry, "provider_status",
                               return_value={"ok": False, "models": []}):
            rows = {r["id"]: r for r in agent_registry.profiles()}
            self.assertEqual(rows["product-architect"]["status"], "BLOCKED")
            self.assertIn("Provider", rows["product-architect"]["status_reason"])
        with mock.patch.object(agent_registry, "provider_status",
                               return_value={"ok": True, "models": ["m1"]}):
            rows = {r["id"]: r for r in agent_registry.profiles()}
            self.assertEqual(rows["product-architect"]["status"], "ACTIVE")
            self.assertEqual(rows["product-architect"]["suggested_model"], "m1")

    def test_device_status_from_real_check(self):
        with mock.patch.object(agent_registry, "provider_status",
                               return_value={"ok": True, "models": []}), \
             mock.patch.object(agent_registry, "_adb_device_connected",
                               return_value=False):
            rows = {r["id"]: r for r in agent_registry.profiles()}
            self.assertEqual(rows["android-engineer"]["status"], "BLOCKED")
        with mock.patch.object(agent_registry, "provider_status",
                               return_value={"ok": True, "models": []}), \
             mock.patch.object(agent_registry, "_adb_device_connected",
                               return_value=True):
            rows = {r["id"]: r for r in agent_registry.profiles()}
            self.assertEqual(rows["android-engineer"]["status"], "ACTIVE")


class LocalPatchTest(unittest.TestCase):
    def setUp(self):
        self.root = config.PROJECT_ROOT / "WORKDIR" / "studio-code" / "hardening"
        self.root.mkdir(parents=True, exist_ok=True)
        self.rel = "tool.py"
        self.p = self.root / self.rel
        self.p.unlink(missing_ok=True)

    def test_valid_write_and_python_ast(self):
        r = coding_engines.run_local_patch("hardening", self.rel,
                                           "def ok():\n    return 1\n", "python")
        self.assertEqual(r["outcome"], "VERIFIED")
        self.assertEqual(r["status"], "PASS")
        self.assertEqual(r["sha256"],
                         hashlib.sha256(self.p.read_bytes()).hexdigest())

    def test_node_verifier_is_real(self):
        p = self.root / "tool.js"
        r = coding_engines.run_local_patch("hardening", "tool.js",
                                           "const ok = 1;\n", "node")
        self.assertEqual(r["outcome"], "VERIFIED")
        self.assertTrue(p.is_file())

    def test_invalid_python_ast_rolls_back_new_file(self):
        r = coding_engines.run_local_patch("hardening", self.rel,
                                           "def broken(:\n", "python")
        self.assertEqual(r["outcome"], "VALIDATION_FAILED")
        self.assertNotIn("sha256", r)
        self.assertFalse(self.p.exists())

    def test_invalid_content_preserves_previous_file(self):
        good = "value = 1\n"
        coding_engines.run_local_patch("hardening", self.rel, good, "python")
        before = hashlib.sha256(self.p.read_bytes()).hexdigest()
        r = coding_engines.run_local_patch("hardening", self.rel, "def x(:\n", "python")
        self.assertEqual(r["outcome"], "VALIDATION_FAILED")
        self.assertEqual(hashlib.sha256(self.p.read_bytes()).hexdigest(), before)
        self.assertEqual(self.p.read_text(), good)

    def test_unknown_verify_is_blocked_without_writing(self):
        r = coding_engines.run_local_patch("hardening", self.rel, "x = 1\n", "bogus")
        self.assertEqual(r["outcome"], "BLOCKED")
        self.assertIn("unknown-verifier", r["reason"])
        self.assertFalse(self.p.exists())

    def test_no_verify_is_executed_but_not_verified(self):
        r = coding_engines.run_local_patch("hardening", self.rel, "x = 1\n", "none")
        self.assertEqual(r["outcome"], "EXECUTED")
        self.assertNotEqual(r["status"], "PASS")
        self.assertNotIn("sha256", r)

    def test_absolute_and_parent_traversal_blocked(self):
        for rel in ("/tmp/escape.py", "../escape.py", "a/../../escape.py"):
            r = coding_engines.run_local_patch("hardening", rel, "x=1\n", "python")
            self.assertEqual(r["outcome"], "BLOCKED", rel)

    def test_symlink_escape_blocked(self):
        outside = Path(tempfile.mkdtemp(prefix="af-escape-")) / "target.py"
        outside.write_text("x=1\n")
        link = self.root / "escape-link.py"
        link.unlink(missing_ok=True)
        try:
            link.symlink_to(outside)
            r = coding_engines.run_local_patch("hardening", "escape-link.py",
                                               "x=2\n", "python")
            self.assertEqual(r["outcome"], "BLOCKED")
            self.assertEqual(outside.read_text(), "x=1\n")
        finally:
            link.unlink(missing_ok=True)

    def test_write_failure_is_not_pass(self):
        with mock.patch.object(coding_engines, "_atomic_write",
                               side_effect=OSError("disk full")):
            r = coding_engines.run_local_patch("hardening", self.rel, "x=1\n", "python")
        self.assertEqual(r["outcome"], "EXECUTION_FAILED")
        self.assertNotEqual(r["status"], "PASS")

    def test_verification_error_is_not_pass(self):
        with mock.patch.object(coding_engines.subprocess, "run",
                               side_effect=OSError("no interpreter")):
            r = coding_engines.run_local_patch("hardening", self.rel, "x=1\n", "python")
        self.assertEqual(r["outcome"], "VALIDATION_FAILED")
        self.assertNotIn("sha256", r)

    def test_result_never_contains_file_content_or_secret(self):
        secret = "token-should-never-appear"
        r = coding_engines.run_local_patch("hardening", self.rel,
                                           "x = '%s'\n" % secret, "python")
        self.assertNotIn(secret, str(r))


class ProviderPolicyTest(unittest.TestCase):
    def test_cost_classes_are_distinct_and_complete(self):
        classes = {s["cost_class"] for s in model_providers.status().values()}
        self.assertEqual(classes, set(model_providers.COST_CLASSES))
        self.assertEqual(model_providers.PROVIDERS["local"]["cost_class"], "free")
        self.assertEqual(model_providers.PROVIDERS["cloudflare"]["cost_class"],
                         "free_tier")
        self.assertEqual(model_providers.PROVIDERS["openrouter"]["cost_class"],
                         "paid")
        self.assertEqual(model_providers.PROVIDERS["claude_subscription"]
                         ["cost_class"], "subscription")
        self.assertEqual(model_providers.PROVIDERS["custom_openai_compatible"]
                         ["cost_class"], "unknown")

    def test_opencode_auth_and_model_cost_reported_separately(self):
        row = model_providers.status()["opencode"]
        self.assertEqual(row["gateway_auth"], "local-server-password")
        self.assertEqual(row["model_cost"], "unknown")

    def test_approval_gate_and_valid_approval(self):
        self.assertEqual(model_providers.guard_call("openrouter")["reason"],
                         "approval-required")
        self.assertEqual(model_providers.guard_call(
            "openrouter", approval=True)["status"], "PASS")
        self.assertEqual(model_providers.assert_allowed("openrouter")["status"],
                         "BLOCKED")

    def test_missing_key_quota_and_rejection_are_different(self):
        reasons = [
            model_providers.guard_call("gemini", approval=True,
                                       key_present=False)["reason"],
            model_providers.guard_call("gemini", approval=True,
                                       quota_exhausted=True)["reason"],
            model_providers.guard_call("gemini", approval=True,
                                       rejected=True)["reason"],
        ]
        self.assertEqual(reasons, ["missing-key", "quota-exhausted",
                                   "auth-rejected"])
        self.assertEqual(len(set(reasons)), 3)

    def test_paid_fallback_requires_explicit_approval(self):
        r = model_providers.guard_call("gemini", approval=True,
                                       allow_paid_fallback=True)
        self.assertEqual(r["status"], "BLOCKED")
        self.assertEqual(r["reason"], "paid-fallback-requires-approval")
        r2 = model_providers.guard_call("gemini", approval=True,
                                        allow_paid_fallback=True,
                                        fallback_approval=True)
        self.assertEqual(r2["status"], "PASS")

    def test_unknown_provider_blocked(self):
        self.assertEqual(model_providers.guard_call("ghost")["reason"],
                         "unknown-provider")

    def test_no_secret_in_status_or_response(self):
        for key, row in model_providers.status().items():
            for field in row:
                self.assertNotIn(field.lower(), ("token", "api_key", "secret",
                                                 "password", "credential"))
            self.assertNotIn("account_id_masked", row)

    def test_policy_enforced_on_actual_model_call_path(self):
        with mock.patch.object(model_providers, "guard_call",
                               return_value={"status": "BLOCKED",
                                             "reason": "approval-required"}) as g:
            with self.assertRaises(PermissionError):
                model_gateway.gateway().prompt("p", "s", "hello",
                                               model="openrouter/x")
            self.assertTrue(g.called)

    def test_model_prefix_maps_to_paid_provider(self):
        self.assertEqual(model_providers.provider_from_model("openrouter/x"),
                         "openrouter")
        self.assertEqual(model_providers.guard_call(
            model="openrouter/x")["reason"], "approval-required")


class StudioSafetyTest(unittest.TestCase):
    def setUp(self):
        self.project = "hardening-studio"
        discovery.start(self.project, "test")
        for key in discovery.QUESTION_BANK:
            discovery.answer(self.project, key, "v")
        self.sha = discovery.spec(self.project)["sha256"]
        discovery.approve(self.project, "owner")

    def test_png_preview_is_real_and_hash_bound(self):
        from PIL import Image
        import io
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), "red").save(buf, "PNG")
        a = studio.add_artifact(self.project, "design", "v.png",
                                buf.getvalue(), "test")
        pv = studio.preview(self.project, a["id"])
        self.assertTrue(pv["previewable"])
        self.assertEqual(pv["sha256"], a["sha256"])
        self.assertIn(a["id"], pv["url"])

    def test_missing_file_and_invalid_mime(self):
        a = studio.add_artifact(self.project, "design", "v.html",
                                b"<h1>x</h1>", "test")
        pv = studio.preview(self.project, a["id"])
        self.assertFalse(pv["previewable"])
        self.assertIn("NOT IMPLEMENTED", pv["reason"])
        p = studio._artifact_path(a)
        p.unlink()
        with self.assertRaises(FileNotFoundError):
            studio.preview(self.project, a["id"])

    def test_escape_path_is_refused(self):
        a = studio.add_artifact(self.project, "design", "v.txt", b"x", "test")
        data = studio._load()
        data["projects"][self.project]["artifacts"][a["id"]]["path"] = \
            "../../../config/cloudflare.token"
        studio._save(data)
        with self.assertRaises(PermissionError):
            studio.preview(self.project, a["id"])

    def test_new_version_revokes_previous_approval(self):
        a = studio.add_artifact(self.project, "design", "v.txt", b"v1", "test")
        studio.approve(self.project, a["id"], "owner")
        self.assertTrue(studio.is_approved(self.project, a["id"]))
        b = studio.add_artifact(self.project, "design", "v.txt", b"v2", "test")
        self.assertFalse(studio.is_approved(self.project, a["id"]))
        self.assertNotEqual(a["sha256"], b["sha256"])

    def test_disk_hash_change_invalidates_approval(self):
        a = studio.add_artifact(self.project, "design", "v.txt", b"v1", "test")
        studio.approve(self.project, a["id"], "owner")
        p = studio._artifact_path(a)
        p.write_bytes(b"tampered")
        self.assertFalse(studio.is_approved(self.project, a["id"]))
        st = studio.status(self.project)
        row = next(x for x in st["artifacts"] if x["id"] == a["id"])
        self.assertEqual(row["integrity"], "MISMATCH")

    def test_invalid_project_name_refused(self):
        with self.assertRaises(ValueError):
            studio.add_artifact("../evil", "design", "v.txt", b"x")
        with self.assertRaises(ValueError):
            studio.status("../evil")

    def test_audio_file_is_real_wav(self):
        row = audio_studio.sfx("hit")
        p = config.PROJECT_ROOT / row["path"]
        self.assertEqual(p.suffix, ".wav")
        self.assertEqual(row["sha256"],
                         hashlib.sha256(p.read_bytes()).hexdigest())


class UISurfaceTest(unittest.TestCase):
    def test_dashboard_declares_only_implemented_capabilities(self):
        base = Path(__file__).resolve().parents[2]
        html = (base / "dashboard/factory.html").read_text(encoding="utf-8")
        js = (base / "dashboard/factory.js").read_text(encoding="utf-8")
        srv = (base / "core/server.py").read_text(encoding="utf-8")
        for rid in ("studioVersion", "studioSelect", "studioCompare",
                    "studioRollback", "studioPlaySfx", "studioAudio",
                    "studioCapabilities"):
            self.assertIn(rid, html)
            self.assertIn(rid, js)
        self.assertIn('route == "/api/studio/rollback"', srv)
        self.assertIn('route == "/api/audio/file"', srv)
        self.assertIn("NOT IMPLEMENTED", js)
        self.assertNotIn("dataset.field", js)


if __name__ == "__main__":
    unittest.main()
