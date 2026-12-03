# وب/بازی وب → APK اندروید — واقعی، آفلاین، امضاشده

`core/engines/webapk.py` → `web-view-apk` (`type_id=web-apk`، نامهای مستعار `webpage-apk`, `game2d-web`, `game3d-web`). قالب بومی در `core/assets/android-webview/`.

**زنجیره واقعی** (`core/engines/build.py::run_apk_pipeline`، API `POST /api/engine/apk`):
Engine Selection → Environment → Build/Package → Sign → Artifact Verification → Runtime Verification → Release.
هر مرحله وضعیت مستقل دارد؛ شکست مرحله، مراحل بعد را متوقف میکند. ساخت/امضا توسط `core/engines/android.py` با aapt2+javac+d8+apksigner انجام میشود — موتور اندروید بازنویسی نشد.

**WebView بومی (بدون AndroidX):** Activity با `shouldInterceptRequest` وorigin مجازی `https://app.local/`، AssetManager محلی، MIME صحیح (`model/gltf-binary`, `model/gltf+json`, `application/javascript`, `application/wasm`, ...)، فاقد مجوز INTERNET، `file access` و mixed content خاموش، URLهای خارجی مسدود، JS Bridge وجود ندارد، چرخهٔ عمر Activity و destroyWebview مدیریت میشود.

**امضا:** فقط از کلید آزمایشی موجود `com.aifactory.test` طریق symlink موقت برای بستههای `com.aifactory.test.*` استفاده میشود؛ کلید انتشار/new key ساخته نشد. رمز کلید هرگز در argv/لاگ/APK قرار نگرفت.

**محدودیت صریح:** `zipalign` در محیط موجود نیست و ادعای اجرای آن نمیشود (تراز توسط `ziputil` داخلی). **هیچ دستگاهreal متصل به adb نیست** → نصب/اجرایreal روی گوشی **NOT TESTED** است؛ `apksigner verify`، `aapt2 dump badging`، classes.dex و محتوای Assetها واقعاً بررسی شدهاند. کنترل لمس/WebGL/GLB در APK فقط از طریق کد و داراییهای بستهشده قابل اثبات است، نه اجرایreal دستگاه.

**نمونهها:** Web App، بازی 2D سهمرحلهای و بازی 3D Three.js/GLB، هر سه در مسیر شواهد ایزوله ساخته و امضا شدند.


## رفع اشکالاتreal فاز پنجم (bugfix)

- منبع محلی ناموجود (`favicon.ico`) اکنون 404real برگردانده میشود؛ هرگز به شبکه سپرده نمیشود.
- `onReceivedError` فقط خطای صفحهٔ اصلی را سراسری نشان میدهد؛ خطاهای فرعی در `Log.w("AIFactoryWebView", ...)` ثبت میشوند.
- Overlay بازی 2D توسط `.overlay[hidden]{display:none}` واقعاً مخفی میشود و وضعیتها `MENU/PLAYING/PAUSED/WON/LOST` صریحاند.
- وضعیت Runtime به `DEVICE_CONNECTED / APK_INSTALLED / ACTIVITY_LAUNCHED / WEBVIEW_PAGE_LOADED / JS_EXECUTED / INTERACTION_VERIFIED` تفکیک شد؛ اتصال ADB بهتنهایی PASS محسوب نمیشود.
