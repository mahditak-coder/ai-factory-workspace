# OpenRouter FREE Image Provider — urgent integration report

## 1. Exact target (official descriptor)
Official page: `https://openrouter.ai/recraft/recraft-v4.1-flash-v2:free` (canonical llms.txt available).
Endpoint: `POST https://openrouter.ai/api/v1/images`.
Exact model ID used: **`recraft/recraft-v4.1-flash-v2:free`**.
Auth: `Authorization: Bearer $OPENROUTER_API_KEY`, header `Content-Type: application/json`.
Confirmed descriptor facts: `response_format` `"b64_json"` (default) or `"url"` (24h signed URL); `aspect_ratio` ∈ `1:1, 2:1, 1:2, 3:2, 2:3, 4:3, 3:4, 5:4, 4:5, 16:9, 9:16, auto`; `n` 1–6 (single-image providers may reject `n>1`); response `data[i].b64_json` / `media_type`, `usage.cost`; errors 400/401/402/403/404/429/502/413; **EU in-region routing not available**.

## 2. Files changed
- `core/image_remote.py` — new `OpenRouterImageProvider` registered in existing `PROVIDERS` (no duplicate system). Exact-model only, free-only, single HTTP call, no retry/fallback, explicit error mapping, response model + `usage.cost == 0` verification, base64 PNG → existing versioned asset storage. `edit()` returns BLOCKED.
- `core/image_governance.py` — minimal fix so an explicitly configured **zero-cost free model** is approvable; unknown or non-zero cost still rejected.
- `config/image_providers.json` — added only `credential_env: OPENROUTER_API_KEY`, `free_cost_model: true`, `estimated_cost_usd: 0.0`, exact model ID, aspect ratios, `max_n: 6`, `supports_reference_images/editing: false`. No key value.
- `core/tests/test_openrouter_image.py` — 7 focused mocked tests.
- This report.

Untouched: game project / Robāh Danā workflow, Moallem, other providers' credentials/settings.

## 3. Strict protection verified
- Only the exact model ID is accepted; any other model → `BLOCKED: non-free-or-invalid-model-rejected`.
- Cost must be exactly `0.0` and flagged free; unknown/non-zero → rejected before any call.
- `references` or `operation=edit` → `BLOCKED` (never ignored).
- EU routing → `BLOCKED: regional-routing-unavailable`; no automatic retry, no fallback to any paid provider (`self.calls` asserted empty on rejection).
- `usage.cost != 0` → `BLOCKED: unexpected-nonzero-charge`, no asset saved.
- `url` responses rejected (no second network request to download).
- Approval hash must match exactly; no auto-approval.

## 4. Tests and regression
Mocked tests **7/7 PASS**: success + real PNG saved + zero billing metadata; missing key; 401/403/429/5xx; EU routing; malformed JSON/base64/URL/nonzero cost; reference/edit/paid-model rejection; approval hash mismatch; zero-cost governance; **zero real network** (`urlopen` patched to raise and no calls recorded).
Regression: Core **222/222** (216 unit), Smart Release **18/18**, AF suites **95/95**, Health `200 / v0.47.0`. Workflow unchanged: `AWAITING_USER_REVIEW`, `s03-art`, rev **43**.

## 5. Status
PASS: implementation, doc-based descriptor compliance, mocked failure matrix, governance, versioned real PNG storage, full regression.
FAIL: none.
BLOCKED: **real authenticated request** — `OPENROUTER_API_KEY` unset; no request was made; no key was read, logged, persisted or committed. No credits bought, no payments, no subscriptions.
NOT VERIFIED: real API connectivity/authentication, availability of the `:free` variant on Nov 28 2026, real `usage.cost`, actual image quality and ratios from a live response.

## 6. Secure Termux configuration (no key exposure)
```
cd ~/AI-Factory
read -rsp 'OPENROUTER_API_KEY: ' OPENROUTER_API_KEY && export OPENROUTER_API_KEY && echo
python3 -c 'import os; print("SET" if os.environ.get("OPENROUTER_API_KEY") else "unset")'
```
Do **not** put the value in `.bashrc`, JSON, source, logs or git. To clear: `unset OPENROUTER_API_KEY`.

## 7. One next action for the first free image
Call `image.request_approval` with `{provider:"openrouter-image", model:"recraft/recraft-v4.1-flash-v2:free", prompt, quality, size/aspect_ratio, operation:"generate", output}` → then **user explicitly** calls `image.decide` with `decision:"approve"` → then `image.generate` with exactly the same fields + `approval_id` + `confirmed_cost_usd:"0"`. Only that sequence performs the first real request. No connection is claimed until it succeeds.

## 8. Git
HEAD `3878db2`, commits **0**, uncommitted **139** (137 baseline + new test + report). No reset/stash/clean/commit/push.
