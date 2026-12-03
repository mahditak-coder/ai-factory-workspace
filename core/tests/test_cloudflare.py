"""Cloudflare Workers AI — credential safety and real response contracts.

The credential is never printed.  A real network call is only performed when
the operator has entered credentials through the panel; otherwise it is
explicitly NOT TESTED (never claimed PASS).
"""
from __future__ import annotations

import base64
import io
import json
import os
import stat
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import core.config as config
import core.server as server
from core import cloudflare, image_assets

TOKEN = "cf-test-token-0123456789abcdefghijklmnop"
ACCOUNT = "0123456789abcdef0123456789abcdef"
MODEL = "@cf/black-forest-labs/flux-1-schnell"


def _jpeg_bytes() -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (8, 6), (30, 90, 180)).save(buf, format="JPEG")
    return buf.getvalue()


class CloudflareLogicTest(unittest.TestCase):
    def setUp(self):
        root = Path(config.PROJECT_ROOT) / "data" / "cf_test"
        root.mkdir(parents=True, exist_ok=True)
        self.cred = root / "cloudflare.token"
        self.testdir = root / "private-tests"
        self.cred.unlink(missing_ok=True)
        self.addCleanup(setattr, cloudflare, "CRED_FILE", cloudflare.CRED_FILE)
        self.addCleanup(setattr, cloudflare, "TEST_DIR", cloudflare.TEST_DIR)
        cloudflare.CRED_FILE = self.cred
        cloudflare.TEST_DIR = self.testdir

    def test_save_status_clear_and_file_mode(self):
        result = cloudflare.save(ACCOUNT, TOKEN)
        self.assertTrue(result["configured"])
        self.assertTrue(result["credential_set"])
        self.assertNotIn(TOKEN, json.dumps(result))
        self.assertNotEqual(result["account_id_masked"], ACCOUNT)
        self.assertEqual(stat.S_IMODE(self.cred.stat().st_mode), 0o600)
        rec = json.loads(self.cred.read_text(encoding="utf-8"))
        self.assertEqual(rec["token"], TOKEN)      # only in the 0600 backend file
        cleared = cloudflare.clear()
        self.assertFalse(cleared["configured"])
        self.assertFalse(self.cred.exists())

    def test_invalid_credentials_are_rejected(self):
        with self.assertRaises(cloudflare.CloudflareError):
            cloudflare.save("bad-id", TOKEN)
        with self.assertRaises(cloudflare.CloudflareError):
            cloudflare.save(ACCOUNT, "short")
        self.assertFalse(self.cred.exists())

    def test_test_connection_uses_documented_read_endpoint(self):
        seen = {}

        def fake(method, url, headers, body, timeout):
            seen.update(method=method, url=url, headers=headers, body=body)
            return 200, json.dumps({"success": True, "result": [{"id": MODEL}],
                                    "errors": [], "messages": []}).encode()

        with mock.patch.object(cloudflare, "_http", fake):
            cloudflare.save(ACCOUNT, TOKEN)
            out = cloudflare.test_connection()
        self.assertEqual(seen["method"], "GET")
        self.assertIn("/accounts/%s/ai/models/search" % ACCOUNT, seen["url"])
        self.assertEqual(seen["headers"]["Authorization"], "Bearer " + TOKEN)
        self.assertTrue(out["ok"])
        self.assertNotIn(TOKEN, json.dumps(out))

    def test_image_generation_converts_real_jpeg_to_validated_png(self):
        seen = {}

        def fake(method, url, headers, body, timeout):
            seen.update(method=method, url=url, body=body)
            return 200, json.dumps({"success": True, "errors": [], "messages": [],
                                    "result": {"image": base64.b64encode(
                                        _jpeg_bytes()).decode("ascii")}}).encode()

        with mock.patch.object(cloudflare, "_http", fake):
            cloudflare.save(ACCOUNT, TOKEN)
            out = cloudflare.generate_image("a blue bird", save=True)
        self.assertEqual(seen["method"], "POST")
        self.assertIn("/accounts/%s/ai/run/%s" % (ACCOUNT, MODEL), seen["url"])
        self.assertEqual(json.loads(seen["body"])["prompt"], "a blue bird")
        png = base64.b64decode(out["image_base64"], validate=True)
        self.assertEqual(image_assets.validate_png(png)["bytes"], len(png))
        self.assertEqual(out["format"], "png")
        self.assertNotIn(TOKEN, json.dumps(out))
        saved = Path(config.PROJECT_ROOT) / out["saved_path"]
        self.assertTrue(saved.is_file())
        self.assertEqual(stat.S_IMODE(saved.stat().st_mode), 0o600)
        self.assertEqual(image_assets.validate_png(saved.read_bytes())["sha256"],
                         out["sha256"])

    def test_bad_responses_and_oversize_are_blocked(self):
        def fake_http(payload):
            return lambda *a, **k: (200, json.dumps(payload).encode())

        cloudflare.save(ACCOUNT, TOKEN)
        bad = [
            {"success": False, "errors": [{"message": "unauthorized " + TOKEN}]},
            {"success": True, "result": {"image": "not-base64!!"}},
            {"success": True, "result": {"image": base64.b64encode(
                b"x" * (cloudflare.MAX_RESPONSE_BYTES + 10)).decode()}},
            {"success": True, "result": {"image": base64.b64encode(b"garbage").decode()}},
        ]
        for payload in bad:
            with mock.patch.object(cloudflare, "_http", fake_http(payload)):
                with self.assertRaises(cloudflare.CloudflareError) as ctx:
                    cloudflare.generate_image("test")
                self.assertNotIn(TOKEN, str(ctx.exception))
        with self.assertRaises(cloudflare.CloudflareError):
            cloudflare.generate_image("test", model="guessed/model")
        self.assertFalse(self.testdir.exists())

    def test_precise_failure_diagnosis(self):
        cases = [
            (401, {"success": False, "errors": [{"message": "invalid token"}]},
             "AUTH_INVALID"),
            (403, {"success": False, "errors": [{"message": "permission denied"}]},
             "PERMISSION_DENIED"),
            (404, {"success": False, "errors": [{"message": "model not found"}]},
             "MODEL_NOT_FOUND"),
            (429, {"success": False, "errors": [{"message": "rate limit exceeded"}]},
             "QUOTA_EXCEEDED"),
            (503, {"success": False, "errors": [{"message": "upstream"}]},
             "UPSTREAM_ERROR"),
        ]
        for code, payload, expected in cases:
            cloudflare.save(ACCOUNT, TOKEN)
            with mock.patch.object(cloudflare, "_http",
                                   lambda *a, c=code, p=payload: (c, json.dumps(p).encode())):
                with self.assertRaises(cloudflare.CloudflareError) as ctx:
                    cloudflare.test_connection()
            self.assertIn(expected, ctx.exception.reason)
            self.assertNotIn(TOKEN, ctx.exception.reason)
            self.assertNotIn(TOKEN, ctx.exception.message)

    def test_http_error_does_not_leak_token(self):
        def fake(method, url, headers, body, timeout):
            raise urllib.error.HTTPError(url, 401, "unauthorized", {},
                                         io.BytesIO(("bad " + TOKEN).encode()))

        cloudflare.save(ACCOUNT, TOKEN)
        with mock.patch.object(cloudflare, "_http", fake):
            with self.assertRaises(cloudflare.CloudflareError) as ctx:
                cloudflare.test_connection()
        self.assertNotIn(TOKEN, str(ctx.exception))
        self.assertEqual(str(ctx.exception), "HTTPError")

    def test_storage_is_outside_projects_git_and_exports(self):
        cred = Path(config.PROJECT_ROOT) / "config" / "cloudflare.token"
        self.assertEqual(cred.suffix.lower(), ".token")
        self.assertNotIn("projects", cred.parts)
        from core import exporter
        self.assertFalse(exporter._allowed(cred, config.PROJECT_ROOT / "projects"))
        repo = Path(__file__).resolve().parents[2]
        import subprocess
        check = subprocess.run(["git", "-C", str(repo), "check-ignore", "-q",
                                "config/cloudflare.token"], capture_output=True)
        self.assertEqual(check.returncode, 0, "credential path must be git-ignored")


class CloudflareHttpTest(unittest.TestCase):
    def setUp(self):
        root = Path(config.PROJECT_ROOT) / "data" / "cf_test_http"
        root.mkdir(parents=True, exist_ok=True)
        self.cred = root / "cloudflare.token"
        self.cred.unlink(missing_ok=True)
        self.addCleanup(setattr, cloudflare, "CRED_FILE", cloudflare.CRED_FILE)
        cloudflare.CRED_FILE = self.cred
        self.h = server.Handler.__new__(server.Handler)
        self.responses = []
        self.h._json = lambda payload, status=200: self.responses.append(
            json.dumps(payload, ensure_ascii=False))
        self.h._error = lambda status, message, **kw: self.responses.append(
            json.dumps({"ok": False, "error": message}, ensure_ascii=False))

    def _last(self):
        return self.responses[-1]

    def test_panel_apis_never_return_token(self):
        body = {"account_id": ACCOUNT, "token": TOKEN}
        self.h._read_json = lambda: body
        with mock.patch.object(cloudflare, "_http", lambda *a, **k: (
                200, json.dumps({"success": True, "result": []}).encode())):
            self.h._api_cloudflare_save()
            self.h._api_cloudflare_status()
            self.h._api_cloudflare_test()
            self.h._api_cloudflare_delete()
        joined = "\n".join(self.responses)
        self.assertNotIn(TOKEN, joined)
        self.assertIn("[REDACTED]" if TOKEN in joined else "ok", joined)

    def test_invalid_token_error_is_scrubbed(self):
        self.h._read_json = lambda: {"account_id": ACCOUNT, "token": "x" + TOKEN}
        self.h._api_cloudflare_save()
        self.assertNotIn(TOKEN, self._last())


class RealConnectionTest(unittest.TestCase):
    """Real Cloudflare calls need credentials entered by the operator.

    Without credentials this is NOT TESTED — never reported as PASS.
    """

    def test_real_connection_and_real_image(self):
        aid = os.environ.get("AI_FACTORY_CF_ACCOUNT_ID", "")
        tok = os.environ.get("AI_FACTORY_CF_TOKEN", "")
        if not (aid and tok):
            self.skipTest("NOT TESTED: operator credentials not entered in panel")
        cloudflare.save(aid, tok)
        conn = cloudflare.test_connection()
        self.assertTrue(conn["ok"])
        image = cloudflare.generate_image("a small blue origami bird", save=True)
        self.assertEqual(image["format"], "png")
        self.assertEqual(image_assets.validate_png(
            base64.b64decode(image["image_base64"]))["sha256"], image["sha256"])


if __name__ == "__main__":
    unittest.main()
