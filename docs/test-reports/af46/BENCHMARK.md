# AF-46 — Product Capability Benchmark & Release Readiness

Benchmark history: real models, real tools, real HTTP, no Mock. Product code was
never written by the harness; only user-level goals were submitted to `/api/tasks`.

## Product 1 — Python webapp with frontend/API/storage (REUSED E2E, not rebuilt)

Evidence: `docs/test-reports/af45/E2E_REPORT.md`.
Task `t-204515-abed` → `done`, cycles 2, verification PASS, real acceptance
25/25 (API CRUD, validation, UI assets, persistence across restart, ZIP integrity).
**Class: اثباتشده محصولی.**

## Product 2 — Small SaaS (auth, roles, data management)

User goal (exact): «یک سرویس نرمافزاری کوچک برای سوابق مشتریان … ثبتنام و ورود، نقشهای ادمین و کاربر، ادمین کاربران را مدیریت کند، هر کاربر فقط دادههای خودش را ببیند، دادهها پایدار، ورودیها اعتبارسنجی، خطاها واضح، رابط کاربری فارسی. معماری و جزئیات فنی را خودت تعیین کن.»

Attempts:
- `t-210545-5503` (beam-free) → failed, model turn ceiling; partial `server.py`, `ui/index.html`.
- `t-212318-bea8` (big-pickle) → `awaiting_user`; benign `command -v python3` rejected → allowlist fixed.
- `t-214921-eb89` (big-pickle) → `awaiting_user`; agent tried shell `cp ui/index.html index.html`; policy correctly refused `destructive-command`; orchestrator parked on ASK. Session `ses_df13740dcffec5esrTgUdCUDUJ`.

Artifact independently tested (`af46_saas_cookie_accept.py`, real HTTP, cookie sessions):

| check | result |
|---|---|
| api-contract.json, real boot, CSRF endpoint | PASS |
| anon `/me` → `{"user":null}`; anon admin → 401 | PASS |
| register user; user on admin endpoint → 403 | PASS |
| user reads/creates own records | PASS |
| bootstrap admin login + admin lists users | PASS |
| data survives real stop/start | PASS |
| invalid body → expected 400, product returns 422 | FAIL (contract mismatch) |
| exported ZIP contains plaintext `data/admin_bootstrap.json` password | FAIL — CRITICAL |

Independent result: **14/16**. Auth/role/isolation behaviour is real; the product
never reached `done`, so factory verification was never obtained.
**Class: ناقص (not released).**

## Product 3 — WordPress / WooCommerce plugin

User goal (exact): «یک افزونه استاندارد WordPress و سازگار با WooCommerce برای لیست محصولات و تنظیمات … ساختار صحیح PHP، صفحه تنظیمات در پیشخوان، shortcode، اتصال واقعی به WooCommerce. جزئیات فنی را خودت تعیین کن.»

Attempts:
- `t-211354-6d77` (mimo) → failed, model switched mid-turn, no files.
- `t-213304-80e6` (big-pickle) → failed, model turn ceiling; session `ses_df1463830ffek3y1h7oX4ZxatF`.

Artifact `af46-wp-1795543384` was produced anyway: nested plugin folder with
`af46-product-manager.php`, `includes/class-*.php` (settings, admin, frontend,
shortcode, products), `templates/products.php`, assets.

Independent checks (`af46_wp_accept.py`): **13/13** structural/static PASS —
`php -l` all 8 files clean, plugin header, `add_shortcode('af46_products')`,
WooCommerce hooks, admin settings pages, no eval/shell, no embedded key,
standard nested structure, ZIP integrity and PHP contents.

**NOT TESTED:** real WordPress/WooCommerce runtime — no `wp-config.php` / WP core
in this environment; `wp-cli` exists but requires an installed site. No factory
project type exists for PHP plugins, so factory verification could never call it
`done` (task state stayed `failed`).
**Class: اثباتنشده محصولی (artifact structurally valid, runtime unproven).**

## Critical defect found and fixed (factory source)

`core/security_gate.py` — the `suspicious-secret-literal` regex did not allow the
closing quote of a JSON key, so `{"password": "..."}` escaped the gate. The SaaS
product exported a plaintext admin credential. Fixed by allowing an optional
quote after the key; non-placeholder values ≥12 chars are now CRITICAL.
Evidence: `core/tests/test_af46_release_gate.py` (2/2) and live export of
`af46-saas-1795544361` → **HTTP 409** with `secret-embedded-literal` on
`data/admin_bootstrap.json` and `tests/test_api.py`. Placeholder values stay warnings.

Other minimal fixes from this benchmark:
- `core/boundary.py` — read-only discovery verbs (`command -v`, `which`, `printf`,
  `wc`, `stat`, `uname`) added to the safe allowlist; a rejection of
  `command -v python3` had parked the first SaaS task.
- `core/tests/test_af45_build_delivery.py` — regression test for that allowlist.

No broader refactor, no new subsystem.

## Capability classification (evidence-based)

**اثباتشده محصولی (real product E2E):** user goal → task → real model/tools →
multi-file product; Python backend + frontend + persistent storage + real API;
independent acceptance; ZIP export with integrity/security gate; headless policy
and same-session rejection recovery (AF-44); ASK for sensitive operations;
Core/Smart Release/Health regression.

**ناقص:** SaaS full lifecycle — auth/role behaviour exists in the generated
artifact but the task did not reach `done`, contract status mismatch (422 vs 400),
and generated plaintext admin credential (now blocked from export); automatic
provider/model failover on quota exhaustion (manual agent config was needed);
WordPress as a first-class project type (no verification path).

**اثباتنشده:** real WP/WooCommerce runtime compatibility; browser-level UI
interaction; delivery into device Downloads; automatic environment refresh
mid-run; multi-product benchmark where all three classes reach `done`.

## Release readiness

| dimension | state |
|---|---|
| stability | PASS — Core 121/121, Smart Release 18/18, service health 200 |
| error handling | PASS — real errors returned to same session, ASK fallback |
| security | PARTIAL — policy + gate proven; new product can still embed a plaintext admin password (export now blocked, product itself not auto-fixed) |
| resource mgmt | PASS-ish — memory floor/timeouts exist; real provider quota is an external dependency |
| UX | PARTIAL — API/asset-level proven, no real browser test |
| install | PARTIAL — `runner` boots Python/Node; no WP install path |
| packaging | PASS — ZIP integrity verified; gate now blocks leaked secrets |
| docs | PASS — README generated per product; factory docs present |
| versioning | PARTIAL — version string present, no automated semantic decision proven here |

## Decision

**آماده انتشار آزمایشی (trial release, supervised)** — NOT ready for general
public release. Rationale: one full product class is end-to-end proven and the
factory core/regressions are green, but 2 of 3 benchmark classes did not reach
`done`, WP runtime is unproven, and a critical generated-secret pattern was found
(and only its delivery path is blocked, not the generator). Blockers for full
release: first-class PHP/WooCommerce support, SaaS contract/status alignment,
automatic quota failover, and a real browser-level acceptance suite.
