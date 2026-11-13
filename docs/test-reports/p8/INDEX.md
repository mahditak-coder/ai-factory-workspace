# P8 — شواهد تولید PWA — 2026-11-10

اجرای واقعی فازهای P8-0 تا P8-4 (مجوز صریح کاربر). فهرست شواهد:

| فایل | محتوا | نتیجه |
|---|---|---|
| `p8-0.log` | ساخت/بوت/سرو واقعی نوع پروژهٔ pwa + قالب + ZIP | 17/17 exit=0 |
| `p8-1.log` | قرارداد رفتاری PWA + ۵ تست منفی واقعی (کinds دقیق) | 9/9 exit=0 |
| `p8-2-build.log` | درایور ساخت واقعی (idempotent) | task=done |
| `p8-2-task-record.json` | رکورد واقعی وظیفهٔ builder: cycles=1، duration=96.7s، contract سبز | — |
| `p8-3.log` | ممیزی نصب‌پذیری کروم روی محصول واقعی + بازکردن در مرورگر گوشی | 3/3 (بخش اتومات‌پذیر) |
| `p8-4.log` | پایپ‌لاین ۴-عاملهٔ واقعی + اعمال allowed_types + عملکرد هر عامل | 13/13 exit=0 |
| `battery/SUMMARY.log` | رگرسیون کامل پس از P8: p5, p6, p7-1..5 | هر ۷ سوئیت exit=0 |
| `battery/reg-*.log` | خروجی کامل هر رگرسیون | — |

## محصول واقعی ماندگار
- **`projects/p8-app-demo`** — PWA «کارهای روز من» ساخته‌شده با مدل (builder/deepseek-v4.1-flash-free)
  و در حال اجرا روی `http://127.0.0.1:8610/` برای نصب دستی A2HS.
- ZIP سالم: `exports/p8-app-demo-*.zip` (9 فایل، testzip پاک).
- **عامل‌های دائمی پایپ‌لاین:** `agents/{planner,designer,frontend,qa}.json` (0600، allowed_types=["pwa"]).

## تغییرات سورس (P8)
- `core/config.py`، `core/factory.py` (TYPES + TYPE_REQUIREMENTS["pwa"] + هوک scaffold + micro-fix
  راهنمای README تکراری)، `core/scaffold.py` (scaffold_pwa)، `core/typetests.py` (check_pwa +
  _png_size + enforce ثبت واقعی SW)، `dashboard/factory.js` (گزینهٔ pwa)،
  `core/pwa_template/*` (قالب جدید: manifest/sw/index/style/app + آیکون‌های PNG stdlib)،
  `core/orchestrator.py` (اعمال واقعی allowed_types)، `scripts/ai-factory-test-p8-0..4`،
  `scripts/ai-factory-p8-2-build`.

## بکاپ‌ها
- پیش از تغییر: `backups/p8-prep/` (config.py، factory.py، scaffold.py، typetests.py،
  factory.js، orchestrator.py + MANIFEST.md5)
- حذف‌های پروژه‌های آزمایشی: `backups/<name>/<name>-<ts>.zip` (خودکار)

## محدودیت‌های اعلام‌شده
- A2HS و تست آفلاین واقعی = گام‌های UI دستگاه؛ اتوماسیون‌نشده (دستور دستی داده شد، P8-3).
- APK/AAB/Capacitor/Flutter/RN ممنوع در این مأموریت (نیازمند مجوز جدا + Java/SDK نصب نیست).
