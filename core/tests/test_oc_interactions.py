"""OpenCode interaction bridge — real v2.2.6 contract + fixture behaviour."""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest import mock

from core import oc_interactions as oi
from core import opencode_bridge as bridge


class NormalizerTest(unittest.TestCase):
    def test_supported_session_shapes(self):
        cases = [
            {"data": {"sessionID": "ses_a"}},
            {"data": {"request": {"sessionID": "ses_b"}}},
            {"data": {"properties": {"sessionID": "ses_c"}}},
            {"data": {"form": {"sessionID": "ses_d"}}},
            {"sessionID": "ses_e", "data": {}},
        ]
        for i, evt in enumerate(cases):
            evt["type"] = "permission.asked"
            n = bridge.normalize_event(evt)
            self.assertEqual(n["sessionID"], "ses_%s" % "abcde"[i])
            self.assertEqual(n["kind"], "permission")

    def test_form_alias_and_request_id(self):
        n = bridge.normalize_event({
            "type": "form.created",
            "data": {"properties": {"sessionID": "ses_f"},
                     "form": {"id": "frm_1", "sessionID": "ses_f"}}})
        self.assertEqual(n["kind"], "form")
        self.assertEqual(n["requestID"], "frm_1")

    def test_cross_session_and_irrelevant_events_rejected(self):
        self.assertIsNone(bridge.normalize_event({"type": "session.idle",
                                                  "data": {"sessionID": "../escape"}}))
        self.assertIsNone(bridge.normalize_event({"type": "server.started",
                                                  "data": {"sessionID": "ses_a"}}))
        self.assertIsNone(bridge.normalize_event({"type": "question.asked",
                                                  "data": {"sessionID": "ses_a"}}))

    def test_capabilities_match_installed_version(self):
        c = oi.capabilities()
        self.assertEqual(c["version"], "2.2.6")
        self.assertFalse(c["question_events"])
        self.assertFalse(c["form_reject"])
        self.assertTrue(c["form_reply"])


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.store = Path(oi._STORE)
        self.store.write_text(json.dumps({"items": {}}), encoding="utf-8")

    def test_record_dedupe_and_terminal(self):
        evt = {"type": "permission.asked", "data": {
            "sessionID": "ses_a", "id": "req_1", "action": "bash",
            "resources": ["x"], "projectID": "p1"}}
        a = oi.record_event(evt, "p1")
        b = oi.record_event(evt, "p1")
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(len(oi.pending()), 1)
        oi.record_event({"type": "permission.replied", "data": {
            "sessionID": "ses_a", "id": "req_1"}})
        self.assertEqual(oi.pending(), [])

    def test_two_sessions_do_not_mix(self):
        oi.record_event({"type": "permission.asked", "data": {
            "sessionID": "ses_a", "id": "req_a"}})
        oi.record_event({"type": "form.created", "data": {
            "sessionID": "ses_b", "form": {"id": "frm_b"}}})
        self.assertEqual([x["session_id"] for x in oi.pending(session="ses_a")], ["ses_a"])
        self.assertEqual([x["session_id"] for x in oi.pending(session="ses_b")], ["ses_b"])
        oi.forget_session("ses_a")
        self.assertEqual(len(oi.pending(session="ses_b")), 1)

    def test_permission_reply_success_only_removes_item(self):
        oi.record_event({"type": "permission.asked", "data": {
            "sessionID": "ses_a", "id": "req_1", "action": "bash"}})
        item = oi.pending(session="ses_a")[0]
        with mock.patch.object(bridge, "permission_reply", side_effect=RuntimeError("api-401")):
            bad = oi.reply_permission(item["id"], "once")
        self.assertFalse(bad["ok"])
        self.assertEqual(len(oi.pending(session="ses_a")), 1)
        with mock.patch.object(bridge, "permission_reply", return_value=None):
            ok = oi.reply_permission(item["id"], "once")
        self.assertTrue(ok["ok"])
        self.assertEqual(oi.pending(session="ses_a"), [])

    def test_form_reply_uses_real_body_schema(self):
        oi.record_event({"type": "form.created", "data": {
            "sessionID": "ses_a", "form": {"id": "frm_1", "questions": [
                {"question": "انتخاب کنید", "options": [{"value": "x"}, {"value": "y"}]}]}}})
        item = oi.pending(session="ses_a")[0]
        seen = {}
        def fake(method, path, **kw):
            seen.update(method=method, path=path, body=kw.get("body"))
            return {"data": {}}
        with mock.patch.object(bridge, "_request", fake):
            ok = oi.reply_form(item["id"], {"q": "x"})
        self.assertTrue(ok["ok"], ok)
        self.assertEqual(seen["body"], {"answer": {"q": "x"}})
        self.assertTrue(seen["path"].endswith("/form/frm_1/reply"))
        self.assertEqual(oi.pending(session="ses_a"), [])

    def test_form_reply_failure_keeps_item(self):
        oi.record_event({"type": "form.created", "data": {
            "sessionID": "ses_a", "form": {"id": "frm_1"}}})
        item = oi.pending(session="ses_a")[0]
        with mock.patch.object(bridge, "_request", side_effect=RuntimeError("http-500")):
            bad = oi.reply_form(item["id"], {"q": "x"})
        self.assertFalse(bad["ok"])
        self.assertEqual(len(oi.pending(session="ses_a")), 1)

    def test_form_reject_is_blocked(self):
        self.assertEqual(oi.reject_form("x")["status"], "BLOCKED")


class RealOpenCodeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.info = bridge._request("GET", "/api/info", timeout=5)
        except Exception as exc:
            raise unittest.SkipTest("opencode serve unavailable: %s" % type(exc).__name__)

    def test_real_version_and_endpoints(self):
        self.assertEqual(self.info.get("version"), "2.2.6")
        sessions = bridge._request("GET", "/api/session?limit=1", timeout=8).get("data") or []
        self.assertTrue(sessions)
        sid = sessions[0]["id"]
        for path in ("/api/session/%s/permission" % sid,
                     "/api/session/%s/form" % sid):
            r = bridge._request("GET", path, timeout=8)
            self.assertIn("data", r)

    def test_real_fetch_pending_is_read_only(self):
        sessions = bridge._request("GET", "/api/session?limit=1", timeout=8).get("data") or []
        if not sessions:
            self.skipTest("no session")
        sid = sessions[0]["id"]
        self.assertIsInstance(oi.fetch_pending(sid), list)


class WiringTest(unittest.TestCase):
    def test_server_routes_and_ui_endpoints(self):
        base = Path(__file__).resolve().parents[2]
        server = (base / "core/server.py").read_text(encoding="utf-8")
        js = (base / "dashboard/work.js").read_text(encoding="utf-8")
        html = (base / "dashboard/workspace.html").read_text(encoding="utf-8")
        for route in ("/api/oc/interactions", "/api/oc/interaction/reply",
                      "/api/oc/capabilities"):
            self.assertIn('route == "%s"' % route, server)
            self.assertIn(route, js)
        self.assertIn('id="interactList"', html)
        self.assertIn("renderOCInteractions", js)

    def test_sse_uses_normalizer_and_form_events(self):
        src = (Path(__file__).resolve().parents[2] / "core/server.py").read_text()
        self.assertIn("normalize_event(evt)", src)
        self.assertIn('keep["form"]', src)


if __name__ == "__main__":
    unittest.main()
