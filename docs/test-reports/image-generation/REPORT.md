# Professional Image Generation — قابلیت واقعی و محدودیتها

## ۱. وضعیت واقعی محیط (RW فقط)
- **ابزار محلی:** `python3 3.14.10`، **Pillow 12.3.0**، `numpy`، `ffmpeg 9.0.2`، `cwebp`، `node`.
- **غیرموجود:** ImageMagick (`convert/magick`)، Inkscape، rsvg-convert، GIMP/Krita، optipng/pngquant/oxipng، Cairo/CairoSVG، OpenCV، torch/diffusers/transformers.
- **Provider متنی:** OpenCode `2.2.6`running (PID 30202)؛ `ModelGateway` فقط modality متنی دارد، **هیچ route/image modalityای وجود ندارد**.
- **مدل تصویر قابل مشاهده در هارنس:** `opencode/grok-imagine-image-2.0` (active در فهرست هارنس) — ولی **Credential معتبر نیست**.
- **اعتبارها (بدون افشا):** متغیرهای محیطی `OPENAI_API_KEY`، `ANTHROPIC_API_KEY`، `GOOGLE/GEMINI`، `FAL`، `REPLICATE`، `STABILITY`، `HF_TOKEN` و … همگی **unset**؛ `~/.config/opencode/opencode.json` فقط مدل پیشفرض، **auth.json وجود ندارد**. `~/.netrc` وجود ندارد. هیچ کلیدی چاپ یا ذخیره نشد.
- **هزینه:** هیچ API پولی یا خرید/اشتراکی انجام نشد.

## ۲. تلاشreal تولید تصویر
یک درخواستreal با پرامپت دقیق «روباه دانا»، سبک گواش دستی، بافت کاغذ، کیفیت تجاری، پسزمینه سفید صاف — ارسال شد.
**نتیجه: BLOCKED — `Invalid credential`.** خطا در `data/image_provider_probe.json` فقط بهصورت متن کوتاه و بدون هیچ secret ثبت شد. **تصویر حرفهای تحویل نشد و هیچ تصویر جعلی/جایگزین معرفی نشد.** تکرار درخواست بدون اعتبار معتبر انجام نشد.

## ۳. تفاوتreal تصویر با SVG/برنامهای
- **تولید واقعی:** مدل diffusion/بصری از پرامپت، بافت قلم و نور و ترکیببندی یادگرفتهشده خلق میکند؛ خروجی raster با جزئیات نقاشی دستی و قابلیت قابلیت حالت ثابت شخصیت با reference.
- **SVG:** هندسه برداری تعریفشده توسط کد است؛ قابل/zoom ولی **تصویرسازی نیست** و نباید جایگزین حرفهای معرفی شود.
- **Pillow محلی:** پردازشreal پیکسل (برش، آلفا، resize، sprite sheet) است، ولی **هیچ سبک هنری خلق نمیکند**؛ الگویprogrammatic/test است، نه اثر گواش.

## ۴. معماری پیادهشده (additive، مستقل از ModelGateway)
- `core/image_providers.py` — لایه Provider مستقل با `ImageProvider` Protocol، `ImageResult`، سه Provider:
  - `harness-opencode-image` (`opencode/grok-imagine-image-2.0`) → **BLOCKED** با دلیلreal credential،
  - `opencode-image` → **BLOCKED** (مسیر image در OpenCode محلی وجود ندارد)،
  - `local-pillow` → **AVAILABLE** (پردازشreal، صریحاً non-generative).
- `config/image_providers.json` — Providerها/مدل/فعالسازی جدا از تنظیمات متنی؛ **هیچ مقدار credential ذخیره نمیشود**؛ `active` خالی است و Provider پولی بدون مجوز هزینه active نمیشود.
- `core/tool_registry.py` + `tool_executor.py` — ابزارهای مجاز `image.generate` (scope `image:generate`) و `image.process` (scope `image:write`)؛ مسیرها از همان SecurityPolicy عبور میکنند. Provider مسدود **هیچ فایلی نسازد** (تستشده).
- `data/image_provider_probe.json` — نتیجه کوتاه و redacted تلاشreal.
- تستها: `core/tests/test_image_provider.py` **8/8**.

## ۵. خروجیreal پردازش محلی (نمونه تست، NOT artwork)
نمونهها صریحاً `TEST_PATTERN_` نامگذاری شدند تا هرگز بهعنوان تصویرسازی حرفهایreports نشوند:
- `TEST_PATTERN_cutout.png` — 512×512 RGBA، آلفا `(0,255)`، sha `c6e76604…a3576f` (real white→alpha).
- `TEST_PATTERN_cutout_256.png` — 256×256 RGBA، LANCZOS، sha `4cd03c88…d10717`.
- `TEST_PATTERN_sheet_4x4.png` — Sprite Sheet 4×4 با frame 64×64، همان sha و ابعاد 256×256.
همه از طریق `image.process` و ToolExecutorreal تولید و با Pillow مجدداً بررسی شدند.

## ۶. نتایج آزمون
- **PASS:** شناساییreal ابزارها/مدلها/اعتبارها بدون افشا؛ جداسازی Provider تصویر از ModelGateway؛ مسدود بودن صادقانه Generator؛ ثبتprobe بدون secret؛ PNG شفافreal، resize و Sprite Sheetreal؛ اسکوپها؛ رگرسیون Core **206/206**، Smart Release **18/18**، AF suites **79/79**، Health `200/v0.47.0`.
- **FAIL:** ندارد (تلاش Generator بهعنوان BLOCKED ثبت شد، FAIL جعلی نیست).
- **BLOCKED:** تولید تصویر گواش/PNG حرفهای (`Invalid credential`)؛ Godot/Unityreal؛ حالتهای ثابت شخصیت با مدل؛ ImageMagick/Inkscape/GIMP.
- **NOT VERIFIED:** یکپارچگی ظاهری در چند حالت، کیفیت تجاری، import/meta Unity، نرخ فریمreal، اتصال هارنسimageبه سرویس AI Factory.

## ۷. پیشنیازها و بدهی
1. اعتبار معتبر image provider + مجوز صریح هزینه؛ سپس active کردن Provider در config (بدون ذخیره کلید).
2. اتصالreal Adapter به API تصویر (Current: قرارداد + BLOCKED، چون OpenCode محلی image route ندارد).
3. پس از اعتبار: تست reference-based consistency، PNG آلفا، sprite sheet و Unity metadata.
4. نصب اختیاری ImageMagick/Inkscape (فقط با مجوز) برای بهینهسازی.

## ۸. حفاظت
HEAD `3878db2`، commitnew **۰**، uncommitted **۱۳۲** (۱۲۸ پیشین + فایلهایnew). Workflow «روباه دانا» بدون تغییر: `AWAITING_USER_REVIEW`، `s03-art`، rev **43**. پروژه Moallem و بازی تغییری نکردند. پروژههای موقت پاک شدند.
