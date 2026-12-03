# موتور بازی سهبعدی وب — واقعی (با محدودیت صریح)

`core/engines/game3d.py` → `game3d-web` (`type_id=game3d`)؛ قالب در `core/assets/games/3d/`.

**وابستگیهای واقعی و محلی:** Three.js `0.180.0` (`three.module.js` + `three.core.js`) و `GLTFLoader.js` + `BufferGeometryUtils.js` از همان نسخه، همگی کپی محلی؛ مدل `assets/models/box.glb` از نمونهٔ رسمی Khronos glTF-Sample-Models (Box.glb). **هیچ CDN و وابستگی آنلاین در زمان اجرا وجود ندارد.** مسیر import داخلی GLTFLoader محلی و اصلاح شده است.

**واقعی و تستشده در Chromium headless:** WebGL context، Scene، PerspectiveCamera، نور محیطی و جهتدار با سایه، Mesh/Geometry/Material، GridHelper، بارگذاریReal GLB توسط GLTFLoader و加入 به scene، کنترل دوربین (drag/keys/wheel)، انیمیشن چرخش و حرکت، طراحی واکنشگرا ۵۰۰/۳۶۰px، عدم خطای مدل.

**محدودیت صریح:** مدل GLB یک نمونهٔ استاندارد Khronos است، **مدل اختصاصی تولید نشده است**. سایهها در headless نرمSoftware رندر میشوند؛ سختافزار GPU و لمسreal دستگاه **NOT TESTED** است. برخی flagهای SwiftShader در این محیط WebGL را میشکنند؛ موتور از تنظیمات پیشفرض Chromium استفاده میکند.

**پشتیبانی نشده:** فیزیک کامل، DRACO/KTX2، انیمیشن اسکلتنیای اختصاصی، Multiplayer.
