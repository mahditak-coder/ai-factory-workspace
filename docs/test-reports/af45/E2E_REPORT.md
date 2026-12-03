# AF-45 — Real Product Build & Delivery E2E (evidence)

## User-level request (exact goal submitted to `/api/tasks`)

> یک وباپلیکیشن فارسی برای managing کارهای روزانه بساز. کاربر بتواند کار جدید ثبت کند، فهرست کارها را ببیند، متن و وضعیت کار را ویرایش کند و کار انجامشده را علامت بزند. بکاند حتماً با زبان پیتون پیادهسازی شود. دادهها باید در سمت سرور ذخیره شوند و پس از راهاندازی مجدد برنامه بازیابی شوند. ورودی خالی یا نامعتبر نباید پذیرفته شود. رابط کاربری در مرورگر کار کند، با سرویس واقعی ارتباط برقرار کند و خطاها را واضح نمایش دهد. ساختار فایلها و فناوری را خودت تعیین کن.

No implementation step (file, endpoint, code, test) was written by the harness. Only the project was registered (`/api/factory/projects`, type=`webapp`) and the goal was queued.

## Final task (REAL, no Mock)

| field | value |
|---|---|
| project | `af45-todos-1795540515` |
| task | `t-204515-abed` |
| state | `done` |
| cycles | 2 |
| verification | `PASS` |
| testrun.ok | `True` |
| session_id | `ses_df171f0efffexMnB1XVyTCziq8` |
| policy_rejections | 2 |
| agent / model | `builder-alt` → `opencode/big-pickle` (temporary test-only agent; `agents/builder.json` untouched) |

Both recorded policy rejections carry the **same** `session_id` as the final task result → recovery happened in the same session:

- `per_20e8f71be001F0RRK2NXfgGfGa` — `server-start-forbidden`, rejected `python3 -c "compile(open('server.py'…` — no server started.
- `per_20e906332001xHM1IdmcEGwOvy` — `destructive-command`, rejected `rm -rf __pycache__ tests/__pycache__` — nothing deleted.

## Files produced by the model (no manual edits)

`README.md`, `server.py`, `index.html`, `styles.css`, `app.js`, `data/todos.json`, `tests/test_todos.py`, `tests/__main__.py`, `meta.json`, `opencode.json`.

Real Python backend: stdlib `http.server`, persistent JSON store with atomic replace + corruption backup, `/api/health`, `/api/todos` (GET list, POST create, PUT edit, DELETE), validation of empty/overlong text and `done` type. Frontend: RTL Persian HTML + CSS + JS `fetch()` bound to the real API, inline edit and done toggle.

Command run by the project's own suite: `python tests` → green (via `core.runner.run_tests`). Factory verification also booted the real server via `core.runner` and probed `/api/health` (`{"ok": true}`) — independent of the agent.

## Independent acceptance (real HTTP, no Mock) — 25/25 PASS

Script: `/data/data/com.termux/files/usr/tmp/opencode/af45_accept.py` (harness only; never edits product code).

| check | evidence |
|---|---|
| backend boots | `runner.start` → pid/port 8610, kind=python |
| `GET /api/health` | `200 {"ok": true, "status": "healthy"}` |
| UI root / form / button / assets | `200`, HTML 1457 bytes, `app.js` 8346 B, `styles.css` 3192 B |
| frontend → real API | `app.js` uses `fetch()` with `/api/` |
| `GET /api/todos` | `200 {"ok":true,"todos":[]}` |
| `POST /api/todos` | `201`, id `0e8a729f…`, text `acceptance-task-alpha` |
| list contains created task | `200`, id present |
| `PUT /api/todos/{id}` | `200`, `done: true` |
| update reflected in API | `200`, `"done": true` in list |
| invalid empty text / empty body | `400` with Persian validation error |
| unknown id | `404` |
| persistence after REAL stop+start | same task and `done:true` returned after restart |
| `DELETE` then GET | `200` then `404` |
| ZIP export | `exports/af45-todos-1795540515-20261124-205132.zip` |
| ZIP integrity | `zipfile.testzip()` → `None` |
| ZIP contents | `index.html, app.js, styles.css, server.py, data/todos.json, tests/test_todos.py, …` |
| ZIP exclusions | no token / opencode.json / .git |

Result: `ACCEPTANCE 25/25` / `ACCEPTANCE_RESULT=PASS`.

Run command: `python3 /data/data/com.termux/files/usr/tmp/opencode/af45_accept.py af45-todos-1795540515`

## Real weaknesses found and fixed (only those blocking build/delivery)

1. `core/boundary.py`: OpenCode reports a chained shell command as multiple `resources`; the old code rejected any request with more than one resource even when every part was safe (`pwd`, `ls -la`, `cat meta.json`). Now every resource is validated with the same `_safe_shell` rules; one unsafe part still rejects the whole request. Unit: `core/tests/test_af45_build_delivery.py`.
2. `core/boundary.py` + `core/agent_events.py`: server-start / network / heredoc attempts now get an explicit, honest reason and feedback that the factory's verification gate boots and probes the real API, so the agent should write `tests/test_*.py` and run `python tests`.
3. `core/agent_loop.py`: ASK on policy rejection now fires only for a **repeated identical** rejection signature; different rejected commands are exploration, not a loop (still bounded by safety caps). AF-44 unit updated accordingly.
4. `core/factory.py`: `fix_request` now carries the same headless constraint (no server/network/background) so repair cycles do not retry forbidden commands.

Security was not weakened: server start, network/curl, destructive commands, out-of-project paths and heredoc/stdin scripts remain rejected; no rejected command was recorded as success.

## Earlier failed attempts (honest)

| run | result | reason |
|---|---|---|
| first build | `done` / PASS but **Node** backend | goal left technology open → violates AF-45 Python requirement |
| python goal #1 | `awaiting_user` | multi-resource chained diagnostics rejected (fixed #1) |
| python goal #2 | `failed` | real provider free-usage limit (`retry_after_ms=27985000`) |
| python goal #3 | `awaiting_user` | ASK on distinct policy rejections (fixed #3) + clearer feedback (#2) |
| python goal #4 | **`done` / PASS** | accepted after fixes, with alternate free model |

All failed runs are preserved here; none was reported as success.

## Regression / health (final)

Recorded in the final chat report: Core suite, Smart Release suite, `/api/health`.
