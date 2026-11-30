"""Phase 10 reliability — confirmed Workspace defects, real functions/HTTP."""
from __future__ import annotations

import http.client
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import core.config as config
import core.model_gateway as mg
import core.panelauth as panelauth
import core.quality_gate as qg
import core.server as server
import core.tasks as tasks
from core import orchestrator

PASSWORD = "AF26-Strong-Passphrase-123"
PROBE = "ws_reliability_probe"


class FakeGateway:
    def __init__(self, state=None, permissions=None):
        self._state = state or {}
        self._permissions = permissions or []
        self.replies = []

    def state(self, session):
        return dict(self._state)

    def permissions(self, session):
        return list(self._permissions)

    def reply_once(self, session, request_id, decision, message=None):
        self.replies.append((session, request_id, decision, message))
        return True


class LogicTest(unittest.TestCase):
    def test_oc_state_delegates_without_recursion(self):
        fake = FakeGateway(state={"session": "ses_x", "outcome": "succeeded",
                                  "running": False})
        with mock.patch.object(mg, "_gateway", fake):
            result = orchestrator.oc_state("ses_x")
        self.assertEqual(result["outcome"], "succeeded")
        self.assertFalse(result["running"])

    def test_recover_orphans_keeps_finished_on_exhausted_task(self):
        original = tasks._STORE
        self.addCleanup(setattr, tasks, "_STORE", original)
        tasks._STORE = Path(config.PROJECT_ROOT) / "data" / "ws_tasks_test.json"
        tasks._STORE.parent.mkdir(parents=True, exist_ok=True)
        agent_patch = mock.patch("core.agents.get_agent",
            return_value={"id": "builder", "enabled": True})
        agent_patch.start(); self.addCleanup(agent_patch.stop)
        tasks._STORE.write_text(json.dumps({"schema": "af-tasks-1.0",
                                            "tasks": []}), encoding="utf-8")
        project = PROBE
        d = config.PROJECTS_DIR / project
        d.mkdir(parents=True, exist_ok=True)
        task = tasks.add_task(project, "goal", max_attempts=1)
        claimed = tasks.claim_next("dead-worker")
        self.assertEqual(claimed["id"], task["id"])
        recovered = tasks.recover_orphans()
        self.assertEqual(len(recovered), 1)
        row = tasks.get_task(task["id"])
        self.assertEqual(row["state"], "failed")
        self.assertIsNotNone(row["finished"])
        self.assertIsNone(row["claimed_by"])

    def test_interactions_events_passes_project_to_canonical_store(self):
        """The SSE handler must scope the REAL store read by project."""
        handler = server.Handler.__new__(server.Handler)
        seen = []
        real = handler._interactions

        def wrapped(project=""):
            seen.append(project)
            return real(project)

        class Stop(Exception):
            pass

        class FakeWfile:
            def write(self, data):
                return len(data)

            def flush(self):
                return None

        handler._interactions = wrapped
        handler.wfile = FakeWfile()
        handler.send_response = lambda *a, **k: None
        handler.send_header = lambda *a, **k: None
        handler.end_headers = lambda *a, **k: None
        with mock.patch.object(server.time, "sleep", side_effect=Stop):
            try:
                handler._api_interactions_events({"project": "ws_a"})
            except Stop:
                pass
        self.assertIn("ws_a", seen, seen)

    def test_interactions_scoped_to_project(self):
        original = tasks._STORE
        self.addCleanup(setattr, tasks, "_STORE", original)
        tasks._STORE = Path(config.PROJECT_ROOT) / "data" / "ws_tasks_i.json"
        agent_patch = mock.patch("core.agents.get_agent",
            return_value={"id": "builder", "enabled": True})
        agent_patch.start(); self.addCleanup(agent_patch.stop)
        tasks._STORE.write_text(json.dumps({"schema": "af-tasks-1.0",
                                            "tasks": []}), encoding="utf-8")
        for name in ("ws_a", "ws_b"):
            (config.PROJECTS_DIR / name).mkdir(parents=True, exist_ok=True)
        a_task = tasks.add_task("ws_a", "ask A", agent="builder")
        b_task = tasks.add_task("ws_b", "ask B", agent="builder")
        tasks.ask_task(a_task["id"], "sA?", ["ok"], "tok-a", "ctx")
        tasks.ask_task(b_task["id"], "sB?", ["ok"], "tok-b", "ctx")
        handler = server.Handler.__new__(server.Handler)
        a = handler._interactions("ws_a")["items"]
        b = handler._interactions("ws_b")["items"]
        self.assertEqual(len(a), 1, a)
        self.assertEqual(len(b), 1, b)
        self.assertNotEqual(a[0]["id"], b[0]["id"])


class HttpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not panelauth.initialized():
            panelauth.init(PASSWORD)
        cls.session, cls.csrf = panelauth.login(PASSWORD)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever,
                                      daemon=True)
        cls.thread.start()
        cls.port = cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)

    def _request(self, method, path, body=None):
        raw = json.dumps(body).encode() if body is not None else None
        headers = {"Cookie": "%s=%s; %s=%s" % (
            panelauth.SESSION_COOKIE, self.session,
            panelauth.CSRF_COOKIE, self.csrf),
            "X-Panel-CSRF": self.csrf}
        if raw is not None:
            headers["Content-Type"] = "application/json"
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request(method, path, body=raw, headers=headers)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        try:
            return resp.status, json.loads(data) if data else {}
        except ValueError:
            return resp.status, {"raw": data[:200].decode("utf-8", "replace")}

    def test_health_version_and_project_identity(self):
        status, body = self._request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["version"], config.APP_VERSION)
        status, body = self._request("GET", "/api/projects")
        self.assertEqual(status, 200)
        row = next((p for p in body["projects"] if p["id"] == PROBE), None)
        if row:
            for key in ("id", "name", "path", "type", "version", "status"):
                self.assertIn(key, row)

    def test_files_have_groups_and_generated_markers(self):
        d = config.PROJECTS_DIR / PROBE
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text("<html></html>", encoding="utf-8")
        status, body = self._request("GET", "/api/files?project=" + PROBE)
        self.assertEqual(status, 200, body)
        row = next(f for f in body["files"] if f["path"] == "index.html")
        self.assertEqual(row["group"], "source")
        self.assertFalse(row["generated"])

    def test_project_list_meta_counts_are_consistent(self):
        status, body = self._request("GET", "/api/projects")
        self.assertEqual(status, 200)
        rows = body["projects"]
        self.assertEqual(body["meta_incomplete_count"],
                         sum(1 for p in rows if not p["meta_complete"]))
        for row in rows:
            if not row["meta_complete"]:
                self.assertEqual(row["identity_source"], "directory-name")
                self.assertEqual(row["version"], "unknown")

    def test_permissions_session_outside_projects_denied(self):
        fake = FakeGateway(state={"directory": "/data/data/com.termux/files/home/AI-Factory"})
        with mock.patch.object(mg, "_gateway", fake):
            status, body = self._request("GET",
                "/api/oc/permissions?session=ses_outside")
        self.assertEqual(status, 403, (status, body))


class _Capture:
    def __init__(self):
        self.chunks = []

    def write(self, data):
        self.chunks.append(data)
        return len(data)

    def flush(self):
        return None

    def ids(self):
        out = []
        for chunk in self.chunks:
            for line in chunk.decode("utf-8", "replace").splitlines():
                if line.startswith("id: "):
                    out.append(int(line[4:].strip()))
        return out


def _sse_handler(headers=None):
    h = server.Handler.__new__(server.Handler)
    h.headers = headers or {}
    h.wfile = _Capture()
    h.close_connection = False
    h.send_response = lambda *a, **k: None
    h.send_header = lambda *a, **k: None
    h.end_headers = lambda *a, **k: None
    h._error = lambda status, message, **k: None
    return h


class _FakeUpstream:
    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.i = 0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n):
        if self.i < len(self.chunks):
            c = self.chunks[self.i]
            self.i += 1
            return c
        raise ConnectionError("upstream done")


class TrackedExecutionTest(unittest.TestCase):
    """Both direct API paths must bind a real valid Task before acting."""

    def setUp(self):
        self.store = Path(config.PROJECT_ROOT) / "data" / "ws_tasks_exec.json"
        self.store.parent.mkdir(parents=True, exist_ok=True)
        self.store.write_text(json.dumps({"schema": "af-tasks-1.0",
                                          "tasks": []}), encoding="utf-8")
        _old_store = tasks._STORE
        tasks._STORE = self.store
        self.addCleanup(setattr, tasks, "_STORE", _old_store)
        agent_patch = mock.patch("core.agents.get_agent",
            return_value={"id": "builder", "enabled": True})
        agent_patch.start()
        self.addCleanup(agent_patch.stop)
        (config.PROJECTS_DIR / "ws_a").mkdir(parents=True, exist_ok=True)

    def test_factory_generate_creates_and_completes_task(self):
        handler = server.Handler.__new__(server.Handler)
        results = {}

        def fake_generate(project, goal, include_plan=None):
            results["called"] = (project, goal)
            return {"ok": True, "project": project, "files": 1}

        body = json.dumps({"project": "ws_a", "goal": "build page"}).encode()
        handler._read_json = lambda: json.loads(body)
        handler._json = lambda payload, status=200: results.update(
            response=payload, status=status)
        handler._error = lambda status, msg, **k: results.update(
            error=status, error_msg=msg)
        with mock.patch("core.factory.generate", fake_generate), \
             mock.patch("core.requestcheck.analyze",
                        return_value={"allowed": True, "note": "ok"}):
            handler._api_factory_generate()
        self.assertNotIn("error", results, results)
        tid = results["response"]["task_id"]
        row = tasks.get_task(tid)
        self.assertEqual(row["project"], "ws_a")
        self.assertEqual(row["kind"], "generate")
        self.assertEqual(row["state"], "done")
        self.assertEqual(results["called"], ("ws_a", "build page"))

    def test_factory_generate_failure_is_recorded(self):
        handler = server.Handler.__new__(server.Handler)
        results = {}

        def fake_generate(project, goal, include_plan=None):
            raise RuntimeError("model-boom")

        body = json.dumps({"project": "ws_a", "goal": "build page"}).encode()
        handler._read_json = lambda: json.loads(body)
        handler._json = lambda payload, status=200: results.update(
            response=payload, status=status)
        with mock.patch("core.factory.generate", fake_generate), \
             mock.patch("core.requestcheck.analyze",
                        return_value={"allowed": True, "note": "ok"}):
            with self.assertRaises(RuntimeError):
                handler._api_factory_generate()
        rows = [t for t in tasks.list_tasks() if t.get("goal") == "build page"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["state"], "failed")
        self.assertIn("RuntimeError", str(rows[0].get("error")))

    def test_oc_message_creates_and_completes_task(self):
        class ChatGateway:
            def prompt(self, project, session, text, model=None, variant=None):
                return {"ok": True, "session": session, "text": text}

        handler = server.Handler.__new__(server.Handler)
        results = {}
        body = json.dumps({"project": "ws_a", "session_id": "ses_chat",
                           "text": "hello"}).encode()
        handler._read_json = lambda: json.loads(body)
        handler._json = lambda payload, status=200: results.update(
            response=payload, status=status)
        handler._error = lambda status, msg, **k: results.update(
            error=status, error_msg=msg)
        with mock.patch.object(mg, "_gateway", ChatGateway()):
            handler._api_oc_message()
        self.assertNotIn("error", results, results)
        tid = results["response"]["task_id"]
        row = tasks.get_task(tid)
        self.assertEqual(row["project"], "ws_a")
        self.assertEqual(row["kind"], "direct-chat")
        self.assertEqual(row["state"], "done")
        self.assertEqual(row["meta"]["session_id"], "ses_chat")

    def test_direct_paths_never_execute_without_task(self):
        """Every successful call must expose a task id bound to the project."""
        handler = server.Handler.__new__(server.Handler)
        results = {}
        body = json.dumps({"project": "ws_a", "session_id": "ses_chat2",
                           "text": "hello"}).encode()
        handler._read_json = lambda: json.loads(body)
        handler._json = lambda payload, status=200: results.update(
            response=payload, status=status)
        handler._error = lambda status, msg, **k: results.update(error=status)

        class BoomGateway:
            def prompt(self, *a, **k):
                raise RuntimeError("prompt-boom")

        before = len(tasks.list_tasks())
        with mock.patch.object(mg, "_gateway", BoomGateway()):
            with self.assertRaises(RuntimeError):
                handler._api_oc_message()
        rows = tasks.list_tasks()
        self.assertEqual(len(rows), before + 1)  # task exists despite failure
        self.assertEqual(rows[-1]["state"], "failed")


class WorkflowStaleTest(unittest.TestCase):
    def setUp(self):
        self.store = Path(config.PROJECT_ROOT) / "data" / "ws_workflow.json"
        self.store.write_text("{}", encoding="utf-8")
        _old = __import__("core.workflow", fromlist=["_STORE"])._STORE
        import core.workflow as wf
        wf._STORE = self.store
        self.addCleanup(setattr, wf, "_STORE", _old)

    def test_same_goal_reuses_but_new_goal_creates_fresh_workflow(self):
        import core.workflow as wf
        first = wf.create("ws_a", "web", "goal one")
        again = wf.create("ws_a", "web", "goal one")
        self.assertEqual(first["id"], again["id"])
        fresh = wf.create("ws_a", "web", "goal two")
        self.assertNotEqual(first["id"], fresh["id"])
        self.assertEqual(fresh["goal"], "goal two")
        archived = wf._load().get("__archived__", [])
        self.assertTrue(any(r.get("id") == first["id"] for r in archived))

    def test_force_new_starts_fresh_even_for_same_goal(self):
        import core.workflow as wf
        first = wf.create("ws_a", "web", "goal one")
        fresh = wf.create("ws_a", "web", "goal one", force_new=True)
        self.assertNotEqual(first["id"], fresh["id"])
        self.assertEqual(wf.by_project("ws_a")["id"], fresh["id"])


class SSEReplayTest(unittest.TestCase):
    def setUp(self):
        import core.sse_replay as sse_replay
        import core.workflow  # noqa: F401
        self.session = "ses_replay"
        server._SSE_RING.clear(self.session)
        self._sse_store = Path(config.PROJECT_ROOT) / "data" / "ws_sse_replay.jsonl"
        self._sse_store.write_text("", encoding="utf-8")
        self._patches = [
            mock.patch.object(sse_replay, "_STORE", self._sse_store),
            mock.patch("core.opencode_bridge.ensure_running"),
            mock.patch("core.opencode_bridge._session_location",
                       return_value="/data/x/projects/ws_a/.opencode"),
            mock.patch("core.opencode_bridge.load_token", return_value="t"),
            mock.patch("core.opencode_bridge._auth_header",
                       return_value="Bearer t"),
            mock.patch("core.opencode_bridge.OBSERVED_EVENTS", set()),
            mock.patch("core.opencode_bridge.permission_event_data",
                       return_value=None),
        ]
        for p in self._patches:
            p.start()
            self.addCleanup(p.stop)

    @staticmethod
    def _chunk():
        ev1 = {"type": "session.message.created",
               "data": {"sessionID": "ses_replay", "messageID": "m1"}}
        ev2 = {"type": "permission.asked",
               "data": {"sessionID": "ses_replay", "id": "p1"}}
        return ("data: " + json.dumps(ev1) + "\n\n"
                "data: " + json.dumps(ev2) + "\n\n").encode("utf-8")

    def test_replay_after_last_event_id_and_no_duplicate(self):
        import urllib.request
        calls = {"n": 0}

        def fresh_urlopen(req, timeout=None):
            calls["n"] += 1
            if calls["n"] > 1:
                raise ConnectionError("done")
            return _FakeUpstream([self._chunk()])

        first = _sse_handler()
        with mock.patch.object(urllib.request, "urlopen", fresh_urlopen):
            first._api_oc_events({"session": self.session, "project": "ws_a"})
        ids = first.wfile.ids()
        self.assertEqual(len(ids), 2, ids)
        self.assertLess(ids[0], ids[1], ids)

        # Reconnect asking only for events after the first id; live stream is empty.
        class Stop(Exception):
            pass

        def empty_urlopen(req, timeout=None):
            raise ConnectionError("no live events")

        second = _sse_handler({"Last-Event-ID": str(ids[0])})
        with mock.patch.object(urllib.request, "urlopen", empty_urlopen):
            second._api_oc_events({"session": self.session, "project": "ws_a"})
        replayed = second.wfile.ids()
        self.assertEqual(replayed, [ids[1]], replayed)  # earlier event NOT replayed

    def test_replay_survives_server_restart(self):
        """A fresh in-memory ring must still replay persisted frames."""
        seq1 = server._SSE_RING.publish(self.session, "ws_a", {"type": "persisted"})
        # Simulate a process restart: memory is gone, durable store remains.
        server._SSE_RING._buf.clear()
        fresh = server._SSEReplayRing()
        rows = fresh.replay(self.session, 0, "ws_a")
        self.assertEqual([s for s, _ in rows], [seq1])
        self.assertEqual(rows[0][1]["type"], "persisted")
        # Sequence numbers continue monotonically after the restart.
        seq2 = fresh.publish(self.session, "ws_a", {"type": "after-restart"})
        self.assertGreater(seq2, seq1)

    def test_replay_is_scoped_to_session_and_project(self):
        server._SSE_RING.publish(self.session, "ws_a", {"type": "a"})
        server._SSE_RING.publish(self.session, "ws_b", {"type": "b"})
        server._SSE_RING.publish("ses_other", "ws_a", {"type": "c"})
        only_a = server._SSE_RING.replay(self.session, 0, "ws_a")
        self.assertEqual(len(only_a), 1)
        self.assertEqual(only_a[0][1]["type"], "a")
        own = server._SSE_RING.replay(self.session, 0)
        self.assertEqual(len(own), 2)
        self.assertTrue(all(payload.get("type") in ("a", "b") for _, payload in own))
        other = server._SSE_RING.replay("ses_other", 0)
        self.assertEqual([p.get("type") for _, p in other], ["c"])

    def test_expired_frames_are_not_replayed(self):
        import time as _time
        self._sse_store.write_text(json.dumps({
            "seq": 1, "session": self.session, "project": "ws_a",
            "at": _time.time() - 9999, "frame": {"type": "old"}}) + "\n",
            encoding="utf-8")
        server._SSE_RING._buf[self.session] = [
            (1, "ws_a", {"type": "old"}, _time.time() - 9999)]
        self.assertEqual(server._SSE_RING.replay(self.session, 0), [])

    def test_mobile_rtl_static_guards_present(self):
        """Static hygiene only — NOT a substitute for a real-browser check."""
        base = Path(__file__).resolve().parents[2] / "dashboard"
        css = (base / "workspace.css").read_text(encoding="utf-8")
        html = (base / "workspace.html").read_text(encoding="utf-8")
        self.assertIn('dir="rtl"', html)
        self.assertIn('lang="fa"', html)
        self.assertIn("overflow-x: auto", css)
        self.assertIn("@media (max-width: 560px)", css)
        self.assertIn("min-width: 0", css)

    def test_client_deduplicates_replayed_events(self):
        js = (Path(__file__).resolve().parents[2] / "dashboard" / "work.js") \
            .read_text(encoding="utf-8")
        self.assertIn("AF_LAST_SSE_ID", js)
        self.assertIn("id <= (window.AF_LAST_SSE_ID", js)


if __name__ == "__main__":
    unittest.main()
