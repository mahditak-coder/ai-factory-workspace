"""Provider/cost policy over the existing ModelGateway — no parallel gateway."""
from __future__ import annotations

from core import specialist_team

PROVIDERS = {
    "opencode": {"title": "OpenCode / ModelGateway", "paid": False,
                 "approval_required": False,
                 "note": "Available free models come from the existing registry"},
    "cloudflare": {"title": "Cloudflare Workers AI", "paid": False,
                   "approval_required": False, "note": "Images only, owner account"},
    "openrouter": {"title": "OpenRouter", "paid": True,
                   "approval_required": True, "note": "Paid models require explicit owner approval"},
    "gemini": {"title": "Google Gemini API", "paid": True,
               "approval_required": True, "note": "Paid beyond free quota; never assumed free"},
}


def status() -> dict:
    base = specialist_team.provider_status()
    out = {}
    for key, spec in PROVIDERS.items():
        if key == "opencode":
            ok = base.get("ok")
            models = base.get("models") or []
        elif key == "cloudflare":
            ok = bool(__import__("core.cloudflare", fromlist=["status"]).status()
                      ["configured"])
            models = ["@cf/black-forest-labs/flux-1-schnell"] if ok else []
        else:
            ok = False; models = []
        out[key] = {"title": spec["title"], "status": "PASS" if ok else "BLOCKED",
                    "paid": spec["paid"], "models": models,
                    "approval_required": spec["approval_required"],
                    "note": spec["note"]}
    return out


def assert_allowed(provider: str, approval: bool = False) -> dict:
    spec = PROVIDERS.get(provider)
    if spec is None:
        return {"ok": False, "status": "BLOCKED", "error": "unknown-provider"}
    if spec["paid"] and not approval:
        return {"ok": False, "status": "BLOCKED",
                "error": "paid-provider-requires-explicit-approval"}
    st = status().get(provider, {})
    if st.get("status") != "PASS":
        return {"ok": False, "status": "BLOCKED", "error": "provider-unavailable"}
    return {"ok": True, "status": "PASS", "provider": provider}
