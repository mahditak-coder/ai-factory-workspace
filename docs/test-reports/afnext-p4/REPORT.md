# AF NEXT Phase 4 — Specialized Product Engines (شواهد واقعی)

## ۱. پایه (پیش از تغییر)
- HEAD `3878db2`، commit جدید **۰**، **۱۱۰ تغییر uncommitted** (۳۴ M، ۷۶ ??).
- Core `168/168`، Smart Release `18/18`، AF suites `41/41`، Health `200 / v0.47.0`.
- Moallem Personal / Cloud و پروژههای مستقل دست نخوردهاند.

## ۲. Discovery محیط واقعی (RW فقط — نصب و تغییری نشد)
معماری `aarch64`، RAM کل `5500MB` /_available `~1056MB` (`/proc/meminfo`).

| ابزار | وضعیت | نسخه واقعی |
|---|---|---|
| python3 / node / npm | AVAILABLE | 3.14.10 / v24.22.2 / 12.2.2 |
| java / javac | AVAILABLE | OpenJDK 21.0.13 |
| aapt2 / d8 / apksigner / keytool | AVAILABLE | 2.20-android-16 / 9.2.4-dev / 0.9 / KeyTool |
| android.jar / bundletool.jar | AVAILABLE | API 35 / jar محلی |
| gradle / adb | AVAILABLE | Gradle / ADB 1.0.41 |
| chromium-browser / chromedriver | AVAILABLE | 156.0.8078.79 |
| ffmpeg | AVAILABLE | 9.0.2 |
| zipalign / bundletool (binary) | MISSING | — (APK توسط موتور اندروید بدون آنها ساخته شد) |
| godot | BLOCKED | نصب نشده؛ قابلیت اجرا در Termux NOT VERIFIED؛ نصب نشد |
| unity / mono | BLOCKED | Editor/licence دسکتاپ، مسیر headless وجود ندارد |
| electron / tauri / flutter | BLOCKED | SDK/toolchain نصب نشده؛ بستهبندی بومی aarch64 Termux ناموجود |
| swift / xcodebuild | BLOCKED | نیازمند macOS + Xcode |

وضعیت `INSTALLABLE` در واژهنامه وجود دارد، ولی **هیچ فناورهای بدون پروب نصب واقعی بدان ارتقا داده نشد**؛ نصب سنگین (Unity/Godot/Flutter/…) نیازمند اجازة صریح کاربر است و انجام نشد.

## ۳. معماریnew
- `core/engine_discovery.py` — کشف real-only با واژهنامه `AVAILABLE / INSTALLABLE / BLOCKED / NOT VERIFIED` و نسخههای واقعی.
- `core/engine_catalog.py` — **شش قرارداد کامل** (نوع محصول، قابلیتها، محدودیتها، ابزارها، ساختار، Build، Preview، Test، خروجی، معیار موفقیت). تمام فیلدها `tuple`اند (باگ تکعضوی بدون کاما بود و با unit تست گیر شد).
- `core/engine_selection.py` — رتبهبندی براساس **نیاز محصول + قابلیت واقعی محیط + کیفیت**، نه صرفاً «هرچه نصب است». هدف 3D/Godot صریحاً `BLOCKED` میشود و 2D HTML5 بهعنوان 3D جا زده نمیشود.
- `core/engine_adapter.py` — Adapter برای هر شش موتور؛ `AndroidEngineAdapter` همان موتورreal قدیمی (بدون افت)؛ چهار موتور دیگر پوششدهندة مسیر اثباتشدة factory test/build/export؛ `desktop` build **و** package هر دو `BLOCKED` و بدون خروجی جعلی. `supported()` اکنون capability-aware است.
- `core/agent_collaboration.py` — Product/Software Architect هنگام اجرا **پیشنهاد موتور مبتنیبر قابلیت** دریافت میکنند (`engine_advice`)؛ ModelGateway، ToolRegistry/Executor و SecurityPolicy دستنخورده.

## ۴. اجرایreal (پروژههای موقت،全部 حذف شدند)
هر فایل پروژه از طریق `project.write_file` در **ToolExecutor** نوشته شد و ToolEventreal ثبت گردید؛ تمام verdictها از اجرای واقعی test/build/export/امضا آمدند، نه از ادعا.

| موتور | پروژه موقت | نتیجه |
|---|---|---|
| **Android** | `afnext-p4-android-…` | **12/12 PASS**: detect/validate → aapt2→javac→d8→امضا → `verify_artifacts` (signed=true, sign_verified=true, badging package/version/target_sdk=35) → delivery (`app-release.apk` 16785B + release.json + MANIFEST.sha256). تست منفی: validate رد شد و build `FAIL` (بدون PASS ساختگی). |
| **Web/SaaS** | `afnext-p4-web_saas-…` | **9/9 PASS**: بوت static + `check_static` + unittest پروژه → ZIP واقعی → QA مستقل. |
| **Backend/API** | `afnext-p4-backend_api-…` | **9/9 PASS**: سرور real با `/api/health` و CRUD کامل `/api/items` (201/200/400/404/204) + قرارداد typetest + unittest. |
| **AI/Agent** | `afnext-p4-ai_agent-…` | **9/9 PASS**: `/api/health` + `/ai.html` + قرارداد real + ZIP. |
| **Game (2D)** | `afnext-p4-game-…` | **8/8 PASS**: HTML5/Canvas real render و previewrunning + DOM contract + unittest + 3D صریحاً BLOCKED. |

**QA مستقل:** `tests.run` و `security.scan` از طریق ToolExecutor اجرا و ToolEventreal با call_id ثبت شد (decision=`once`)؛ نتایج توسعهدهنده مبنا قرار نگرفت.
**Screenshot:** `shell.safe_run` توسط **SecurityPolicy** رد شد (`command-not-allowed`)؛ وضعیت **BLOCKED** ثبت شد و **هیچ فایل تصویری جعلی ساخته نشد**. شواهد بصری جایگزین: preview واقعی روی پورت + DOM contract test + ToolEventها.

**Godot جدی ارزیابی شد:** باینری وجود ندارد، مسیر headless اثبات نشده، نصب بدون اجازه انجام نشد → BLOCKED. 3D-native (**Godot/Unity**) BLOCKED است و HTML5/Canvas فقط تنها مسیر *قابل اجرا* برای 2D معرفی شد، نه تنها راهحل ممکن محصول.

## ۵. آزمونها و رگرسیون
- Unit P4 **۷/۷** (قرارداد شش موتور، tuple-typeها، discovery، selection، 3D، desktop بدون artifact، مشاوره معماران).
- E2E: factory **27/27**، Android **12/12**، Game **8/8**.
- Core **175/175** (169 unittest)، Smart Release **18/18**، AF suites **48/48**، Health **200 / v0.47.0** — بدون افت نسبت به پایه.
- **صادقانه:** سه اجرای نخست E2E بهعلت اشکال *خود اسکریپت تست* (call_id تکراری، بررسی `supported` قبل از نوشتن فایلها، و تکعضوی بدون کاما) شکست خورد؛ همگی اصلاح و مجدداً اجرا شدند — پنهان نشد.

## ۶. فایلها
- **جدید:** `core/engine_discovery.py`, `core/engine_catalog.py`, `core/engine_selection.py`, `core/tests/test_afnext_p4_engines.py`, `docs/test-reports/afnext-p4/REPORT.md`.
- **تغییر:** `core/engine_adapter.py`, `core/agent_collaboration.py` (اضافی، additive).
- HEAD `3878db2`، Commit/Push **هیچ**، uncommitted **۱۱۵** (۱۱۰ پایه + ۵ فایلnew P4 شامل همین report). پروژهها/ZIPها/لاگهای موقت پاک شدند.

## ۷. BLOCKED / NOT VERIFIED / بدهی فنی
- **BLOCKED:** Godot، Unity، Electron، Tauri، Flutter، Swift/Xcode، 3D-native Game، Desktop بومی، Chromium screenshot از طریق SecurityPolicy.
- **NOT VERIFIED:** نصبپذیریreal Godot/Flutter در Termux، بستهبندی دسکتاپ، PWA offline کامل، و جایگزینی ابزارهای سمت OpenCode با ToolRegistry.
- بدهی: موتورهای factory-backedwrapper مسیر اثباتشدهاند، موتور بومی مستقل جدیدی ساخته نشد (صادقانه)؛ اجرای موازیreal موتورها و نصب امن با اجازة کاربر در Phase آینده.
