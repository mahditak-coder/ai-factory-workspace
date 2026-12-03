# AF-56 — بازیابی مجوزها و رفعstall Workspace (شواهد)

## علت و اصلاح
- علت AF-55: Workspace فقط به رویداد SSE `permission.asked` تکیه داشت و هیچگاه `/api/oc/permissions` راpoll نمیکرد؛ SSE در لحظهٔ بحرانی بسته/重组 شد و رویداد مجوز گم شد،tool در حالت `running` منتظر مجوز ماند، رابط هشدارstall ۹۰ثانیهای داد، کاربر لغو کرد وturn với `Step interrupted` تمام شد، سپس «ادامه» چرخه را تکرار کرد.
- اصلاح:
  - `core/opencode_bridge.py`: `reply_once()` قفلشده (جلوگیری از پاسخ دوباره/متناقض)، `expire_permission()` با officials decision `reject` + پیام«درخواست مجوز بدون پاسخ منقضی شد»، watcher تکبا TTL پیشفرض ۳۰۰s (`AF_PERMISSION_TTL_S`) و **snapshot legacy** فقط پس از دردسترس شدن OpenCode، `state()` با `pending_permissions/awaiting_permission` و settlement واقعی براساس assistant message terminal (نه busy陈旧).
  - `core/server.py`: `/api/oc/permissions` قراردادreal (`session`, `permissions`, `pending_count`, `awaiting_permission`) و نرمالسازی پارامتر query؛ `/api/oc/permission` از `reply_once` استفاده میکند و reject با پیامreal میفرستد؛ watcher در `main()` آغاز میشود.
  - `dashboard/work.js`:poll مجوزها هنگامopen session، select session، reconnect SSE، recovery و هر ۵ ثانیه؛ نمایش全部 مجوزهای معلق همان session با `data-rid` واقعی؛ هشدار «منتظر تأیید شما» بجایstall اشتباه؛ پاسخ از طریق `/api/oc/permission` با همان rid و بازبینیrealپس از پاسخ.

## نسخه پشتیبان
`backups/af56-20261125-182906/` شامل هفت فایل تغییریافته.

## آزمونreal
| آزمون | نتیجه |
|---|---|
| مجوز قدیمی اسnapshot شود و منقضی نشود (TTL=10, legacy) | PASS — `per_21343e…` پس از ۱۶s هنوز pending ماند |
| انقضای مجوز جدیدپس از آغاز watcher (TTL=10) | PASS — لاگ `expired after 10s`؛tool error `permission.rejected` با پیام دقیق؛ pending=0؛ assistant `finish=stop` |
| وضعیتrealپس از انقضاء | PASS — `running=False`, `awaiting_permission=False` |
| رد مجوز با `/api/oc/permission` | PASS — tool error `{"type":"permission.rejected","message":"کاربر مجوز را رد کرد"}` |
| پاسخ دوباره به همان rid | PASS — «مجوز قبلاً پاسخ داده شده یا منقضی است» (هیچ عملیات متناقض) |
| UI: مجوز ایجادشدهpre.page-open بازیابی بدون رویدادnew (موبایل 390) | PASS — `.af-perm[data-rid=…]` نمایش یافت |
| تأییدrealبا همان rid و ادامهٔ مدل | PASS — pending=0، assistant/tool-callsnew |
| بدون خطای JS/API (پس از ورود) | PASS |
| Unit `test_af56_permissions` | 3/3 PASS |

**آزمونrealچندمرحلهای بدون Resume دستی:** همان جریان «ایجاد مجوز → قطع/غیاب رویداد → بازیابی → پاسخ → ادامهٔ مدل» در sessionnew و مدلreal `big-pickle` اجرا شد؛ مدل بدون دخالت دستیturnخود را ادامه داد (PASS).

## وضعیت Session قدیمی «باهوش کوچولو»
در نخستین تلاش آزمون TTL=10، watcher قبل از دردسترس بودن OpenCode آغاز شد، اسnapshotlegacy خالی ماند و مجوز قدیمی `per_212d702ce…` **بهطور ناخواسته منقضی شد**. این یک اشتباه آزمونی بود و صریحاً ثبت میشود؛ بلافاصله کد اصلاح شد تا اسnapshotlegacy تنها پس از اتصالreal OpenCode انجام شود و آزمون بعدی PASS شد. فایلها/پروژهٔ «باهوش کوچولو» تغییری نکردند. اکنون آن session: `running=False`, `outcome=interrupted`, pending=0؛ برای ادامه needs explicit user message — هیچ اقدام خودکار دیگری نیاز نیست.

## NOT TESTED
- همزمانی تأیید و انقضاء (تنها توسط قفل one-shot در Unit پوشش داده شد).
- هشدارstall در تمام عرضهاپس از تغییر مجدداً آزمون نشد (AF-53 44/44 قبلاً PASS بود).
