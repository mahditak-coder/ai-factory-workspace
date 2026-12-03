"""Persian / RTL specialised audit (static + browser DOM evidence)."""
from __future__ import annotations

import re
from pathlib import Path

from core import paths


def run(project: str, browser_report: dict | None = None) -> dict:
    d = paths.project_dir(project)
    html = ""
    js = ""
    css = ""
    for f in d.rglob("*"):
        if not f.is_file() or "__pycache__" in f.parts or "build" in f.parts:
            continue
        if f.suffix.lower() in (".html", ".htm"):
            html += f.read_text(encoding="utf-8", errors="replace")
        elif f.suffix.lower() in (".js", ".mjs"):
            js += f.read_text(encoding="utf-8", errors="replace")
        elif f.suffix.lower() == ".css":
            css += f.read_text(encoding="utf-8", errors="replace")
    checks = {
        "lang_fa": bool(re.search(r'<html[^>]*lang=["\']fa', html, re.I)),
        "dir_rtl": bool(re.search(r'<html[^>]*dir=["\']rtl', html, re.I)),
        "persian_text": bool(re.search(r'[\u0600-\u06FF]', html)),
        "narrow_no_break_space": "\u200b" not in html,
        "unicode_digits_used": not bool(re.search(r'\b\d{2,}\b', html[:8000])),
        "font_declared": bool(re.search(r'font-family', css, re.I)),
        "rtl_aware_css": bool(re.search(r'direction\s*:\s*rtl|margin-inline|padding-inline', css)),
    }
    dom = ((browser_report or {}).get("checks") or {})
    checks["browser_rtl"] = bool(dom.get("rtl"))
    checks["browser_lang_fa"] = bool(dom.get("lang_fa"))
    findings = []
    if not checks["lang_fa"]:
        findings.append({"severity": "High", "title": "lang=fa缺失", "location": "index.html"})
    if not checks["dir_rtl"]:
        findings.append({"severity": "High", "title": "dir=rtl缺失", "location": "index.html"})
    if checks["unicode_digits_used"]:
        findings.append({"severity": "Low", "title": "اعداد لاتین در متن فارسی",
                         "location": "html", "suggestion": "از ارقام فارسی ۰–۹ استفاده کنید"})
    return {"ok": checks["lang_fa"] and checks["dir_rtl"] and checks["persian_text"]
            and checks["browser_rtl"] and checks["browser_lang_fa"],
            "checks": checks, "findings": findings}
