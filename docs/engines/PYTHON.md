# موتور Python (واقعی)

`core/engines/python_engine.py` — `PythonEngine` با `type_id=python` (قابل انتخاب از طریق `core.engines.build.run`).

**پشتیبانی واقعی:** پروژهٔ stdlib شامل `tool.py` و `tests/test_tool.py`، اجرای کنترلشده با stdin/stdout، timeout، بررسی Syntax، تست عملکرد، ثبت Artifact و SHA256، تبدیل ورودی JSON و محاسبهٔ hash.

**پشتیبانی نشده:** نصب وابستگی، محیط مجازی، سرویس وب، packaging/PyPI.

**نکته:** نوع `python` فعلاً در لیست انواع پروژهٔ پنل اضافه نشده تا خط لولهٔ وجودی دچار رفتار ناسازگار نشود؛ موتور از مسیر API/Engine قابل استفاده و تست است.
