"""AF NEXT Phase 3 — independent Specialist Agent contracts.

Each role has explicit inputs, responsibilities, allowed tool scopes, REAL
artifact paths and its own acceptance criteria.  No new model engine is added:
execution goes through ModelGateway, tools through ToolRegistry/ToolExecutor.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ArtifactSpec:
    path: str                    # relative to projects/<project>/
    format: str                  # md | html | json | py
    required_sections: tuple[str, ...] = ()

    def validate(self, content: str) -> str | None:
        if not content or not content.strip():
            return "خروجی خالی است"
        for section in self.required_sections:
            if section not in content:
                return "بخش اجباریmissing: " + section
        if self.format == "json":
            import json
            try:
                json.loads(content)
            except ValueError as exc:
                return "JSON نامعتبر: %s" % exc
        if self.format == "svg" and "<svg" not in content.lower():
            return "SVG معتبر یافت نشد"
        return None


@dataclass
class SpecialistRole:
    id: str
    title: str
    purpose: str
    inputs: tuple[str, ...]
    responsibilities: tuple[str, ...]
    allowed_scopes: tuple[str, ...]
    artifacts: tuple[ArtifactSpec, ...]
    acceptance: tuple[str, ...]
    depends_on: tuple[str, ...] = ()
    product_types: tuple[str, ...] = ("*",)

    def can_use(self, scope: str) -> bool:
        return scope in self.allowed_scopes

    def instruction(self, goal: str, context: dict | None = None) -> str:
        ctx = context or {}
        lines = [
            "نقش تو: " + self.title,
            "وظیفه: " + self.purpose,
            "هدف کاربر: " + str(goal)[:1200],
            "ورودیهای موجود: " + ", ".join(self.inputs),
            "مسئولیتها: " + " | ".join(self.responsibilities),
            "معیار پذیرش: " + " | ".join(self.acceptance),
            "فقط ابزارهای مجاز سطح دسترسی " + ", ".join(self.allowed_scopes) + " را بکار بگیر.",
            "خروجی را دقیقاً بهصورت markdown کامل بنویس؛فقط خروجی بنویس، توضیح اضافی نده.",
        ]
        if ctx:
            lines.append("اطلاعات قبلی (قابل ردیابی): " +
                         str(ctx)[:1200])
        for a in self.artifacts:
            secs = ("؛ بخشهای اجباری: " + ", ".join(a.required_sections)
                    if a.required_sections else "")
            lines.append("===FILE %s (%s)%s" % (a.path, a.format, secs))
        return "\n".join(lines)


ROLES: tuple[SpecialistRole, ...] = (
    SpecialistRole(
        "product-architect", "معمار محصول", "تحلیل نیاز، مخاطب و تعریف محصول",
        ("goal", "constraints"),
        ("Product Brief", "PRD", "non-goals", "success criteria"),
        ("project:read",),
        (ArtifactSpec("spec/product-brief.md", "md",
                      ("## Target User", "## Scope", "## Success Criteria")),),
        ("Product Briefrealبا مخاطب و معیار قابل تست",),
    ),
    SpecialistRole(
        "software-architect", "معمار نرمافزار", "معماری، فناوری و ساختار پروژه",
        ("product-brief.md", "project model"),
        ("ADR", "module boundaries", "test strategy"),
        ("project:read",),
        (ArtifactSpec("spec/architecture.md", "md",
                      ("## Decisions", "## Components", "## Test Strategy")),),
        ("تصمیمها قابل ردیابی و با ابزارهای موجود سازگار",),
        ("product-architect",),
    ),
    SpecialistRole(
        "ui-ux-designer", "طراح تجربه کاربری", "رابط فارسی RTL و Design System",
        ("product-brief.md", "architecture.md"),
        ("wireframe", "design tokens", "accessibility"),
        ("project:read", "project:write"),
        (ArtifactSpec("spec/design-spec.md", "md",
                      ("## Layout", "## Tokens", "## States")),
         ArtifactSpec("spec/wireframe.html", "html", ("<html", "dir=\"rtl\""))),
        ("رابطrealrender شود و حالتهای خالی/خطا/موفقیت تعریف شوند",),
        ("product-architect",),
    ),
    SpecialistRole(
        "game-designer", "طراح بازی", "مکانیک، مراحل و تعادل",
        ("product-brief.md",),
        ("mechanics", "levels", "balance"),
        ("project:read",),
        (ArtifactSpec("spec/game-design.md", "md",
                      ("## Mechanics", "## Levels", "## Balance")),),
        ("هر مرحله با معیارreal قابل تست",),
        ("product-architect",),
        ("webapp", "fullstack", "android", "webpage"),
    ),
    SpecialistRole(
        "visual-artist", "هنرمند بصری", "سبک هنری و داراییهایreal",
        ("product-brief.md", "game-design.md"),
        ("art direction", "asset manifest", "no fake assets"),
        ("project:read", "project:write"),
        (ArtifactSpec("spec/art-direction.md", "md",
                      ("## Style", "## Assets")),
         ArtifactSpec("spec/asset-manifest.json", "json")),
        ("فقط داراییهایreal موجود فهرست شوند؛ موارد ساختگی NOT VERIFIED",),
        ("product-architect",),
    ),
    SpecialistRole(
        "audio-designer", "طراح صدا", "مشخصات صوتی و هماهنگی",
        ("product-brief.md", "game-design.md"),
        ("audio spec", "real files only"),
        ("project:read",),
        (ArtifactSpec("spec/audio-spec.md", "md",
                      ("## Music", "## Effects", "## Availability")),),
        ("بدون ابزارreal، فقط مشخصات؛ ادعای فایل صوتی ممنوع است",),
        ("product-architect",),
    ),
    SpecialistRole(
        "developer", "توسعهدهنده", "پیادهسازیreal کد و داراییها",
        ("architecture.md", "design-spec.md"),
        ("source code", "tests", "build-ready layout"),
        ("project:read", "project:write", "shell:execute", "tests:run"),
        (ArtifactSpec("src/game.py", "py", ("def ",)),),
        ("کدreal قابل اجرا و تست",),
        ("software-architect", "ui-ux-designer"),
    ),
    SpecialistRole(
        "qa-engineer", "مهندس کیفیت", "تست مستقل عملکرد، رابط و امنیت",
        ("implementation", "product-brief.md"),
        ("independent tool execution", "verdicts", "evidence"),
        ("project:read", "tests:run", "security:read", "shell:execute"),
        (ArtifactSpec("spec/test-report.md", "md",
                      ("## Results", "## Evidence")),),
        ("PASS فقط با شاهد ابزار واقعی؛NOT VERIFIED جدا ثبت شود",),
        ("developer",),
    ),
    SpecialistRole(
        "security-reviewer", "بازبین امنیت", "ممیزی مجوزها و محتوای قابل انتشار",
        ("test-report.md", "source"),
        ("secret scan", "permission audit", "release decision"),
        ("project:read", "security:read"),
        (ArtifactSpec("spec/security-report.md", "md",
                      ("## Findings", "## Decision")),),
        ("هیچ Secret واقعی در خروجی باقی نماند",),
        ("developer",),
    ),
)

# AF NEXT — Human-Gated Workflow roles. Additive: the original nine roles and
# their tests/planning stay untouched; these roles drive the staged studio DAG.
EXTRA_ROLES: tuple[SpecialistRole, ...] = (
    SpecialistRole("product-director", "مدیر محصول", "سند محصول، مخاطب و تجربهٔ موردنظر",
        ("goal", "constraints"), ("Product Brief", "audience", "experience goals"),
        ("project:read",), (ArtifactSpec("spec/product-brief.md", "md",
            ("## Target User", "## Scope", "## Success Criteria")),),
        ("سندrealبا مخاطب و معیار قابل بررسی",)),
    SpecialistRole("game-designer-gdd", "طراح بازی", "مکانیک، مراحل و جریان بازی",
        ("product-brief.md",), ("mechanics", "levels", "flow"),
        ("project:read",), (ArtifactSpec("spec/game-design.md", "md",
            ("## Mechanics", "## Levels", "## Flow")),),
        ("هر مرحله قابل تستreal",), ("product-director",)),
    SpecialistRole("art-director", "مدیر هنری", "سبک، رنگ، نور و فرم 2.5D",
        ("product-brief.md", "game-design.md"), ("style", "palette", "lighting"),
        ("project:read",), (ArtifactSpec("spec/art-direction.md", "md",
            ("## Style", "## Palette", "## Lighting")),),
        ("مرجع بصریrealو قابل پیادهسازی",), ("product-director",)),
    SpecialistRole("character-artist", "هنرمند شخصیت", "Character Bible و شیتreal",
        ("art-direction.md",), ("character bible", "sheet", "silhouette"),
        ("project:read", "project:write"),
        (ArtifactSpec("spec/character-bible.md", "md", ("## Identity", "## Silhouette")),
         ArtifactSpec("spec/character-sheet.svg", "svg")),
        ("SVGrealقابل نمایش و بزرگنمایی",), ("art-director",)),
    SpecialistRole("environment-artist", "هنرمند محیط", "طراحی محیط و نقشه صحنهها",
        ("art-direction.md", "game-design.md"), ("level map", "depth layers"),
        ("project:read", "project:write"),
        (ArtifactSpec("spec/environment-design.md", "md", ("## Layout", "## Depth")),
         ArtifactSpec("spec/level-map.svg", "svg")),
        ("نقشهrealقابل نمایش",), ("art-director",)),
    SpecialistRole("ui-game", "طراح UI/UX", "رابط، جریان تعامل و نمونه صفحات",
        ("product-brief.md", "art-direction.md"), ("flow", "wireframe"),
        ("project:read", "project:write"),
        (ArtifactSpec("spec/design-spec.md", "md", ("## Layout", "## States")),
         ArtifactSpec("spec/wireframe.html", "html", ("<html",))),
        ("صفحهرئال render شود",), ("product-director",)),
    SpecialistRole("technical-artist-25d", "Technical Artist 2.5D", "لایهبندی، عمق، دوربین و Pipeline",
        ("art-direction.md", "environment-design.md"), ("parallax", "camera", "asset pipeline"),
        ("project:read",), (ArtifactSpec("spec/technical-art-25d.md", "md",
            ("## Layers", "## Camera", "## Pipeline")),),
        ("معماری قابل ارتقا به 3D مستند باشد",), ("environment-artist", "ui-game")),
    SpecialistRole("animator", "انیماتور", "انیمیشن و حالتهای شخصیتها",
        ("character-bible.md", "technical-art-25d.md"), ("states", "timing"),
        ("project:read",), (ArtifactSpec("spec/animation-spec.md", "md",
            ("## States", "## Timing")),),
        ("حالتهاrealتعریف و قابل تست",), ("character-artist", "technical-artist-25d")),
    SpecialistRole("audio-game", "طراح صدا", "صدا، موسیقی و افکت واقعی",
        ("game-design.md",), ("sfx", "music", "availability"),
        ("project:read", "media:write"),
        (ArtifactSpec("spec/audio-spec.md", "md", ("## Music", "## Effects")),),
        ("فایل صوتیrealدر صورت وجود ابزار؛ Otherwise NOT VERIFIED",), ("game-designer-gdd",)),
    SpecialistRole("game-developer", "توسعهدهنده بازی", "پیادهسازی و یکپارچهای real",
        ("game-design.md", "technical-art-25d.md"), ("source", "integration"),
        ("project:read", "project:write", "tests:run"),
        (ArtifactSpec("src/game.py", "py", ("def ",)),),
        ("کدrealقابل اجرا",), ("animator", "audio-game", "ui-game")),
    SpecialistRole("qa-game", "مهندس کیفیت", "تست مستقل و Reportreal",
        ("src/game.py",), ("independent tools", "evidence"),
        ("project:read", "tests:run", "security:read"),
        (ArtifactSpec("spec/test-report.md", "md", ("## Results", "## Evidence")),),
        ("PASS فقط با شاهد ابزار",), ("game-developer",)),
    SpecialistRole("security-game", "بازبین امنیت", "امنیت و حریم خصوصی",
        ("test-report.md",), ("secret scan", "permissions"),
        ("project:read", "security:read"),
        (ArtifactSpec("spec/security-report.md", "md", ("## Findings", "## Decision")),),
        ("گزارشrealبدون Secret",), ("game-developer",)),
    SpecialistRole("release-engineer", "مهندس انتشار", "ساخت، بستهبندی و شواهدrelease",
        ("test-report.md", "security-report.md"), ("build", "evidence"),
        ("project:read", "release:export"),
        (ArtifactSpec("spec/release-evidence.md", "md", ("## Artifact", "## Decision")),),
        ("خروجیrealبا هش و وضعیت تست",), ("qa-game", "security-game")),
    SpecialistRole("android-developer", "توسعهدهنده اندروید", "چیدمان minimal و ساخت APK",
        ("architecture.md",), ("manifest", "java", "build"),
        ("project:read", "project:write", "build:android"),
        (ArtifactSpec("spec/android-build-notes.md", "md", ("## Build", "## Limits")),),
        ("APKrealامضا شده",), ("developer",)),
    SpecialistRole("ai-engineer", "مهندس AI", "ماژول عامل و پیکربندی real",
        ("architecture.md",), ("module", "config", "provider"),
        ("project:read", "project:write"),
        (ArtifactSpec("spec/ai-module-spec.md", "md", ("## Module", "## Provider")),),
        ("بدون کلید جاسازیشده",), ("software-architect",)),
)

# Phase 06 — roles required for the real collaboration workflow (additive).
EXTRA_ROLES += (
    SpecialistRole(
        "market-researcher", "تحلیلگر بازار", "تحلیل مخاطب، رقبا و فرصتهایreal",
        ("goal", "product-brief.md"),
        ("audience", "competitors", "market-gap", "risk", "monetisation"),
        ("project:read",),
        (ArtifactSpec("spec/market-research.md", "md",
                      ("## Audience", "## Competitors", "## Opportunity", "## Risks")),),
        ("تحلیل مستند و قابل استناد (منبعreal در صورت موجود بودن)",),
        ("product-architect",)),
    SpecialistRole(
        "independent-critic", "منتقد مستقل", "ارزیابی بدون وابستگی به توسعهدهنده",
        ("goal", "product-brief.md", "artifacts"),
        ("gap-analysis", "issue-ranking", "ui-ux-critique", "release-blocker"),
        ("project:read",),
        (ArtifactSpec("spec/critical-review.md", "md",
                      ("## Verdict", "## Issues", "## Evidence")),),
        ("ایرادها با شماره و شاهد واقعی؛ تأیید صرف.report سازنده ممنوع",),
        ("developer",), ("*",)),
    SpecialistRole(
        "level-designer", "طراح مراحل بازی", "مراحل، منحنی سختی و پاداش",
        ("game-design.md", "art-direction.md"),
        ("levels", "difficulty-curve", "rewards", "playability"),
        ("project:read",),
        (ArtifactSpec("spec/level-design.md", "md",
                      ("## Levels", "## Difficulty", "## Rewards")),),
        ("هر مرحله قابل بازی و دارای معیارreal",),
        ("game-designer",), ("game", "game2d", "game3d")),
)

# Game-action production roles (real DAG participants in specialist_team).
EXTRA_ROLES += (
    SpecialistRole("game-director", "مدیر بازی", "کنترل هدف، دامنه و کیفیت کلی بازی",
        ("goal",), ("scope", "vision", "acceptance", "priority"), ("project:read",),
        (ArtifactSpec("spec/game-vision.md", "md", ("## Vision", "## Scope", "## Acceptance")),),
        ("دامنهreal و معیار قابل تست",), (), ("*",)),
    SpecialistRole("combat-designer", "طراح مبارزه", "مکانیک حمله، ترکیب، دوج و باس",
        ("game-design.md",), ("attacks", "combo", "damage", "boss-phases"), ("project:read",),
        (ArtifactSpec("spec/combat-design.md", "md", ("## Attacks", "## Damage", "## Boss")),),
        ("هر حمله دارای نتیجهٔ قابل اندازهگیریreal",), (), ("game", "game2d", "game3d")),
    SpecialistRole("technical-artist", "هنرمند فنی", "piperline دارایی، نور و بهینهسازی رندر",
        ("art-direction.md",), ("assets", "materials", "shadows", "budget"), ("project:read", "project:write"),
        (ArtifactSpec("spec/technical-art.md", "md", ("## Pipeline", "## Budget")),),
        ("budget مشخص و قابل اجرا در Three.js",), (), ("game3d", "webpage")),
    SpecialistRole("vfx-artist", "هنرمند جلوهها", "ذرات و افکتهای مبارزه",
        ("combat-design.md",), ("sparks", "fire", "ice", "lightning", "ultimate"), ("project:read", "project:write"),
        (ArtifactSpec("spec/vfx-design.md", "md", ("## Effects", "## Particle Budget")),),
        ("هر افکت قابل فعالسازیbase و دارای محدودیت ذرات",), (), ("game2d", "game3d")),
    SpecialistRole("ai-programmer", "برنامهنویس هوش بازی", "رفتار دشمن و باس",
        ("combat-design.md", "level-design.md"), ("enemy-ai", "waves", "boss-phases"), ("project:read", "project:write"),
        (ArtifactSpec("spec/ai-design.md", "md", ("## Enemies", "## Waves", "## Boss")),),
        ("رفتارreal قابل تست در صحنه",), (), ("game2d", "game3d")),
    SpecialistRole("gameplay-programmer", "برنامهنویس گیمپلی", "ادغام ورودی، انیمیشن و مبارزه",
        ("combat-design.md", "character-animation.md"), ("input", "state", "combat", "save"), ("project:read", "project:write"),
        (ArtifactSpec("spec/gameplay-impl.md", "md", ("## Input", "## State", "## Combat")),),
        ("نتیجهٔ حمله و برخورد قابل ثبت",), (), ("game2d", "game3d")),
    SpecialistRole("threejs-engineer", "مهندس Three.js", "صحنه، دوربین ایزومتریک و بارگذاری GLB",
        ("architecture.md", "asset-manifest.json"), ("scene", "camera", "gltf", "render"), ("project:read", "project:write"),
        (ArtifactSpec("spec/threejs-impl.md", "md", ("## Scene", "## Camera", "## GLTF")),),
        ("صحنهreal در Chromium و WebGL بارگذاری شود",), (), ("game3d", "webpage")),
    SpecialistRole("android-engineer", "مهندس اندروید", "بستهبندی WebAPK و مجوزها",
        ("architecture.md",), ("webapk", "manifest", "signing", "offline"), ("project:read", "build:android"),
        (ArtifactSpec("spec/android-build.md", "md", ("## APK", "## Permissions")),),
        ("APK امضاشده با SHA256real",), (), ("*",)),
    SpecialistRole("performance-specialist", "متخصص عملکرد", "پروفایل هدف و بودجه رندر",
        ("technical-art.md", "vfx-design.md"), ("fps", "memory", "quality", "budget"), ("project:read",),
        (ArtifactSpec("spec/performance-profile.md", "md", ("## Target", "## Quality", "## Budget")),),
        ("پروفایلreal قابل اعمال در تنظیمات کیفیت",), (), ("game2d", "game3d")),
)

# Unified production-studio roles with concrete output contracts.
EXTRA_ROLES += (
    SpecialistRole("factory-director", "مدیر کارخانه", "کنترل هدف کلی و تخصیص منابع",
        ('goal',), ('scope', 'resources', 'priority'), ('project:read',),
        (ArtifactSpec("spec/factory-director.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), (), ("*",)),
    SpecialistRole("product-manager", "مدیر محصول", "تبدیل نیاز به الزاماتfirst",
        ('goal',), ('requirements', 'priority', 'acceptance'), ('project:read',),
        (ArtifactSpec("spec/product-manager.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), (), ("*",)),
    SpecialistRole("project-manager", "مدیر پروژه", "زمانبندی و وضعیت مراحل",
        ('requirements',), ('schedule', 'status', 'risks'), ('project:read',),
        (ArtifactSpec("spec/project-manager.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('product-manager',), ("*",)),
    SpecialistRole("workflow-manager", "مدیر گردش کار", "ترتیب و وابستگی مراحل",
        ('schedule',), ('dag', 'gates', 'approval'), ('project:read',),
        (ArtifactSpec("spec/workflow-manager.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('project-manager',), ("*",)),
    SpecialistRole("resource-manager", "مدیر منابع", "بودجه و سهمیه منابع",
        ('goal',), ('budget', 'quota', 'limits'), ('project:read',),
        (ArtifactSpec("spec/resource-manager.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('factory-director',), ("*",)),
    SpecialistRole("agent-orchestrator", "هماهنگکننده ایجنتها", "اجرای ایمن و قابل ردیابی نقشها",
        ('dag',), ('dispatch', 'status', 'handoff'), ('project:read', 'project:write'),
        (ArtifactSpec("spec/agent-orchestrator.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('workflow-manager',), ("*",)),
    SpecialistRole("product-researcher", "پژوهشگر محصول", "تحلیل نیاز و سناریوها",
        ('goal',), ('user-needs', 'scenarios', 'insights'), ('project:read',),
        (ArtifactSpec("spec/product-researcher.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('product-manager',), ("*",)),
    SpecialistRole("competitor-analyst", "تحلیلگر رقبا", "بررسی محصولات مشابه",
        ('goal',), ('competitors', 'gap', 'positioning'), ('project:read',),
        (ArtifactSpec("spec/competitor-analyst.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('market-researcher',), ("*",)),
    SpecialistRole("product-strategist", "استراتژیست محصول", "تعریف ارزش و تمایز",
        ('market-research.md',), ('value', 'differentiation', 'roadmap'), ('project:read',),
        (ArtifactSpec("spec/product-strategist.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('competitor-analyst',), ("*",)),
    SpecialistRole("business-analyst", "تحلیلگر کسبوکار", "مدل درآمد و هزینه",
        ('product-strategy.md',), ('revenue', 'cost', 'risks'), ('project:read',),
        (ArtifactSpec("spec/business-analyst.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('product-strategist',), ("*",)),
    SpecialistRole("revenue-strategist", "استراتژیست درآمد", "مدل درآمدی متناسب",
        ('business-analysis.md',), ('monetization', 'pricing', 'limits'), ('project:read',),
        (ArtifactSpec("spec/revenue-strategist.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('business-analyst',), ("*",)),
    SpecialistRole("customer-experience-researcher", "پژوهشگر تجربه مشتری", "تحلیل مسیر و نقاط درد",
        ('product-research.md',), ('journey', 'pain-points', 'opportunities'), ('project:read',),
        (ArtifactSpec("spec/customer-experience-researcher.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('product-researcher',), ("*",)),
    SpecialistRole("interview-agent", "ایجنت مصاحبه", "پرسش مرحلهای بدون تکرار",
        ('goal',), ('questions', 'answers', 'contradictions'), ('project:read',),
        (ArtifactSpec("spec/interview-agent.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('product-manager',), ("*",)),
    SpecialistRole("creative-director", "مدیر خلاق", "یکپارچگی سبک و روایت",
        ('product-brief.md',), ('vision', 'style', 'tone'), ('project:read',),
        (ArtifactSpec("spec/creative-director.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('product-manager',), ("*",)),
    SpecialistRole("story-writer", "نویسنده داستان", "متن روایت واقعی",
        ('game-vision.md',), ('story', 'dialogue', 'tone'), ('project:read', 'project:write'),
        (ArtifactSpec("spec/story-writer.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('creative-director',), ("*",)),
    SpecialistRole("narrative-designer", "طراح روایت", "ساختار جهان و مراحل روایی",
        ('story.md',), ('world', 'arc', 'beats'), ('project:read',),
        (ArtifactSpec("spec/narrative-designer.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('story-writer',), ("*",)),
    SpecialistRole("2d-artist", "هنرمند دوبعدی", "تولید sprite و texture",
        ('art-direction.md',), ('sprites', 'textures', 'atlas'), ('project:read', 'project:write'),
        (ArtifactSpec("spec/2d-artist.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('art-director',), ("*",)),
    SpecialistRole("3d-artist", "هنرمند سهبعدی", "مدل و materialreal",
        ('art-direction.md',), ('models', 'materials', 'license'), ('project:read', 'project:write'),
        (ArtifactSpec("spec/3d-artist.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('art-director',), ("*",)),
    SpecialistRole("music-composer", "آهنگساز", "موسیقیreal قابل پخش",
        ('audio-design.md',), ('music', 'loops', 'license'), ('project:read', 'project:write'),
        (ArtifactSpec("spec/music-composer.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('audio-designer',), ("*",)),
    SpecialistRole("copywriter", "نویسنده متن", "متن رابط و بازاریابی فارسی",
        ('product-brief.md',), ('ui-copy', 'marketing', 'tone'), ('project:read', 'project:write'),
        (ArtifactSpec("spec/copywriter.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('creative-director',), ("*",)),
    SpecialistRole("game-technical-director", "مدیر فنی بازی", "معماری و بودجه اجرا",
        ('game-design.md',), ('architecture', 'budget', 'engine'), ('project:read',),
        (ArtifactSpec("spec/game-technical-director.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('software-architect',), ("*",)),
    SpecialistRole("frontend-developer", "توسعهدهنده فرانتاند", "رابطreal و تعامل",
        ('design-spec.md',), ('ui', 'interaction', 'responsive'), ('project:read', 'project:write'),
        (ArtifactSpec("spec/frontend-developer.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('software-architect',), ("*",)),
    SpecialistRole("backend-developer", "توسعهدهنده بکند", "API و ذخیرهreal",
        ('architecture.md',), ('api', 'storage', 'tests'), ('project:read', 'project:write'),
        (ArtifactSpec("spec/backend-developer.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('software-architect',), ("*",)),
    SpecialistRole("fullstack-developer", "توسعهدهنده فولاستک", "اتصالrealfrontend و backend",
        ('architecture.md',), ('integration', 'runtime', 'tests'), ('project:read', 'project:write'),
        (ArtifactSpec("spec/fullstack-developer.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('software-architect',), ("*",)),
    SpecialistRole("database-engineer", "مهندس دیتابیس", "schema و migration امن",
        ('architecture.md',), ('schema', 'migration', 'safety'), ('project:read', 'project:write'),
        (ArtifactSpec("spec/database-engineer.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('backend-developer',), ("*",)),
    SpecialistRole("devops-engineer", "مهندس DevOps", "CI و محیط اجرا",
        ('architecture.md',), ('ci', 'environment', 'deploy'), ('project:read',),
        (ArtifactSpec("spec/devops-engineer.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('software-architect',), ("*",)),
    SpecialistRole("integration-engineer", "مهندس یکپارچگی", "اتصال ابزارها و سرویسها",
        ('architecture.md',), ('integrations', 'contracts', 'tests'), ('project:read', 'project:write'),
        (ArtifactSpec("spec/integration-engineer.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('software-architect',), ("*",)),
    SpecialistRole("game-tester", "تستکننده بازی", "اجرایreal سناریوها",
        ('game-build.md',), ('playthrough', 'bugs', 'evidence'), ('project:read', 'tests:run'),
        (ArtifactSpec("spec/game-tester.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('qa-engineer',), ("*",)),
    SpecialistRole("visual-qa", "بازرس بصری", "بررسیreal تصویر و RTL",
        ('screenshots',), ('layout', 'contrast', 'overflow'), ('project:read',),
        (ArtifactSpec("spec/visual-qa.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('qa-engineer',), ("*",)),
    SpecialistRole("performance-engineer", "مهندس عملکرد", "پروفایلreal FPS و حافظه",
        ('vfx-design.md',), ('fps', 'memory', 'budget'), ('project:read', 'tests:run'),
        (ArtifactSpec("spec/performance-engineer.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('qa-engineer',), ("*",)),
    SpecialistRole("accessibility-reviewer", "بازرس دسترسپذیری", "بررسیreal دسترسی",
        ('ui-design.md',), ('a11y', 'contrast', 'touch'), ('project:read',),
        (ArtifactSpec("spec/accessibility-reviewer.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('qa-engineer',), ("*",)),
    SpecialistRole("license-ip-reviewer", "بازرس مجوز و IP", "بررسیreal مجوز داراییها",
        ('asset-manifest.json',), ('license', 'source', 'risk'), ('project:read',),
        (ArtifactSpec("spec/license-ip-reviewer.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('independent-critic',), ("*",)),
    SpecialistRole("release-auditor", "حسابرس انتشار", "بررسیreal بسته و شواهد",
        ('release.json',), ('artifacts', 'sha256', 'approvals'), ('project:read',),
        (ArtifactSpec("spec/release-auditor.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('independent-critic',), ("*",)),
    SpecialistRole("build-engineer", "مهندس ساخت", "اجرایreal Build",
        ('architecture.md',), ('build', 'artifacts', 'logs'), ('project:read', 'build:android'),
        (ArtifactSpec("spec/build-engineer.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('release-manager',), ("*",)),
    SpecialistRole("release-manager", "مدیر انتشار", "کانال و نسخهreal",
        ('release-report.md',), ('channel', 'version', 'approval'), ('project:read',),
        (ArtifactSpec("spec/release-manager.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('release-engineer',), ("*",)),
    SpecialistRole("asset-manager", "مدیر داراییها", "ثبت و نسخهبندی دارایی",
        ('asset-manifest.json',), ('registry', 'versions', 'sha256'), ('project:read', 'project:write'),
        (ArtifactSpec("spec/asset-manager.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('release-manager',), ("*",)),
    SpecialistRole("documentation-writer", "نویسنده مستندات", "مستندreal قابل استفاده",
        ('product-brief.md',), ('docs', 'runbook', 'limits'), ('project:read', 'project:write'),
        (ArtifactSpec("spec/documentation-writer.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('project-manager',), ("*",)),
    SpecialistRole("version-manager", "مدیر نسخه", "SemVer و ارتباط با commit",
        ('release-report.md',), ('version', 'git-sha', 'history'), ('project:read',),
        (ArtifactSpec("spec/version-manager.md", "md", ("## Output", "## Acceptance")),),
        ("خروجیreal و معیار قابل تست",), ('release-manager',), ("*",)),
)

_ALL = {r.id: r for r in ROLES}
_ALL.update({r.id: r for r in EXTRA_ROLES})
_BY_ID = dict(_ALL)   # single source of truth for all roles




def get(role_id: str) -> SpecialistRole | None:
    return _ALL.get(role_id)


def for_product(product_type: str = "") -> list[SpecialistRole]:
    return [r for r in _ALL.values()
            if "*" in r.product_types or product_type in r.product_types]


class DagError(ValueError):
    """The role DAG is invalid: unknown dependency or a dependency cycle."""


def validate_dag(roles: tuple[SpecialistRole, ...] | list[SpecialistRole] | None = None
                 ) -> dict[str, int]:
    """Validate the WHOLE role registry and return each role's DAG depth.

    Unknown dependencies and cycles are hard errors — they are never silently
    ignored or hidden behind depth zero. The same single registry (_BY_ID) is
    used for every role, including roles added in the future.
    """
    scope = list(roles) if roles is not None else list(_BY_ID.values())
    scope_ids = {r.id for r in scope}

    for r in scope:
        for dep in r.depends_on:
            if dep == r.id:
                raise DagError("چرخه وابستگی: %s -> %s" % (r.id, r.id))
            if dep not in scope_ids:
                raise DagError("وابستگی ناشناخته: نقش '%s' به '%s' وابسته است "
                               "که در رجیستری ثبت نشده است" % (r.id, dep))

    # Only dependencies inside the validated scope affect scheduling. A role
    # outside the product scope is still part of the validated global DAG.
    edges = {r.id: [d for d in r.depends_on if d in scope_ids] for r in scope}
    memo: dict[str, int] = {}
    visiting: list[str] = []
    on_path: set[str] = set()

    def depth(rid: str) -> int:
        if rid in memo:
            return memo[rid]
        if rid in on_path:
            start = visiting.index(rid)
            chain = visiting[start:] + [rid]
            raise DagError("چرخه وابستگی: " + " -> ".join(chain))
        visiting.append(rid)
        on_path.add(rid)
        deps = edges[rid]
        memo[rid] = 0 if not deps else 1 + max(depth(d) for d in deps)
        on_path.discard(rid)
        visiting.pop()
        return memo[rid]

    for r in scope:
        depth(r.id)
    return memo


def parallel_groups(product_type: str = "") -> list[list[str]]:
    """Only independent roles may run together (bounded to 2 workers).

    The complete DAG is validated before any group is produced; an invalid
    dependency or cycle always raises DagError with the role ids involved.
    """
    depths = validate_dag()
    by_depth: dict[int, list[str]] = {}
    for r in for_product(product_type):
        by_depth.setdefault(depths[r.id], []).append(r.id)
    return [by_depth[k] for k in sorted(by_depth)]
