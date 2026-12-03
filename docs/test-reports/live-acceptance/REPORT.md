# Live Integration & Human Workflow Acceptance — شواهد

## ۱. حفاظت و سرویس اصلی
پایه: HEAD `3878db2`، ۰ commitnew، **۱۲۷ uncommitted**، Moallem Personal/Cloud untouched.
سرویس 8580: PID 30020 → پس از restartهای مکرر با `scripts/ai-factory-start`، PID فعلی **30119**، Health `200/v0.47.0`، OpenCode `2.2.6` (PID 30202، `127.0.0.1:4556`)running. قبل از هر restart هش `data/*.json` ثبت و post برابر بود. امنیت Git ۱۰۰٪ حفظ شد. هیچ Reset/Stash/Clean/Commit/Push نبود.

## ۲. routeها و Workspace واقعی
`GET /api/workflow/state` → `200`، `POST start/run/approve/reject/revise/ask/answer/goal/retry` → `200`، `GET /api/workflow/artifact` → بایتreal (MD/SVG/WAV)، `GET /api/workflow/events` → first frame حاوی state. `workflow.html/js/css` → `200`.
**BLOCKED:** Screenshot/مرورگرreal توسط SecurityPolicy (`chromium` در allowlist shell نیست) — دور زده نشد. راه امن: ابزار `preview.screenshot` با argv ثابت، مسیر داخل پروژه و scope تاییدشده توسط SecurityPolicy. در نتیجه چیدمان موبایل، RTL، اسکرول، اندازه دکمهها، zoom تصویر و کلیکها **NOT VERIFIED** هستند ( markup/css/js وجود دارد و node --check PASS است).

## ۳. زنجیرهreal متخصصها (مدل واقعی — بدون Mock)
پروژه موقت `afaccept-1795683260`، Workflow `wf-2cb419bb6cf3`، DAG 13 مرحلهای.

| مرحله | وضعیت | Artifactreal | نسخهها / sha واپسین |
|---|---|---|---|
| Product Director | **APPROVED** (پس از 2 رد+اصلاحreal کاربر) | `spec/product-brief.md` | 3 نسخه، v3=`addccc2f7e8e57dc` |
| Game Designer | **APPROVED** (پس از 4 رد+اصلاحreal) | `spec/game-design.md` | 5 نسخه، v5=`78b7432fa56f37df` |
| Art Director | **AWAITING_USER_REVIEW** | `spec/art-direction.md` | 2 نسخه، v2=`c837b30a21fa2001` |
| Character Artist / Environment Artist | **BLOCKED** | — | توقف صریح کاربر |

همه مراحل توسط ModelGateway + Specialist Systemreal اجرا شدند (زمانها: 119s، 85s، 72s، 113s، 156s، 108s، 50s، 304s، 95s). هر بار فقط پس از Approval صریح کاربر مرحله بعد شروع شد؛ تکثیر Approval و اجرای مکرر token مسدود است. تمام رد/اصلاحها توسط کاربر واقعی ثبت شدند، نه جعلی.

**صادقانه:** تلاش GDD v4 ابتدا **FAIL** شد چون مدل فایل را با ابزار自己的 OpenCode نوشت و تحویل governedsده نداشت — PASS جعلی صادر نشد؛ از مسیر `retry_failed` با همان متخصصreal مجدداً اجرا و v4生产 شد. سپس کاربر خواست نشانگر `===FILE` حذف شود → v5 دقیقاً فقط همان خط+خط خالی حذف شد (diff تأیید).

## ۴. اصلاحاتreal مشاهدهشده (همه additive + تستهدفمند)
- `POST /api/workflow/goal` + `workflow.set_goal`: هدف اصلاحشده کاربر برای متخصصان بعدی پایدار بماند.
- ذخیره کامل یادداشت اصلاح (۴۰۰۰ کاراکتر) + ارسال آن به ModelGateway + نمایش در Workspace (`state().stages[].note` و JS).
- `POST /api/workflow/retry` + `workflow.retry_failed`: بازیابی از FAIL واقعی بدون تبدیل آن به PASS.
- `agent_collaboration._strip_fence`: نشانگر `===FILE` بهعنوان متن Artifact ذخیره نشود.
- تستها: workflow gate **12/12**، P3 specialists **8/8** — بدون حذف تست ناموفق.

## ۵. رگرسیون
Core **198/198** (192 unittest)، Smart Release **18/18**، AF suites **71/71**، Health `200/v0.47.0`.

## ۶. وضعیتها
PASS: سرویسmain، routeها، پایداری بعد از restart/refresh، Approvalreal، رد/اصلاح و نسخهها، Artifactreal مدل، retry صادق، رگرسیون.
BLOCKED: Screenshot/UIreal (SecurityPolicy)، Character/Environment Artist (توقف کاربر)، تصویرسازی حرفهای گواش/PNG و Unity 6/Godotreal (ابزار موجود نیست؛ Art Direction صریحاً BLOCKED ثبت کرد)، Android Build.
NOT VERIFIED: چیدمان موبایل و تعاملات UI، خروجی ۵ متخصص کامل، امکانسنجیreal موتور بازی، GPT-based art.

## ۷. Git
HEAD `3878db2`، commitnew ۰، uncommitted **۱۲۸** (۱۲۷ پیشین + همین report). پروژه آزمایشی و workflowstate عمداً حفظ شدند تا کاربر بتواند در Workspace بررسی و تصمیم دهد.
