# Professional Multi-Provider Image Generation — گزارش پیادهسازی واقعی

## ۱. بررسی repository-first
پایه: HEAD `3878db2`، ۰ commitnew، **۱۳۲ uncommitted**، Health `200/v0.47.0`. بررسی شدند: `core/image_providers.py`، `config/image_providers.json`، `core/tool_registry.py`، `core/tool_executor.py`، `core/boundary.py`، تستها و تنظیمات. **سیستم موازی نساختم**؛ لایه موجود ImageProvider را گسترش دادم.

## ۲. شواهد مستندات رسمی (بدون حدس)
- **OpenAI** — https://platform.openai.com/docs/api-reference/images/create :
  مدلها `gpt-image-2.6-sunburst` (کیفیت بالا/ویرایش دقیق) و `gpt-image-2.6-flare` (سریعتر)؛ `POST /v1/images/generations` و `POST /v1/images/edits`؛ JSON شامل `model,prompt,n,size,output_format:"png",quality`، `background:"transparent"`، و `images:[{image_url}]` (تا 16 مرجع)؛ پاسخ `data[0].b64_json` و `usage`.
- **Google** — https://ai.google.dev/gemini-api/docs/image-generation?api=rest :
  `gemini-nano-banana-2.1` و `gemini-3-pro-image`؛ `POST https://generativelanguage.googleapis.com/v1beta/interactions`، هدرهای `x-goog-api-key` و `Api-Revision: 2026-05-20`؛ `input` آرایهای از `{type:text}` و `{type:image,mime_type,data(base64)}`؛ `response_format`؛ `previous_interaction_id` برای multi-turn؛ پاسخ `output_image.data`. حداکثر مرجع: 14 (Nano Banana 2.1) / 5 (Pro).
- **BFL** — https://docs.bfl.ai/quick_start/generating_images و https://docs.bfl.ai/api_integration/integration_guidelines :
  `POST /v1/flux-2-max` و `/v1/flux-2-pro`، هدر `x-key`، بدنه `prompt,width,height,input_image[_N]` (تا 8 مرجعvia URL)، پاسخ `id` + `polling_url`، polling تا `status=Ready`، سپس `result.sample` (لینک ۱۰دقیقهای)؛ 402=اعتبار ناکافی، 429=rate limit.

## ۳. پیادهسازیreal
- `core/image_remote.py` — سه Adapter پشت **یک رابط**: `OpenAIImageProvider`, `GeminiImageProvider`, `BFLImageProvider`. transport قابل تزریق (`_http`, `_download`) تا全部 تماسها mock شوند. Generate + Edit + reference + PNG + size + quality + timeout + خطاهایprovider-specific (redacted).
- `core/image_governance.py` — درخواست تأیید تکبارهمجهربه hash دقیق درخواست؛ **بدون auto-approve و بدون timeout approve**؛ تخمین هزینه از config (null = رد)، حد per-request و daily، usage tracking. **هیچ تضمین سختگیرانهای ادعا نمیشود**؛ صورتحساب provider مرجع است.
- `core/image_assets.py` — ذخیرهreal PNG با validation (magic+PIL)، **نسخهگذاری و عدم overwrite**، sidecar شامل provider/model/prompt hash/reference hashes/dimensions/usage/cost/approval. مسیرها فقط داخل پروژه (`paths.project_path`).
- `core/image_providers.py` — ثبت Adapterها بدون سیستم موازی (lazy import)، Provider مستقل از ModelGateway متنی.
- `core/tool_registry.py` + `tool_executor.py` — ابزارهای `image.request_approval`، `image.decide`، `image.generate` (scope `image:generate`) و بررسی مسیر خروجی.
- `config/image_providers.json` — فقط **نام env**ها، NOT مقدار secret؛ تخمین هزینه `null` (پیش از هر تماس پولی باید توسط اپراتور تنظیم شود).

## ۴. تستها (همهexternal calls mock)
`core/tests/test_image_remote.py` **9/9 PASS**: generation/edit OpenAI با مرجع، Gemini multi-turn + محدودیت مرجع، BFL polling + رد مرجع محلی، auth failure (401)، malformed JSON، timeout، missing credential، cost-unknown/limit rejection، approval pact، versioning/عدم overwrite، path restriction، و **عدم وقوع هرگونه network real** (urlopen patched to raise).
رگرسیون: Core **215/215** (209 unittest)، Smart Release **18/18**، AF suites **88/88**، Health `200`. `core/tests/test_image_provider.py` 8/8 و workflow gate 12/12 بدون افت.

## ۵. وضعیت اتصال و هزینه
**هیچ تماس پولی واقعی انجام نشد. هیچ کلیدی خوانده/چاپ/ذخیره/committed نشد.** وضعیت اعتبارها:
- `OPENAI_API_KEY` — **unset**
- `GEMINI_API_KEY` — **unset**
- `BFL_API_KEY` — **unset**
هر سه Adapter وضعیت `BLOCKED / credential unset / active=false / authenticated=false` دارند. **هیچ Providerمتصل اعلام نمیشود** تا authenticatereal موفق ثبت شود (NOT VERIFIED).

## ۶. وضعیتها
PASS: مستنداترسمی بررسیشده؛ رابط واحد سه Provider؛ mock-testها؛ approval/cost/path governance؛ asset versioning+PNG validation؛ رگرسیون کامل.
FAIL: ندارد.
BLOCKED: تماس واقعی هر سه Provider (credential unset + تخمین هزینه null)؛ BFL مرجع محلی (آپلود طبق مستندات تأییدنشده؛ فقط URL مجاز).
NOT VERIFIED: سازگاری واقعی API (فقط مستندات + mock)، کیفیت/هزینه واقعی، حفظ هویت شخصیت در چند حالت، multi-turn واقعی، اتصالreal.

## ۷. فایلها و Git
جدید: `core/image_remote.py`, `core/image_governance.py`, `core/image_assets.py`, `core/tests/test_image_remote.py`, همین report.
تغییر: `core/image_providers.py`, `core/tool_registry.py`, `core/tool_executor.py`, `config/image_providers.json`.
HEAD `3878db2`، commitnew **۰**، uncommitted **۱۳۷**. Workflow «روباه دانا» بدون تغییر (`AWAITING_USER_REVIEW`، `s03-art`، rev 43)؛ Moallem untouched؛ Character Artist اجرا نشد.

## ۸. گام بعدی دقیق برایfirst approved paid generation
1) سه secret را **فقط در محیطprocess** تنظیم کن (`OPENAI_API_KEY` / `GEMINI_API_KEY` / `BFL_API_KEY`) — نه در repository و نه در JSON.
2) `estimated_cost_usd` را در `config/image_providers.json` از pricing **جاری** همان provider وارد کن (غیرsecret). بدون آن درخواست رد میشود.
3) `image.request_approval` با `{provider,model,quality,prompt,size,references,operation,output}` صدا بزن تا `approval_id` + هزینه تخمینی صادر شود.
4) کاربر صریحاً `image.decide` با `decision:"approve"` ثبت کند (هیچ self-approval مجاز نیست).
5) `image.generate` با **همان دقیقاً فیلدها** + `approval_id` + `confirmed_cost_usd` فراخوانی شود؛ تنها آنگاه تماس پولی واقعی رخ میدهد. fallback خودکار وجود ندارد.
