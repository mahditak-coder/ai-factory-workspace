"""Interactive production studio: real artifacts, versions, variants, approvals."""
from __future__ import annotations

import difflib
import hashlib
import json
import mimetypes
import os
import re
import threading
import time
import uuid
from pathlib import Path

import core.config as config
from core import discovery, paths

_STORE = config.PROJECT_ROOT / "data" / "studio.json"
_LOCK = threading.RLock()
ROOT = config.PROJECT_ROOT / "WORKDIR" / "studio"

# Safe preview formats only. text/html and GLB are deliberately excluded:
# live HTML and interactive 3D are NOT IMPLEMENTED in this workspace.
PREVIEW_MIMES = frozenset({
    "image/png", "image/jpeg", "image/gif", "image/webp", "image/svg+xml",
    "audio/wav", "audio/mpeg", "audio/ogg", "text/plain",
})
_KIND_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_FILE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


def _inside(path: Path, root: Path) -> bool:
    try:
        p, r = path.resolve(), root.resolve()
        return p == r or r in p.parents
    except OSError:
        return False


def _artifact_path(rec: dict) -> Path:
    """Resolve a stored artifact path and guarantee it stays in the workspace."""
    if not paths.project_name_valid(rec.get("project", "")):
        raise ValueError("invalid-artifact-project")
    p = config.PROJECT_ROOT / rec["path"]
    if not _inside(p, ROOT) or not _inside(p, config.PROJECT_ROOT):
        raise PermissionError("artifact-path-escapes-workspace")
    return p


def _live_hash(rec: dict) -> str:
    p = _artifact_path(rec)
    if not p.is_file():
        return "MISSING"
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _atomic_write(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex[:8])
    try:
        with open(tmp, "xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


def _load() -> dict:
    try:
        d = json.loads(_STORE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {"projects": {}}
    except (OSError, ValueError):
        return {"projects": {}}


def _save(data: dict) -> None:
    _STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = _STORE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(_STORE)


def _state(data: dict, project: str) -> dict:
    return data.setdefault("projects", {}).setdefault(project, {
        "artifacts": {}, "selected": {}, "approvals": {}, "feedback": [],
        "history": []})


def add_artifact(project: str, kind: str, filename: str, content: bytes,
                 producer: str = "", note: str = "") -> dict:
    if not paths.project_name_valid(project) or not _KIND_RE.match(kind or ""):
        raise ValueError("invalid-artifact-project-or-kind")
    safe = Path(str(filename or "")).name
    if not _FILE_RE.match(safe):
        raise ValueError("invalid-artifact-filename")
    aid = "art-" + uuid.uuid4().hex[:10]
    version = 1
    with _LOCK:
        data = _load(); st = _state(data, project)
        siblings = [a for a in st["artifacts"].values()
                    if a["kind"] == kind and a["source_name"] == safe]
        version = 1 + len(siblings)
        d = ROOT / project / kind / aid
        d.mkdir(parents=True, exist_ok=True)
        p = d / safe
        _atomic_write(p, content)
        rec = {"id": aid, "project": project, "kind": kind, "version": version,
               "source_name": safe, "path": str(p.relative_to(config.PROJECT_ROOT)),
               "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content),
               "mime": mimetypes.guess_type(safe)[0] or "application/octet-stream",
               "producer": producer[:120], "note": note[:300],
               "at": time.time(), "approved": False, "superseded": False,
               "integrity": "OK"}
        # A new version invalidates every earlier approval of the same kind.
        revoked = []
        for old in siblings:
            ap = st["approvals"].get(old["id"])
            if ap and not ap["revoked"]:
                ap["revoked"] = True
                old["approved"] = False
                revoked.append(old["id"])
        st["artifacts"][aid] = rec
        st["selected"][kind] = aid
        st["history"].append({"at": time.time(), "event": "artifact-added",
                              "id": aid, "version": version, "kind": kind,
                              "revoked": revoked})
        _save(data)
        return rec


def list_artifacts(project: str, kind: str = "") -> list[dict]:
    with _LOCK:
        st = _state(_load(), project)
    rows = list(st["artifacts"].values())
    if kind:
        rows = [x for x in rows if x["kind"] == kind]
    return sorted(rows, key=lambda x: (x["kind"], x["version"]))


def get(project: str, artifact_id: str) -> dict | None:
    with _LOCK:
        return _state(_load(), project)["artifacts"].get(artifact_id)


def select_variant(project: str, artifact_id: str) -> dict:
    with _LOCK:
        data = _load(); st = _state(data, project)
        art = st["artifacts"].get(artifact_id)
        if art is None:
            raise KeyError("artifact-not-found")
        previous = st["selected"].get(art["kind"])
        st["selected"][art["kind"]] = artifact_id
        if previous and previous != artifact_id:
            ap = st["approvals"].get(previous)
            if ap and not ap["revoked"] and ap["sha256"] != art["sha256"]:
                ap["revoked"] = True
                if previous in st["artifacts"]:
                    st["artifacts"][previous]["approved"] = False
        st["history"].append({"at": time.time(), "event": "variant-selected",
                              "id": artifact_id, "previous": previous or ""})
        _save(data)
        return art


def preview(project: str, artifact_id: str) -> dict:
    art = get(project, artifact_id)
    if art is None:
        raise KeyError("artifact-not-found")
    p = _artifact_path(art)
    if not p.is_file():
        raise FileNotFoundError("artifact-file-missing")
    live = hashlib.sha256(p.read_bytes()).hexdigest()
    if live != art["sha256"]:
        raise ValueError("artifact-hash-mismatch")
    mime = art["mime"]
    previewable = mime in PREVIEW_MIMES
    return {"id": art["id"], "kind": art["kind"], "project": project,
            "path": art["path"], "mime": mime,
            "previewable": previewable,
            "reason": "" if previewable else "NOT IMPLEMENTED: " + mime,
            "url": "/api/studio/preview?project=" + project +
                   "&id=" + artifact_id if previewable else "",
            "sha256": art["sha256"], "bytes": art["bytes"],
            "version": art["version"]}


def compare(project: str, a_id: str, b_id: str) -> dict:
    a, b = get(project, a_id), get(project, b_id)
    if not a or not b:
        raise KeyError("artifact-not-found")
    out = {"a": a["sha256"], "b": b["sha256"], "same": a["sha256"] == b["sha256"]}
    pa, pb = _artifact_path(a), _artifact_path(b)
    if a["mime"].startswith("image/") and pa.is_file() and pb.is_file():
        try:
            from PIL import Image, ImageChops
            ia = Image.open(pa).convert("RGB"); ib = Image.open(pb).convert("RGB")
            if ia.size != ib.size:
                ib = ib.resize(ia.size)
            diff = ImageChops.difference(ia, ib).convert("L")
            hist = diff.histogram(); total = sum(hist) or 1
            out.update({"changed_ratio": round(sum(hist[16:]) / total, 4),
                        "bbox": list(diff.point(lambda x: 255 if x > 40 else 0)
                                     .getbbox() or [])})
        except Exception as exc:  # noqa: BLE001
            out["image_diff_error"] = type(exc).__name__
    else:
        try:
            lines_a = pa.read_text(encoding="utf-8").splitlines()
            lines_b = pb.read_text(encoding="utf-8").splitlines()
            out["text_diff"] = "\n".join(list(difflib.unified_diff(
                lines_a, lines_b, lineterm=""))[:80])
        except (OSError, UnicodeDecodeError):
            out["text_diff"] = ""
    return out


def feedback(project: str, artifact_id: str, note: str, author: str = "user") -> dict:
    with _LOCK:
        data = _load(); st = _state(data, project)
        if artifact_id not in st["artifacts"]:
            raise KeyError("artifact-not-found")
        rec = {"id": "fb-" + uuid.uuid4().hex[:8], "artifact": artifact_id,
               "note": str(note)[:2000], "author": author[:80], "at": time.time()}
        st["feedback"].append(rec)
        st["history"].append({"at": time.time(), "event": "feedback",
                              "id": artifact_id})
        _save(data)
        return rec


def approve(project: str, artifact_id: str, approver: str) -> dict:
    if not approver.strip():
        raise ValueError("approver-required")
    art = get(project, artifact_id)
    if art is None:
        raise KeyError("artifact-not-found")
    disc = discovery.status(project)
    if not disc.get("approved"):
        raise ValueError("discovery-approval-required")
    with _LOCK:
        data = _load(); st = _state(data, project)
        rec = {"artifact": artifact_id, "sha256": art["sha256"],
               "version": art["version"], "approver": approver[:80],
               "at": time.time(), "revoked": False,
               "spec_sha256": (disc.get("spec") or {}).get("sha256", "")}
        st["approvals"][artifact_id] = rec
        st["artifacts"][artifact_id]["approved"] = True
        st["history"].append({"at": time.time(), "event": "approved",
                              "id": artifact_id, "sha256": art["sha256"]})
        _save(data)
        return rec


def is_approved(project: str, artifact_id: str = "") -> bool:
    with _LOCK:
        st = _state(_load(), project)
    def valid(aid: str, ap: dict) -> bool:
        art = st["artifacts"].get(aid)
        if not art or ap["revoked"] or ap["sha256"] != art["sha256"]:
            return False
        # An approval is only as good as the bytes currently on disk.
        try:
            return _live_hash(art) == ap["sha256"]
        except (OSError, ValueError, PermissionError):
            return False

    if artifact_id:
        rec = st["approvals"].get(artifact_id)
        return bool(rec and valid(artifact_id, rec))
    return any(valid(aid, ap) for aid, ap in st["approvals"].items())


def invalidate(project: str, artifact_id: str, reason: str) -> dict:
    """Changing an approved artifact revokes approvals and marks downstream stages."""
    with _LOCK:
        data = _load(); st = _state(data, project)
        art = st["artifacts"].get(artifact_id)
        if art is None:
            raise KeyError("artifact-not-found")
        affected = []
        for aid, ap in st["approvals"].items():
            other = st["artifacts"].get(aid)
            if other and other["kind"] == art["kind"] and not ap["revoked"]:
                ap["revoked"] = True
                other["approved"] = False
                affected.append(aid)
        st["artifacts"][artifact_id]["superseded"] = True
        st["history"].append({"at": time.time(), "event": "invalidated",
                              "id": artifact_id, "reason": reason[:300],
                              "affected": affected})
        _save(data)
        return {"ok": True, "affected": affected,
                "downstream": "approval revoked; dependent stages need re-review"}


def rollback(project: str, kind: str) -> dict:
    rows = [x for x in list_artifacts(project, kind)]
    if len(rows) < 2:
        raise ValueError("no-previous-version")
    rows.sort(key=lambda x: x["version"])
    return select_variant(project, rows[-2]["id"])


def status(project: str) -> dict:
    if not paths.project_name_valid(project):
        raise ValueError("invalid-project-name")
    with _LOCK:
        data = _load(); st = _state(data, project)
        rows = list(st["artifacts"].values())
        changed = False
        for art in rows:
            live = _live_hash(art)
            state = "OK" if live == art["sha256"] else \
                    "MISSING" if live == "MISSING" else "MISMATCH"
            if art.get("integrity") != state:
                art["integrity"] = state
                changed = True
            if state != "OK":
                ap = st["approvals"].get(art["id"])
                if ap and not ap["revoked"]:
                    ap["revoked"] = True
                    art["approved"] = False
                    changed = True
        if changed:
            _save(data)
        return {"project": project, "artifacts": rows,
                "selected": dict(st["selected"]),
                "approvals": dict(st["approvals"]),
                "feedback": st["feedback"][-50:], "history": st["history"][-100:],
                "approved": is_approved(project)}
