# AF NEXT Phase 5 — Professional Product Quality & Release Gates (شواهد)

## ۱. پایه
HEAD `3878db2`، **۰ commit جدید**، **۱۱۵ تغییر uncommitted**، Core `175/175`، Smart Release `18/18`، AF subset `28/28`، Health `200 / v0.47.0`. Moallem Personal/Cloud و پروژههای مستقل دستنخورده.

## ۲. معماری Quality System (new)
- `core/quality_checks.py` — تحلیلهای خالص و evidence-only؛ **هیچ دستگاه مستقیم به فایلها** — فقط محتوایی که از ToolExecutor آمده است. ده بُعد: functionality، ui_ux، visual، code_architecture، performance، accessibility، security_privacy، media، build_packaging، real_ux.
- `core/quality_gate.py` — Gate مرکزی: شدت `Critical/High/Medium/Low`، وضعیت `PASS/FAIL/BLOCKED/SKIPPED/NOT VERIFIED`، امتیاز وزندار قابل توضیح، و **تصمیم severity-first** (`RELEASE / HOLD / BLOCK RELEASE`)؛ امتیاز بالا نمیتواند Critical را پنهان کند (تست شده: score 41.9 + Critical → BLOCK). پرونده شواهد `quality/quality-report.json` و `quality/release-evidence.json` از طریق `project.write_file` ذخیره میشود. `explicit_decision` فقط High را با تصمیم ثبتشده آزاد میکند و Critical را هرگز.
- `core/orchestrator.py` — `quality_gate(project, engine, do_build)`additive.
- `core/server.py` — مسیر additive `POST/GET /api/quality/gate` (مسیرهای قبلی تغییری نکردند).

**استقلال QA:** تمام ورودیها از ابزارهای مجاز ToolRegistry میآیند: `project.inspect`، `project.read_file`، `tests.run`، `security.scan`، `shell.safe_run` — هرکدام با call_idreal و ToolEvent. Build از EngineAdapterreal. Developer نمیتواند PASS صادر کند؛ Security Reviewer جدا از QA است.

## ۳. معیارهای Engine (Real، اندازهگیری شده)
| Engine | Budget Build | Budget خروجی | منبع عملکردی |
|---|---|---|---|
| Android | 420000ms | 12MB | Build+امضا+`verify_artifacts` (بدون unittest جعلی) |
| Web/SaaS | 180000ms | 5MB | own unittest + contract HTTP |
| Backend/API | 180000ms | 5MB | CRUD contract + own unittest |
| AI/Agent | 180000ms | 5MB | health + /ai.html contract |
| Game 2D | 180000ms | 8MB | Canvas DOM + own unittest |
| Desktop | 180000ms | 8MB | BLOCKED (قرارداد فقط) |

زمانها از `time.monotonic` و `ToolResult.duration_ms` و اندازهها از فایلهایreal گرفته شدند. **RAM/CPU، کمبود منابع و دستگاه ضعیفتر: NOT VERIFIED** (ابزار مجاز اندازهگیری وجود ندارد).

## ۴. Visual QA — صادقانه
Screenshot از طریق `shell.safe_run` تلاش شد؛ **SecurityPolicy`command-not-allowed` صادر کرد** (chromium در allowlist نیست). وضعیت **BLOCKED** ثبت شد و **هیچ Screenshot جعلی/تولیدشدهای استفاده نشد**؛ بررسی پیکسلی (overflow، همپوشانی، فاصلهها، کنتراست واقعی، touch target) **NOT VERIFIED** اعلام شد.
راه امن و مجاز پیشنهادی: اضافه کردن ابزار `preview.screenshot` با argv ثابت، مسیر داخل پروژه و scope اختصاصی که توسط SecurityPolicy تأیید شود — **در Phase 5 پیاده نشد**.
آنچهreal بررسی شد از منبعreal via ToolExecutor: RTL (`dir=rtl`)، متن فارسی، placeholderهای پرنشده، title/h1، viewport موبیل، حالتها، overflow:hidden، زبان سند، برچسبها/aria، فونت، لورم/TODO.

## ۵. سه پروژهreal (پاکسازی شدند)
| پروژه | حالت پاک | ایراد تزریقشده | کشف QA | تصمیم Gate |
|---|---|---|---|---|
| Android `afnext-p5-android-…` | Build امضاشده PASS، بدون Critical | حذف کامل `res/` | `build-failed`Critical + `no-test-coverage` | **BLOCK RELEASE** (score 41.9 نتوانست پنهان کند) |
| Web/SaaS `afnext-p5-web-…` | Build/test PASS، بدون Critical | `{{title}}` + کلید `sk-…`real-pattern | `unfilled-placeholder`High + `security-gate-blocked`Critical + `functional-tests-failed` | **BLOCK RELEASE** |
| Game 2D `afnext-p5-game-…` | Build/test PASS، بدون Critical | حذف دکمه + `lorem ipsum` | `no-main-path` + `untranslated-or-todo`High | **HOLD** → با تصمیم صریح `EX-P5-GAME` → **RELEASE** |

ToolEventreal: Android 15، Web 21، Game 28 — مستقل از SSE. در هر سه پرونده شواهدreal ذخیره شد (sha256، تستهای اجراشده، یافتهها، محدودیتها، تصمیم نهایی).

## ۶. آزمونها و رگرسیون
- Unit P5 **۱۰/۱۰** (شدت، استقلال امتیاز، override،analyzerها، ارزیابیreal).
- E2E **23/23** (سه محصول، حالت پاک + معیوب + override).
- Core **185/185** (179 unittest) — از 175/175 پایه بدون افت؛ Smart Release **18/18**؛ AF suites **58/58**؛ Health **200 / v0.47.0**.
- **صادقانه:** سه اجرای نخست E2E بهعلت اشکال *اسکریپت تست* (ساختار `files.value` در `project.inspect`، کلید `error` و `do_build=False`) شکست خورد؛ اصلاح و مجدداً اجرا شد. هشدار ResourceWarning موجود در `typetests.runner.start` پیشین بود و اصلاح نشد و اصلاح نشد.

## ۷. فایلها
- **جدید:** `core/quality_checks.py`, `core/quality_gate.py`, `core/tests/test_afnext_p5_quality.py`, `docs/test-reports/afnext-p5/REPORT.md`.
- **تغییر (additive):** `core/orchestrator.py`, `core/server.py`.
- HEAD `3878db2`، Commit/Push **هیچ**، uncommitted **۱۱۹** (۱۱۵ پایه + ۴ فایلnew). پروژهها/لاگهای موقت پاک شدند.

## ۸. BLOCKED / NOT VERIFIED / بدهی فنی
- **BLOCKED:** Screenshot پیکسلی توسط SecurityPolicy؛ Desktop بومی (از Phase 4)؛ 3D/Godot/Unity.
- **NOT VERIFIED:** RAM/CPU و رفتار کمبود منابع، تست صفحهخوان، اندازه ناحیه لمس بدون render، کیفیت ادراکی صوت/تصویر، جلسه UX انسانی، مسیر APInew در سرویس در حال اجرا (سرویس عمداً restart نشد؛ فقط compile و Health بررسی شد).
- بدهی: analyzeها مبتنیبر منبع و contractاند، نه pixel/audio real؛ اضافه کردن ابزار screenshot مجاز و اندازهگیری منابع از طریق ابزارهای گونهدشده در آینده.
