# موتور Backend/API (واقعی)

`core/engines/api.py` — `ApiEngine` با `type_id=api`.

**پشتیبانی واقعی:** سرور stdlib (`http.server`) با `PORT` از محیط و bind به `127.0.0.1`، `GET /api/health`، CRUD کامل `/api/items`، اعتبارسنجی ورودی (400)، 404، اجرای ایزوله با subprocess و timeout، تست Real HTTP با `unittest`.

**پشتیبانی نشده:** دیتابیس، احراز هویت، CORS، WebSocket، frameworkها.

**خروجی:** `server.py`, `tests/test_api.py`, `README.md` + فهرست Artifact با SHA256.
