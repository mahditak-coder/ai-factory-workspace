"""Unified OpenCode permission/form interaction store (real v2.2.6 APIs).

SSE is only one source: pending items are also fetched from the documented
REST endpoints on connect/session switch/reconnect and by a light poll. An item
is removed only after the server confirms a reply.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

import core.config as config
from core import opencode_bridge as bridge

_STORE = config.PROJECT_ROOT / "data" / "oc_interactions.json"
_LOCK = threading.RLock()
TTL_S = 30 * 60


def _load() -> dict:
    try:
        d = json.loads(_STORE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {"items": {}}
    except (OSError, ValueError):
        return {"items": {}}


def _save(data: dict) -> None:
    _STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = _STORE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(_STORE)


def _key(session: str, kind: str, rid: str) -> str:
    return "%s|%s|%s" % (session, kind, rid)


def _prune(data: dict) -> None:
    cutoff = time.time() - TTL_S
    for key, item in list(data["items"].items()):
        if item.get("status") in ("ANSWERED", "REJECTED"):
            continue
        if float(item.get("received") or 0) < cutoff:
            item["status"] = "EXPIRED"


def _form_view(form: dict) -> dict:
    fid = str(form.get("id") or form.get("formID") or "")
    questions = form.get("questions") or form.get("fields") or []
    text = str(form.get("title") or form.get("question") or "")
    options = []
    for q in questions if isinstance(questions, list) else []:
        if not isinstance(q, dict):
            continue
        if not text:
            text = str(q.get("question") or q.get("title") or q.get("label") or "")
        for opt in q.get("options") or []:
            if isinstance(opt, dict):
                value = opt.get("value", opt.get("label", ""))
            else:
                value = opt
            if value not in options:
                options.append(str(value))
        qtype = str(q.get("type") or "")
        if qtype and not text:
            text = qtype
    return {"request_id": fid, "text": text[:800], "options": options[:24],
            "input_type": str(form.get("type") or "form"),
            "raw": form}


def _permission_view(p: dict, session: str) -> dict:
    rid = str(p.get("id") or p.get("requestID") or "")
    resources = p.get("resources")
    return {"request_id": rid, "session_id": session,
            "kind": "permission", "action": str(p.get("action") or "؟"),
            "resource": (", ".join(map(str, resources)) if isinstance(resources, list)
                         else str(p.get("resource") or "")),
            "agent": str(p.get("agent") or ""), "text": str(p.get("description") or ""),
            "options": [], "input_type": "decision", "raw": p}


def record_event(evt: dict, project: str = "") -> dict | None:
    norm = bridge.normalize_event(evt)
    if norm is None or not norm["interaction"]:
        return None
    sid, kind, rid = norm["sessionID"], norm["kind"], norm["requestID"]
    if not rid:
        return None
    with _LOCK:
        data = _load(); _prune(data)
        key = _key(sid, kind, rid)
        existing = data["items"].get(key)
        terminal = ("replied", "cancelled", "rejected")
        if norm["type"].endswith(terminal):
            if existing:
                existing["status"] = "ANSWERED" if "replied" in norm["type"] else "REJECTED"
                existing["updated"] = time.time()
                _save(data)
            return None
        if existing and existing.get("status") == "ANSWERED":
            return existing
        raw = norm["data"]
        item = existing or {"id": key, "kind": kind, "session_id": sid,
                            "project_id": project or norm["projectID"],
                            "request_id": rid, "received": time.time(),
                            "status": "PENDING", "source": "sse"}
        if kind == "permission":
            item.update(_permission_view(raw.get("request") or raw, sid))
        elif kind == "form":
            form = raw.get("form") or raw
            item.update(_form_view(form))
        else:
            item.update({"text": str(raw.get("question") or raw.get("text") or ""),
                         "options": [str(x) for x in raw.get("options") or []],
                         "input_type": str(raw.get("type") or "question")})
        item["event_type"] = norm["type"]
        item["updated"] = time.time()
        item["session_id"] = sid
        data["items"][key] = item
        _save(data)
        return item


def fetch_pending(session: str, project: str = "") -> list[dict]:
    """Read REAL pending lists from OpenCode REST; never assume SSE was complete."""
    out = []
    for kind, path, wrap in (("permission", bridge.PERMISSION_LIST_PATH, _permission_view),
                             ("form", bridge.FORM_LIST_PATH, _form_view)):
        try:
            resp = bridge._request("GET", path.format(session=session), timeout=15)
        except Exception:  # noqa: BLE001 - transient API failure is not success
            continue
        for raw in resp.get("data") or []:
            if not isinstance(raw, dict):
                continue
            view = wrap(raw, session) if kind == "permission" else wrap(raw)
            rid = str(view.get("request_id") or "")
            if not rid:
                continue
            with _LOCK:
                data = _load(); _prune(data)
                key = _key(session, kind, rid)
                item = data["items"].get(key) or {
                    "id": key, "kind": kind, "session_id": session,
                    "project_id": project, "request_id": rid,
                    "received": time.time(), "status": "PENDING", "source": "api"}
                item.update(view)
                item["source"] = "api"
                item["updated"] = time.time()
                data["items"][key] = item
                _save(data)
            out.append(item)
    return out


def pending(project: str | None = None, session: str | None = None) -> list[dict]:
    with _LOCK:
        data = _load(); _prune(data)
        items = [dict(x) for x in data["items"].values()
                 if x.get("status") == "PENDING"]
        _save(data)
    if session:
        items = [x for x in items if x["session_id"] == session]
    if project:
        items = [x for x in items if not x.get("project_id") or
                 x["project_id"] == project]
    return sorted(items, key=lambda x: float(x.get("received") or 0), reverse=True)


def get(item_id: str) -> dict | None:
    with _LOCK:
        return _load()["items"].get(item_id)


def _mark(item_id: str, status: str, evidence: dict) -> dict | None:
    with _LOCK:
        data = _load()
        item = data["items"].get(item_id)
        if item is None:
            return None
        item["status"] = status
        item["updated"] = time.time()
        item["evidence"] = evidence
        _save(data)
        return dict(item)


def reply_permission(item_id: str, decision: str, message: str = "") -> dict:
    item = get(item_id)
    if item is None or item["kind"] != "permission":
        return {"ok": False, "error": "request-not-found"}
    if item.get("status") != "PENDING":
        return {"ok": False, "error": "request-not-pending"}
    try:
        bridge.permission_reply(item["session_id"], item["request_id"],
                                decision, message or None)
    except Exception as exc:  # noqa: BLE001 - never claim success on API error
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:200]}
    return {"ok": True, "item": _mark(item_id, "ANSWERED",
                                      {"decision": decision, "at": time.time()})}


def reply_form(item_id: str, answers: dict) -> dict:
    """Real body validated against v2.2.6: {"answer": {field: value}}."""
    item = get(item_id)
    if item is None or item["kind"] != "form":
        return {"ok": False, "error": "request-not-found"}
    if item.get("status") != "PENDING":
        return {"ok": False, "error": "request-not-pending"}
    if not isinstance(answers, dict) or not answers:
        return {"ok": False, "error": "answer-required"}
    path = bridge.FORM_REPLY_PATH.format(
        session=item["session_id"], form=item["request_id"])
    try:
        bridge._request("POST", path, body={"answer": answers}, timeout=20)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:200]}
    return {"ok": True, "item": _mark(item_id, "ANSWERED",
                                      {"answers": list(answers.keys()),
                                       "at": time.time()})}


def reject_form(item_id: str, reason: str = "") -> dict:
    """No documented form-reject endpoint exists in OpenCode 2.2.6."""
    return {"ok": False, "status": "BLOCKED",
            "error": "form-reject-not-supported-by-this-version"}


def forget_session(session: str) -> None:
    with _LOCK:
        data = _load()
        for key in [k for k, v in data["items"].items()
                    if v.get("session_id") == session]:
            data["items"].pop(key, None)
        _save(data)


def capabilities() -> dict:
    return {"version": "2.2.6", "permission_list": True,
            "permission_reply": True, "form_list": True, "form_reply": True,
            "form_reject": False, "question_events": False,
            "note": "question.* event names do not exist in installed OpenCode; "
                    "interactive questions arrive as form.created"}
