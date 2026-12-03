# موتور بازی دوبعدی وب — واقعی

`core/engines/game2d.py` → `game2d-web` (`type_id=game2d`)؛ قالب در `core/assets/games/2d/`.

**واقعی و تستشده:** Canvas 2D، سه مرحلهٔ واقعی (جنگل/غار/قلعه) با سختی متفاوت، منوی شروع/پایان، حرکت کیبورد و لمس (Pointer Events)، پرش و گرانش، برخورد AABB، دوربین دنبالشونده، امتیاز و جان، سکه و دشمن، ذخیرهٔ پیشرفت در `localStorage`، توقف/ادامه/شروع دوباره، صدای WebAudio، Asset محلی (`coin.svg`, `jump.wav`)، اجرای آفلاین و تست در Chromium در عرض ۵۰۰ و ۳۶۰ پیکسل.

**پشتیبانی نشده:** شبکهٔ多人، موتور فیزیک خارجی، Texture atlas، سطح موبایلreal لمسی، Music حرفهای.

**اثبات:** `core/tests/test_game_engines.py::test_game2d_three_levels_real_play` — خودآزمایی درونمرورگر ۱۶ چک واقعی از جمله پیمایش مرحله ۱→۲→۳، برد/باخت، ذخیره و Assetها.
