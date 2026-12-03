# Dana image — SUCCESS (free OpenRouter model)

## Root cause of previous FAIL
Real provider response (captured safely this run) had `media_type: "image/webp"` and decoded bytes starting with `RIFF....WEBP` — a REAL WebP image. The old adapter required PNG magic bytes and rejected it as `invalid-png:not-a-png`. It was not a fake or error-text response.

## Minimal fix
`core/image_remote.py` — after base64 decode, detect image format with Pillow; if bytes are a decodable non-PNG image, convert safely to PNG in memory, record `converted_from` and safe response diagnostics; if bytes are text/JSON or undecodable, reject with diagnostics instead of pretending an image. No provider/settings/governance/workflow changes.
Tests: `core/tests/test_openrouter_image.py` +2 mock tests (JPEG→PNG conversion; JSON/text rejection with diagnostics).

## Real run
- One governed cycle this mission: fresh `image.request_approval` → `image.decide` → **one** `image.generate` call.
- Approval used: `ap-img-bafba9ab736239c2` (new, zero cost); previous `ap-img-dab3da5fc4578042` remains consumed and untouched.
- Provider `openrouter-image`, exact model `recraft/recraft-v4.1-flash-v2:free`, prompt restored verbatim from the ToolEvent ledger.
- Tool call id `p5-auto-generate-0cb73118e6`, result PASS.
- Provider response: `response_model` exact match, `usage.cost = 0`, `is_byok=false`, upstream costs 0, `image_tokens=4175`. `media_type=image/webp`, `converted_from=WEBP`.
- Real attempts total: 2 (one earlier FAIL before fix, one SUCCESS now). No retry inside a failed request, no fallback, no paid model.

## Delivered artifact
- Final PNG: `projects/afaccept-1795683260/assets/generated-tests/dana-openrouter-free-test.png`
- sha256 `0934061033055951f1c0da39f859fec8138ce778665a74cbedd921d543e63bc4`
- 1024×1024, RGB, 812951 bytes; Pillow `verify()` PASS and visually inspected (orange fox guide with Dana label).
- Preview: `projects/afaccept-1795683260/assets/generated-tests/dana-openrouter-free-test-preview.png` (512×512).
- Asset sidecar contains provider, model, prompt hash, usage/cost metadata, approval id, diagnostics.

## Tests and state
Mock image suite 12/12, Core **227/227** (one unrelated flaky workflow concurrency test failed once then passed on rerun), Smart Release 18/18, Health 200. Usage entries 1, cost 0. Workflow unchanged: `AWAITING_USER_REVIEW`, `s03-art`, rev **43**. Character Artist not started; Moallem untouched. No commit/push/reset/stash/clean. Git before 140 → after 141 (this report only).
