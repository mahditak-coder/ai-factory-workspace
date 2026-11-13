"""P7-5 — shared memory for agents & projects + agent performance report.

Design (stdlib-only, mobile-first):
  * ONE store file ``data/memory.json`` (0600, atomic tmp+replace, module
    lock) — the same durability pattern as the task queue.
  * Namespaces: ``agent:<name>``, ``project:<name>`` and ``global`` —
    each is an isolated key/value space so agents never overwrite each
    other and project facts never leak into agent memory.
  * Values are small strings (≤4000 chars); every entry records who wrote
    it and when. Per-namespace entry cap with oldest-eviction keeps the
    phone storage bounded.
  * Agent performance aggregation: the orchestrator reports every terminal
    task outcome here (bump_agent), so the panel shows REAL per-agent
    counters (done/failed, avg duration, last errors) — never guessed.

Memory never talks to the model and never executes anything.
"""

import json
import os
import re
import threading
import time
from datetime import datetime
from pathlib import Path

import core.config as config

_lock = threading.RLock()
_STORE = config.PROJECT_ROOT / "data" / "memory.json"

_NS_RE = re.compile(r"^(agent:[a-z0-9][a-z0-9_-]{1,31}|project:[A-Za-z0-9][A-Za-z0-9_-]{0,47}|global)$")
_KEY_MAX = 80
_VALUE_MAX = 4000
_NS_ENTRY_CAP = 200
_ERRORS_CAP = 20


class MemoryError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def _empty() -> dict:
    return {"version": 1, "ns": {}, "perf": {}, "errors": {}}


def _load() -> dict:
    try:
        d = json.loads(_STORE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and isinstance(d.get("ns"), dict) else _empty()
    except (OSError, ValueError):
        return _empty()


def _save(mem: dict) -> None:
    _STORE.parent.mkdir(parents=True, exist_ok=True)
    try:
        _STORE.parent.chmod(0o700)
    except OSError:
        pass
    tmp = _STORE.with_name(_STORE.name + ".tmp")
    tmp.write_text(json.dumps(mem, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(_STORE)


def _check_ns(ns: str) -> None:
    if not _NS_RE.match(ns or ""):
        raise MemoryError(400, "فضای نامعتبر (agent:نام یا project:نام یا global)")


def _evict(entries: dict) -> None:
    """Keep the newest _NS_ENTRY_CAP entries per namespace."""
    if len(entries) <= _NS_ENTRY_CAP:
        return
    keep = sorted(entries.items(),
                  key=lambda kv: kv[1].get("ts") or 0,
                  reverse=True)[:_NS_ENTRY_CAP]
    entries.clear()
    entries.update(dict(keep))


# ------------------------------------------------------------- key/value ----

def set_value(ns: str, key: str, value: str, by: str = "panel") -> dict:
    _check_ns(ns)
    key = str(key or "").strip()
    if not key or len(key) > _KEY_MAX:
        raise MemoryError(400, f"کلید لازم است (حداکثر {_KEY_MAX} کاراکتر)")
    value = str(value)
    if len(value) > _VALUE_MAX:
        raise MemoryError(400, f"مقدار حداکثر {_VALUE_MAX} کاراکتر است")
    with _lock:
        mem = _load()
        space = mem["ns"].setdefault(ns, {})
        entry = {"value": value, "ts": time.time(),
                 "by": str(by or "?")[:60]}
        space[key] = entry
        _evict(space)
        _save(mem)
    return {"ns": ns, "key": key, **entry}


def get_value(ns: str, key: str) -> dict | None:
    _check_ns(ns)
    with _lock:
        e = _load()["ns"].get(ns, {}).get(str(key or "").strip())
    return dict(e) if e else None


def delete_value(ns: str, key: str) -> dict:
    _check_ns(ns)
    key = str(key or "").strip()
    with _lock:
        mem = _load()
        space = mem["ns"].get(ns, {})
        if key not in space:
            raise MemoryError(404, "کلید یافت نشد")
        space.pop(key, None)
        if not space:
            mem["ns"].pop(ns, None)
        _save(mem)
    return {"deleted": key, "ns": ns}


def keys(ns: str) -> list[str]:
    _check_ns(ns)
    with _lock:
        return sorted(_load()["ns"].get(ns, {}).keys())


def list_namespaces() -> list[dict]:
    with _lock:
        mem = _load()
        out = []
        for ns, space in sorted(mem["ns"].items()):
            newest = max((e.get("ts") or 0) for e in space.values()) if space else 0
            out.append({"ns": ns, "keys": len(space),
                        "updated": _iso(newest)})
        return out


def namespace_dump(ns: str) -> dict:
    """All entries of one namespace (human-facing ISO timestamps)."""
    _check_ns(ns)
    with _lock:
        space = _load()["ns"].get(ns, {})
    return {k: {**v, "ts": _iso(v.get("ts"))} for k, v in space.items()}


# ----------------------------------------------------- agent performance ----

def bump_agent(agent: str, *, ok: bool, duration_s: float | None = None,
               error: str | None = None, project: str = "") -> dict:
    """Record a REAL terminal task outcome for an agent (called only by the
    orchestrator — never fabricated)."""
    with _lock:
        mem = _load()
        p = mem["perf"].setdefault(agent, {
            "total": 0, "done": 0, "failed": 0,
            "duration_total_s": 0.0, "last_ts": None,
        })
        p["total"] = int(p.get("total") or 0) + 1
        p["done" if ok else "failed"] = int(p["done" if ok else "failed"]) + 1
        if duration_s is not None:
            p["duration_total_s"] = round(
                float(p.get("duration_total_s") or 0) + float(duration_s), 1)
        p["last_ts"] = time.time()
        if not ok and error:
            errs = mem["errors"].setdefault(agent, [])
            errs.insert(0, {"ts": _iso(time.time()),
                            "project": str(project)[:60],
                            "error": str(error)[:300]})
            del errs[_ERRORS_CAP:]
        _save(mem)
        return dict(p)


def agent_report() -> dict:
    """Performance view for the panel: counters + avg duration + last errors."""
    with _lock:
        mem = _load()
    out = {}
    for agent, p in mem["perf"].items():
        total = int(p.get("total") or 0)
        dur = float(p.get("duration_total_s") or 0)
        done = int(p.get("done") or 0)
        out[agent] = {
            "total": total, "done": done, "failed": int(p.get("failed") or 0),
            "avg_duration_s": round(dur / total, 1) if total else None,
            "last_seen": _iso(p.get("last_ts")),
            "errors": mem["errors"].get(agent, [])[:5],
        }
    return out


def reset_agent(agent: str) -> dict:
    """Explicit operator action (panel button) — clears one agent's stats."""
    with _lock:
        mem = _load()
        mem["perf"].pop(agent, None)
        mem["errors"].pop(agent, None)
        _save(mem)
    return {"reset": agent}


def _iso(ts: float | None) -> str | None:
    if not ts:
        return None
    return datetime.fromtimestamp(ts).isoformat(timespec="seconds")
