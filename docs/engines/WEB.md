# موتور Web (واقعی)

`core/engines/web.py` — `WebEngine` با `type_id=webpage` و نامهای مستعار `webapp`, `shop`, `dashboard`, `webtool`.

**پشتیبانی واقعی:** HTML/CSS/JS چندصفحهای، RTL و فارسی، طراحی واکنشگرا (`@media`)، Asset محلی SVG، ناوبری و تعامل JS، Preview محلی با `python3 -m http.server`، تست DOM با Chromium موجود.

**پشتیبانی نشده:** بکاند، PWA/Service Worker، Framework/باندلر، WordPress، Fullstack. موفقیت فقط با خروجی واقعی و تست DOM/HTTP اعلام میشود؛ نبود Chromium صریحاً BLOCKED میشود.

**خروجی:** `index.html`, `about.html`, `styles.css`, `app.js`, `assets/mark.svg` با SHA256 و `run_id`/`git_sha` در report.
