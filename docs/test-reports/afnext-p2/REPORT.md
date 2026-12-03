# AF NEXT Phase 2 — Tool Registry & Execution Governance

## Baseline (قبل از تغییر)
HEAD `3878db2`، commitnew 0، uncommitted **101** (34 tracked + 67 untracked)؛ Core **147/147**، Smart Release **18/18**، AF suites **26/26**، Health 200 / v0.47.0.

## معماری قبل ← بعد
| قبل | بعد |
|---|---|
| ابزارهاprاکنده در Core: factory/runner/exporter/security_gate + ابزارهایOpenCode | `core/tool_registry.py`: 8 ToolSpecreal با id/توضیح/ورودی/خروجی/capability/scope/timeout/enabled/validator |
| اجرا بدون لایهٔ حاکمیت واحد | `core/tool_executor.py`: lookup→validate→SecurityPolicy→execute→evidence→ToolEvent |
| ToolEvent وابسته به SSE | `core/tool_events.json` (0600, atomic, 600 رویداد) — مستقل از مرورگر |
| مدل فهرست ثابت ابزار نداشت | `factory.perception_block` فقط کاتالوگ مجاز scope را تزریق میکند |

## SecurityPolicy
مرجع نهایی `boundary.headless_permission` باقی ماند؛ write/shell فقط داخل پروژه و مجاز، `package.export` نیازمندconfirm صریح. هیچ ابزاری بدون policy اجرا نشد.

## ابزارهای مهاجرتکرده (8)
`project.inspect`, `project.read_file`, `project.write_file`, `shell.safe_run`, `tests.run`, `security.scan`, `package.export`, `android.build` —全部Adapter روی ماژولهای موجود، بدون تغییر رفتار.

## آزمونreal (11/11)
ثبت/بازیابی، اعتبارسنجی ورودی، اجرایreal read/shell/tests/security، جلوگیری از export بدونconfirm، خطایrealread،duplicate call، لغوreal (پس از رفع نقصsignal)، ToolEvent پایدار در headless.
Unit 8/8 + Gateway 6/6 + Core **161/161** + Smart Release **18/18** + AF suites **34/34** + Health 200.
نقصد.real کشف و اصلاح شد: `cancel()` ابتدا فقط رویداد مینوشت و اجرای درحالانجام را signal نمیکرد — اکنون Eventreal به thread ارسال میشود.

## باقیمانده / NOT VERIFIED
- ابزارهای内置 OpenCode (write/edit/glob/shell در سمت مدل) هنوز از طریق ModelGateway اجرا میشوند؛ زیرساخت Registry فعلی فقط ابزارهای Factory Core را پوشش میدهد (مسیر سازگاری فعلی حفظ شد).
- جایگزینی کامل OpenCode ابزارها با Registry **NOT VERIFIED**.
- موتورهایnew (Godot/Unity/iOS/Desktop) در Phase 2 ساخته نشدند.

## فایلها
جدید: `core/tool_registry.py`, `core/tool_executor.py`, `core/tool_events.py`, `core/tests/test_afnext_p2_registry.py`, `docs/test-reports/afnext-p2/REPORT.md`. تغییر: `core/factory.py`.
HEAD بدون تغییر، commitnew 0، uncommitted 105، Moallem Personal/Cloud untouched.
