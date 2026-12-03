"""Phase 06 — specialist team registry, contracts, collaboration and E2E."""
from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

import core.config as config
from core import agent_collaboration as ac
from core import opstatus, specialists
from core.engines import build as engbuild
from core.engines import list_engines
from core import specialist_team as team

_FIXED: set[str] = set()


def fixture_executor(project: str, role: str, goal: str, inputs: dict) -> dict:
    """Documented fixture — real files/artifacts, NOT a real AI model turn."""
    rel = "spec/%s.md" % role
    content = ("# %s\n\n## Goal\n%s\n\n## Inputs\n%s\n" % (
        role, goal[:400], json.dumps(inputs.get("handoff") or {}, ensure_ascii=False)[:500]))
    # Fixture writes REAL files directly (a documented fixture, not a model turn).
    from core import paths as _paths
    target = _paths.project_path(project, rel)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    wr = {"status": opstatus.PASS, "path": rel,
          "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
          "fixture": True, "error": ""}
    artifacts = [wr]
    evidence = {"fixture": True, "note": "NOT a real model execution"}
    status = opstatus.PASS if artifacts else opstatus.FAIL
    if role == "independent-critic":
        issues = [] if (project in _FIXED or
                        inputs.get("step") == "final-review") else \
            ["I-1: unclear onboarding state"]
        evidence["issues"] = issues
    if role == "developer":
        built = engbuild.run(project, "game2d", {"replace": True})
        status = opstatus.PASS if built.get("ok") else opstatus.FAIL
        evidence["engine"] = "game2d-web"
        evidence["checks"] = (built.get("execution") or {}).get("checks") or {}
    if inputs.get("step") == "developer-fix":
        _FIXED.add(project)
    if role == "qa-engineer":
        built = engbuild.run(project, "game2d", {"replace": True})
        checks = (built.get("execution") or {}).get("checks") or {}
        ok = built.get("ok") and all(checks.get(k) for k in
                                     ("menu_start", "overlay_hidden", "level3", "win"))
        status = opstatus.PASS if ok else opstatus.FAIL
        evidence["checks"] = checks
    return {"status": status, "artifacts": artifacts, "evidence": evidence}


class RegistryTest(unittest.TestCase):
    def test_ten_real_roles_have_contracts(self):
        ids = {p["id"] for p in team.profiles()}
        expected = {"product-architect", "software-architect", "ui-ux-designer",
                    "visual-artist", "game-designer", "developer", "audio-designer",
                    "market-researcher", "independent-critic"}
        self.assertTrue(expected.issubset(ids), ids)
        for p in team.profiles():
            self.assertTrue(p["purpose"])
            self.assertTrue(p["outputs"] or p["responsibilities"])
            self.assertTrue(p["acceptance"])
            self.assertTrue(p["version"])

    def test_missing_roles_added_to_existing_role_registry(self):
        for rid in ("market-researcher", "independent-critic", "level-designer"):
            self.assertIsNotNone(specialists.get(rid), rid)

    def test_provider_status_is_honest(self):
        p = team.provider_status()
        self.assertIn(p["connection"], (opstatus.PASS, opstatus.BLOCKED))
        self.assertIsInstance(p["models"], list)
        self.assertIn("cost_data", p)

    def test_existing_engines_still_registered(self):
        ids = {e["type_id"] for e in list_engines()}
        self.assertTrue({"android", "webpage", "api", "python",
                         "game2d", "game3d", "web-apk"}.issubset(ids), ids)


class ContractTest(unittest.TestCase):
    def setUp(self):
        self.project = "team-contract"
        d = config.PROJECTS_DIR / self.project
        d.mkdir(parents=True, exist_ok=True)

    def test_dependency_not_satisfied(self):
        with self.assertRaises(ValueError):
            team.assign(self.project, "developer", "build")

    def test_assign_and_run_task_records_artifacts_and_history(self):
        t = team.assign(self.project, "product-architect", "brief")
        done = team.run_task(t["id"], fixture_executor)
        self.assertEqual(done["status"], opstatus.PASS)
        self.assertTrue(done["artifacts"])
        st = team.status(self.project)
        self.assertTrue(any(h["event"] == "finished" for h in st["history"]))
        self.assertIn(t["id"], st["artifacts"])

    def test_failure_is_recorded_not_faked(self):
        def bad(*a, **k):
            return {"status": opstatus.FAIL, "error": "real-failure", "artifacts": []}
        t = team.assign(self.project, "product-architect", "brief")
        done = team.run_task(t["id"], bad)
        self.assertEqual(done["status"], opstatus.FAIL)
        self.assertIn("real-failure", done["error"])
        self.assertEqual(team.status(self.project)["artifacts"].get(t["id"]), None)

    def test_no_provider_never_returns_pass(self):
        t = team.assign(self.project, "product-architect", "brief")
        done = team.run_task(t["id"])
        self.assertNotEqual(done["status"], opstatus.PASS)

    def test_retry_attempt_count(self):
        t = team.assign(self.project, "product-architect", "brief")
        team.run_task(t["id"], fixture_executor)
        t2 = team.run_task(t["id"], fixture_executor)
        self.assertEqual(t2["attempts"], 2)


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.project = "team-e2e"
        config.PROJECTS_DIR.joinpath(self.project, "spec").mkdir(
            parents=True, exist_ok=True)
        _FIXED.discard(self.project)

    def test_critic_is_independent_from_developer(self):
        self.assertTrue(next(s for s in team.WORKFLOW if s["id"] == "critic")[
            "independent"])
        self.assertNotEqual(
            next(s for s in team.WORKFLOW if s["id"] == "critic")["role"],
            next(s for s in team.WORKFLOW if s["id"] == "developer")["role"])

    def test_parallel_group_and_artifact_handoff(self):
        report = team.run_workflow(self.project, "بازی دوبعدی فارسی", fixture_executor)
        self.assertTrue(report["ok"], report["violations"])
        steps = {t["step"] for t in report["tasks"]}
        for s in ("ui-ux", "visual-artist", "game-designer", "sound-designer"):
            self.assertIn(s, steps)
        dev = next(t for t in report["tasks"] if t["step"] == "developer")
        self.assertTrue(dev["handoff"])
        self.assertTrue(any(x.get("path", "").startswith("spec/")
                            for arts in dev["handoff"].values() for x in arts))

    def test_fix_loop_is_bounded_and_release_blocked(self):
        def always_issues(project, role, goal, inputs):
            r = fixture_executor(project, role, goal, inputs)
            if role == "independent-critic":
                r["evidence"]["issues"] = ["unresolved"]
            if role == "qa-engineer":
                r["status"] = opstatus.FAIL     # never resolves → loop must stop at cap
            return r
        p2 = config.PROJECTS_DIR / "team-loop"
        p2.mkdir(parents=True, exist_ok=True)
        report = team.run_workflow("team-loop", "test", always_issues,
                                   max_fix_cycles=2)
        self.assertEqual(report["cycles"], 2)
        self.assertEqual(report["release"]["status"], opstatus.BLOCKED)

    def test_e2e_artifacts_are_real_files(self):
        report = team.run_workflow(self.project, "بازی دوبعدی فارسی", fixture_executor)
        state = team.status(self.project)
        self.assertTrue(report["ok"])
        for task in state["tasks"]:
            for art in task.get("artifacts") or []:
                self.assertTrue((config.PROJECTS_DIR / self.project / art["path"]).is_file(),
                                art["path"])
        game = config.PROJECTS_DIR / self.project / "game.js"
        self.assertTrue(game.is_file())
        self.assertIn("overlay[hidden]", (config.PROJECTS_DIR / self.project /
                                          "styles.css").read_text(encoding="utf-8"))


class SecurityAndPanelTest(unittest.TestCase):
    def test_no_api_key_literals_in_team_sources(self):
        base = Path(__file__).resolve().parents[2]
        for name in ("core/specialist_team.py", "dashboard/factory.js",
                     "dashboard/factory.html"):
            src = (base / name).read_text(encoding="utf-8")
            self.assertNotIn("ghp_", src)
            self.assertNotIn("api_key=", src)

    def test_panel_exposes_real_status(self):
        base = Path(__file__).resolve().parents[2]
        html = (base / "dashboard/factory.html").read_text(encoding="utf-8")
        js = (base / "dashboard/factory.js").read_text(encoding="utf-8")
        self.assertIn('data-t="team"', html)
        self.assertIn("/api/team/specialists", js)
        self.assertIn("/api/team/run", js)
        self.assertIn("/api/team/workflow", js)

    def test_server_routes_registered(self):
        src = (Path(__file__).resolve().parents[2] / "core/server.py").read_text()
        for route in ("/api/team/specialists", "/api/team/workflow", "/api/team/run"):
            self.assertIn('route == "%s"' % route, src)


if __name__ == "__main__":
    unittest.main()
