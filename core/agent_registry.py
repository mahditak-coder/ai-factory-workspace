"""Single central agent registry — a read-only view over core.specialists.

Does not introduce a second role store. Adds contract metadata, execution
status and suggested model/provider from the existing real registries.
"""
from __future__ import annotations

from core import specialists, specialist_team

LIMITS = {
    "independent-critic": "اجرایreal مدل نیازمند اتصال Provider معتبر است",
    "release-engineer": "انتشار خارجی نیازمند مجوز و اعتبارنامه صریح است",
    "android-engineer": "تستreal دستگاه نیازمند adb device متصل است",
}


def provider_status() -> dict:
    return specialist_team.provider_status()


def profiles() -> list[dict]:
    prov = provider_status()
    workflow_roles = {s["role"] for s in specialist_team.WORKFLOW}
    models = prov.get("models") or []
    out = []
    for role in sorted(specialists._ALL.values(), key=lambda r: r.id):
        built_in = role.id in specialists.ROLES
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
            "limits": LIMITS.get(role.id, "executed only with real evidence"),
            "suggested_model": models[0] if models and prov.get("ok") else "none",
            "provider": "OpenCode/ModelGateway" if prov.get("ok") else "BLOCKED",
            "status": ("ACTIVE" if role.id in workflow_roles else
                       "BLOCKED" if role.id in LIMITS else "DEFINED"),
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
