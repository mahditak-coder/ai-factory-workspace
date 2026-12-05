"""Phase 2 — real Discovery: interview, contradictions, spec and approval gate."""
from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from pathlib import Path

import core.config as config
_STORE = config.PROJECT_ROOT / "data" / "discovery.json"

FIELDS = ("goal", "audience", "problem", "features", "style", "platform",
          "budget", "offline", "acceptance", "out_of_scope")
QUESTION_BANK = {
    "goal": "محصول دقیقاً چه مشکلهای را حل میکند؟",
    "audience": "مخاطب اصلی کیست؟",
    "problem": "بزرگترین درد کاربر چیست؟",
    "features": "سه قابلیت اصلی که حتماً باید وجود داشته باشند کداماند؟",
    "style": "سبک بصری و زبان رابط چگونه باشد؟",
    "platform": "پلتفرم هدف چیست (اندروید، وب، هر دو)؟",
    "budget": "محدودیت هزینه و سهمیه چیست؟",
    "offline": "آیا عملکرد آفلاین لازم است؟",
    "acceptance": "معیار پذیرش نهایی شما چیست؟",
    "out_of_scope": "چه چیزی خارج از محدوده است؟",
}


def _load() -> dict:
    try:
        d = json.loads(_STORE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {"sessions": {}}
    except (OSError, ValueError):
        return {"sessions": {}}


def _save(data: dict) -> None:
    _STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = _STORE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(_STORE)


def start(project: str, idea: str) -> dict:
    rec = {"id": "disc-" + uuid.uuid4().hex[:10], "project": project,
           "idea": str(idea or "")[:4000], "answers": {}, "asked": [],
           "history": [], "spec": None, "approval": None, "at": time.time()}
    data = _load(); data["sessions"][project] = rec; _save(data)
    return rec


def contradictions(answers: dict) -> list[dict]:
    out = []
    text = json.dumps(answers, ensure_ascii=False).lower()
    if "رایگان" in text and ("پولی" in text or "پرداخت" in text):
        out.append({"id": "C1", "issue": "رایگان بودن با پرداخت تناقض دارد",
                    "resolution": "مشخص کنید کدام بخش رایگان و کدام اختیاری است"})
    if "آفلاین" in text and ("آنلاین" in text or "سرور" in text):
        out.append({"id": "C2", "issue": "آفلاین و اتصال اجباری تناقض دارد",
                    "resolution": "گیمپلی آفلاین و خرید اختیاری آنلاین را جدا کنید"})
    if "اندروید" in text and "وب" in text and "فقط" in text:
        out.append({"id": "C3", "issue": "پلتفرم واحد و چند پلتفرم تناقض دارد",
                    "resolution": "پلتفرم اولویتمدار را مشخص کنید"})
    return out


def next_question(project: str) -> dict | None:
    data = _load(); rec = data["sessions"].get(project)
    if rec is None:
        return None
    missing = [k for k in FIELDS if not str(rec["answers"].get(k) or "").strip()
               and k not in rec["asked"]]
    if not missing:
        return None
    key = missing[0]
    rec["asked"].append(key)
    rec["history"].append({"at": time.time(), "event": "asked", "field": key})
    _save(data)
    return {"field": key, "question": QUESTION_BANK[key],
            "asked_count": len(rec["asked"])}


def answer(project: str, field: str, value: str) -> dict:
    data = _load(); rec = data["sessions"].get(project)
    if rec is None:
        raise KeyError("discovery-not-started")
    if field not in FIELDS:
        raise ValueError("unknown-field:" + field)
    rec["answers"][field] = str(value)[:2000]
    rec["history"].append({"at": time.time(), "event": "answered",
                           "field": field})
    _save(data)
    return {"ok": True, "field": field, "recorded": True}


def spec(project: str) -> dict:
    data = _load(); rec = data["sessions"].get(project)
    if rec is None:
        raise KeyError("discovery-not-started")
    a = rec["answers"]
    missing = [k for k in FIELDS if not str(a.get(k) or "").strip()]
    spec_obj = {
        "product": project, "goal": a.get("goal") or rec["idea"],
        "audience": a.get("audience", ""), "problem": a.get("problem", ""),
        "features": [x.strip() for x in str(a.get("features") or "").split(",")
                     if x.strip()],
        "expected_experience": a.get("style", ""),
        "visual_style": a.get("style", ""),
        "constraints": {"budget": a.get("budget", ""),
                        "offline": a.get("offline", "")},
        "technology": a.get("platform", ""),
        "risks": contradictions(a),
        "acceptance": a.get("acceptance", ""),
        "out_of_scope": a.get("out_of_scope", ""),
        "complete": not missing, "missing": missing,
    }
    raw = json.dumps(spec_obj, ensure_ascii=False, sort_keys=True).encode()
    spec_obj["sha256"] = hashlib.sha256(raw).hexdigest()
    rec["spec"] = spec_obj; _save(data)
    return spec_obj


def approve(project: str, approver: str, reason: str = "") -> dict:
    if not approver.strip():
        raise ValueError("approver-required")
    data = _load(); rec = data["sessions"].get(project)
    if rec is None or rec.get("spec") is None:
        raise ValueError("spec-missing")
    s = rec["spec"]
    if not s.get("complete"):
        raise ValueError("spec-incomplete:" + ",".join(s["missing"]))
    conflicts = contradictions(rec["answers"])
    if conflicts:
        raise ValueError("unresolved-contradictions:" +
                         ",".join(c["id"] for c in conflicts))
    approval = {"project": project, "approver": approver[:80],
                "reason": reason[:300], "spec_sha256": s["sha256"],
                "at": time.time(), "revoked": False}
    rec["approval"] = approval
    rec["history"].append({"at": time.time(), "event": "approved",
                           "sha256": s["sha256"]})
    _save(data)
    return approval


def is_approved(project: str, spec_sha256: str = "") -> bool:
    rec = _load()["sessions"].get(project)
    if not rec or not rec.get("approval") or rec["approval"].get("revoked"):
        return False
    if spec_sha256 and rec["approval"]["spec_sha256"] != spec_sha256:
        return False
    return True


def revoke(project: str, reason: str) -> dict:
    data = _load(); rec = data["sessions"].get(project)
    if rec is None or not rec.get("approval"):
        raise ValueError("approval-missing")
    rec["approval"]["revoked"] = True
    rec["approval"]["revoked_reason"] = str(reason)[:300]
    rec["history"].append({"at": time.time(), "event": "approval-revoked"})
    _save(data)
    return rec["approval"]


def next_field(project: str) -> str | None:
    """Peek at the next unanswered field without mutating session state."""
    rec = _load()["sessions"].get(project)
    if rec is None:
        return None
    for key in FIELDS:
        if not str(rec["answers"].get(key) or "").strip() and key not in rec["asked"]:
            return key
    return None


def status(project: str) -> dict:
    rec = _load()["sessions"].get(project)
    if rec is None:
        return {"project": project, "started": False, "approved": False,
                "next_field": None}
    return {"project": project, "started": True, "answers": rec["answers"],
            "asked": rec["asked"], "next_field": next_field(project),
            "contradictions": contradictions(rec["answers"]),
            "spec": rec["spec"], "approval": rec["approval"],
            "approved": is_approved(project)}
