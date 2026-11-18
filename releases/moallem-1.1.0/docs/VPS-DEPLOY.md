# AF-MOALLEM-14 —راهنمای استقرار لینوکس VPS «معلم من»

> **وضعیت:** ابزارها و مستندات آمادهاند؛ **هیچ VPS، دامنه یا گواهی واقعی در اختیار این کار نبوده و استقراری انجام نشده است.** تمام مقادیر `{{DOMAIN}}` placeholderاند و توسط مالک پر میشوند.

---

## ۰) پیشنیازهایی که فقط مالک باید فراهم کند

1. VPS لینوکس (Ubuntu 22.04+ یا Fedora) با دسترسی sudo و آدرس IP عمومی.
2. دامنهٔreal و رکورد DNS `A`/`AAAA` به IP سرور.
3. کلید خصوصی/گواهی معتبر (via certbot) برای دامنه.
4. توکن درگاه هوش مصنوعی مرکزی (در صورت استفاده) — بهصورت فایل ۰۶۰0، نه در APK.
5. در صورت نیاز به پرداخت واقعی: مجوز و کلیدهای درگاه بانکی (AF-13). تا آن زمان `AF_PAYMENT_PROVIDER=disabled` بماند.

## ۰٫۱ وابستگیها

- Python 3.10+ (توسعه با ۳٫۱۴). هسته سرور فقط از کتابخانه استاندارد استفاده میکند.
- بستههای `requirements.txt`: `pypdf` (استخراج PDF) و `pycryptodome` (رمزنگاری قالب `enc2`). نصب توسط `install-vps.sh` انجام میشود.
- بستههای سیستم: `nginx`, `certbot`, `python3-certbot-nginx`, `ufw`/`firewalld`, `logrotate`, `rsync`, `curl`.
- فونت رابط داخل APK قرار دارد؛ سرور به فونت سیستمی وابسته نیست.

---

## ۱) نصب و پیکربندی

```bash
sudo bash deploy/install-vps.sh
sudo nano /etc/moallem/moallem.env          # مقادیرreal را وارد کنید؛ هیچ رازی در Git
sudo install -m 0644 deploy/nginx-moallem.conf /etc/nginx/sites-available/moallem
sudo sed -i 's/{{DOMAIN}}/example.com/g' /etc/nginx/sites-available/moallem
sudo ln -sf /etc/nginx/sites-available/moallem /etc/nginx/sites-enabled/moallem
sudo nginx -t
sudo install -m 0644 deploy/moallem.service /etc/systemd/system/moallem.service
sudo install -m 0644 deploy/logrotate-moallem.conf /etc/logrotate.d/moallem
sudo systemctl daemon-reload
```

---

## ۲) انتقال داده (قابل تکرار و قابل بازگشت)

روی **سرور فعلی Termux** (منبع):

```bash
python3 deploy/migrate.py export \
  --bundle /path/to/bundle \
  --db "$PWD/data/moaleman.db" \
  --files-dir "$PWD/data/files" \
  --ai-dir "$PWD/data/ai_workspace" \
  --config "$PWD/config.json" \
  --key "$PWD/data/secret.key" \
  --key "$PWD/data/activation.pepper"
python3 deploy/migrate.py verify --bundle /path/to/bundle
```

بستهٔ حاصل را با کانال امن به VPS منتقل کنید (`scp`/rsync over SSH). سپس روی **VPS**:

```bash
python3 deploy/migrate.py import \
  --bundle /path/to/bundle \
  --data-dir /var/lib/moallem \
  --keys-dir /var/lib/moallem \
  --config-dest /opt/moallem/server/config.json \
  --snapshot /var/backups/moallem/pre-import   # Dry-run (پیشفرض)
# پس از بررسیplan، نوشتن واقعی:
python3 deploy/migrate.py import ... --apply
```

ابزار بهطور خودکار قبل از `--apply` از مقصد snapshot میسازد و شمارش جداول، `PRAGMA integrity_check`، بررسی foreign key و نبود کاربر/اشتراک تکراری را تأیید میکند.

---

## ۲٫۱ تنظیم هوش مصنوعی روی VPS

پیکربندی پیشفرض `config.json` متعلق به محیط توسعه است (`http://127.0.0.1:4556`) و کشف خودکار توکن از ساختار AI-Factory وابسته به Termux است. روی VPS حتماً یکی از موارد زیر را تنظیم کنید:

- **توصیهشده:** درگاه مرکزی: `AF_AI_GATEWAY=on|require`, `AF_AI_GATEWAY_BASE=https://…`, کلید در `AF_GATEWAY_KEY_FILE` با مجوز ۰۶۰۰ (هرگز در APK یا لاگ).
- یا مسیر صریح توکن قدیمی: `AF_FACTORY_TOKEN_FILE=/etc/moallem/opencode.token` (فایل ۰۶۰۰).

هیچ ارتباط ناامن خام با Provider در production پذیرفته نمیشود.

## ۳) HTTPS و Network

```bash
sudo certbot --nginx -d {{DOMAIN}}
sudo systemctl enable --now certbot.timer      # تمدید خودکار
sudo bash deploy/firewall.sh                   # فقط 22/80/443؛ پورت 8620 بسته میماند
sudo systemctl enable --now moallem
sudo systemctl status moallem
bash deploy/healthcheck.sh                     # BASE=https://{{DOMAIN}}
```

`AF_HOST=127.0.0.1` باقی میماند؛ nginx تنها نقطهٔ عمومی است. production بدون `AF_HTTPS=1` یا `AF_TLS_TERMINATED=1` توسط `settings.validate_startup()` متوقف میشود.

---

## ۴) پشتیبان و بازیابی

```bash
sudo install -m 0755 deploy/backup.sh /usr/local/bin/moallem-backup
# cron: هر روز ساعت ۰۳:۰۰
echo '0 3 * * * root /usr/local/bin/moallem-backup' | sudo tee /etc/cron.d/moallem-backup
```

بازگشت کامل:

```bash
sudo systemctl stop moallem
sudo python3 deploy/migrate.py rollback \
  --snapshot /var/backups/moallem/pre-import \
  --data-dir /var/lib/moallem --force
sudo systemctl start moallem
bash deploy/healthcheck.sh
```

---

## ۵) جداسازی Termux از production

| مورد | Termux (توسعه) | VPS (production) |
|---|---|---|
| آدرس شنود | `127.0.0.1:8620` | `127.0.0.1:8620` پشت nginx |
| دادهها | `projects/دستیار/data` | `/var/lib/moallem` |
| کلیدها | همان پوشه (مجوز ۰۶۰۰) | `/var/lib/moallem/*.key` (مجوز ۰۶۰۰) |
| اپ | `http://127.0.0.1:8620` صرفاً توسعه | `https://{{DOMAIN}}` |
| پرداخت | Mock مجاز است | `disabled` تا مجوز مالک |
| HTTPS | اختیاری | **الزامی** |

هیچ مسیر `/data/data/com.termux/...` در کد production وجود ندارد؛ تمام مسیرها از متغیرهای `AF_*` میآیند.

---

## ۶) نکات امنیتی

- کوکی نشست `HttpOnly` + `Secure` + `SameSite=Lax` هنگام HTTPS؛ کوکی CSRF همان «double-submit» است.
- هدرهای امنیتی (CSP، X-Frame-Options، Referrer-Policy و …) توسط سرور و nginx ارسال میشوند.
- CORS وجود ندارد (همهٔ درخواستها همانoriginاند)؛ gateway باپورت 8620 به بیرون باز نیست.
- فایلهای خام با CSP `sandbox` و MIME تعیینشده توسط سرور ارسال میشوند.
- هیچ کلید/رازی در لاگ، report یا APK قرار ندارد.
- آدرس اپ توسط `cloud.js` اعتبارسنجی میشود: تنها HTTPS (یا loopback در حالت توسعه) و ذخیره در Android Keystore.

### ریسکهای باقیمانده

- شمارشگرهای قفل ورود و سقف IP درونحافظهایاند؛ بنابراین سرویس را **تکپروسه** نگه دارید (همان `moallem.service`). محدودیت `limit_req` nginx بهعنوان لایه دوم عمل میکند.
- CSP شامل `unsafe-inline` است چون صفحات دارای اسکریپت بوتاسترپ درونخطیاند.
- `auth/logout` برای سازگاری با آزمونهای قدیمی بدون CSRF کار میکند (ریسک کم AF-12).
- HSTS تا پایداری گواهی در nginx غیرفعال مانده و باید توسط مالک فعال شود.

---

## ۷) آزمونها

| آزمون | وضعیت |
|---|---|
| ابزار migrate: export/verify/import/rollback روی کپی DB | شبیهسازی شده — PASS |
| `bash -n` روی اسکریپتها | شبیهسازی شده — PASS |
| `nginx -t` با الگوی اصلاحشده | شبیهسازی شده (محیط شبکه واقعی در دسترس نیست) |
| systemd service واقعی | NOT TESTED (systemd در محیط فعلی موجود نیست) |
| HTTPS با دامنه و گواهیreal | NOT TESTED |
| ثبتنام/ورود از شبکه خارجی | NOT TESTED |
| AI/سهمیه/پرداخت Mock روی VPS | NOT TESTED |
| APK روی دستگاه فیزیکی | NOT TESTED |

**آزمون شبیهسازی شده با استقرار واقعی VPS یکسان نیست.**
