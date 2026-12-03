# UI/UX v2 — real local preview enabled

## Exact preview URL
**`http://127.0.0.1:8610/`** — open this in the browser on the same Android phone that runs Termux. The page is an iframe launcher to `spec/wireframe-v2.html`; approved images resolve relative to the project root.

## How it was enabled (allowed path)
- Audited SecurityPolicy: `shell.safe_run` forbids starting servers (`server-start-forbidden`) and Chromium screenshots (`command-not-allowed`). No bypass was attempted.
- Used the official AI Factory API `POST /api/factory/run` with project `afaccept-1795683260`.
- Created only a new preview entry `projects/afaccept-1795683260/index.html` (iframe) through governed `project.write_file`. No approved design file was modified.
- Runner started static server PID **24819**, port **8610**, bound `127.0.0.1`.

## Real HTTP verification (not a browser test)
| URL | Result |
|---|---|
| `http://127.0.0.1:8610/` | HTTP 200, 433 bytes, contains iframe to `spec/wireframe-v2.html` |
| `http://127.0.0.1:8610/spec/wireframe-v2.html` | HTTP 200, 19,096 bytes, `dir="rtl"` present |
| `http://127.0.0.1:8610/assets/generated-tests/character-universe-v3/dana-concept.png` | HTTP 200, `Content-type: image/png`, 865,093 bytes |

## Status
- **PASS:** official preview mechanism, exact URL, real HTTP responses, approved assets reachable, no design/Workflow change.
- **BLOCKED:** screenshot/Chromium render via governed tool (`command-not-allowed`). No screenshot fabricated.
- **NOT TESTED:** actual browser rendering on the phone, touch behaviour, Persian font shaping, audible chime.

## Safety / integrity
Hashes unchanged: wireframe-v2 `28c83263…`, design-spec-v2 `327ed9fd…`, wireframe v1 `0dd9e80c…`, design-spec v1 `71a0d6be…`, GDD v5 `78b7432f…`, Art Direction v6 `1f4c0d5b…`. Workflow `AWAITING_USER_REVIEW`, `s06-ui`, rev **92**; `s07-tech25d` PENDING. Image cost 0.0 USD (18 usage entries). No commit/push/reset/stash.

## If the browser is on a different device
`adb devices` shows no attached device. For a second phone, connect via adb then `adb reverse tcp:8610 tcp:8610`; that was NOT done and is NOT TESTED. On the Termux phone itself, the URL above works directly.
