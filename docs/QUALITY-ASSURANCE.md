# سیستم QA مرکزی AI Factory (فاز هفتم)

## معماری
`core/qa_system.py` تنها نقطهٔ ورود است: Test Plan Manager، Test Runner，Defect Tracker，Evidence Store，Auto-Fix Coordinator，Regression Manager، Quality Gate و Release Approval. ماژولهای adapter در `core/qa_browser.py`, `qa_visual.py`, `qa_persian.py`, `qa_product.py` قرار دارند و از Engine Registry و Specialist Team فاز ششم استفاده میکنند — Registry و Pipeline موازی وجود ندارد.

هر چک دارای `id`, `title`, `status`, `duration_s`, `product_version` و شواهد است. سوابق در `data/qa_system.json` (0600) ذخیره میشوند.

## ابزار واقعی
- **Chromium 156** headless + سرور HTTP محلی + probe JS تزریقشده: کلیک واقعی، رویدادها، Console error، بارگذاری Assetها، `scrollWidth` در ۳۶۰/۳۹۰/۵۰۰/۷۶۸/۱۲۸۰px و Screenshot واقعی در ۳۶۰ و ۵۰۰px.
- **Playwright** در npm موجود است (`1.65.2`) ولی در مخزن نصب نشده؛ driver بومی Chromium استفاده شد و بهعنوان Playwright معرفی نمیشود.
- **Pillow 12.3** برای مقایسهٔ واقعی تصاویر قبل/بعد (نسبت تغییر + bounding box؛ محتوای پویا میتواند مشروع باشد).
- **Engine Registry**: Game2D/Game3D/API/Python/WebAPK همان مسیرهای واقعی Factory را اجرا میکنند.
- **AI Visual Critic**: `BLOCKED` تا زمانی که Provider بیناییreal متصل شود؛ تحلیل فعلی rule-based است.

## فارسی و RTL
`core/qa_persian.py` وجود `lang=fa` و `dir=rtl`، متن فارسی، نیمفاصه، ارقام، فونت و CSS جهتدار را بررسی میکند و شواهد DOM مرورگر را با استاتیک ترکیب میکند.

## ایرادها و اصلاح
هر ایراد: id، عنوان، محل، مراحل بازتولید، شدت، اولویت، شواهد، نسخه، مسئول، وضعیت و نتیجهٔ تست مجدد دارد. `auto_fix` حداکثر ۳ چرخه، وظیفه را از طریق `specialist_team.assign_direct` به Developer/Visual Artist میسپارد، سپس **Critic مستقل** اصلاح را ارزیابی کرده و QA دوباره تست میکند.ایراد حلنشده Release را مسدود میکند. `WAIVED` فقط با مجوز صریح مالک و هرگز به PASS تبدیل نمیشود.

## نمونه E2E
`core/tests/test_quality_assurance.py::EndToEndTest::test_full_cycle_detect_fix_retest_gate`:
ایرادreal `overlay_hidden` با حذف قانون `.overlay[hidden]{display:none}` در پروژهٔ ایزوله تزریق میشود → Browser/Visual/Game QA آن را ثبت میکند → وظیفه به Developer ارسال میشود → اصلاح → Critic مستقل → تست مجدد → Quality Gate PASS با ۰ ایراد باز و Screenshots قبل/بعد.

## محدودیتها
نصب/اجرایreal APK روی گوشی `NOT TESTED` است (adb device متصل نیست)؛ جای آن تست Chromium قرار نگرفته است. AI Visual Critic و مدلreal متخصصان `BLOCKED/NOT TESTED`اند.
