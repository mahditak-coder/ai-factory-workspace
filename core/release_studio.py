"""Phase 08 — Release Studio: versions, builds, artifacts, QA-gated releases.

Sits beside Pipeline, Specialist Team (phase 6) and QA (phase 7). It reuses
their APIs and the existing Engine Registry; it does not create a parallel
pipeline or second artifact store.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

from core import config, paths

_STORE = config.PROJECT_ROOT / "data" / "release_studio.json"
_LOCK = threading.RLock()
EVIDENCE = config.PROJECT_ROOT / "WORKDIR" / "release-studio"
SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
                    r"(?:-([0-9A-Za-z.-]+))?(?:\+([0-9A-Za-z.-]+))?$")
CHANNELS = ("internal", "development", "alpha", "beta", "release-candidate", "stable")
LIFECYCLE = ("idea", "planning", "design", "development", "testing",
             "release-candidate", "released", "maintenance", "deprecated", "archived")


def _load() -> dict:
    try:
        d = json.loads(_STORE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(data: dict) -> None:
    _STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = _STORE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(_STORE)


def _project(data: dict, product: str) -> dict:
    return data.setdefault("products", {}).setdefault(product, {
        "version": "0.1.0", "lifecycle": "idea", "versions": [],
        "artifacts": {}, "releases": {}, "history": []})


def git_sha() -> str:
    try:
        r = subprocess.run(["git", "-C", str(config.PROJECT_ROOT), "rev-parse", "HEAD"],
                           capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def parse_version(v: str) -> dict:
    m = SEMVER.match(str(v or "").strip())
    if not m:
        raise ValueError("invalid-semver:" + str(v)[:40])
    major, minor, patch, pre, build = m.groups()
    return {"major": int(major), "minor": int(minor), "patch": int(patch),
            "prerelease": pre or "", "build": build or ""}


def suggest_bump(current: str, change_type: str) -> str:
    p = parse_version(current)
    if p["prerelease"]:
        return "%d.%d.%d" % (p["major"], p["minor"], p["patch"])
    kind = str(change_type or "patch").lower()
    if kind in ("breaking", "major", "incompatible"):
        return "%d.0.0" % (p["major"] + 1)
    if kind in ("feature", "minor", "compatible"):
        return "%d.%d.0" % (p["major"], p["minor"] + 1)
    return "%d.%d.%d" % (p["major"], p["minor"], p["patch"] + 1)


def set_version(product: str, version: str, reason: str,
                change_type: str = "patch") -> dict:
    parse_version(version)
    if not reason.strip():
        raise ValueError("version-change-requires-reason")
    with _LOCK:
        data = _load(); p = _project(data, product)
        if any(v["version"] == version for v in p["versions"]):
            raise ValueError("duplicate-version:" + version)
        rec = {"version": version, "reason": reason[:400],
               "change_type": change_type, "git_sha": git_sha(),
               "at": time.time(), "suggested_from": p["version"]}
        p["version"] = version
        p["versions"].append(rec)
        p["history"].append({"at": time.time(), "event": "version-set",
                             "version": version, "reason": reason[:200]})
        _save(data)
        return rec


def _sha(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build(product: str, product_type: str, version: str,
          opts: dict | None = None) -> dict:
    """Isolated real build through the existing Engine Registry dispatcher."""
    from core.engines import build as engbuild
    from core.engines import common
    opts = dict(opts or {})
    d = paths.project_dir(product)
    t0 = time.time()
    rep = {"ok": False, "project": product, "product_type": product_type,
           "version": version, "steps": [], "errors": [], "artifacts": []}
    try:
        built = engbuild.run(product, product_type, opts)
        rep["engine_report"] = built
        rep["steps"] = built.get("steps") or []
        if not built.get("ok"):
            rep["errors"].append(str(built.get("error") or "engine-build-failed"))
            return rep
        for f in sorted(d.rglob("*")):
            if not f.is_file() or "build" in f.parts or "__pycache__" in f.parts:
                continue
            rel = f.relative_to(d).as_posix()
            if rel in ("meta.json", "README.md") or rel.startswith(".factory/"):
                continue
            rep["artifacts"].append({"path": rel, "sha256": _sha(f),
                                     "bytes": f.stat().st_size})
        rep["ok"] = bool(rep["artifacts"])
    except Exception as exc:  # noqa: BLE001 - failed build is never a release
        rep["errors"].append(type(exc).__name__ + ": " + str(exc)[:300])
    rep["duration_s"] = round(time.time() - t0, 2)
    rep["run_id"] = "build-" + uuid.uuid4().hex[:10]
    rep["git_sha"] = git_sha()
    return rep


def register_artifact(product: str, version: str, rel: str, kind: str,
                      engine: str, qa_status: str = "NOT TESTED") -> dict:
    src = paths.project_path(product, rel)
    if not src.is_file():
        raise FileNotFoundError(rel)
    sha = _sha(src)
    with _LOCK:
        data = _load(); p = _project(data, product)
        for a in p["artifacts"].values():
            if a["sha256"] == sha and a["version"] == version and a["path"] == rel:
                return a
            if a["version"] == version and a["path"] == rel and a.get("released"):
                raise ValueError("released-artifact-cannot-be-replaced")
        aid = "art-" + uuid.uuid4().hex[:10]
        dest = EVIDENCE / product / version / Path(rel).name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            shutil.copyfile(src, dest)
        rec = {"id": aid, "product": product, "version": version, "path": rel,
               "kind": kind, "engine": engine, "git_sha": git_sha(),
               "at": time.time(), "bytes": src.stat().st_size, "sha256": sha,
               "storage": str(dest.relative_to(config.PROJECT_ROOT)),
               "validation": "PASS" if sha == _sha(dest) else "FAIL",
               "qa": qa_status, "released": False, "release_ids": []}
        p["artifacts"][aid] = rec
        p["history"].append({"at": time.time(), "event": "artifact-registered",
                             "id": aid, "version": version})
        _save(data)
        return rec


def compare_artifacts(product: str, version_a: str, version_b: str) -> dict:
    with _LOCK:
        arts = list(_project(_load(), product)["artifacts"].values())
    a = [x for x in arts if x["version"] == version_a]
    b = [x for x in arts if x["version"] == version_b]
    return {"version_a": version_a, "version_b": version_b,
            "count_a": len(a), "count_b": len(b),
            "same_hash": bool(a and b and {x["sha256"] for x in a} ==
                              {x["sha256"] for x in b}),
            "new": [x["path"] for x in b if x["path"] not in {y["path"] for y in a}],
            "removed": [x["path"] for x in a if x["path"] not in {y["path"] for y in b}]}


CHANGE_SECTIONS = ("Added", "Changed", "Fixed", "Security", "Performance",
                   "Removed", "Known Issues", "Limitations")


def changelog(product: str, version: str, changes: dict | None = None) -> dict:
    changes = dict(changes or {})
    sections = {k: [str(x) for x in (changes.get(k) or [])] for k in CHANGE_SECTIONS}
    md = ["# %s %s" % (product, version), ""]
    for k in CHANGE_SECTIONS:
        md.append("## " + k)
        md.extend(["- " + x for x in sections[k]] or ["- —"])
        md.append("")
    return {"version": version, "sections": sections,
            "markdown": "\n".join(md)}


def release_notes(product: str, version: str, changes: dict | None,
                  limitations: list[str] | None = None) -> dict:
    cl = changelog(product, version, changes)
    lines = ["# یادداشت انتشار %s — %s" % (product, version), "",
             "## آنچه واقعاً تغییر کرد", ""]
    for k in CHANGE_SECTIONS:
        items = cl["sections"][k]
        if items:
            lines.append("### " + k)
            lines.extend("- " + x for x in items)
            lines.append("")
    lines.append("## محدودیتها")
    lines.extend("- " + x for x in (limitations or [
        "اجرایreal مدل/Provider در صورت نبود اتصال NOT TESTED است",
        "نصبreal APK در صورت نبود دستگاه NOT TESTED است"]))
    lines.append("")
    lines.append("ギ commit: `%s`" % git_sha())
    return {"markdown": "\n".join(lines), "json": cl}


def _qa_ok(product: str) -> tuple[bool, dict]:
    from core import qa_system
    g = qa_system.quality_gate(product)
    return g.get("status") == "PASS", g


def _critic_ok(product: str) -> bool:
    from core import specialist_team as team
    try:
        tasks = team.status(product).get("tasks") or []
        return any(t.get("role") == "independent-critic" and
                   t.get("status") == "PASS" for t in tasks)
    except Exception:  # noqa: BLE001
        return False


def create_rc(product: str, version: str, changes: dict | None = None,
              limitations: list[str] | None = None,
              artifact_ids: list[str] | None = None) -> dict:
    ok, gate = _qa_ok(product)
    if not ok:
        raise ValueError("qa-gate-not-pass:" + str(gate.get("failed_checks") or
                                                   gate.get("critical") or ""))
    if not _critic_ok(product):
        raise ValueError("independent-critic-required")
    with _LOCK:
        data = _load(); p = _project(data, product)
        ids = artifact_ids or list(p["artifacts"])
        arts = [p["artifacts"][i] for i in ids if i in p["artifacts"]]
        if not arts or any(a["validation"] != "PASS" for a in arts):
            raise ValueError("invalid-artifact")
        rid = "rel-" + uuid.uuid4().hex[:10]
        notes = release_notes(product, version, changes, limitations)
        rec = {"id": rid, "product": product, "version": version,
               "channel": "release-candidate", "status": "CREATED",
               "artifacts": [a["id"] for a in arts], "qa": gate,
               "critic": "PASS", "changelog": notes["json"]["sections"],
               "release_notes": notes["markdown"], "limitations": limitations or [],
               "git_sha": git_sha(), "at": time.time(), "approved_by": "",
               "approval_reason": "", "published": False, "stable": False,
               "outside_publish": "BLOCKED: external publish requires owner approval/token"}
        p["releases"][rid] = rec
        for a in arts:
            a["release_ids"].append(rid)
        p["history"].append({"at": time.time(), "event": "rc-created", "id": rid,
                             "version": version})
        _save(data)
        return rec


def approve_stable(release_id: str, approval_reason: str, owner: str) -> dict:
    if not approval_reason.strip() or not owner.strip():
        raise ValueError("stable-release-requires-explicit-approval")
    with _LOCK:
        data = _load()
        rec = next((r for p in data.get("products", {}).values()
                    for r in p["releases"].values() if r["id"] == release_id), None)
        if rec is None:
            raise KeyError(release_id)
        if rec["channel"] != "release-candidate":
            raise ValueError("only-rc-can-be-stable")
        ok, gate = _qa_ok(rec["product"])
        if not ok:
            raise ValueError("qa-gate-not-pass-before-stable")
        rec["channel"] = "stable"
        rec["stable"] = True
        rec["status"] = "APPROVED"
        rec["approved_by"] = owner[:80]
        rec["approval_reason"] = approval_reason[:400]
        rec["approved_at"] = time.time()
        p = data["products"][rec["product"]]
        p["lifecycle"] = "released"
        p["history"].append({"at": time.time(), "event": "stable-approved",
                             "id": release_id})
        _save(data)
        return rec


def rollback(release_id: str, target_id: str, reason: str) -> dict:
    """Non-destructive recovery into an isolated folder; no source deletion."""
    if not reason.strip():
        raise ValueError("rollback-requires-reason")
    with _LOCK:
        data = _load()
        found = None
        for prod, p in data.get("products", {}).items():
            if release_id in p["releases"] and target_id in p["releases"]:
                found = (prod, p); break
        if found is None:
            raise KeyError("release-or-target-not-found")
        product, p = found
        target = p["releases"][target_id]
        out = EVIDENCE / product / "rollback" / target_id
        out.mkdir(parents=True, exist_ok=True)
        restored = []
        for aid in target["artifacts"]:
            a = p["artifacts"][aid]
            src = config.PROJECT_ROOT / a["storage"]
            dst = out / Path(a["path"]).name
            if not src.is_file() or _sha(src) != a["sha256"]:
                raise ValueError("target-hash-mismatch:" + aid)
            shutil.copyfile(src, dst)
            restored.append({"artifact": aid, "path": str(dst.relative_to(
                config.PROJECT_ROOT)), "sha256": _sha(dst), "ok": _sha(dst) == a["sha256"]})
        rec = {"id": "rb-" + uuid.uuid4().hex[:10], "from_release": release_id,
               "target_release": target_id, "reason": reason[:400],
               "at": time.time(), "restored": restored,
               "ok": all(x["ok"] for x in restored),
               "regression": "NOT TESTED", "destructive": False}
        p["history"].append({"at": time.time(), "event": "rollback",
                             "id": rec["id"], "target": target_id})
        _save(data)
        return rec


def external_publish(release_id: str) -> dict:
    """Never publishes outside without explicit owner approval + token."""
    return {"status": "BLOCKED", "release": release_id,
            "reason": "external-publish-requires-owner-approval-and-credentials",
            "note": "هیچ GitHub Release/Bazaar/MyKet خودکار ایجاد نمیشود"}


def status(product: str) -> dict:
    with _LOCK:
        p = _project(_load(), product)
    return {"product": product, "version": p["version"], "lifecycle": p["lifecycle"],
            "versions": p["versions"][-30:], "artifacts": list(p["artifacts"].values()),
            "releases": list(p["releases"].values()), "history": p["history"][-100:],
            "channels": list(CHANNELS), "lifecycle_states": list(LIFECYCLE),
            "git_sha": git_sha()}
