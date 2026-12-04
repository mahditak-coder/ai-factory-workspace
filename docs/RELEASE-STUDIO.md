# استودیوی انتشار AI Factory (فاز هشتم)

## معماری
`core/release_studio.py` تنها نقطهٔ ورود است و از Pipeline، Engine Registry، تیم متخصصان (فاز ۶) و QA (فاز ۷) استفاده میکند — سامانه موازی وجود ندارد. اجزا: Version Manager، Build Orchestrator، Artifact Registry، Changelog/Release Notes، QA Gate، Release Approval/Cannels، Rollback، History، Compatibility و Delivery Manifest. سوابق در `data/release_studio.json` (0600) و خروجیها در `WORKDIR/release-studio/` نگهداری میشوند.

## نسخهبندی
Semantic Versioning (`MAJOR.MINOR.PATCH`) با pre-release/build، شماره Build و Git SHA. پیشنهاد افزایش نسخه براساس نوع تغییر (`major/feature/patch`) و **ثبت دلیل الزامی** است؛ تکرار نسخه رد میشود. هر محصول نسخه مستقل دارد.

## Build و Artifact
Build از طریق `core.engines.build.run` واقعاً اجرا میشود؛ شکست Build هرگز بهعنوان نسخهٔ آماده ثبت نمیشود. هر Artifact با شناسه، نسخه، موتور، Git SHA، اندازه، SHA256، نتیجه اعتبارسنجی و وضعیت QA ثبت میشود. فایل منتشرشده جایگزین نمیشود؛ Artifact قبلی حذف نمیشود.

## QA پیشنیاز انتشار
`create_rc` تنها زمانی موفق است که `qa_system.quality_gate == PASS` و یک وظیفهٔ `independent-critic` با وضعیت PASS وجود داشته باشد. Critical/High باز، Regression ناموفق، Artifact نامعتبر و نبود شواهد انتشار را مسدود میکنند. `BLOCKED/NOT TESTED` خودکار PASS نمیشوند؛ `WAIVED` نیازمند مجوز صریح است و PASS محسوب نمیشود.

## کانالها و انتشار
internal → development → alpha → beta → release-candidate → stable. هر RC با دلیل و مالک تأیید میشود. انتشار خارجی (GitHub Release / Bazaar / MyKet) **BLOCKED** است مگر اینکه مالک صریحاً مجوز و اعتبارنامه بدهد؛ هیچ درخواست خودکار خارجی وجود ندارد.

## Rollback
بازگشت فقط با Hash معتبر به نسخه سالم قبلی، در پوشه ایزوله `WORKDIR/release-studio/<product>/rollback/`， بدون حذف هیچ فایل اصلی یا Artifact ناموفق. Regression پس از بازیابی دوباره اجرا میشود. Migration تخریبی خودکار اجرا نمیشود.

## چرخه End-to-End
`core/tests/test_release_studio.py::EndToEndTest::test_sixteen_step_release_cycle` ۱۶ مرحله را اجرا میکند: تعریف محصول، نسخه، Build، ثبت Artifact، QA با اصلاح محدود، شواهد، Changelog، RC، Critic مستقل، Gate، Stable آزمایشی، SHA/Manifest، سناریوی Rollback، بازیابی، Regression و گزارش نهایی.

## محدودیتها
مدلreal متخصصان و AI Visual Critic (`BLOCKED/NOT TESTED`)، نصبreal APK بدون دستگاه (`NOT TESTED`) و انتشار خارجی بدون مجوز (`BLOCKED`) صریح باقی میمانند.
