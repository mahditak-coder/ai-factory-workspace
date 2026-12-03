"""registry — کشف و ثبت موتورهای تولید (افزونه‌پذیر: موتور جدید = یک ماژول + یک خط).

هیچ موتور دیگری اینجا تعریف نمی‌شود تا هسته دست‌نخورده بماند؛ افزودن موتور وب/
WordPress/… بعداً فقط یک import + یک ورودی در ENGINE_REGISTRY است.
"""

from typing import Dict, Type


class EngineError(Exception):
    def __init__(self, status: int, message: str, findings: list | None = None):
        super().__init__(message)
        self.status = status
        self.message = message
        # AF-50 — structured build failures (file/line/kind/message) for the
        # agent's repair loop. Additive: existing callers are unchanged.
        self.findings = findings or []


ENGINE_REGISTRY: Dict[str, Type] = {}   # type_id -> engine class (فرمت ساده و افزونه‌پذیر)
ALIASES: Dict[str, str] = {}   # alias type_id -> canonical type_id


def register(cls) -> Type:
    """دکوراتور ثبت موتور بر اساس type_id (با نامهای مستعار اختیاری)."""
    ENGINE_REGISTRY[cls.type_id] = cls
    for alias in tuple(getattr(cls, "aliases", ())):
        ALIASES[alias] = cls.type_id
    return cls


def resolve_type(type_id: str) -> str:
    return ALIASES.get(type_id, type_id)


def get_engine(type_id: str):
    cls = ENGINE_REGISTRY.get(resolve_type(type_id))
    if cls is None:
        raise EngineError(404, f"موتوری برای نوع «{type_id}» ثبت نشده است")
    return cls()


def list_engines() -> list[dict]:
    out = []
    for tid, cls in ENGINE_REGISTRY.items():
        eng = cls()
        try:
            av = eng.available()
        except Exception as exc:  # noqa: BLE001 — گزارش صادقانه، نه کرش
            av = {"ok": False, "tools": {}, "notes": [f"خطای بررسی: {exc}"]}
        out.append({"id": eng.id, "type_id": tid, "label": eng.label,
                    "available": bool(av.get("ok")), "notes": av.get("notes", []),
                    "modes": getattr(eng, "supported_modes", [])})
    return out


def select_engine(type_id: str) -> tuple[object, dict]:
    """Select by product type and verify REAL environment readiness."""
    eng = get_engine(type_id)
    av = eng.available()
    if not av.get("ok"):
        raise EngineError(503, "موتور «%s» در این محیط آماده نیست: %s" % (
            type_id, ", ".join(av.get("notes") or []) or "ابزار غایب"))
    return eng, av
