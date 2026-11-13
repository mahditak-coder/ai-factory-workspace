# آرشیو شواهد تست P6 (پایدار) — ۱۴۰۴/۸/۲۰ (2026-11-10)

این پوشهٔ **آرشیو فقط‌خواندنیِ شواهد** است. لاگ‌های اصلی در TMPDIR اپه‌مِرال بودند؛
برای ماندگاری همین‌جا کپی شده‌اند. محتوا عیناً از اجراهای واقعی است — هیچ فایلی
برای «سبز جلوه‌دادن» دست‌کاری نشده است.

## فایل‌ها و معنای دقیق هرکدام

| فایل | محتوا | وضعیت نهایی |
|---|---|---|
| `p6-full.log` | Part A (auth، ۲۴ چک) + Part B (۴ محصول) — **قبل از فیکس B7** | ۳۵ سبز، **۱ قرمز (B7 api testrun)** |
| `reg-remaining.log` | مارکرهای زنجیرهٔ رگرسیون (p1، zipfix سبز؛ oc قطع‌شده توسط ری‌استارت هارنس) | بخشی — ادامه در بقیه |
| `reg-ai-factory-test.log` | سوئیت p1 کامل | **۱۵/۰ سبز** |
| `reg-ai-factory-test-zipfix.log` | ZIP/نشت/مسیر | **۱۴/۰ سبز** |
| `reg-ai-factory-test-oc.log` | bridge کامل | **۲۴/۰ سبز** |
| `reg-ai-factory-test-factory.log` | کارخانه + مدل واقعی | **۲۵/۰ سبز** |
| `reg-ai-factory-test-workspace.log` | workspace | **۴۸/۰ سبز** |
| `reg-p5-FINAL-all-green.log` | p5 کامل: ۱۳ سناریوی IDE + ۹ رگرسیون (p1، fullstack ۲۵/۲۵، ai، aiadmin، oc، zipfix، workspace، p4، e2e) | **۱۰/۰ — ALL GREEN** |
| `gen-ok.json` / `gen-bad.json` | P6-3: پذیرش درخواست سالم / رد درخواست خطرناک (400 + علت فارسی) | شواهد API |
| `run.json` / `stop.json` | P6-5: start واقعی (پورت 8610) / stop با port_free | شواهد API |
| `deps.json` | P6-4: survey ضمیمهٔ /api/factory/deps | شواهد API |

## نکتهٔ صداقت دربارهٔ B7

در `p6-full.log` یک قرمز دیده می‌شود: `B7 api testrun سبز (expected=ran green got=ran red)`.
ریشه: `import server` در آزمون‌های پروژه بدون `PYTHONPATH` رد می‌شد → شیم
`PYTHONPATH` در `core/runner.run_tests` اضافه شد. تأییدِ پس از فیکس در
`logs/server.log` همان روز ثبت است: `10:06:18 factory testrun: p6-api-094946
own_ran=True contract_ran=True` و رگرسیون نهایی (`reg-p5-FINAL-all-green.log`)
شامل `fullstack 25/25` و همهٔ سوئیت‌هاست. اجرای مجدد کامل Part B لاگ آرشیوشدهٔ
جداگانه ندارد — این صادقانه مستند می‌شود.

## لاگ‌های زندهٔ مرجع (روی دیسک، همیشه تازه)

- `logs/server.log` — همهٔ درخواست‌های HTTP و رویدادهای testrun/fix/run
- `logs/runs/<project>.log` — خروجی اجرای هر پروژه
- `logs/opencode-serve.log` — لاگ bridge
