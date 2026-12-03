# Professional Human-Gated Specialist Workflow — شواهدreal

## ۱. وضعیت پایه
HEAD `3878db2`، ۰ commitnew، **۱۱۹ تغییر uncommitted**، Core `185/185`، SR `18/18`، Health `200/v0.47.0`. Moallem Personal/Cloud و تمام پروژههای مستقل untouched. هیچ Reset/Stash/Clean/Commit/Push انجام نشد.

## ۲. معماری (کاملاً additive)
- `core/specialists.py` — ۱۵ نقش workflowجدید (EXTRA_ROLES) بدون تغییر ۹ نقش موجود؛ ArtifactSpec شامل `svg`real.
- `core/workflow_roles.py` — DAGreal: بازی **۱۳ مرحله** (Product Director → Game Designer → Art Director → Character Artist → Environment Artist → UI/UX → 2.5D Technical Artist → Animator → Audio → Game Developer → QA → Security → Release) و DAG متناسب Web، Android، AI و API.
- `core/workflow.py` — ماشین وضعیت پایدار در `data/workflow_state.json` (atomic tmp+replace، `0600`، RLock): شناسه ثابت Workflow/Stage/Approval، نسخهها و sha256،History، سؤال/گزینه/پاسخ، توکن اجرای idempotent، قفل تکمرحلهای،باطل شدن خودکار تأیید در صورت تغییر Artifact. وضعیتها: `RUNNING / AWAITING_USER_REVIEW / AWAITING_USER_ANSWER / REJECTED / COMPLETED / FAILED`.
- `core/workflow_executor.py` — اجرای پیشفرض: اسناد/کد از طریق **Specialist System + ModelGateway**؛ SVGreal و WAVreal از طریق ToolExecutor.
- `core/tool_registry.py` + `core/tool_executor.py` — ابزار مجازnew `media.generate_wav` (scope `media:write`) producing real PCM WAV via stdlib، با همان بررسی مسیر امنیتی.
- `core/server.py` — مسیرهای additive: `GET /api/workflow/state|artifact|events` و `POST /api/workflow/start|run|approve|reject|revise|ask|answer`؛ سرویس درحالاجرا restart نشد.
- `dashboard/workflow.html|js|css` — Workspace موبایلمحور: Timeline، متخصصactive، Artifactreal (تصویر با قابلیت بزرگنمایی، پخشکننده صدا، سند/کد، بیتها)، نسخهها، سؤال با گزینهها، دکمه تأیید/رد/اصلاح، History، توقف و دلیل آن، SSE + poll fallback. **هیچ Auto-approve و Timeout وجود ندارد.**

## ۳. شواهدreal (E2E بر روی سرور موقت 8591؛ سرویس 8580 دستنخورده)
**34/34 PASS** در ۱۴ سناریو: DAG 13 مرحلهای، توقف قبل از تأیید، اجرای دقیقاً یکبار مرحله بعد، سؤال+پاسخ پایدار، رد و اصلاح (v1 حفظ و v2new)، تأیید فقط نسخه جاری، SVGreal (592B، `<svg`)، WAVreal (52964B، `RIFF`) و پخش از طریق endpoint، Refresh همان وضعیت، reconnect SSE بدون ToolEvent اضافی (11 events قبل/بعد)، token replay idempotent، وابستگی تأییدنشده مسدود، تغییر Artifact → باطل شدن تأیید + REVISION، ToolEventها با decision=`once`.
همچنین **یک مرحلهreal ModelGateway** (`product-architect`) با executor پیشفرض اجرا و Artifact `spec/product-brief.md` با sha256real تولید و به `AWAITING_USER_REVIEW` متوقف شد.
Unit **۹/۹** شامل: دو اجرای همزمان → فقط یکی PASS، خطای Tool → FAIL نه PASS، کار عادی بدون درخواست مجوز اضافی.

## ۴. نتایج و محدودیتها
- **PASS:** ساخت/نمایش Artifactreal تصویر، صدا، سند؛ gate انسانی؛ پایداری سؤال/تأیید؛ جلوگیری اجرای تکراری و همزمان؛ باطل شدن نسخه تغییریافته؛ ToolEvent.
- **BLOCKED:** Screenshot بصری UI توسط SecurityPolicy (`chromium` در allowlist shell نیست) — تصویر جعلی استفاده نشد.
- **NOT VERIFIED:** بازبینی بصری کلیک/zoom توسط انسان یا مرورگر headless؛ گوش دادن انسانی به WAV (فقط بایتها/هدر real بررسی شد)؛ اجرای کامل ۱۳ مرحله با مدلreal (فقط یک مرحلهreal اثبات شد؛ بقیه E2E با producer تعیینپذیر و ابزارهایreal governed)؛ مسیر APInew روی سرویس 8580 تا restart.
- کیفیت هنری SVG و موسیقی سنتز شده صریحاً NOT VERIFIED است (فایلreal است،و نه اثر هنری حرفهای).

## ۵. رگرسیون
Core **194/194** (188 unittest) — بدون افت؛ Smart Release **18/18**؛ AF suites **67/67**؛ Health `200/v0.47.0`.
پروژهها و لاگهای موقت پاک شدند؛ `data/workflow_state.json` به حالت خالی بازگردانده شد.

## ۶. فایلها
جدید: `core/workflow.py`, `core/workflow_roles.py`, `core/workflow_executor.py`, `core/tests/test_workflow_gate.py`, `dashboard/workflow.html`, `dashboard/workflow.js`, `dashboard/workflow.css`, `docs/test-reports/studio-workflow/REPORT.md`.
تغییر additive: `core/specialists.py`, `core/tool_registry.py`, `core/tool_executor.py`, `core/server.py`, `dashboard/index.html`, `dashboard/workspace.html`.
HEAD `3878db2`، commitnew ۰، uncommitted **۱۲۷**.
