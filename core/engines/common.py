"""Shared, safe primitives for real product engines (no parallel registry)."""
from __future__ import annotations

import hashlib
import os
import shutil
import shutil
import subprocess
import time
import uuid
from pathlib import Path

import core.config as config
from core import paths


class RunLog:
    """Step-by-step evidence, compatible with AndroidEngine's StepLog."""

    def __init__(self):
        self.steps: list[dict] = []

    def add(self, step: str, message: str, status: str = "ok") -> None:
        self.steps.append({"step": step, "message": str(message)[:400],
                           "status": status, "at": time.strftime("%Y-%m-%dT%H:%M:%S")})

    def __call__(self, step, message, status="ok"):
        self.add(step, message, status)


def project_dir(project: str) -> Path:
    return paths.project_dir(project)          # validates name + containment


def write(project: str, rel: str, text: str, replace: bool = False) -> Path:
    target = paths.project_path(project, rel)
    if target.exists() and not replace:
        raise FileExistsError("existing-product-file-not-replaced: " + rel)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def context() -> dict:
    """Run identity attached to every engine report, without leaking secrets."""
    git_sha = "unknown"
    try:
        r = subprocess.run(["git", "-C", str(config.PROJECT_ROOT), "rev-parse", "HEAD"],
                           capture_output=True, text=True, timeout=10)
        if r.returncode == 0:
            git_sha = r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return {"run_id": "eng-" + uuid.uuid4().hex[:12], "git_sha": git_sha,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S")}


def artifact(path: Path, label: str) -> dict:
    return {"label": label, "path": str(path.relative_to(project_dir_root(path))),
            "sha256": sha256(path), "bytes": path.stat().st_size}


def project_dir_root(path: Path) -> Path:
    """Find the owning projects/<name> root for a contained artifact."""
    try:
        path.relative_to(config.PROJECTS_DIR)
    except ValueError:
        raise PermissionError("artifact-outside-projects")
    parts = path.relative_to(config.PROJECTS_DIR).parts
    return config.PROJECTS_DIR / parts[0]


def run(argv: list[str], cwd: Path | None = None, timeout: float = 60.0,
        env: dict | None = None, stdin: str | None = None) -> dict:
    """Controlled process execution: no shell, timeout, captured output."""
    e = dict(os.environ)
    e["PYTHONDONTWRITEBYTECODE"] = "1"
    if env:
        e.update(env)
    started = time.time()
    try:
        p = subprocess.run(argv, cwd=str(cwd) if cwd else None, env=e,
                           input=stdin, capture_output=True, text=True,
                           timeout=timeout, check=False)
        return {"ok": p.returncode == 0, "code": p.returncode,
                "stdout": p.stdout[:4000], "stderr": p.stderr[:2000],
                "seconds": round(time.time() - started, 3)}
    except subprocess.TimeoutExpired:
        return {"ok": False, "code": 124, "stdout": "",
                "stderr": "timeout-after-%ss" % timeout,
                "seconds": round(time.time() - started, 3)}
    except FileNotFoundError:
        return {"ok": False, "code": 127, "stdout": "",
                "stderr": "tool-not-found: " + argv[0], "seconds": 0}


def tool(name: str) -> str:
    return shutil.which(name) or ""


def copy_tree(project: str, source: Path, replace: bool = False) -> dict:
    """Copy a bundled template into ONE project, never overwriting user files."""
    if not source.is_dir():
        raise FileNotFoundError("template-missing: " + str(source))
    out = {}
    for f in sorted(source.rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(source).as_posix()
        target = paths.project_path(project, rel)
        if target.exists() and not replace:
            raise FileExistsError("existing-product-file-not-replaced: " + rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, target)
        out[rel] = artifact(target, rel)
    return out
