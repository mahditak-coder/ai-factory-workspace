# موتورهای اجرایی AI Factory

تمام موتورها از یک Registry (`core/engines/registry.py`) و یک قرارداد واحد پیروی میکنند:
`id/type_id/label`, `available()`, `detect()`, `validate()`, `build()`, `verify_artifacts()`.
انتخاب براساس نوع محصول و آمادگی واقعی محیط через `select_engine()` است؛ موتور ناموجود FAIL صادقانه برگردانده میشود.

سه موتور Web/API/Python توابع `run()` اختیاری دارند که محصول نمونه را واقعاً اجرا و اعتبارسنجی میکند.
مسیر واحد: `core/engines/build.py::run(project, product_type)` ← API `POST /api/engine/build`.

- `WEB.md`, `API.md`, `PYTHON.md`, `GAME2D.md`, `GAME3D.md` قابلیت واقعی و محدودیتها را مشخص میکنند.
- انواع `game2d`, `game3d` و `python` در `core/config.py` تعریف و به Engine مربوط متصلاند.
- `WEBAPK.md`: مسیر واقعی بستهبندی Web/Game به APK امضاشده و محدودیت دستگاهreal.
- موتور Android بدون بازنویسی باقی ماند و تنها از طریق همان Registry قابل مشاهده است.
