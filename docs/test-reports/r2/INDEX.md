# R2 — واقعی‌سازی چهار نوع ناقص (api / dashboard / webapp / webtool) — 2026-11-11

## نتیجهٔ یک‌نگاهی
- سوئیت پذیرش `scripts/ai-factory-test-r2-1`: **۲۹/۲۹ ALL GREEN** (exit=0)
- رگرسیون پس از تغییرات، `scripts/ai-factory-test-p10-1`: **۲۱/۲۱ + باتری ۱۱ سوئیت (p5, p6, p7-1..5, p8-0/1/3/4) همگی exit=0**
- چهار محصول ماندگارِ مدل‌ساخته روی دیسک: `projects/r2-api-notes`، `r2-dash-sales`، `r2-webapp-calc`، `r2-tool-passgen`

## شکست صادقانه در مسیر (اثبات ثبت شده)
- `r2-1.run1.log` — اجرای اول: بخش A (۵ سیم‌کشی) و B (۹ منفی) سبز؛ بخش C در ثبت وظیفه شکست خورد:
  متن goal حاوی کوتیشن دوتایی خام بود → JSON بدنه نامعتبر → 400 → پاسخ بدون کلید `task` → KeyError.
  کد قدیمی با TID خالی در حلقهٔ انتظار می‌ماند → سوئیت kill شد، leftover پاک‌سازی شد.
- اصلاح: (۱) استخراج TID با `.get('task',{}).get('id','')` + بلوک fail-fast؛ (۲) هر ۴ goal بدون هیچ
  کاراکتر `"` و بدون بک‌اسلش بازنویسی شد؛ ترکیب JSON هر ۴ goal پیش از اجرا به‌صورت محلی parse و تأیید شد.

## فایل‌های شواهد
| فایل | محتوا |
|---|---|
| `r2-1.log` | اجرای نهایی سبز: A سیم‌کشی، B قراردادهای منفی دقیق، C چهار ساخت واقعی، D استقلال |
| `r2-1.run1.log` | اجرای اول (شکست ثبت وظیفه + KeyError — ریشهٔ واقعی) |
| `p10-1.log` | رگرسیون کامل پس از R2: ۲۱ چک + ۱۱ سوئیت |
| `reg-*.log` | خروجی کامل هر سوئیت رگرسیون در اجرای پس از R2 |

## تغییرات سورس
- `core/config.py` — SSOT: قراردادهای webapp (جدید؛ قبلاً None)، api (CRUD دقیق `/api/items` + 400/404 + stdlib)، dashboard (جدول/نمودار بدون کتابخانه/فیلتر/js)، webtool (منطق addEventListener + خروجی) بازنویسی/سخت‌گیرانه شد
- `core/typetests.py` — پارسر `_HTML` غنی‌تر (tables/charts/scripts/inline_js/ids/classes)؛ `_js_texts()`؛ کلاینت `_api_req()`؛ `check_api()` با چرخهٔ کامل CRUD (create→list→update→readback→validation→notfound→delete→delete-verify؛ kinds: api-crud-*/api-validation/api-notfound)؛ شاخه‌های `check_static` برای webtool/webapp/dashboard؛ dispatch دیگر webapp را به webpage سقوط نمی‌دهد؛ نوع api اکنون `check_api` را روی سرویس واقعی اجرا می‌کند
- `scripts/ai-factory-test-r2-1` — سوئیت پذیرش جدید (منفی‌ها روی پروژه‌های دورریز + ۴ ساخت واقعی + استقلال)

## محصولات ماندگار (شواهد منطق واقعی)
| محصول | نوع | شواهد |
|---|---|---|
| `r2-api-notes` | api | server.py با ۱۳ ارجاع `/api/items`؛ tests/test_api.py؛ چرخهٔ CRUD کامل در testrun سبز؛ اجرای مستقل `PORT=8797 python3 server.py` → health+POST+GET سبز |
| `r2-dash-sales` | dashboard | جدول+SVG+select در index.html؛ ۵ addEventListener در app.js؛ سبز قرارداد dashboard |
| `r2-webapp-calc` | webapp | ۵ addEventListener + localStorage در app.js؛ قرمز شدن صفحهٔ صرف اثبات بی‌سقوطی |
| `r2-tool-passgen` | webtool | id=output در index.html؛ Math.random + ۳ addEventListener در app.js |

استقلال: هر ۴ محصول با `python3 -m http.server` / اجرای مستقیم server.py و بدون هیچ کد Factory سبز شدند؛
صفر ارجاع متنی به Factory در سورس محصولات (کش `__pycache__` حذف شد).

## بکاپ و rollback
- `backups/r2-prep/` — config.py + typetests.py + MANIFEST.md5 (تأیید `md5sum -c`: همه OK)
- بازیابی: توقف فقط پروسهٔ پنل → کپی دو فایل از r2-prep → `scripts/ai-factory-start`

## محدودیت ثبت‌شده
- p8-2 (درایور بازساخت p8-app-demo) مطابق تصمیم P10 در باتری نیست؛ شواهدش در `docs/test-reports/p8/`.
- نوسان مدل رایگان ممکن است در ساخت‌ها گاهی دور دوم اصلاح (max_attempts=2) را لازم کند — در این اجرا هر ۴ ساخت در همان دور سبز شدند.
