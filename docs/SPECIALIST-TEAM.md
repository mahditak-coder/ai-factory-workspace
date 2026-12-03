# تیم متخصصان AI Factory (فاز ششم)

## معماری
- `core/specialists.py` — تنها منبع نقشها (Profile، مسئولیت، Input/Output، ابزار مجاز، Artifact و معیار پذیرش). سه نقشreal اضافه شد: `market-researcher`, `independent-critic`, `level-designer`.
- `core/specialist_team.py` — لایهٔ هماهنگی: Specialist Registry براساس همان نقشها، Task Assignment، Dependency Management، Artifact Handoff، اجرای موازی گروههای مستقل، حلقهٔ اصلاح محدود، Independent Critic، QA، History و Provider Status.
- `core/agent_collaboration.py` — اجرایreal متخصص با ModelGateway موجود (بدون موتور جدید).
- `core/server.py` — API: `GET /api/team/specialists`, `GET /api/team/workflow`, `POST /api/team/run`.
- `dashboard/factory.html` + `factory.js` — تب «تیم متخصصان» با فهرست نقشها، وضعیت ارتباطreal، Workflow و نتیجهٔ اجرا.

## Workflow واقعی
`User Request → Product Architect → Market Research / Software Architect → (UI/UX + Visual Artist + Game Designer + Sound DesignerParallel) → Developer → Independent Critic → Developer Fix → QA Engineer → Final Review → Release`.

- وابستگیها قبل از اجرا بررسی میشوند؛ خروجی هر مرحله بهعنوان `handoff` به مرحلهٔ بعد منتقل میشود.
- منتقد مستقل از توسعهدهنده است (`role=independent-critic`) و report سازنده را تأیید نمیکند.
- حلقهٔ اصلاح حداکثر ۲ بار است؛ اگر ایراد مهم باقی بماند Release مسدود میشود.
- اجرای موازی با `ThreadPoolExecutor` و قفل ذخیرهٔ durable انجام میشود.

##Provider و صداقت
`provider_status()` از `ModelGateway.status()/list_models()` میخواند. اگر اتصال یا مدلی موجود نباشد، وضعیت `BLOCKED` ثبت میشود و **هیچ متخصصی PASS ساختگی نمیشود**. هیچ API Key در کد، report، Git یا محصولات قرار ندارد. سرویسهای پولی بدون مجوز کاربر فراخوانی نمیشوند.

## نمونه E2E و محدودیت
`core/tests/test_specialist_team.py` یک Workflow کامل را با `fixture_executor` اجرا میکند: فایلها و Artifactها واقعاً نوشته میشوند، Developer واقعاً موتور `game2d-web` را Build و Chromium-run میکند، Critic/issues و QA واقعی ثبت میشوند. **این Fixture جایگزین اجرای واقعی مدل نیست**؛ وضعیت مدلها در این محیط صادقانه `BLOCKED/NOT TESTED` باقی میماند.

## کیفیت بصری قبل از ساخت
Product Architect و Software Architect  hierarchical خروجیهای `spec/` را میسازند؛ UI/UX، Visual Artist و Game Designer قبل از Developer، Design System / Art Direction / Level Design را بهعنوان Artifact تحویل میدهند. تصاویر Placeholder بهعنوان Asset نهایی معرفی نمیشوند.
