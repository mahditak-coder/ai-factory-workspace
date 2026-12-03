"""Central image-asset service for the real app build pipeline.

Turns the project's own spec/plan/page design into image requirements, generates
each image through the Cloudflare Workers AI backend service, validates PNG
bytes and saves them into the project's real ``assets/generated/`` folder.

No OpenCode state is read here.  Without configured credentials the service
fails closed (BLOCKED) and never contacts the network, so ordinary builds keep
working.
"""
from __future__ import annotations

import base64
import hashlib
import re
import time
from pathlib import Path

import core.config as config
from core import cloudflare, image_assets, opstatus, paths

MAX_IMAGES = 3
MAX_TEXT = 12000
_CUES = re.compile(
    r"image|images|hero|illustration|logo|banner|background|artwork|photo|"
    r"picture|visual|thumbnail|avatar|ئسته|تصویر|تصاویر|لوگو|بنر|پس\s*زمینه|"
    r"گرافیک|طرح|نقش", re.I)
_HEAD = re.compile(r"^\s{0,3}#{1,4}\s+(.+?)\s*$", re.M)
_SLUG = re.compile(r"[^a-z0-9]+")
_STYLE = re.compile(
    r"(minimal|flat|modern|gradient|glass|dark|light|retro|cartoon|3d|"
    r"ساده|مینیمال|تخت|مدرن|تاریک|روشن)", re.I)


def _spec_text(project: str, goal: str, include_plan: str, plan) -> str:
    chunks = [str(goal or ""), str(include_plan or "")]
    if isinstance(plan, dict):
        chunks.append(str(plan.get("goal") or ""))
        chunks.append(str(plan.get("description") or ""))
    d = config.PROJECTS_DIR / project
    # Only real project files — never another project's directory.
    for name in ("README.md", "spec/product-brief.md", "spec/ui-spec.md",
                 "spec/design.md", "spec/pages.md"):
        p = paths.project_path(project, name)
        if p.is_file():
            try:
                chunks.append(p.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                pass
    try:
        for p in sorted((d / "spec").glob("*.md")):
            if p.is_file():
                chunks.append(p.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        pass
    return "\n".join(chunks)[:MAX_TEXT]


def _slug(text: str, fallback: str = "hero") -> str:
    s = _SLUG.sub("-", str(text or "").lower()).strip("-")[:36]
    return s or fallback


def requirements(project: str, goal: str = "", include_plan: str = "",
                 plan=None, product_type: str = "",
                 max_images: int = MAX_IMAGES) -> list[dict]:
    """Extract real image needs from project specs and page design text."""
    text = _spec_text(project, goal, include_plan, plan)
    headings = [m.strip() for m in _HEAD.findall(text) if m.strip()][:12]
    style = ", ".join(dict.fromkeys(x.lower() for x in _STYLE.findall(text))) or \
        "clean modern flat UI"
    needs: list[dict] = []
    seen: set[str] = set()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for line in lines:
        if not _CUES.search(line):
            continue
        label = line.lstrip("#*- ").strip()[:90] or "hero"
        key = hashlib.sha256(label.lower().encode()).hexdigest()[:12]
        if key in seen:
            continue
        seen.add(key)
        needs.append({"slug": _slug(label, "hero"), "purpose": label,
                      "prompt": ("UI asset for project '%s' (%s). Purpose: %s. "
                                 "Visual identity: %s. RTL-friendly layout, "
                                 "centered composition, no text and no lettering, "
                                 "transparent-looking clean background." %
                                 (project, product_type or "app", label, style))})
        if len(needs) >= max_images:
            break
    if not needs:
        label = (headings[0] if headings else str(goal or project).strip()[:90]
                 or "main page")
        needs = [{"slug": "hero", "purpose": label,
                  "prompt": ("Hero illustration for '%s' (%s), focused on %s. "
                             "Visual identity: %s. RTL-friendly UI asset, no text, "
                             "no lettering, clean centered composition." %
                             (project, product_type or "app", label, style))}]
    return needs


def _already(project: str, rel: str) -> dict | None:
    p = paths.project_path(project, rel)
    if not p.is_file():
        return None
    try:
        info = image_assets.validate_png(p.read_bytes())
    except (OSError, ValueError):
        return None
    return {"path": rel, "status": opstatus.PASS, "sha256": info["sha256"],
            "bytes": info["bytes"], "note": "existing-valid-png-skipped"}


def generate_for_project(project: str, goal: str = "", include_plan: str = "",
                         plan=None, product_type: str = "",
                         max_images: int = MAX_IMAGES,
                         timeout_s: float = cloudflare.DEFAULT_TIMEOUT_S,
                         retries: int = 1) -> dict:
    """Generate and save real UI images inside ``projects/<id>/assets/generated``."""
    out: dict = {"ok": False, "status": opstatus.BLOCKED, "images": [],
                 "errors": [], "provider": "cloudflare-workers-ai",
                 "model": cloudflare.DEFAULT_MODEL}
    if not cloudflare.status()["configured"]:
        out["errors"].append("cloudflare-credentials-not-configured")
        out["note"] = "بدون اعتبارنامه، ساخت تصویر متوقف شد؛ ساخت اپلیکیشن ادامه مییابد."
        return out
    needs = requirements(project, goal, include_plan, plan, product_type, max_images)
    for need in needs:
        rel = "assets/generated/%s.png" % need["slug"]
        existing = _already(project, rel)
        if existing:
            out["images"].append(existing)
            continue
        last = ""
        for attempt in range(int(retries) + 1):
            try:
                res = cloudflare.generate_image(need["prompt"], save=False,
                                                timeout_s=timeout_s)
                png = base64.b64decode(res["image_base64"], validate=True)
                saved = image_assets.save(
                    project, rel, png,
                    {"provider": "cloudflare-workers-ai", "model": res["model"],
                     "prompt": need["prompt"][:600], "purpose": need["purpose"],
                     "attempt": attempt + 1})
                out["images"].append({
                    "path": saved["path"], "status": opstatus.PASS,
                    "sha256": saved["sha256"], "bytes": saved["bytes"],
                    "dimensions": saved["dimensions"], "attempt": attempt + 1,
                    "prompt": need["prompt"][:300]})
                last = ""
                break
            except Exception as exc:  # noqa: BLE001 — report honestly, keep building
                last = getattr(exc, "reason", None) or type(exc).__name__
        if last:
            out["errors"].append({"slug": need["slug"], "error": last[:300]})
    out["ok"] = bool(out["images"]) and not out["errors"]
    out["status"] = opstatus.PASS if out["ok"] else (
        opstatus.BLOCKED if not out["images"] and not out["errors"] else opstatus.FAIL)
    out["note"] = ("%d تصویر واقعی در assets/generated ذخیره شد" % len(out["images"])
                   if out["ok"] else "برخی تصاویر تولید نشدند؛ جزئیات در errors")
    return out
