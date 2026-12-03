"""Rule-based visual QA with real screenshots and before/after comparison.

AI Visual Critic is reported BLOCKED unless a real vision provider is
connected; no fabricated visual verdicts are produced.
"""
from __future__ import annotations

from pathlib import Path

from core import config


def _contrast(fg: str, bg: str) -> float | None:
    def lum(c):
        m = __import__("re").findall(r"\d+", c or "")
        if len(m) < 3:
            return None
        vals = [int(x) / 255 for x in m[:3]]
        return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]
    a, b = lum(fg), lum(bg)
    if a is None or b is None:
        return None
    hi, lo = max(a, b), min(a, b)
    return round((hi + .05) / (lo + .05), 2)


def compare(before: Path, after: Path) -> dict:
    """Real image comparison with dynamic-content tolerance."""
    from PIL import Image, ImageChops
    if not before.is_file() or not after.is_file():
        return {"ok": False, "error": "screenshot-missing"}
    a = Image.open(before).convert("RGB")
    b = Image.open(after).convert("RGB")
    if a.size != b.size:
        b = b.resize(a.size)
    diff = ImageChops.difference(a, b).convert("L")
    hist = diff.histogram()
    total = sum(hist)
    changed = sum(hist[20:])
    ratio = round(changed / total, 4) if total else 0.0
    box = diff.point(lambda p: 255 if p > 40 else 0).getbbox()
    return {"ok": True, "changed_ratio": ratio,
            "change_bbox": list(box) if box else None,
            "meaningful_change": ratio > 0.002,
            "note": "pixel diff is evidence only; dynamic content may be legitimate"}


def run(project: str, browser_report: dict | None = None,
        before: Path | None = None, after: Path | None = None) -> dict:
    checks = {}
    c = (browser_report or {}).get("checks") or {}
    checks["title_present"] = bool(c.get("title"))
    checks["rtl_document"] = bool(c.get("rtl"))
    checks["font_set"] = bool(c.get("font_size"))
    contrast = _contrast(c.get("primary_color", ""), c.get("bg_color", ""))
    checks["contrast_ratio"] = contrast if contrast is not None else 0
    checks["contrast_readable"] = bool(contrast and contrast >= 3.0)
    for w in (360, 390, 500, 768, 1280):
        vp = (browser_report or {}).get("viewports", {}).get(str(w)) or {}
        checks["no_overflow_%d" % w] = bool(vp.get("no_overflow"))
    shots = (browser_report or {}).get("screenshots") or []
    checks["screenshots_captured"] = len(shots) >= 2
    comp = compare(before, after) if before and after else None
    findings = []
    if contrast and contrast < 3.0:
        findings.append({"severity": "Medium", "title": "کنتراست کم متن",
                         "location": "computed body color/background"})
    if any(not checks.get("no_overflow_%d" % w) for w in (360, 390, 500, 768, 1280)):
        findings.append({"severity": "High", "title": "سرریز افقی در یک viewport",
                         "location": "documentElement.scrollWidth"})
    try:
        from core import specialist_team
        provider = specialist_team.provider_status()
        ai_status = "PASS" if provider["ok"] else "BLOCKED"
    except Exception:  # noqa: BLE001
        ai_status = "BLOCKED"
    return {"ok": all(v for k, v in checks.items() if k != "contrast_ratio"),
            "checks": checks, "findings": findings, "comparison": comp,
            "screenshots": shots, "ai_visual_critic": ai_status,
            "note": "rule-based visual audit; AI vision critic requires a real provider"}
