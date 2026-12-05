"""Single central agent registry — a read-only view over core.specialists.

Does not introduce a second role store. Adds contract metadata, execution
status and suggested model/provider from the existing real registries.
"""
from __future__ import annotations

import shutil
import subprocess
import time

from core import specialists, specialist_team

# ROLES holds SpecialistRole objects, not ids. Compare ids to ids.
BASE_ROLE_IDS = frozenset(r.id for r in specialists.ROLES)
WORKFLOW_ROLE_IDS = frozenset(s["role"] for s in specialist_team.WORKFLOW)

_LIMIT_REASONS = {
    "independent-critic": "اجرای واقعی مدل نیازمند Provider معتبر است",
    "release-engineer": "انتشار خارجی نیازمند مجوز و اعتبارنامه صریح مالک است",
    "android-engineer": "تست واقعی دستگاه نیازمند adb device متصل است",
}
_device_cache: tuple[float, bool] = (0.0, False)


def provider_status() -> dict:
    return specialist_team.provider_status()


def _adb_device_connected() -> bool:
    """Real device check, cached briefly so the panel stays responsive."""
    global _device_cache
    now = time.time()
    if now - _device_cache[0] < 10:
        return _device_cache[1]
    connected = False
    if shutil.which("adb"):
        try:
            out = subprocess.run(["adb", "devices"], capture_output=True,
                                 text=True, timeout=5).stdout
            connected = any(line.strip().endswith("\tdevice")
                            for line in out.splitlines()[1:])
        except (OSError, subprocess.SubprocessError):
            connected = False
    _device_cache = (now, connected)
    return connected


def _status_for(role_id: str, provider_ok: bool) -> tuple[str, str]:
    """Derive status from observable facts, never from a string comparison."""
    if role_id == "release-engineer":
        return "BLOCKED", _LIMIT_REASONS[role_id]
    if role_id == "android-engineer" and not _adb_device_connected():
        return "BLOCKED", _LIMIT_REASONS[role_id]
    if role_id in WORKFLOW_ROLE_IDS:
        if provider_ok:
            return "ACTIVE", "نقش در Workflow واقعی است و Provider پاسخ میدهد"
        return "BLOCKED", "نقش در Workflow است ولی Provider در دسترس نیست"
    if role_id == "android-engineer":
        return "DEFINED", "دستگاه متصل است؛ نقشواره تعریفشده است"
    return "DEFINED", "قرارداد تعریفشده؛ اجرا با شواهد واقعی الزامی است"


def profiles() -> list[dict]:
    prov = provider_status()
    provider_ok = bool(prov.get("ok"))
    models = prov.get("models") or []
    out = []
    for role in sorted(specialists._ALL.values(), key=lambda r: r.id):
        built_in = role.id in BASE_ROLE_IDS
        status, reason = _status_for(role.id, provider_ok)
        out.append({
            "id": role.id, "title": role.title, "purpose": role.purpose,
            "product_types": list(role.product_types),
            "inputs": list(role.inputs),
            "outputs": [a.path for a in role.artifacts],
            "tools": list(role.allowed_scopes),
            "access_level": "project-write" if "project:write" in
                            role.allowed_scopes else "project-read",
            "dependencies": list(role.depends_on),
            "acceptance": list(role.acceptance),
            "limits": _LIMIT_REASONS.get(role.id,
                                         "executed only with real evidence"),
            "suggested_model": models[0] if models and provider_ok else "none",
            "provider": "OpenCode/ModelGateway" if provider_ok else "BLOCKED",
            "status": status,
            "status_reason": reason,
            "source": "core.specialists.ROLES" if built_in
                      else "core.specialists.EXTRA_ROLES",
        })
    return out


def get(role_id: str) -> dict | None:
    return next((p for p in profiles() if p["id"] == role_id), None)


def summary() -> dict:
    rows = profiles()
    return {"total": len(rows),
            "active": sum(1 for r in rows if r["status"] == "ACTIVE"),
            "defined": sum(1 for r in rows if r["status"] == "DEFINED"),
            "blocked": sum(1 for r in rows if r["status"] == "BLOCKED"),
            "provider": provider_status()}
