# R3 — استانداردسازی انتشار و تحویل مستقل محصولات — 2026-11-11

## نتیجهٔ یک‌نگاهی
- سوئیت پذیرش `scripts/ai-factory-test-r3-1`: **۷۹/۷۹ ALL GREEN** (exit=0)
- رگرسیون داخل همان اجرا: `p10-1` (۲۱/۲۱ + باتری ۱۱ سوئیت p5..p8) و `r2-1` (۲۹/۲۹) — هر دو exit=0
- **۱۰ بستهٔ انتشار مستقل** برای هر ۱۰ نوع، از محصولات واقعی موجود + یک محصول واقعی جدید مدل‌ساخته برای fullstack-python

## خط لولهٔ انتشار (جدید)
`core/release.py` → `POST /api/factory/release` (زیر گیت پنل؛ 401 بدون احراز) → دکمهٔ «🚀 بستهٔ انتشار مستقل» در داشبورد (تب خروجی):
1. **تشخیص خودکار فناوری** از سورس واقعی: AST ایمپورت‌ها منهای stdlib/لوکال + requirements.txt + package.json؛ env-varهای واقعی خوانده‌شده (PORT، AI_FACTORY_PORT، AI_FACTORY_DB، …)
2. **پاک‌سازی**: meta.json (ثبت داخلی کارخانه)، tests/ و test_*.py (آزمایشی)، *.db/*.sqlite (دادهٔ ران‌تایم/هش‌ها)، secrets، __pycache__/*.pyc، opencode.json — روی استثناهای exporter موجود
3. **تولید**: `release.json` (نسخهٔ 1.0.0 + build stamp + نوع + deps + env + فهرست فایل‌ها)، `README.md` (راهنمای اجرا/استقرار/پیکربندی متناسب نوع؛ README اصلی محصول زیرش حفظ می‌شود)، `run.sh` + `run.bat`
4. **نمونه‌سازی دو شکلی میزبانی**: static-web (هر هاست استاتیک؛ entry=index.html) و python-server (اجرا با env؛ entry=server.py) + node-server در تشخیص (محصول node وجود ندارد → آزمایش‌نشده)
5. **verify_release**: سلامت ZIP + تک‌پوشهٔ ریشه + صفر فایل ممنوع + release.json معتبر + README/runners/entry + فایل‌ها

## محصولات واقعی استفاده‌شده (هر ۱۰ نوع)
webpage=p6-page-211542 · webapp=r2-webapp-calc · pwa=p8-app-demo · shop=p6-shop-211542 · dashboard=r2-dash-sales · webtool=r2-tool-passgen · api=r2-api-notes · ai-tool=p6-ai-211542 · fullstack=af4mdl-115543 · **fullstack-python=r3-store-fspy (ساخت واقعی جدید با builder — فروشگاه با SQLite/PBKDF2/نقش‌ها طبق FS contract)**

## اجرای مستقل از ZIP استخراج‌شده (بدون هیچ کد Factory)
- ۶ محصول استاتیک با `sh run.sh` تولیدی → 200 + محتوا؛ pwa: manifest.json+sw.js → 200
- api: health + POST /api/items (200/201+id) + GET list — سبز
- ai-tool: /api/health + /ai.html → 200
- fullstack و fullstack-python: ریشهٔ UI 200 + /api/health 200 + **دیتابیس در بوت بدون db داخل بسته ساخته شد** (اثبات حذف امن *.db)
- اسکن وابستگی پنهان: صفر مورد `/data/data/com.termux` و `127.0.0.1:8580` و `/AI-Factory` در کد همهٔ بسته‌ها
- مصونیت سورس: sha256 هر ۱۰ درخت محصول قبل/بعد همه‌چیز — **بایت‌به‌بایت یکسان**

## شکست‌های صادقانه در مسیر (همه باگ خودِ ابزار، نه محصولات)
1. **ساخت اول r3-store-fspy گیر کرد** (۲۲ دقیقه بدون نوشتن فایل — فراخوان مدل معلق) → وظیفه لغو، پروژه بازسازی و ساخت دوباره ثبت شد → دور دوم ~۴ دقیقه done (۱۹ فایل)
2. **اجرای اول سوئیت**: باگ `local` چندتایی در bash با `set -u` (بسط `$P` پیش از انتساب) → جداکردن local → رفع
3. **اجرای دوم (`r3-1.run1.log`)**: بخش اجرای مستقل api قرمز شد چون `wait_up` در بخش api نگذاشته بودم و curlها قبل از بوت سرور شلیک شدند (لاگ سرور خالی = بدون کرش) → رفع → اجرای کامل نهایی ALL GREEN

## فایل‌های شواهد
| فایل | محتوا |
|---|---|
| `r3-1.log` | اجرای نهایی ۷۹/۷۹ سبز |
| `r3-1.run1.log` | اجرای دوم (قرمز صادقانهٔ api با ریشهٔ مشخص) |
| `reg-p10-1.log` / `reg-r2-1.log` | رگرسیون‌های کامل پس از R3 |

## تغییرات سورس
- `core/release.py` — **جدید**: بسته‌ساز انتشار مستقل (تشخیص فناوری/وابستگی/env، پاک‌سازی، تولید release.json/README/run.sh/run.bat، verify ساختاری)
- `core/server.py` — POST `/api/factory/release` (201/400/401؛ همان گیت پنل)
- `dashboard/factory.html` + `dashboard/factory.js` — دکمهٔ «بستهٔ انتشار مستقل» + `doRelease()` با نمایش نتیجهٔ verify
- `scripts/ai-factory-test-r3-1` — **جدید**: سوئیت پذیرش
- `scripts/ai-factory-test-r2-1` — نگهبان idempotent در build(): محصول موجود بازسازی نمی‌شود (فقط راستی‌آزمایی) تا اجرای مجدد رگرسیون محصولات ماندگار را بازنویسی نکند

## بکاپ و rollback
- `backups/r3-prep/` — server.py، exporter.py، config.py، factory.js، factory.html، ai-factory-test-r2-1 + MANIFEST.md5 (تأیید md5sum -c: همه OK)
- بازیابی: توقف فقط پروسهٔ پنل → کپی از r3-prep → `scripts/ai-factory-start`

## محدودیت‌ها و آزمایش‌نشده‌ها (صادقانه)
1. **run.bat برای ویندوز تولید می‌شود ولی در این محیط (Android/Termux) اجرا نشدنی است — آزمایش‌نشده؛** run.sh آزمایش شده است.
2. **node-server** در تشخیص فناوری پشتیبانی می‌شود اما هیچ محصول node واقعی وجود ندارد → مسیرش آزمایش‌نشده است.
3. نسخهٔ محصولات فعلاً 1.0.0 + build stamp است؛ نسخه‌دهی معنایی خودکار از تاریخچهٔ تغییرات در مأموریت‌های آینده.
4. سرویس‌های 8580/4556/8610 حین مأموریت یک‌بار همگی مرده بودند (مدیریت پردازشی اندروید، پیش از شروع R3) — پنل با رویهٔ فقط-پنل بالا آمد، بریج با اولین وظیفه خودکار spawn شد.
