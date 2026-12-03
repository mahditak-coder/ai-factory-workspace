# Premium Character Universe — Robāh Danā (workspace delivery)

## Names proposed (final in Art Direction v4)
- **دانا (Dana)** — orange fox, main guide; red scarf + turquoise emblem; kind/clever/playful/brave/curious.
- **دانوش (Danoosh)** — small owl guide; round glasses + book; curious/knowledgeable/humorous/warm; literacy.
- **چابک (Chābak)** — white rabbit; outfit + backpack; energetic/social/playful; memory/speed/discovery.

## Art Direction artifact
- Workflow `wf-2cb419bb6cf3`, stage `s03-art`: **AWAITING_USER_REVIEW**, rev **62**.
- Versions preserved: v2 `c837b30a…`, v3 `6d4e898e…`, v4 `1390c63f…`, v5 `f4fc74c3…`, **v4 `1390c63f19e6e8716a9384e93cd5d382337bc47925893b24f1d7c3e5a53c8769`** (current, 18279 bytes).
- v4 differs from v2: replaces chibi/oversized-eye guidance with Premium Stylized 2.5D/3D, adds three-character roster/names/roles/palette, updates the former `BLOCKED` image-production path to reflect a REAL zero-cost image tool, and keeps Unity 6 URP / 2.5D layer / lighting framework.
- Conflicts identified for user decision: GDD v5 M8 says Dana is the *only* guide, while v4 adds Danoosh and Chabak — GDD is APPROVED and was NOT changed. v3 mistakenly named the rabbit «نیتی»; v4 corrected it to «چابک».

## Real images (governed, free model)
All four: provider `openrouter-image`, exact model `recraft/recraft-v4.1-flash-v2:free`, `usage.cost=0`, `media_type=image/webp` decoded and safely converted to PNG by Pillow, 1024×1024 RGB, 1:1, n=1, no references, no fallback, no retry.

| Artifact | sha256 (prefix) | bytes |
|---|---|---|
| `projects/afaccept-1795683260/assets/generated-tests/character-universe/dana-fullbody.png` | `266b9ca58621` | 1,223,555 |
| `.../danoosh-owl-fullbody.png` | `7068bc0995f7` | 1,057,665 |
| `.../chabak-rabbit-fullbody.png` | `7102e93eb6f2` | 1,050,265 |
| `.../trio-group.png` | `68e0a48d566d` | 1,094,606 |

512×512 previews (`*-preview.png`) created via `image.process`. All PNGs passed `Pillow.verify()` and were visually inspected. Sidecar JSON contains model, cost, approval, diagnostics.

## Quality finding — identity drift (NOT VERIFIED / for user decision)
Solo concepts are coherent and usable. The **group image drifts**: Dana wears a different striped outfit, the rabbit is purple instead of white. The free model has **no reference-image/editing support** (governance rejects references), so cross-image identity cannot be enforced with this model. No paid/fallback model was used. User decision needed: accept solo concepts only, or authorize another allowed path.

## Tests / state
Image suite 12/12 + 64-test focused set PASS after the adapter fix; Core **227/227**; Health 200. Usage entries 5, total cost **0.0 USD**. Workflow unchanged apart from Art Direction revisions: still `AWAITING_USER_REVIEW` at `s03-art`; Character Artist NOT started; Moallem untouched. Git HEAD `3878db2`, 0 commits, uncommitted **141 → 142** (this report).

**Status:** PASS for real zero-cost image delivery and Art Direction v4; NOT VERIFIED for cross-image identity consistency; awaiting user review/approval.
