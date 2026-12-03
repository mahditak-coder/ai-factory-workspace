# AF NEXT Phase 3 — Specialist Agent System (شواهد)

## معماری
- `core/specialists.py` — 9 نقشreal با قرارداد مستقل: ورودی، مسئولیت، scope ابزاری، ArtifactSpec (مسیر/فرمت/بخشهای اجباری) و معیار پذیرش؛ DAG وابستگی + `parallel_groups` (فقط کارهای مستقل موازی).
- `core/agent_collaboration.py` — اجرایreal نقشها از طریق ModelGateway، نوشتن خروجیها از طریق ToolRegistry/ToolExecutor (`project.write_file`)، نسخهبندی و sha256، `can_start`brای جلوگیری از شروع زودهنگام، `handoff`، `conflicts/decide`، QA مستقل با اجرایreal ابزارها.
- `core/orchestrator.py` — `specialist_plan(project, goal, product_type)`additive، بدون تغییر مسیر generate/pipeline.

## زنجیرهreal (پروژه موقت `afnext-p3-1795662675`)
全部 ۹ نقش PASS با فایل واقعی:
product-brief.md, architecture.md, design-spec.md, wireframe.html, game-design.md, art-direction.md, asset-manifest.json, audio-spec.md, src/game.py, test-report.md, security-report.md.
- QA مستقل: `tests.run` PASS + `security.scan` PASS با call_idreal (`qa-tests-run-…`, `qa-security-scan-…`) — نه بر اساس ادعای developer.
- 13 ToolEventreal (decision=once، status=PASS) مستقل از SSE.
- Visual Artist فقط داراییreal (`wireframe.html`) را فهرست کرد؛ Audio Designer صریحاً اعلام کرد فایل صوتیreal موجود نیست (NOT VERIFIED، بدون جعل).
- `src/game.py`real توسط عامل نوشته و تستrealآن PASS شد.

## آزمونها
Unit 7/7 قراردادها/وابستگیها/نسخهها/تضاد؛ real chain 9/9 + QA + Security PASS؛ Core **168/168**، Smart Release **18/18**، AF suites **41/41**، Health 200.
نکات صادقانه: نخستین اجرای زنجیرهبهعلت سقف ۹۰۰ثانیهایHarnesspost از QA متوقف شد؛ مرحله امنیتreal جداگانه اجرا و PASS شد. یک تست Unitpost از آلودگی fixture شکست و با ایزولیشن اصلاح شد — پنهان نشد.

## محدودیتها / بدهی فنی
- Memory/Freshessing sequentmodelturnها slow است (≈15 دقیقه برای ۹ نقش)؛ needs parallel execution در آینده.
- جایگزینی ابزارهای سمت مدل OpenCode با ToolRegistry کامل نشده (NOT VERIFIED).
- موتورهای Godot/Unity/iOS/Desktop خارج از Phase 3 ساخته نشدند.
- تحویل واقعی صوتی/تصویری پیچیدهوجود ندارد؛ فقط مشخصات و داراییreal فعلی.

## فایلها
جدید: `core/specialists.py`, `core/agent_collaboration.py`, `core/tests/test_afnext_p3_specialists.py`, `docs/test-reports/afnext-p3/REPORT.md`. تغییر: `core/orchestrator.py`.
HEAD `3878db2`، commitnew 0، uncommitted 109، Moallem Personal/Cloud untouched، پروژه و عامل موقت حذف شدند.
