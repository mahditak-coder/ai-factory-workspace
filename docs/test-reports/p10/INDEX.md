# P10-1 — R4-a: منبع حقیقت واحد انواع پروژه — 2026-11-11

اجرای واقعیِ طراحی تأییدشدهٔ R4-a (یکپارچه‌سازی تعریف انواع از ۳ محل به ۱ محل).

## نتیجهٔ یک‌نگاهی
- سوئیت پذیرش `scripts/ai-factory-test-p10-1`: **۲۱/۲۱ ALL GREEN** (exit=0)
- باتری رگرسیون داخل همان اجرا: **p5, p6, p7-1..5, p8-0/1/3/4 — هر ۱۱ سوئیت exit=0**
- اجرای اول (`p10-1.run1.log`): ۱۸ سبز، ۳ قرمز — ریشه‌یابی: ۲ باگ خودِ سوئیت (شروع قراردادها با `\n`؛ هدر CSRF جامانده در testrun) + ۱ چک منسوخ p8-0-B3 که وجود هاردکد `"pwa"` در factory.js را می‌خواست (دقیقاً همان چیزی که R4-a حذف کرد → چک به endpoint منتقل شد). اثبات گذرا بودن p5 تودرتو در p6: اجرای دوم p6 = 40/40.

## فایل‌های شواهد
| فایل | محتوا |
|---|---|
| `p10-1.log` | اجرای نهایی سبز: A/B/C + ۱۱ رگرسیون |
| `p10-1.run1.log` | اجرای اول (شامل خطاها و ریشه‌یابی صادقانه) |
| `reg-*.log` | خروجی کامل هر سوئیت رگرسیون در اجرای نهایی |

## تغییرات سورس
- `core/config.py` — `PROJECT_TYPE_SPECS` (تنها تعریف انسانی؛ id/ترتیب منجمد) + `PROJECT_TYPES` مشتق + `FULLSTACK_TYPES` + `FS_REQUIREMENT`
- `core/factory.py` — `TYPES` / `TYPE_REQUIREMENTS` / `FULLSTACK_TYPES` / `FS_REQUIREMENT` مشتق از config (امضا و نام‌ها حفظ)
- `core/server.py` — GET `/api/factory/types` (زیر همان گیت پنل؛ 401 بدون احراز)
- `dashboard/factory.js` — حذف هاردکد TYPES؛ دریافت از API؛ خطا → غیرفعال‌سازی فرم بدون لیست پنهانی
- `dashboard/work.js` — حذف هاردکد `"fullstack"`؛ نوع از همان endpoint (رفتار قبلی حفظ)
- `scripts/ai-factory-test-p8-0` — B3 به‌روزرسانی‌شده به چک endpoint (نیت اصلی حفظ)
- `scripts/ai-factory-test-p10-1` — سوئیت پذیرش جدید

## بکاپ و rollback
- `backups/p10-prep/` — config.py، factory.py، server.py، factory.js، work.js، test-p8-0 + MANIFEST.md5 (تأیید md5sum -c: همه OK)
- بازیابی: توقف فقط پروسهٔ پنل → کپی فایل‌ها از p10-prep → `scripts/ai-factory-start`

## محدودیت ثبت‌شده
- p8-2 (درایور ساخت) عمداً در باتری نیست — اجرای آن پروژهٔ واقعی p8-app-demo را بازمی‌سازد (تغییر پروژهٔ موجود ممنوع بود)؛ شواهد پذیرش آن در `docs/test-reports/p8/` موجود است.
