# گزارش نهایی P7 — چند-عامله (Multi-Agent) — 2026-11-10

مأموریت P7-0 تا P7-5 کامل شد. همهٔ نتایج زیر از **اجراهای واقعی** است (exit code و شمارش
مستقیم سوئیت‌ها)، نه از کدنویسی بدون اجرا. شواهد خام: همین پوشه (`INDEX.md` فهرست شواهد).

## ۱) فازهای انجام‌شده

- **P7-0 — پیش‌نیازها**: رفع مسابقهٔ انتخاب نشست در `factory.generate` (نشست جدید per-call +
  ثبت در `_gen_reg`؛ `generation_session()` با اعتبارسنجی مسیر از `oc_state`)؛ قفل `append_history`؛
  پوشهٔ پایدار شواهد P6؛ رگرسیون p5/p6 سبز.
- **P7-1 — رجیستر عامل‌ها** (`core/agents.py`): schema سخت (فیلد ناشناخته رد، secrets سخت-رد)،
  نوشتن اتمیک 0600، seed ‹builder›، اعتبارسنجی RAW بدنه در update، model override صریح.
- **P7-2 — صف وظایف پایا** (`core/tasks.py`): `data/tasks.json` (0600، اتمیک، RLock ماژول)،
  attempts/retry/cancel، بازیابی یتیم پس از ری‌استارت، `peek_next_queued()` برای پرش از پروژهٔ مشغول.
- **P7-3 — orchestrator** (`core/orchestrator.py`): start/stop صریح، ۱–۲ کارگر، گیت requestcheck
  (بدون retry)، قفل per-project، چرخهٔ generate→testrun→(fix)→testrun، `testrun_combined` به‌عنوان
  منبع واحد پذیرش، `_model_failure_reason()` برای علت واقعی مدل.
- **P7-4 — هم‌زمانی واقعی**: رفع مسابقهٔ TOCTOU پورت در `core/runner.py` (`_port_lock` +
  رزرو با TTL 45s + آزادسازی در stop)؛ skip-before-claim؛ گارد RAM با کف 450MB.
- **P7-5 — حافظهٔ مشترک + UI** (`core/memory.py`, `core/server.py`, `dashboard/*`):
  فضاهای `agent:/project:/global`، فروشگاه اتمیک 0600 با cap 200 و تخلیهٔ کهنه‌ها،
  `bump_agent`/`agent_report` روی همهٔ مسیرهای پایانی، کارت «عامل‌ها و وظایف» در پنل،
  رفع decode فارسی در `_query()`.
- **پذیرش نهایی + دمو**: باتری کامل P5→P7 و دموی چند-عاملهٔ واقعی (هر دو ALL GREEN).

## ۲) فایل‌های تغییر‌یافته/ایجادشده

| فایل | نوع | فاز |
|---|---|---|
| `core/agents.py` | جدید | P7-1 |
| `core/tasks.py` | جدید | P7-2 |
| `core/orchestrator.py` | جدید | P7-3/4 |
| `core/memory.py` | جدید | P7-5 |
| `core/runner.py` | تغییر | P7-4 (پورت) |
| `core/factory.py` | تغییر | P7-0 (`_gen_reg`, `testrun_combined`, `generate(model=)`) |
| `core/server.py` | تغییر | P7 (مسیرهای API + `_query` UTF-8) |
| `dashboard/index.html`, `dashboard/app.js` | تغییر | P7-5 (کارت عامل‌ها و وظایف) |
| `scripts/ai-factory-test-p7-1…5`, `scripts/ai-factory-demo-p7` | جدید | پذیرش |
| `data/tasks.json`, `data/memory.json`, `agents/builder.json` | دادهٔ جدید (0600) | P7 |
| `docs/test-reports/p7/…`, `docs/test-reports/p6-evidence-2026-11-10/` | شواهد | همه |

## ۳) نتایج دقیق تست‌ها

| سوئیت | نتیجه | exit |
|---|---|---|
| `ai-factory-test-p5` (مگا: ۱۳ سناریو IDE + رگرسیون p1/fullstack/ai/aiadmin/oc/zipfix/workspace/p4/e2e) | ALL GREEN | 0 |
| `ai-factory-test-p6` (شامل ساخت‌های واقعی Part B — p6-*-173521) | 40/40 | 0 |
| `ai-factory-test-p7-1` رجیستر عامل‌ها | 21/21 | 0 |
| `ai-factory-test-p7-2` صف پایا (+ری‌استارت واقعی پنل، بازیابی یتیم) | 21/21 | 0 |
| `ai-factory-test-p7-3` orchestrator (+ساخت واقعی) | 13/13 | 0 |
| `ai-factory-test-p7-4` هم‌زمانی=۲ واقعی، ۲۰ نخ پورت، گارد RAM | 19/19 | 0 |
| `ai-factory-test-p7-5` حافظهٔ مشترک + UI + 401 | 27/27 | 0 |
| `ai-factory-demo-p7` دموی چند-عامله | 10/10 | 0 |

بخش‌های کلیدی اثبات‌شده در اجرا: دو ساخت واقعی هم‌زمان با دو کارگر متمایز (w1/w2)،
جداسازی قفل پروژه در ۱۲ نمونه، وظیفهٔ خطرناک → failed بدون retry، round-trip فارسی حافظه،
۱۰ نخ هم‌زمان روی فروشگاه واقعی، 401 برای نشست بدون ورود، فوترِ enhancer واقعاً در index.html،
طراح با مدل اختصاصی (big-pickle) و یک دور اصلاح واقعی (cycles=2) در دمو، تجمیع عملکرد هر ۳ عامل.

## ۴) خطاها و ریشه‌یابی‌ها (همه واقعی و رفع‌شده)

1. **P7-1: 20/21 در اولین اجرا** — `update_agent` بدنهٔ نرمال‌شده را اعتبارسنجی می‌کرد؛
   اصلاح به اعتبارسنجی RAW بدنه → 21/21.
2. **بن‌بست (deadlock) در P7-3** — `_reg_lock` غیر-reentrant با `running()` تودرتو؛
   → `threading.RLock()` + مسیر سریع بیرون قفل.
3. **P7-4 قرمز پس از یک اجرای سبز** — دو ریشه: (الف) نمونه‌برداری A5 سوئیت حتی وقتی ساخت
   running نبود؛ (ب) `provider.free-limit` واقعی مدل رایگان. رفع هر دو (نمونه‌برداری فقط در
   پنجرهٔ busy + model override رسمی از رجیستر).
4. **شفافیت خطای مدل** — `_model_failure_reason()` اضافه شد؛ نوع خطا + `retry_after_ms`
   واقعی در رکورد وظیفه ثبت می‌شود (در دمو عملاً خودش را نشان داد).
5. **فارسی در query (`_query`)** — http.server خط درخواست را latin-1 می‌بیند؛ بازیابی
   بایت-درست اضافه شد (percent-encoded دست‌نخورده).
6. **مسابقهٔ TOCTOU پورت (P7-4)** — قفل + رزرو TTL + آزادسازی؛ تست ۲۰ نخ متمایز سبز.
7. **باگ‌های خودِ سوئیت‌ها** — الگوی `^-t` دمو، زیررشتهٔ D8، نقل‌قول bash در p7-5/B7؛
   اصلاح و اجرای مجدد سبز.
8. **آرشیو ناقص `p7-3.log`** — با نسخهٔ کامل باتری جایگزین شد.

## ۵) اقلام ناتمام / آزموده‌نشده (صادقانه)

- **شاخهٔ گارد RAM** با قرائت حافظهٔ شبیه‌سازی‌شده آزموده شد (ادعای کمبود RAM واقعی روی دستگاه
  امن نیست)؛ خودِ شاخه و توقف claim واقعاً اجرا شد. این محدودیت در لاگ سوئیت هم اعلان شده.
- **سهمیهٔ رایگان مدل‌ها** گذراست و خارج از کنترل پروژه؛ رفتار سیستم در برابرش (شکست شفاف +
  علت ثبت‌شده) آزموده و درست است.
- **نشست‌های OC در حافظه‌اند** — پس از ری‌استارت پنل، لاگین دوباره لازم است (رفتار پلتفرم، نه باگ).

## ۶) امنیت و منابع موبایل

- همهٔ فروشگاه‌های داده 0600: `tasks.json`, `memory.json`, `panel_admin.json` (بررسی شد).
- `panel_admin.json` (PBKDF salt/iterations/hash) و رمز پنل **دست‌نخورده**؛
  همهٔ مسیرهای حافظه/وظایف پشت auth+CSRF پنل (401 بدون نشست — تست شد).
- گیت requestcheck قبل از مدل؛ وظیفهٔ خطرناک failed بدون retry؛ secrets در رجیستر سخت-رد.
- منابع: حداکثر ۲ کارگر، کف ۴۵۰MB RAM آزاد برای claim، پورت‌های اجرا 8610–8659 رزروشده،
  stdlib-only. در پایان: RAM آزاد ≈۱۳۹۴MB؛ پنل 8580 و پل 4556 LISTENING؛ صف queued=0.
- `projects/دستیار` و سرویس‌های شخصی ترمینال **دست‌نخورده** (history دستیار: 2026-11-08).

## ۷) بکاپ‌ها و بازیابی

- **بکاپ پیش از P7**: `backups/p7-prep/` — ۲۱ فایل (snapshot کامل پیش از اولین تغییر P7).
- **بکاپ‌های خودکار پیش از حذف**: `backups/<project>/<project>-<ts>.zip` برای هر حذف.
- **جامانده‌های پاک‌شده**: `backups/p7-strays/p7x-mem-172226.json`.
- **بازیابی**: `bash scripts/ai-factory-stop` → کپی فایل‌های مربوطه از `backups/p7-prep/`
  به محل اصلی (core/, dashboard/, scripts/) → `bash scripts/ai-factory-start`.
  برای بازگردانی یک پروژه: زیپ داخل `backups/<name>/` را در `projects/` باز کنید.

## ۸) راهنمای استفاده

```bash
# ورود به پنل (بعد از هر ری‌استارت)
scripts/ai-factory-panel-login          # رمز: از ~/.af-panel/panel-pass.txt (AF-05.1 — پیش‌فرض ثابت حذف شد)

# شروع/توقف پنل
scripts/ai-factory-start | scripts/ai-factory-stop

# دموی چند-عاملهٔ آماده (۳ عامل، ۲ پروژه، هم‌زمانی واقعی)
bash scripts/ai-factory-demo-p7
```

در پنل (`http://127.0.0.1:8580`): کارت **«عامل‌ها و وظایف»** —
شروع orchestrator (۱ یا ۲ کارگر)، ثبت عامل، ثبت وظیفه (پروژه/عامل/هدف)،
مشاهدهٔ زندهٔ صف و عملکرد هر عامل؛ بروزرسانی خودکار هر ۵ ثانیه.

API اصلی: `POST /api/tasks` (project, agent, goal, max_attempts)،
`POST /api/orchestrator/start|stop`، `GET /api/orchestrator`،
`GET|POST /api/memory[/set|/delete|/namespaces|/agents|/agents/reset]`،
`POST /api/agents` + `POST /api/agents/update` (+فیلد اختیاری `model`).
