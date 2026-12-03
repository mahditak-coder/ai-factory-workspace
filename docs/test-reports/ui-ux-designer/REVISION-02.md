# UI/UX Revision 02 — based on USER-REVIEW

## Scope and safety
Read USER-REVIEW report and the two current files. Created ONLY new files `spec/design-spec-v2.md` and `spec/wireframe-v2.html` in the project. v1 hashes unchanged: design-spec `71a0d6bed483ec0f…`, wireframe `0dd9e80c24bd6b4d…`. GDD v5 `78b7432f…`, Art Direction v6 `1f4c0d5b…`, Character Bible v3 `08eafc6c…` unchanged. No workflow action: state remains `AWAITING_USER_REVIEW`, `s06-ui`, rev 92; `s07-tech25d` PENDING. No image generation, no paid call; usage entries 18, total cost 0.0 USD.

| New artifact | Sha256 | Bytes |
|---|---|---|
| `projects/afaccept-1795683260/spec/design-spec-v2.md` | `327ed9fd4f18cdba66883274c292888d3df331af5e48af9a40077430ec3327cc` | 4,403 |
| `projects/afaccept-1795683260/spec/wireframe-v2.html` | `28c832635581e93c80761193b5fbe99ed89cea7a6fc28bd5b0e5794b03ffe8a1` | 17,943 |

## Fix verification
| # | Required fix | Status | Evidence |
|---|---|---|---|
| 1 | Question and answers consistent, correct/incorrect distinguishable | PASS (static) | Prompt asks «کدام یک دانا است؟»; options carry `data-correct` true/false; correct is Dana. |
| 2 | Real answer evaluation, retry and child feedback, no 3 stars on wrong | PASS (static) | JS counts attempts, computes 3/2/1 stars, shows gentle feedback, retry button, third-attempt hint. |
| 3 | Parent gate real verification, no timed/direct entry | PASS (static) | 4-6: 3s hold → explicit «ورود به تنظیمات» tap; 7-8: `data-answer==='5'` check → same explicit tap; only one `data-go="dashboard"` in parent states page; no child direct route. |
| 4 | All touch controls ≥110dp | PASS (static) | `--touch:110px`, `.sound` 110×110, `.ghost` ≥110, no `min-height:64px`. |
| 5 | 360×640 clipping/scroll fixed | PASS (static) | `.phone` has `overflow:visible`, `min-height:100svh`, safe-area padding; NOT TESTED on real device. |
| 6 | Text contrast ≥4.5:1 | PASS (measured tokens) | CTA white/#8A4B22 = 6.75:1; feedback white/#1F6B52 = 6.40:1; muted #5B4B37/#FBE3B3 = 6.68:1; ink/paper = 10.66:1. Browser rendering NOT TESTED. |
| 7 | Loading / Empty / Error states added | PASS (static) | Sections `id="loading"`, `id="empty"`, `id="error"` with CTAs. |
| 8 | Sound buttons real visible behaviour | PASS (implementation) / NOT TESTED (audible) | Toggle + `aria-pressed` + Web Audio chime; no external audio. Browser audio NOT TESTED. |
| 9 | Persian font and RTL considered | PASS (static) / NOT TESTED (render) | `lang="fa" dir="rtl"`; Vazir / Noto Naskh Arabic / DejaVu Sans stack. Real shaping NOT TESTED. |
| 10 | Danoosh book separated from games | PASS | Home secondary entry `data-go="book"`; selection grid has exactly five game cards, no parent route. |
| 11 | Environment images have useful alt text | PASS | All five environment card images have descriptive `alt`. |
| 12 | Star/reward animation, fewer emoji | PASS (static) / NOT TESTED (visual) | CSS clip-path stars with 1.2s pop, CSS gift/coin, inline SVG speaker/paw; no emoji codepoints found. |

## Static validation
`required_sections`, `rtl_html`, `no_phone_overflow_hidden`, `touch_110`, `sound_target`, `no_empty_alt`, `loading_empty_error`, `correct_flag`, `math_answer_check`, `explicit_dashboard_entry`, `only_one_direct_dashboard_go`, `persian_font_stack`, `no_emoji_like`, `no_paid_reference`, `JS_SYNTAX` — all **PASS**.

## Preview
Real preview attempt via governed `shell.safe_run` with Chromium returned **BLOCKED — command-not-allowed**. No bypass. No screenshot fabricated. Visual QA, touch behaviour on 360×640, audible playback and Persian shaping remain **NOT TESTED**.

## Result
Revision delivered as new files for user review. No approval given; Workflow unchanged and `s07-tech25d` not started.
