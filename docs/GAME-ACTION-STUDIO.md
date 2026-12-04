# استودیوی بازی اکشن AI Factory

## معماریreal
- قالب: `core/assets/games/action3d/` — Three.js **r180** محلی، importmap، بدون CDN.
- ایجاد/اجرا/APK: `core/game_template.py` (`create`, `run`, `apk`, `run_full`).
- دارایی: `core/game_asset_pipeline.py` — بررسیreal GLB/GLTF/PNG/JPG/WebP، شمارش Mesh/Material/Texture/Animation/Skin، ثبت منبع و مجوز؛ `generate_concept_art` فقط تصویر دوبعدیreal با Cloudflare است.
- شخصیت/انیمیشن: `js/character.js` — AnimationMixer + State Machinereal + انیمیشن رویهای برای voxel/low-poly.
- مبارزه: `js/combat.js` — HP، Damage، Cooldown، Combo، Dodge، Special، Ultimate، Knockback، دشمن/موج/باس فازهایreal و قابل ثبت.
- VFX: `js/vfx.js` — particle poolreal با کیفیتlow/medium/high و ۹ preset.
- محیط/دوربین: `js/environment.js` + `js/core.js` — OrthographicCamera ایزومتریک دنبالشونده، fog، نور/سایه، موانع و spawn.
- QA: `core/game_qa.py` — پروفایل `Poco X3 Pro / Android 12 / ARM64` و جداسازی تست کد/مرورگر/WebGL/APK/دستگاه.

## Workspace
تب «بازی سهبعدی» در `dashboard/factory.html` به APIreal `/api/game/status|create|run|apk|art` متصل است.

## محدودیت صریح
مدل GLB نمونه دارای Animation Clipreal (`IdleSpin`) است ولی **Skeleton ندارد** (`skeleton=false`)؛ Factory مدل/ریگ سهبعدی اختصاصی تولید نمیکند. Cloudflare فقط Concept Art/Texture دوبعدی میسازد. WebGL در Chromium headless با `CONTEXT_LOST_WEBGL (37442)` مواجه میشود؛ بنابراین تست بصریreal GPU/dستگاه **NOT TESTED** است، در حالی که منطق صحنه/GLB/انیمیشن/مبارزه توسط self-testreal DOM تأیید میشود.
