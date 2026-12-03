# Image-generation method audit — reference / style consistency

Scope: read-only. No image was generated, no provider API was called, no cost was incurred. v1/v2 files, hashes, history, GDD v5 and Art Direction v6 preserved. Workflow remains `AWAITING_USER_REVIEW` at `s05-environment` v2, rev 85; `s06-ui` and environment v3 not started.

## Real current stack
- Registered providers (`core/image_providers.py`): `harness-opencode-image`, `opencode-image`, `local-pillow`, `openai-image`, `gemini-image`, `bfl-image`, `openrouter-image`.
- Credential presence (names only): `OPENAI_API_KEY`, `GEMINI_API_KEY`, `BFL_API_KEY` unset in this process; `OPENROUTER_API_KEY` SET only in server PID environment. No secret value read or stored.
- Local stack: Pillow 12.3.0 + numpy available; no torch/diffusers/transformers/cv2/cairosvg. `pango-view` and `fribidi` available for text shaping only. No local diffusion/image-to-image engine.
- Harness image model list: only `opencode/grok-imagine-image-2.0` (active). Previous real attempt with it failed `Invalid credential`; current validity NOT TESTED (no request made). It is a harness tool, not wired into AI Factory server/ToolRegistry.
- AI Factory text ModelGateway exposes no image modality; local OpenCode image route not exposed.

## Official capability evidence (documentation only)
| Provider / model | Reference-image / img2img | Official evidence | Cost status |
|---|---|---|---|
| OpenRouter `recraft/recraft-v4.1-flash-v2:free` | **NO** — documented request fields are only `model`, `prompt`, `response_format`, `aspect_ratio`, `n` | `https://openrouter.ai/recraft/recraft-v4.1-flash-v2:free/llms.txt` | free variant verified 0 USD in our usage; standard variant listed `$0.007/image` |
| OpenAI `gpt-image-2.6-sunburst` / `flare` | **YES** — `/v1/images/edits` accepts `images:[{image_url|file_id}]` up to 16, prompt, size, quality, output_format; `input_fidelity` on supported models | `https://platform.openai.com/docs/api-reference/images/create` | paid; key unset; exact price must be read at approval time |
| Gemini `gemini-nano-banana-2.1` / `gemini-3-pro-image` | **YES** — `POST /v1beta/interactions`, `input` array of text + base64 images, up to 14 / 5 references, `previous_interaction_id` multi-turn | `https://ai.google.dev/gemini-api/docs/image-generation?api=rest` | paid/free-tier rules vary; key unset; no verified free reference-capable image path |
| BFL `flux-2-max` / `flux-2-pro` | **YES via URL** — `input_image`, `input_image_2`… up to 8 URLs; polling via `polling_url`, `result.sample` | `https://docs.bfl.ai/flux_2/flux2_image_editing.md`, `https://docs.bfl.ai/api_integration/integration_guidelines` | paid credits (1 credit = $0.01); key unset; exact price from calculator/response |
| Harness `opencode/grok-imagine-image-2.0` | Tool schema accepts `images`, but model capability not verified; prior auth failed | model list from OpenCode tool catalog | cost unknown/NOT VERIFIED |
| Local Pillow | **NO AI reference** — only resize/alpha/crop/composite | local module | free, but cannot create a shared 3D material language |

## Verdicts
- **PASS** — read-only audit, official capability verification, no secrets exposed, no new image, no cost.
- **FAIL** — the currently connected free model can produce independent images only; textual Style Lock cannot enforce a shared material/light world. This is now proven by v1/v2 results.
- **NOT TESTED** — authenticated calls to OpenAI/Gemini/BFL/harness image model; no keys and no cost approval.
- **BLOCKED (free path)** — no free, reachable, AI-Factory-integrated provider with reference-image or img2img support exists in this environment.
- **BLOCKED (paid path)** — reference-capable providers exist and are already implemented as adapters, but require env credentials, configured non-null cost estimates and explicit user cost approval.
- **NOT TESTED** — local deterministic harmonisation can only adjust tone/colour; it cannot create unified 3D materials or camera/light geometry.

## Real alternative
1. Preferred: use an existing implemented reference-capable adapter — OpenAI `gpt-image-2.6-sunburst` or Gemini `gemini-3-pro-image` — with `OPENAI_API_KEY` / `GEMINI_API_KEY` in the process environment, a configured per-model cost estimate, and explicit user cost approval. Use the approved style probe or one approved environment as the shared reference for all three scenes, then verify `usage.cost` and returned model. No code path needs to be invented; governance already rejects unknown/non-zero cost.
2. If paid use remains disallowed: there is no verified free method to guarantee one art world. The honest option is to keep v2 as Concept Art only and use a human artist / manual Unity material library for production assets. Do not claim v2 is a coherent production art set.

## Exact next action for a paid reference attempt (only after user approval)
Export key securely, set a verified `estimated_cost_usd` per model in `config/image_providers.json`, then `image.request_approval` → explicit user `image.decide` → exactly one `image.generate` per scene with the same reference hash. No fallback, no retry.
