"""Web/Game → signed Android APK packaging engine (native WebView, no AndroidX).

Reuses the existing AndroidEngine for aapt2/javac/d8/apksigner and delivery
verification.  The WebView host is a small Activity with a local-only asset
interceptor providing correct MIME types; no INTERNET permission is requested.
"""
from __future__ import annotations

import json
import os
import shutil
import time
import zipfile
from pathlib import Path

from core import paths
from core.engines import android as androidmod
from core.engines import common
from core.engines.registry import EngineError, register

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "android-webview"
TEST_KEY = "com.aifactory.test"
SUPPORTED = ("webpage", "webapp", "game2d", "game2d-web", "game3d", "game3d-web")
EXCLUDE = {".token", ".pem", ".key", ".jks", ".keystore", ".env"}


def _safe_source(d: Path) -> list[Path]:
    out = []
    for f in sorted(d.rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(d).as_posix()
        if rel.startswith(("build/", ".git/", ".factory/", "__pycache__/")):
            continue
        if f.suffix.lower() in EXCLUDE or f.name.lower() in ("panel_admin.json", ".env"):
            continue
        out.append(f)
    return out


@register
class WebApkEngine:
    id = "web-view-apk"
    type_id = "web-apk"
    aliases = ("webpage-apk", "game2d-web", "game3d-web")
    label = "وب/بازی وب → APK اندروید (WebView محلی و امضاشده)"
    supported_modes = ("webview", "offline", "signed-apk", "native-no-androidx")

    def available(self) -> dict:
        tools = {n: common.tool(n) for n in
                 ("aapt2", "javac", "d8", "apksigner", "java")}
        av = androidmod.AndroidEngine().available()
        notes = list(av.get("notes") or [])
        if not (androidmod.PRODUCT_KEYS / (TEST_KEY + ".jks")).is_file():
            notes.append("کلید آزمایشی موجود نیست — امضا BLOCKED")
        if not common.tool("zipalign"):
            notes.append("zipalign موجود نیست — تراز با ziputil داخلی انجام میشود")
        notes.append("AndroidX در محیط موجود نیست؛ WebView بومی و shouldInterceptRequest使用")
        return {"ok": bool(av.get("ok") and tools["aapt2"] and
                           (androidmod.PRODUCT_KEYS / (TEST_KEY + ".jks")).is_file()
                           and TEMPLATE.is_dir()),
                "tools": {**tools, "android_jar": str(androidmod.SDK_JAR)
                          if androidmod.SDK_JAR.is_file() else ""},
                "notes": notes}

    def detect(self, project_dir: Path) -> dict:
        return {"supported": (project_dir / "AndroidManifest.xml").is_file(),
                "mode": "webview-apk" if (project_dir / "AndroidManifest.xml").is_file()
                else None, "reason": "Android wrapper project"}

    def validate(self, project_dir: Path) -> dict:
        problems = []
        for rel in ("AndroidManifest.xml", "java/MainWebActivity.java",
                    "res/values/strings.xml", "assets/index.html"):
            if not (project_dir / rel).is_file():
                problems.append("missing:" + rel)
        mf = (project_dir / "AndroidManifest.xml").read_text(encoding="utf-8") \
            if (project_dir / "AndroidManifest.xml").is_file() else ""
        if "uses-permission" in mf:
            problems.append("unexpected-permission")
        java = (project_dir / "java/MainWebActivity.java").read_text(encoding="utf-8") \
            if (project_dir / "java/MainWebActivity.java").is_file() else ""
        for needle in ("shouldInterceptRequest", "model/gltf-binary",
                       "setAllowFileAccess(false)", "MIXED_CONTENT_NEVER_ALLOW",
                       "onDestroy", "setJavaScriptEnabled(true)"):
            if needle not in java:
                problems.append("missing-webview-guard:" + needle)
        return {"ok": not problems, "problems": problems,
                "info": {"androidx": False, "offline": True,
                         "permissions": [], "mime_glb": True}}

    def _prepare(self, wrapper: str, source: str, package: str, label: str,
                 opts: dict, log) -> dict:
        d = paths.project_dir(wrapper)
        src = paths.project_dir(source)
        mf = (TEMPLATE / "AndroidManifest.xml.tpl").read_text(encoding="utf-8")
        mf = mf.replace("__PACKAGE__", package)
        (d / "AndroidManifest.xml").write_text(mf, encoding="utf-8")
        java_dir = d / "java" / Path(package.replace(".", "/"))
        java_dir.mkdir(parents=True, exist_ok=True)
        java = (TEMPLATE / "java" / "MainWebActivity.java.tpl").read_text(encoding="utf-8")
        java = java.replace("__PACKAGE__", package)
        (java_dir / "MainWebActivity.java").write_text(java, encoding="utf-8")
        res = d / "res" / "values"
        res.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(TEMPLATE / "res/values/strings.xml", res / "strings.xml")
        (res / "strings.xml").write_text(
            (res / "strings.xml").read_text(encoding="utf-8").replace(
                "AI Factory Web", label), encoding="utf-8")
        (d / "meta.json").write_text(json.dumps(
            {"name": wrapper, "type": "webpage", "version":
             str(opts.get("version") or "1.0.0")}, ensure_ascii=False), encoding="utf-8")
        assets = d / "assets"
        if assets.exists():
            shutil.rmtree(assets)
        assets.mkdir(parents=True)
        files = _safe_source(src)
        if not any(f.name == "index.html" for f in files):
            raise EngineError(400, "source-product-missing-index-html")
        for f in files:
            rel = f.relative_to(src)
            target = assets / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, target)
        log("prepare", "copied %d web asset(s) into Android wrapper" % len(files))
        return {"source": source, "files": len(files), "package": package,
                "rel_paths": [f.relative_to(src).as_posix() for f in files]}

    def _test_keys(self, package: str) -> list[Path]:
        """Temporary symlinks to the pre-existing TEST key; never create a key."""
        made = []
        for suffix in (".jks", ".env"):
            target = androidmod.PRODUCT_KEYS / (package + suffix)
            if target.exists() or target.is_symlink():
                continue
            origin = androidmod.PRODUCT_KEYS / (TEST_KEY + suffix)
            if not origin.is_file():
                raise EngineError(409, "pre-existing-test-key-missing")
            target.symlink_to(origin)
            made.append(target)
        return made

    def build(self, project: str, opts: dict, log) -> dict:
        t0 = time.time()
        wrapper = project
        source = str(opts.get("source_project") or "")
        ptype = str(opts.get("product_type") or opts.get("source_type") or "webpage")
        if ptype not in SUPPORTED:
            raise EngineError(400, "unsupported-product-type:" + ptype)
        slug = ptype.replace("-web", "").replace("2d", "game2d").replace("3d", "game3d")
        package = str(opts.get("package") or "com.aifactory.test." + slug)
        if not package.startswith("com.aifactory.test."):
            raise EngineError(400, "test-package-scope-required")
        label = str(opts.get("label") or "AI Factory " + ptype)
        rep = common.context()
        rep.update({"ok": False, "project": wrapper, "source_project": source,
                    "product_type": ptype, "engine": self.id, "package": package,
                    "artifacts": {}, "steps": []})
        prep = self._prepare(wrapper, source, package, label, opts, log)
        rep["prepared"] = prep
        eng = androidmod.AndroidEngine()
        unsigned = eng.build(wrapper, {"kind": "apk", "sign": False}, log)
        rep["unsigned"] = unsigned
        made = []
        try:
            made = self._test_keys(package)
            signed = eng.sign_and_finalize(wrapper, unsigned, log)
        finally:
            for p in made:
                try: p.unlink()
                except OSError: pass
        rep["signed"] = True
        rep["apk"] = signed["apk"]
        rep["sha256"] = signed["sha256"]
        rep["badging"] = signed["badging"]
        rep["output_dir"] = signed["output_dir"]
        rep["artifacts"] = unsigned.get("artifacts") or {}
        rep["ok"] = True
        rep["duration_s"] = round(time.time() - t0, 1)
        log("apk", "signed APK " + rep["sha256"][:16])
        return rep

    def verify_artifacts(self, out_dir: Path, log, report: dict | None = None) -> dict:
        eng = androidmod.AndroidEngine()
        rep = eng.verify_artifacts(out_dir, log)
        apk = out_dir / "app-release.apk"
        with zipfile.ZipFile(apk) as z:
            names = set(z.namelist())
        problems = []
        rels = set(((report or {}).get("prepared") or {}).get("rel_paths") or [])
        entry = ("assets/game3d.js" if "game3d.js" in rels else
                 "assets/game.js" if "game.js" in rels else "assets/app.js")
        needed = ["classes.dex", "assets/index.html", entry]
        if "vendor/three/three.module.js" in rels:
            needed += ["assets/vendor/three/three.module.js",
                       "assets/assets/models/box.glb"]
        for n in needed:
            if n not in names:
                problems.append("missing-in-apk:" + n)
        return {"ok": rep["ok"] and not problems,
                "problems": (rep.get("problems") or []) + problems,
                "info": {"signed": rep["signed"], "badging": rep["badging"],
                         "apk_entries": len(names)}}

    def run(self, project: str, opts: dict, log) -> dict:
        """Static APK verification + honest device-runtime status."""
        rep = opts.get("report") or {}
        apk = Path(rep.get("apk") or "")
        checks = {"apk_exists": apk.is_file(), "sha256_len": len(str(
            rep.get("sha256") or "")) == 64}
        if apk.is_file():
            v = common.run([common.tool("apksigner"), "verify", "--print-certs",
                            str(apk)], timeout=60)
            checks["apksigner_verify"] = v["ok"]
            b = common.run([common.tool("aapt2"), "dump", "badging", str(apk)],
                           timeout=60)
            checks["badging"] = b["ok"] and "package:" in b["stdout"]
            with zipfile.ZipFile(apk) as z:
                names = set(z.namelist())
            checks["classes_dex"] = "classes.dex" in names
            checks["local_assets"] = any(n.startswith("assets/") for n in names)
        devices = common.run([common.tool("adb"), "devices"], timeout=20) \
            if common.tool("adb") else {"ok": False, "stdout": ""}
        lines = [l for l in (devices.get("stdout") or "").splitlines()
                 if l.strip() and not l.startswith("*") and not l.startswith("List")]
        connected = bool(lines)
        checks["device_attached"] = connected
        package = str((opts.get("report") or {}).get("package") or "")
        installed = False
        if connected and package:
            pm = common.run([common.tool("adb"), "shell", "pm", "path", package],
                            timeout=30)
            installed = pm["ok"] and package in (pm.get("stdout") or "")
        # A connected device alone proves NOTHING about install/page/JS/input.
        # These become PASS only with separate, observed evidence.
        statuses = {
            "DEVICE_CONNECTED": "PASS" if connected else "NOT TESTED",
            "APK_INSTALLED": "PASS" if installed else "NOT TESTED",
            "ACTIVITY_LAUNCHED": "NOT TESTED",
            "WEBVIEW_PAGE_LOADED": "NOT TESTED",
            "JS_EXECUTED": "NOT TESTED",
            "INTERACTION_VERIFIED": "NOT TESTED",
        }
        overall = "PASS" if all(v == "PASS" for v in statuses.values()) \
            else "NOT TESTED"
        log("runtime", "device runtime " + overall, "ok" if overall == "PASS" else "not-tested")
        return {"ok": all(v for k, v in checks.items()
                          if k not in ("device_attached",)),
                "status": overall, "checks": checks, "statuses": statuses,
                "reason": "" if connected else "no-adb-device-connected"}
