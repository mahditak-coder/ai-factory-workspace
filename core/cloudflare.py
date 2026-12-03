"""Cloudflare Workers AI — independent backend service.

This service is deliberately separate from the OpenCode bridge: it stores its
own credential in a backend-only 0600 file, calls the documented Workers AI
REST API, and never returns or logs the token.  No OpenCode state, config or
model selection is read or modified here.
"""
from __future__ import annotations

import base64
import binascii
import io
import json
import os
import re
import threading
import time
from pathlib import Path

import core.config as config
from core import errreason, opstatus

# Documented Cloudflare API (developers.cloudflare.com/workers-ai/get-started/rest-api)
BASE_URL = "https://api.cloudflare.com/client/v4"
# Model Search — read-only endpoint, accepts Workers AI Read (API reference:
# developers.cloudflare.com/api/resources/ai/subresources/models/methods/list)
MODELS_SEARCH_PATH = "/ai/models/search"
# Real, currently catalogued Workers AI text-to-image model (official model page:
# developers.cloudflare.com/workers-ai/models/flux-1-schnell)
MODELS = ("@cf/black-forest-labs/flux-1-schnell",)
DEFAULT_MODEL = MODELS[0]

# Backend-only credential.  `config/` is outside projects/, `/data/` and the
# `*.token` suffix keeps it out of Git, exports and backups.
CRED_FILE = config.PROJECT_ROOT / "config" / "cloudflare.token"
TEST_DIR = config.PROJECT_ROOT / "WORKDIR" / "cloudflare-tests"

MAX_PROMPT = 2048            # Cloudflare model parameter limit
MAX_MODEL_LEN = 120
MAX_RESPONSE_BYTES = 12 * 1024 * 1024
DEFAULT_TIMEOUT_S = 180.0
TEST_TIMEOUT_S = 20.0
_ACCOUNT_RE = re.compile(r"^[0-9a-fA-F]{32}$")
_LOCK = threading.RLock()


def _classify(status: int, detail: str) -> str:
    """Turn a real HTTP/transport failure into an actionable, token-free cause."""
    d = str(detail or "").lower()
    if status == 409 or "credential" in d or "اعتبارنامه" in d:
        return "CREDENTIALS_MISSING — اعتبارنامهٔ Cloudflare ذخیره نشده است"
    if status == 401 or "invalid token" in d or "authentication" in d:
        return "AUTH_INVALID — توکن نامعتبر است (401)"
    if status == 403 or "permission" in d or "forbidden" in d:
        return ("PERMISSION_DENIED — مجوز Workers AI Read/Workers AI Metadata Read "
                "روی توکن فعال نیست (403)")
    if status == 404 or ("model" in d and ("not found" in d or "unknown" in d)):
        return "MODEL_NOT_FOUND — مدل در حساب YOU موجود نیست (404)"
    if status == 429 or "rate limit" in d or "quota" in d or "limit exceeded" in d:
        return "QUOTA_EXCEEDED — محدودیت نرخ یا سهمیه حساب (429)"
    if status >= 500:
        return "UPSTREAM_ERROR — خطای سرویس Cloudflare (%s)" % status
    if status in (408, 504) or "timeout" in d or "timed out" in d:
        return "NETWORK_TIMEOUT — قطع یا کندی اتصال به Cloudflare"
    if "urlerror" in d or "network" in d or "connection" in d:
        return "NETWORK_ERROR — اتصال شبکه برقرار نشد"
    return "REQUEST_FAILED — درخواست واقعی Cloudflare ناموفق بود (HTTP %s)" % status


class CloudflareError(Exception):
    """Sanitized error — never carries the credential."""

    def __init__(self, status: int, message: str, reason: str = ""):
        super().__init__(message)
        self.status = status
        self.message = message
        self.reason = reason or _classify(status, message)


def _scrub(text: object, token: str = "") -> str:
    out = errreason.redact(str(text or ""))[:300]
    if token and token in out:
        out = out.replace(token, "[REDACTED]")
    return out


def _mask(account_id: str) -> str:
    s = str(account_id or "")
    return s[:4] + "…" + s[-4:] if len(s) >= 8 else ""


def _load(token: str = "") -> dict:
    try:
        raw = json.loads(CRED_FILE.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and raw.get("account_id") and raw.get("token"):
            return raw
    except (OSError, ValueError):
        pass
    return {}


def _write(rec: dict) -> None:
    CRED_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(CRED_FILE.parent, 0o700)
    except OSError:
        pass
    tmp = CRED_FILE.with_suffix(".token.tmp")
    tmp.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, CRED_FILE)
    os.chmod(CRED_FILE, 0o600)


def save(account_id: str, token: str) -> dict:
    """Persist credentials; the token is never included in the return value."""
    aid = str(account_id or "").strip().lower()
    tok = str(token or "").strip()
    if not _ACCOUNT_RE.match(aid):
        raise CloudflareError(400, "Account ID نامعتبر است (۳۲ رقم هگز)")
    if not (20 <= len(tok) <= 500) or any(ord(c) < 33 or ord(c) > 126 for c in tok):
        raise CloudflareError(400, "API Token نامعتبر است")
    with _LOCK:
        _write({"account_id": aid, "token": tok})
    return status()


def clear() -> dict:
    with _LOCK:
        try:
            CRED_FILE.unlink()
        except FileNotFoundError:
            pass
    return status()


def status() -> dict:
    """Observable state WITHOUT the secret or a reversible representation."""
    with _LOCK:
        rec = _load()
        mode = ""
        try:
            mode = oct(CRED_FILE.stat().st_mode & 0o777)
        except OSError:
            pass
    return {
        "ok": True,
        "configured": bool(rec),
        "account_id_masked": _mask(rec.get("account_id", "")),
        "credential_set": bool(rec.get("token")),
        "file_mode": mode,
        "outside_projects": True,
        "git_ignored": CRED_FILE.suffix.lower() == ".token",
        "model": DEFAULT_MODEL,
        "models": list(MODELS),
        "note": "Token فقط در فایل 0600 سمت سرور نگهداری میشود و بازگردانده نمیشود.",
    }


def _credentials() -> tuple[str, str]:
    rec = _load()
    if not rec:
        raise CloudflareError(409, "اعتبارنامهٔ Cloudflare ذخیره نشده است")
    return rec["account_id"], rec["token"]


def _default_http(method: str, url: str, headers: dict, body: bytes | None,
                  timeout_s: float) -> tuple[int, bytes]:
    """Injectable transport — returns (status, raw bytes)."""
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return int(resp.status), resp.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        return int(exc.code), exc.read(MAX_RESPONSE_BYTES + 1)


_http = _default_http


def _call(method: str, path: str, payload: dict | None, token: str,
          timeout_s: float) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/json",
        "User-Agent": "ai-factory-cloudflare/1.0",
    }
    if body is not None:
        headers["Content-Type"] = "application/json"
    url = BASE_URL + path
    code, raw = _http(method, url, headers, body, timeout_s)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise CloudflareError(413, "پاسخ Cloudflare بزرگتر از حد مجاز است")
    try:
        data = json.loads(raw.decode("utf-8", errors="replace"))
    except ValueError:
        raise CloudflareError(502, "پاسخ غیرقابل تجزیه از Cloudflare") from None
    if not isinstance(data, dict):
        raise CloudflareError(502, "ساختار پاسخ Cloudflare نامعتبر است")
    if code < 200 or code >= 300 or data.get("success") is not True:
        detail = data.get("errors") or data.get("messages") or "http-" + str(code)
        safe = _scrub(detail, token)
        raise CloudflareError(code if code >= 400 else 502, safe,
                              _classify(code, safe))
    return data


def test_connection(timeout_s: float = TEST_TIMEOUT_S) -> dict:
    """Real, read-only call to Cloudflare's documented Models Search API."""
    aid, token = _credentials()
    t0 = time.time()
    try:
        # Small page, no prompt: verifies account id, token and Workers AI read
        # permission without running a paid inference model.
        data = _call("GET", "/accounts/%s%s?per_page=1" % (aid, MODELS_SEARCH_PATH),
                     None, token, timeout_s)
    except CloudflareError as exc:
        raise CloudflareError(exc.status, _scrub(exc.message, token),
                              exc.reason) from None
    except Exception as exc:  # noqa: BLE001 - transport failure, never leak token
        name = _scrub(type(exc).__name__, token)
        raise CloudflareError(502, name, _classify(0, name)) from None
    return {
        "ok": True, "status": opstatus.PASS,
        "account_id_masked": _mask(aid),
        "model": DEFAULT_MODEL,
        "elapsed_ms": int((time.time() - t0) * 1000),
        "result_count": len(data.get("result") or []),
        "note": "اتصال واقعی با API جستجوی مدل Cloudflare تأیید شد.",
    }


def generate_image(prompt: str, model: str = DEFAULT_MODEL,
                   timeout_s: float = DEFAULT_TIMEOUT_S,
                   save: bool = False) -> dict:
    """Run a real Workers AI image model and return a validated PNG.

    The model response is base64 (JPEG for flux-1-schnell); it is decoded,
    converted to PNG and re-validated before anything is returned or saved.
    """
    aid, token = _credentials()
    text = str(prompt or "").strip()
    if not (1 <= len(text) <= MAX_PROMPT):
        raise CloudflareError(400, "متن تصویر باید ۱ تا ۲۰۴۸ کاراکتر باشد")
    if str(model or "") not in MODELS:
        raise CloudflareError(400, "مدل تصویر تأییدشده نیست")
    t0 = time.time()
    path = "/accounts/%s/ai/run/%s" % (aid, model)
    try:
        data = _call("POST", path, {"prompt": text, "steps": 4},
                     token, float(timeout_s))
    except CloudflareError as exc:
        raise CloudflareError(exc.status, _scrub(exc.message, token),
                              exc.reason) from None
    except Exception as exc:  # noqa: BLE001
        name = _scrub(type(exc).__name__, token)
        raise CloudflareError(502, name, _classify(0, name)) from None
    result = data.get("result")
    encoded = result.get("image") if isinstance(result, dict) else None
    if not isinstance(encoded, str) or not encoded:
        raise CloudflareError(502, "پاسخ Cloudflare فاقد تصویر است")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        raise CloudflareError(502, "تصویر base64 نامعتبر است") from None
    if not raw or len(raw) > MAX_RESPONSE_BYTES:
        raise CloudflareError(413, "حجم تصویر خارج از محدودهٔ مجاز است")
    try:
        from PIL import Image
        with Image.open(io.BytesIO(raw)) as im:
            converted = im.convert("RGB")
            out = io.BytesIO()
            converted.save(out, format="PNG")
            width, height = converted.size
        png = out.getvalue()
    except Exception:  # noqa: BLE001 - corrupt / unsupported image
        raise CloudflareError(502, "تصویر دریافتی قابل تبدیل به PNG نیست") from None
    from core import image_assets
    info = image_assets.validate_png(png)
    payload = {
        "ok": True, "status": opstatus.PASS, "provider": "cloudflare-workers-ai",
        "model": model, "format": "png", "width": int(info["width"]),
        "height": int(info["height"]), "bytes": len(png),
        "sha256": info["sha256"], "image_base64": base64.b64encode(png).decode("ascii"),
        "elapsed_ms": int((time.time() - t0) * 1000),
        "note": "تصویر واقعی Workers AI دریافت و به PNG معتبر تبدیل شد.",
    }
    if save:
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(TEST_DIR, 0o700)
        except OSError:
            pass
        target = TEST_DIR / ("cloudflare-%s.png" % info["sha256"][:12])
        target.write_bytes(png)
        os.chmod(target, 0o600)
        payload["saved_path"] = str(target.relative_to(config.PROJECT_ROOT))
    return payload
