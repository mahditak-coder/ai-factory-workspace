# Character Artist v3 — professional concept characterisation

## خلاصه
بهتر شد: سه شخصیتreal 1024×1024 با مدل رایگان生产的 شدند و از نظر سبک 3D Stylized، نور و پالت یک خانوادهٔ هنری منسجماند؛ Bible v3 دارای شخصیتپردازی مفهومی کامل (معنا، نماد، اخلاق، نقاط قوت/ضعف، زبان بدن، حالتها، روابط، نشانهها و ممنوعیتها) است؛ SVG v3 معتبر و self-contained است.
 هنوز مشکل: مدل رایگان Reference Image ندارد، بنابراین تثبیت هویت مبتنی بر تصویر مرجع NOT VERIFIED است؛ مدل سهبعدی و دارایی آماده انیمیشن وجود ندارند؛ رند واقعی متن فارسی SVG NOT TESTED است.
 نتیجه: از نظر مفهومی و هنری **قابل تأیید بهعنوان Concept Art**، ولی **نه** بهعنوان مدل سهبعدی/دارانی تولیدی نهایی.

## وضعیت واقعی قبل
HEAD `3878db2`، 142 uncommitted، Workflow `wf-2cb419bb6cf3`، `s04-character` AWAITING_USER_REVIEW v2. Art Direction v6 `1f4c0d5b…` و GDD v5 `78b7432f…` مصوب و بدون تغییر. v2 در `spec/archive/character-bible-v2.md` و `spec/archive/character-sheet-v2.svg` و تاریخچه Workflow حفظ شد.

## مدل و هزینه
Provider `openrouter-image`، مدل دقیق `recraft/recraft-v4.1-flash-v2:free`، 3 درخواست مستقلogenicityZero-cost via `image.request_approval` → `image.decide` → `image.generate` (هرکدام یکبار). مدل پولی/fallback/retry کور وجود نداشت. usage entries = 8، مجموع هزینه = **0.0 USD**. تصویر ردشده `trio-group.png` مرجع نشد.

## تصاویرreal
| نام | Sha256 | ابعاد | حجم |
|---|---|---|---|
| `assets/generated-tests/character-universe-v3/dana-concept.png` | `d0b614640c3d9a473e7688f6cfa4d3ea07156948e314ef62359321a6f0102c14` | 1024×1024 RGB | 865,093 B |
| `.../danoosh-concept.png` | `7f94900e482b68676e774c4a7064d3080b188d6fd39c2f12ced24297a555e16f` | 1024×1024 RGB | 837,950 B |
| `.../chabak-concept.png` | `767f470dfd509d02ef57906a55f2c84ec3bfbbdfec0caa19c11a9c2bf28b772b` | 1024×1024 RGB | 820,191 B |
همه WebPreal را با Pillow به PNG معتبر تبدیل و verify شدند؛ 512px previewalso ساخته شد.

## اسناد v3
- `spec/character-bible.md` sha `08eafc6cc1a00d24b47de39e7b0323ba35b1282f3ee8e7c5823aeb4cafec5ac0` — فاقد mixed-script، دارای `## Identity` / `## Silhouette`.
- `spec/character-sheet.svg` sha `831582429f51ce29785e44a5c817eb16693e1f98b8cc67f4ffd801a3adb09fa1` — XML معتبر، بدون duplicate attribute، فونت DejaVuSans بهصورت base64 تعبیهشده و سه تصویرreal Embedded.

## جدول معیارها
| معیار | نتیجه | شاهد |
|---|---|---|
| 1. اعتبار XML | PASS | ET.parse موفق |
| 2. نمایش فارسی در رند واقعی | NOT TESTED | رندرر SVG مجاز وجود ندارد؛ فونت تعبیه وglyphها بررسی شدند |
| 3. تمایز سه شخصیت | PASS | شال/مدال، عینک/کتاب، گوشها/پاپیون در تصاویرreal قابل مشاهده |
| 4. هماهنگی سبک/نور/رنگ | PASS | بررسی بصری سه تصویر v3 |
| 5. تشخیص نقش از ظاهر | PASS | ژست دانا دعوتکننده، دانوش مشاهدهگر، چابک پرش/بازی |
| 6. دانا تنها راهنما | PASS | Bible و SVG صریحاً Danosh/Chabak را غیرراهنما میخوانند |
| 7. عدم استفاده از trio-group ردشده | PASS | فقط بهعنوان REJECTED ذکر شده |
| 8. صحت هشها | PASS | sha فایلها با رکوردها مطابق |
| 9. Concept Art vs 3D vs animation asset | PASS / NOT TESTED / NOT TESTED | Concept Art real؛ مدل 3D و دارایی انیمیشن وجود ندارند |

## محدودیتها
- Reference Image پشتیبانی نمیشود → حفظ هویت مبتنی بر تصویر مرجع **NOT VERIFIED**.
- نماهای جلو/پهلو/پشت و حالتهای چهرهreal بهصورت جداگانهproduction نشدند (در SVGbrای آنها NOT TESTED درج شد).
- مدل سهبعدی و Unity-ready asset وجود ندارند.
- فونت فارسی در SVG نیازمند viewer با RTL shaping است؛ رند واقعی NOT TESTED.

## وضعیت نهایی
Workflow `AWAITING_USER_REVIEW`، `s04-character`، v3، rev **76**؛ مرحله بعدی آغاز نشد. Core 227/227، Health 200، Git 142، 0 commit. Moallem untouched.
