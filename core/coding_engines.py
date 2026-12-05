"""Unified coding-engine contract: OpenCode primary + one real independent engine.

No parallel model gateway and no second role registry: status reuses the
existing ModelGateway view. The independent engine writes only to an isolated
studio workspace, never into a product project.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import uuid

import core.config as config
from core import paths, specialist_team

ENGINES = {
    "opencode": {"title": "OpenCode", "primary": True, "tool": "opencode"},
    "local-patch": {"title": "Local Patch Engine", "primary": False, "tool": ""},
    "aider": {"title": "Aider", "primary": False, "tool": "aider"},
    "codex": {"title": "Codex CLI", "primary": False, "tool": "codex"},
    "claude": {"title": "Claude Code", "primary": False, "tool": "claude"},
}

CODE_ROOT = config.PROJECT_ROOT / "WORKDIR" / "studio-code"

# Only these verifiers are real. Anything else is blocked, never a no-op.
VERIFIERS = {
    "python": ["python3", "-c",
               "import ast,sys;ast.parse(open(sys.argv[1],encoding='utf-8').read())"],
    "node": ["node", "--check"],
}
NO_VERIFY = "none"


def status() -> dict:
    """Honest availability from real binaries and the existing gateway."""
    gateway = specialist_team.provider_status()
    out = {}
    for key, spec in ENGINES.items():
        if key == "opencode":
            avail = bool(gateway.get("ok"))
            reason = "" if avail else gateway.get("note") or "gateway unavailable"
        elif key == "local-patch":
            avail, reason = True, ""
        else:
            avail = bool(shutil.which(spec["tool"]))
            if avail and key == "claude":
                # Binary present is not proof of usable auth or accepted terms.
                out[key] = {"title": spec["title"], "primary": spec["primary"],
                            "status": "NOT TESTED",
                            "reason": "binary present; authentication and terms not validated"}
                continue
            reason = "" if avail else "binary not installed"
        out[key] = {"title": spec["title"], "primary": spec["primary"],
                    "status": "PASS" if avail else "BLOCKED", "reason": reason}
    return out


def _result(outcome: str, *, project: str, rel: str, base: Path, reason: str = "",
            before: bytes | None = None, content: str = "", verifier: str = "",
            stderr: str = "", verified: bool = False) -> dict:
    """One honest result shape. SHA is only attached after successful verify."""
    out = {"engine": "local-patch", "project": project, "path": rel,
           "workspace": str(base.relative_to(config.PROJECT_ROOT)) if
           _inside(base, config.PROJECT_ROOT) else "",
           "outcome": outcome, "status": "PASS" if verified else "FAIL",
           "verified": verified, "verifier": verifier,
           "changed": before != content.encode("utf-8") if before is not None else True,
           "reason": reason[:300], "stderr": stderr[:300]}
    if verified:
        p = base / rel
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        out["sha256"] = digest
        out["verified_sha256"] = digest
    return out


def _inside(path: Path, root: Path) -> bool:
    try:
        p, r = path.resolve(), root.resolve()
        return p == r or r in p.parents
    except OSError:
        return False


def safe_output_path(base: Path, rel: str) -> Path:
    """Resolve an output path that cannot escape the isolated workspace.

    Rejects absolute paths, '..' segments and any symlink (direct or in a
    parent component) whose real target lies outside the workspace.
    """
    rel = str(rel or "").strip()
    if not rel or rel.startswith("/") or rel.startswith("\\") or \
            re.match(r"^[A-Za-z]:", rel):
        raise PermissionError("absolute-or-empty-output-path")
    if ".." in rel.replace("\\", "/").split("/"):
        raise PermissionError("parent-traversal-in-output-path")
    candidate = base / rel
    resolved = candidate.resolve()
    root = base.resolve()
    if resolved != root and root not in resolved.parents:
        raise PermissionError("output-path-escapes-workspace")
    # Explicit symlink inspection (resolve() alone hides *why* it was refused).
    probe = root
    for part in candidate.relative_to(base).parts:
        probe = probe / part
        if probe.is_symlink() and not _inside(probe, root):
            raise PermissionError("symlink-escapes-workspace")
    return resolved


def _atomic_write(p: Path, data: bytes) -> None:
    tmp = p.with_name(p.name + ".tmp-" + uuid.uuid4().hex[:8])
    try:
        with open(tmp, "xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


def run_local_patch(project: str, rel: str, content: str,
                    verify: str = "python") -> dict:
    """Real independent engine: governed write + controlled verification.

    Writes are confined to WORKDIR/studio-code/<project>/. On verification
    failure the previous file is restored (or a newly created file removed),
    and no verified SHA-256 is ever reported.
    """
    if not paths.project_name_valid(project):
        return _result("BLOCKED", project=str(project)[:40], rel=str(rel)[:120],
                       base=CODE_ROOT, reason="invalid-project-name")
    if verify not in VERIFIERS and verify != NO_VERIFY:
        return _result("BLOCKED", project=project, rel=rel, base=CODE_ROOT,
                       reason="unknown-verifier:%s" % str(verify)[:40])
    base = CODE_ROOT / project
    try:
        base.mkdir(parents=True, exist_ok=True)
        p = safe_output_path(base, rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.is_dir():
            raise PermissionError("output-path-is-directory")
    except (OSError, PermissionError, ValueError) as exc:
        return _result("BLOCKED", project=project, rel=rel, base=base,
                       reason=type(exc).__name__ + ":" + str(exc)[:160])

    before = p.read_bytes() if p.is_file() else None
    try:
        _atomic_write(p, content.encode("utf-8"))
    except OSError as exc:
        return _result("EXECUTION_FAILED", project=project, rel=rel, base=base,
                       reason="write-failed", before=before, content=content,
                       verifier=verify, stderr=type(exc).__name__)

    changed = before != content.encode("utf-8")
    if verify == NO_VERIFY:
        out = _result("EXECUTED", project=project, rel=rel, base=base,
                      before=before, content=content, verifier=verify,
                      reason="written-but-not-verified")
        return out

    stderr = ""
    ok = False
    try:
        r = subprocess.run(VERIFIERS[verify] + [str(p)], capture_output=True,
                           text=True, timeout=30)
        ok = r.returncode == 0
        stderr = r.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        stderr = type(exc).__name__

    if not ok:
        # Roll back the invalid output; never leave it as a successful artifact.
        try:
            if before is None:
                p.unlink(missing_ok=True)
            else:
                _atomic_write(p, before)
        except OSError:
            pass
        return _result("VALIDATION_FAILED", project=project, rel=rel, base=base,
                       before=before, content=content, verifier=verify,
                       stderr=stderr, reason="verification-failed; output rolled back")

    out = _result("VERIFIED", project=project, rel=rel, base=base,
                  before=before, content=content, verifier=verify,
                  stderr=stderr, verified=True)
    out["changed"] = changed
    return out
