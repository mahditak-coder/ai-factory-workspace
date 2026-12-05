"""Provider/cost policy over the existing ModelGateway — no parallel gateway.

Cost classes are explicit and distinct. Nothing here exposes a key or a
reversible representation of one; only booleans and notes are returned.
"""
from __future__ import annotations

from core import specialist_team

COST_CLASSES = ("free", "free_tier", "paid", "subscription", "unknown")

# approval_required means: never run without an explicit owner decision.
PROVIDERS = {
    "opencode": {
        "title": "OpenCode / ModelGateway",
        "cost_class": "free_tier",
        "gateway_auth": "local-server-password",
        "model_cost": "unknown",
        "key_required": False,
        "approval_required": False,
        "paid_fallback": False,
        "note": "Gateway محلی رایگان است؛ هزینهٔ مدل انتخابشده جداگانه وابسته به Provider مدل است",
    },
    "local": {
        "title": "Local lightweight model",
        "cost_class": "free",
        "gateway_auth": "none",
        "model_cost": "free",
        "key_required": False,
        "approval_required": False,
        "paid_fallback": False,
        "note": "مدل محلی سبک بدون هزینه؛ تنها پس از تأیید سازگاری سختافزار فعال میشود",
    },
    "cloudflare": {
        "title": "Cloudflare Workers AI",
        "cost_class": "free_tier",
        "gateway_auth": "owner-account-token",
        "model_cost": "free_tier",
        "key_required": True,
        "approval_required": False,
        "paid_fallback": False,
        "note": "رایگان با سهمیهٔ حساب مالک؛ رایگان نامحدود فرض نمیشود",
    },
    "openrouter": {
        "title": "OpenRouter",
        "cost_class": "paid",
        "gateway_auth": "api-key",
        "model_cost": "paid",
        "key_required": True,
        "approval_required": True,
        "paid_fallback": True,
        "note": "مدلهای پولی بدون تأیید صریح مالک اجرا نمیشوند",
    },
    "gemini": {
        "title": "Google Gemini API",
        "cost_class": "free_tier",
        "gateway_auth": "api-key",
        "model_cost": "free_tier",
        "key_required": True,
        "approval_required": True,
        "paid_fallback": True,
        "note": "سهمیهٔ رایگانhas limits؛ مسیر پولی جایگزین بدون تأیید ممنوع است",
    },
    "claude_subscription": {
        "title": "Claude subscription plan",
        "cost_class": "subscription",
        "gateway_auth": "subscription-login",
        "model_cost": "subscription",
        "key_required": True,
        "approval_required": True,
        "paid_fallback": False,
        "note": "ورود با اشتراک، API Key رایگان نیست؛ شرایط استفاده جداگانه است",
    },
    "custom_openai_compatible": {
        "title": "Custom OpenAI-compatible endpoint",
        "cost_class": "unknown",
        "gateway_auth": "unknown",
        "model_cost": "unknown",
        "key_required": True,
        "approval_required": True,
        "paid_fallback": False,
        "note": "هزینه و مجوز نامشخص؛ تا تأیید مالک اجرا نمیشود",
    },
}

_MODEL_PREFIXES = {
    "openrouter/": "openrouter",
    "gemini/": "gemini",
    "google/": "gemini",
    "anthropic/": "claude_subscription",
    "claude/": "claude_subscription",
}


def provider_from_model(model: str | None) -> str:
    """Best-effort provider hint; unknown ids stay on the local gateway."""
    m = str(model or "").lower()
    for prefix, provider in _MODEL_PREFIXES.items():
        if m.startswith(prefix):
            return provider
    return "opencode"


def status() -> dict:
    """Observable state without any credential material."""
    base = specialist_team.provider_status()
    out = {}
    for key, spec in PROVIDERS.items():
        row = {
            "title": spec["title"], "cost_class": spec["cost_class"],
            "gateway_auth": spec["gateway_auth"], "model_cost": spec["model_cost"],
            "approval_required": spec["approval_required"],
            "key_required": spec["key_required"],
            "paid_fallback": spec["paid_fallback"],
            "quota": "unknown" if spec["cost_class"] != "free" else "not-applicable",
            "models": [], "status": "BLOCKED", "reason": "not-configured",
            "note": spec["note"],
        }
        if key == "opencode":
            row["models"] = base.get("models") or []
            row["status"] = "PASS" if base.get("ok") else "BLOCKED"
            row["reason"] = "" if base.get("ok") else \
                (base.get("note") or "gateway-unavailable")
            row["quota"] = "local-registry"
        elif key == "cloudflare":
            from core import cloudflare
            cf = cloudflare.status()
            row["credential_set"] = bool(cf.get("credential_set"))
            row["models"] = list(cf.get("models") or [])
            row["status"] = "PASS" if cf.get("configured") else "BLOCKED"
            row["reason"] = "" if cf.get("configured") else "missing-key"
        out[key] = row
    return out


def assert_allowed(provider: str, approval: bool = False, *,
                   key_present: bool | None = None,
                   quota_exhausted: bool = False, rejected: bool = False,
                   allow_paid_fallback: bool = False,
                   fallback_approval: bool = False) -> dict:
    """Full decision: policy + observable failure state, no secrets."""
    spec = PROVIDERS.get(provider)
    if spec is None:
        return {"ok": False, "status": "BLOCKED", "reason": "unknown-provider"}
    if spec["approval_required"] and not approval:
        return {"ok": False, "status": "BLOCKED",
                "reason": "approval-required"}
    if spec["paid_fallback"] and allow_paid_fallback and not fallback_approval:
        return {"ok": False, "status": "BLOCKED",
                "reason": "paid-fallback-requires-approval"}
    if spec["key_required"] and key_present is False:
        return {"ok": False, "status": "BLOCKED", "reason": "missing-key"}
    if quota_exhausted:
        return {"ok": False, "status": "BLOCKED", "reason": "quota-exhausted"}
    if rejected:
        return {"ok": False, "status": "BLOCKED", "reason": "auth-rejected"}
    st = status().get(provider, {})
    if st.get("status") != "PASS":
        return {"ok": False, "status": "BLOCKED",
                "reason": st.get("reason") or "provider-unavailable"}
    return {"ok": True, "status": "PASS", "provider": provider,
            "cost_class": spec["cost_class"], "reason": ""}


def guard_call(provider: str = "opencode", *, model: str | None = None,
               approval: bool = False, key_present: bool | None = None,
               quota_exhausted: bool = False, rejected: bool = False,
               allow_paid_fallback: bool = False,
               fallback_approval: bool = False) -> dict:
    """Policy-only guard used on EVERY model call path.

    Deliberately does not probe the network (no recursion into the gateway),
    so it is safe to call from inside ModelGateway.prompt().
    """
    provider = provider_from_model(model) if model else provider
    spec = PROVIDERS.get(provider)
    if spec is None:
        return {"ok": False, "status": "BLOCKED", "reason": "unknown-provider"}
    if spec["approval_required"] and not approval:
        return {"ok": False, "status": "BLOCKED", "reason": "approval-required"}
    if spec["paid_fallback"] and allow_paid_fallback and not fallback_approval:
        return {"ok": False, "status": "BLOCKED",
                "reason": "paid-fallback-requires-approval"}
    if spec["key_required"] and key_present is False:
        return {"ok": False, "status": "BLOCKED", "reason": "missing-key"}
    if quota_exhausted:
        return {"ok": False, "status": "BLOCKED", "reason": "quota-exhausted"}
    if rejected:
        return {"ok": False, "status": "BLOCKED", "reason": "auth-rejected"}
    return {"ok": True, "status": "PASS", "provider": provider,
            "cost_class": spec["cost_class"], "reason": ""}
