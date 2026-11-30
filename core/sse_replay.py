"""Durable, bounded SSE replay frames (SSE transport layer only).

The in-memory ring in ``core.server`` is intentionally ephemeral; this module
is its restart-safe backing store.  It is NOT a second status/event registry —
``agent_events`` remains the durable decision record.  This file only stores
the already-serialized SSE frames so a browser reconnecting after a *server
restart* can still request missed events with ``Last-Event-ID``.

Each line is an atomic JSON record with a globally monotonic ``seq``.  Files
are written 0600 and pruned to a bounded size, never growing without limit.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

import core.config as config

_STORE = config.PROJECT_ROOT / "data" / "sse_replay.jsonl"
_LOCK = threading.RLock()
MAX_FRAMES = 2000


def _read() -> list[dict]:
    try:
        rows = []
        for line in _STORE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict) and all(
                    k in rec for k in ("seq", "session", "project", "at", "frame")):
                rows.append(rec)
        return rows
    except (OSError, ValueError):
        return []


def _write(rows: list[dict]) -> None:
    _STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = _STORE.with_suffix(".jsonl.tmp")
    tmp.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"
                   if rows else "", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(_STORE)


def append(session: str, project: str, frame: dict) -> int:
    """Append one frame; return its monotonic sequence number."""
    with _LOCK:
        rows = _read()
        seq = int(rows[-1]["seq"]) + 1 if rows else 1
        rows.append({"seq": seq, "session": session, "project": project,
                     "at": time.time(), "frame": frame})
        if len(rows) > MAX_FRAMES:
            rows = rows[-MAX_FRAMES:]
        _write(rows)
        return seq


def replay(session: str, last_id: int, project: str = "",
           ttl_s: float = 600.0) -> list[tuple[int, dict]]:
    """Frames after ``last_id`` for this session (never another session)."""
    with _LOCK:
        cutoff = time.time() - ttl_s
        out = []
        for row in _read():
            if row["session"] != session or int(row["seq"]) <= last_id:
                continue
            if float(row["at"]) < cutoff:
                continue
            if project and row["project"] != project:
                continue
            out.append((int(row["seq"]), row["frame"]))
        return out
