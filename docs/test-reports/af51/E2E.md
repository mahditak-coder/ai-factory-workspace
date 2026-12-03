# AF-51 — real E2E evidence

## Reasoning control

- `GET /api/reasoning/models` on live server → 10 real models:
  - `beam-free`: variants `[low,medium,high,xhigh,max]` → low→low, medium→medium, high→high, maximum→max.
  - `deepseek-v4.1-flash-free`: `[low,high,max]` → medium is honestly mapped to `low` (`exact=false`).
  - `big-pickle`, `iceman-free`: no variants → all levels `supported=false`.
  - `hy4-flash-free`: `[none,high]`.
- `POST /api/reasoning/settings` `{reasoning_level:high}` → persisted; `GET` → high. (Reset to auto after the test.)
- Real OpenCode session `ses_deee9c320ffeHHO5Vu7MrPJNQJ`:
  - `/api/oc/message` with `model=opencode/beam-free, variant=low` → session model `{"id":"beam-free","providerID":"opencode","variant":"low"}`.
  - same session with `variant=high` → session model variant `high`.
- Task `t-083347-6d8e` created with `reasoning=high` → stored `meta.reasoning=high` in the real task record.

## Live interaction center

- Fresh task `t-083347-6d8e` (sensitive goal «push to github») reached `awaiting_user` at stage `start`, agent `builder`, question + 3 options, one-shot token.
- `GET /api/interactions` returned it as `status=open` with task/stage/agent/token.
- `GET /api/interactions/events` SSE streamed the real item list.
- `POST /api/interactions/answer` with correct token → `state=queued`, `ask_answer` saved, context preserved (same task/checkpoint).
- Replaying the same token → **HTTP 409** (duplicate answer refused).
- Independent tasks were not parked: orchestrator worker remained available; only the dependent task was held.

## Browser

Real Chromium 156 headless, `workspace.html` at **390x844** and **1280x800**:
DOM contains `#reasonSel`, `#interactCard`, `#interactList`, `dir="rtl"` in both; no JS SyntaxError/TypeError in stderr. Browser screenshot/click-through with authenticated session was NOT performed.

## Regression

Core 140/140, Smart Release 18/18, `test_af51_reasoning` 5/5, AF-49/AF-50 suites 6/6, health 200 / version 0.47.0.
Unit tests: `core/tests/test_af51_reasoning.py` (mapping, auto, honesty).
