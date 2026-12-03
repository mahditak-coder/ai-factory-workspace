# AF-50 — Real Android build self-repair (evidence)

## Root cause found in AF-49

1. `EngineError` carried only a string: `javac` failures (file/line/kind/message)
   were lost, so the agent could not be given the exact source line.
2. The repair attempt used a per-turn `model` override. `bridge.prompt()` calls
   `set_session_model()` on the session **before** posting the prompt; on a busy
   session this produced `provider.transport ECONNRESET` and left `state.running`
   stuck (busy timestamp without matching idle) — AF-49's editable prompt never landed.

## Minimal general fixes (no rewrite)

- `core/engines/registry.py`: `EngineError` gained an additive `findings` field.
- `core/engines/android.py`: `_run()` parses real compiler lines
  `file:line: error|warning: message` into structured findings (via `_compile_findings`)
  and attaches them to the failure.
- `core/factory.py`: `android_build_repair(project, build, agent)` — bounded (≤3)
  same-session loop: structured findings → existing `fix_request()` → `wait_done()`
  → retry the REAL build. It interrupts a busy session instead of prompting it,
  refuses to prompt on an unsettled `provider.transport` error, and stops on a
  repeated identical error signature (no endless loop).
- `core/engines/android.py` `start_build()` worker and `core/pipeline.py`
  `_run_stages_android()` now call that shared loop; `/api/factory/android/build`
  accepts an optional `agent`.
- `core/tests/test_af50_build_repair.py`, `core/tests/test_af50_repair_loop.py`
  (unit: parsing, repeated-error stop, busy-session interrupt).

## Real E2E (no Mock, no manual product edit)

Isolated public root `AI_FACTORY_TEST_ROOT=/usr/tmp/opencode/af50-root`, project
`af50-selfheal` (outside the factory source and outside Moallem Personal).
A real `javac` error was created in the fixture: `t.setText(Bridge.msg())` where
`Bridge.msg()` returns `JSONObject`.

- Session `ses_def56d4e4ffeXHuEjom624bB8J` (title `🏭 تولید — af50-selfheal`).
- Public build API → first `javac` failed with finding
  `MainActivity.java:9 error: no suitable method found for setText(JSONObject)`.
- The agent edited the SAME project file through its own tools:
  `t.setText(Bridge.msg().toString());` — no human edit in this run.
- **cycles = 1**, same session remained active (`state.outcome=succeeded`, no new
  session, no prompt while busy).
- Second build: `javac` → `d8` → assets → `apksigner sign` → `apksigner verify`
  → `aapt2 dump badging` → success in 4.4s.
- APK: `app-release.apk` 12,752B, `testzip=None`, `assets/index.html` present.
- Independent `AndroidEngine.verify_artifacts`: `ok=True`, `signed=True`,
  `com.aifactory.test`, vc=10000, target 34; delivery dir has `release.json` +
  `MANIFEST.sha256`.

Regression: Core **133/133**, Smart Release **18/18**,
`test_af50_*` + `test_af49_assets` **6/6**, health 200 / version 0.47.0.

## Still limited / NOT TESTED

- Device install/run: `adb devices` empty; MIUI blocks `pm install` (AF-49 evidence).
- The loop cannot repair a provider transport failure itself — it stops honestly
  (no new session, no queued prompt) rather than faking success.
- Gradle/AGP and external Android libraries remain unsupported by design.
