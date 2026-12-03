# AF-52 — real Workspace UX + end-to-end interaction (evidence)

## Real defects found and fixed
1. `orchestrator._execute` referenced `cycles` in the quota-fallback path before
   assignment on a fresh task → `UnboundLocalError` after a user answer.
   Fixed by initializing `cycles=1` at task start (`core/orchestrator.py`).
   Real re-test: task `af52-fix-*` answered via interaction center → `state=running`,
   no `cycles` error.
2. SSE `/api/interactions/events` logged `BrokenPipe` when a browser disconnected.
   Now catches broken pipe/reset and closes cleanly (`core/server.py`).

## Real Chromium (Selenium + chromedriver) flows
- **Mobile 390x844** and **Desktop 1280x800** (`af52_ui.py`): 10/10 each —
  login → real models loaded → provider/model selectable → Auto→medium,
  Low→low, Medium→medium, High→high, Maximum→max on `beam-free`;
  `big-pickle` honestly shows «پشتیبانی نمیشود»; mobile chat ordered before
  settings (`order 1 < 3`); no console errors.
- **Full user flow** (`af52_flow.py`, 11/11):
  - reasoning `high` chosen in Workspace → persisted → task created from the
    dashboard carried `meta.reasoning=high`;
  - agent question appeared in the interaction center with task/stage/agent;
  - answered by **option** through UI → same task resumed with `ask_answer`;
  - second task answered by **free text** after a **real server restart** →
    open request survived restart and resumed the correct task;
  - replay of the same token → HTTP 409;
  - task A answer was not transferred to task B;
  - no browser console errors.
- Status labels verified in dashboard (Persian: `در صف`, `ناموفق`, …).

## Regression
Core **140/140**, Smart Release **18/18**, AF-51 reasoning unit **5/5**,
AF-49/AF-50 suites **6/6**, health 200 / v0.47.0.

## NOT TESTED
- Touch/click-by-finger on a physical device (headless Chromium used).
- SSE behaviour after a server restart was verified via REST state, not by
  keeping an EventSource connection across the restart.
- Real WordPress runtime and full browser click-through remain NOT TESTED (AF-47/49 limits).
