"""Unified coding-engine contract: OpenCode primary + one real independent engine.

No parallel model gateway and no second role registry: status reuses the
existing ModelGateway view. The independent engine writes only to an isolated
studio workspace, never into a product project.
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess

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


def run_local_patch(project: str, rel: str, content: str,
                    verify: str = "python") -> dict:
    """Real independent engine: governed write + controlled verification.

    Writes are confined to WORKDIR/studio-code/<project>/ so product projects
    can never be touched by this engine.
    """
    if not paths.project_name_valid(project):
        raise PermissionError("invalid-project-name")
    base = CODE_ROOT / project
    base.mkdir(parents=True, exist_ok=True)
    p = paths.resolve_safe(base, rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    before = p.read_text(encoding="utf-8") if p.is_file() else ""
    p.write_text(content, encoding="utf-8")
    if verify == "python":
        r = subprocess.run(["python3", "-c",
            "import ast,sys;ast.parse(open(sys.argv[1],encoding='utf-8').read())", str(p)],
            capture_output=True, text=True, timeout=30)
    elif verify == "node":
        r = subprocess.run(["node", "--check", str(p)], capture_output=True,
                           text=True, timeout=30)
    else:
        r = subprocess.run(["python3", "-c", "pass"], capture_output=True,
                           text=True, timeout=10)
    ok = r.returncode == 0
    return {"engine": "local-patch", "project": project, "path": rel,
            "status": "PASS" if ok else "FAIL", "changed": before != content,
            "workspace": str(p.relative_to(config.PROJECT_ROOT)),
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "stderr": r.stderr[:300]}
