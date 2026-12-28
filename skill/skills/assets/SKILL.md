---
name: assets
description: >-
  Org-agnostic visual asset production and blind-audit engine. Consumes any valid BRAND.md
  (schema_version: 1) plus per-repo caller inputs to explore, blind-evaluate, optically size,
  verify, and wire standardized assets/ bundles with zero hardcoded org styles.
---

# Org-Agnostic Asset Production Engine

Engine-only workflow for repository visual assets. All aesthetic grammar, palettes, grids, reference registries, and rubrics come **exclusively** from the loaded `BRAND.md`—never hardcode org styles, colors, dimensions, or universal anatomy/figure-count quotas.

## 1. Inputs & Preflight Validation

Resolve inputs and validate `BRAND.md` (`ars verify-assets --brand <BRAND.md>`) before generating anything:

- **Required caller fields:** `slug` (kebab-case stem), `display_name` (XML/HTML-escaped in `aria-label` and `alt`), `description` (1-line summary for OG card), and `mechanism` (concrete structural verb + object or failure mode).
- **Optional caller fields:** `brand_spec` (defaults to `<org>/.github/BRAND.md`), `candidate_count` (integer `>= 3`, default `3`; use `4–6` for broad discovery or targeted single-concept refinement), `auto_pick` (boolean, default `false`), and paired `accent_light` + `accent_dark` (only when `color_mode: ink_plus_accent`; reject partial overrides).

Fail fast unless `BRAND.md` YAML frontmatter satisfies all `schema_version: 1` invariants:
- Non-empty `org`, `style_id`; `construction_mode` ∈ `{raster_to_vector, pure_svg}`; `color_mode` ∈ `{monochrome, ink_plus_accent}`; boolean `requires_light_dark_variants`.
- Valid 4-number positive `master_viewbox` and `favicon_viewbox`; non-empty hex arrays `surfaces.light` and `surfaces.dark`; hex tokens `ink.light`, `ink.dark`, `og_card_surface`.
- Non-empty positive integer arrays `contact_sheet_check_sizes_px` and `favicon_ico_sizes_px`; optional unique positive integer array `optical_sizes_px`; optional positive integer `mark_png_size_px` (defaults to `master_viewbox` size); optional `[W, H]` positive `lockup_size_px` (defaults to `[512, 620]` stacked vertical lockup); `[W, H]` positive `og_card_size_px`; positive integer `readme_mark_width_px`.
- Sections 1–7 present with complete construction and OG layout rules (never invent undocumented defaults).

## 2. Exploration, Spec Consistency & Contact Sheet

### A. Pre-Generation Intent Specification (Strict Spec Consistency)
1. Draft `candidate_count` candidates spanning **genuinely distinct emotional registers, primary silhouettes, and compositional hierarchies** staging `mechanism` under `BRAND.md` Sections 1–3.
2. **No arbitrary figure/anatomy quotas:** Avoid repetitive mood or forced bilateral symmetry unless required by `BRAND.md`. Reserve aggressive simplification for `pure_svg` authoring and post-trace optical-size/favicon distillation—never starve `raster_to_vector` master concepts of richness just to pre-optimize for `16–32 px`.
3. **Raster Prompt Isolation (`raster_to_vector` only):** Keep artistic direction strictly separated from SVG/export engineering rules.
   - **Send to the image generator:** Positive medium, paper/ink contrast, texture, linework/hatching character, expressive anatomy, dynamic silhouette, emotional register, and concrete action. Let the raster model render rich, committed artwork.
   - **Never send to the image generator:** Vector/lint/bundle jargon (`flat`, `strictly 1 opaque ink layer`, `fill-opacity`, `viewBox`, `role="img"`, hex codes, `zero gradients`/`shadows`/`halftones`, `hard binary threshold`, `transparent ground`, `no clutter`, or `16 px`/`32 px` legibility). Enforce all of those **after** generation in deterministic thresholding, speck removal, polarity carving, optical-size distillation, and SVG verification.
4. **1:1 internal consistency:** Candidate IDs, traits, and props must match across the summary table, detailed prose, and generation prompts (`ars verify-assets --spec <spec.md>`). Keep **Pre-Generation Intent** strictly separated from **Post-Render Observed Output**.

### B. Actual Rendered Multi-Size & Polarity Contact Sheet
1. Render all candidates onto a scratch/artifact **contact sheet PNG** (never committed to target repo) across every surface in `surfaces.light` and `surfaces.dark`.
2. **Actual rendered pixel verification:** Render true `1:1` bitmaps at master scale plus every pixel size in `contact_sheet_check_sizes_px` and `min(favicon_ico_sizes_px)` (adding nearest-neighbor magnified pixel-grid insets for `<= 32 px` inspection). Never infer small-size legibility from full-size artwork.
3. **Observed-output logging:** Inspect rendered pixels and record **Observed Output** and brief-vs-render discrepancies per candidate. Never credit unrendered prompt text.

### C. Polarity Evaluation (`direct substitution` vs. `polarity-specific artwork`)
- Test straightforward single-mask ink substitution (`ink.light` ↔ `ink.dark`) across all `surfaces.light` and `surfaces.dark` first.
- When `requires_light_dark_variants: true` or direct substitution causes photographic-negative inversion, loss of volume/expression, or material collapse on dark surfaces, author or carve **polarity-specific artwork** sharing the same composition and recognizable outer silhouette while preserving strict single-ink rules per polarity.
- **Monochrome engraving polarity carving (never a photo-negative):** Do **not** simply swap `ink.light` → `ink.dark` (e.g., `#1A1918` → `#E8E4DA`) on the ink strokes of wood-engraving/shaded artwork, which inverts faces and shading into a photo negative. Instead, render `ink.dark` (e.g., `#E8E4DA`) for the **lit interior paper areas + thin outer rim**, and punch **all original dark engraving strokes cleanly through to transparent ground** (`Darken` composite before tracing / `fill-rule="evenodd"` cutouts in SVG) so the dark surface (`surfaces.dark`, e.g., `#0D1117` / `#0A0A0A`) supplies the dark linework alongside the `ink.dark` lit surfaces.
- **Thin, clean organic halo on dark-mode marks:** Carve the outer silhouette rim with a **true circular/Euclidean kernel** (e.g., ImageMagick `-morphology Dilate Disk:3.5` on a `1024 × 1024` raster, ~`1.5–2 px` at `512 × 512`) so the outer rim is thin, crisp, and organic. **Forbid** square-kernel morphological dilations (e.g., PIL `MaxFilter(15)`) and thick, blocky sticker-style halos. Use **exterior floodfill from canvas corners** (not aggressive `connected-components` area thresholds) so small detached motif elements (bubbles, sparks, dots) are preserved cleanly with the same thin rim while open background gaps remain transparent.
- Present direct substitution alongside polarity-specific treatment; adopt separate polarity geometry only when the side-by-side proof demonstrates clear visual gain.

### D. Optical-Size Evaluation (Comparison Against Direct Downsampling)
- Do not assume one detailed master mark serves every display scale (`512 px` down to `16 px`).
- Compare **direct master downsampling** (control) at `contact_sheet_check_sizes_px`, `favicon_ico_sizes_px`, and any `optical_sizes_px` (e.g., `128`, `64`, `32`, `16 px`) against purpose-built optical-size compositions that progressively strip secondary hatching, enlarge identifying features, or distill to a bust/silhouette cut while preserving character identity.
- Produce standalone optical-size variants (`assets/<slug>-mark-<px>[-dark|-light].svg`) **only** for sizes where rendered pixel proofs beat direct downsampling; always distill `favicon.svg`/`.ico` for `favicon_ico_sizes_px`.

## 3. Two-Stage Independent Blind Visual Evaluation & Triage Gate

Delegate candidate review to a **fresh cold-context visual reviewer** (cross-family model where available; zero shared builder history):

1. **Stage 1 — Blind Observation (`ars verify-assets --blind-dir <dir>`):** Pass **only** shuffled neutral candidate plates (`Alpha`, `Beta`, …) with titles, repo `slug`, metaphors, prompts, and prior rankings stripped. Reviewer independently records from pixels alone: *(a)* literal depiction, *(b)* apparent actions, *(c)* temperament/personality, *(d)* relationships among figures/elements, *(e)* strongest identifying hooks, *(f)* anatomical/structural/polarity defects, and *(g)* actual recognizability across small-size pixel renders.
2. **Stage 2 — Disclosed Rubric & Generative Name-Swap Test:** Disclose `slug`, `description`, `mechanism`, `BRAND.md`, and intended concepts. Score semantic fit, distinctiveness, stylistic authenticity, memorability, structural/anatomical coherence, hierarchy, silhouette, optical-size adaptability, polarity performance, and vectorizability. Run a **generative Name-Swap Test** naming concrete alternative projects each mark could plausibly represent.
3. **Explicit Triage Outcomes (Never Manufacture a Winner):**
   - **Reject (single or all candidates):** Candidate fails semantic fit, Name-Swap Test, or basic coherence. Rejecting **all** candidates is explicitly permitted; regenerate with revised framing (max 2 retries under `auto_pick: true`, then halt for user direction).
   - **Targeted Refinement Pass:** Core concept leads semantically, but hierarchy, register, polarity, or optical sizing needs focused variant iteration (`X1..X4`) before vectorization.
   - **Advance to Production Bundle:** When `auto_pick: false`, present the contact sheet, blind review, and recommendation, then pause for user selection before final vectorization.

## 4. Construction, Color & Standard Output Bundle (`assets/`)

- **`construction_mode`:** `raster_to_vector` refines only the chosen winner (plus justified polarity/optical-size cuts) at full resolution with hard binary thresholds and speck removal before vector-tracing onto `master_viewbox`; `pure_svg` authors clean vector primitives directly.
- **`color_mode`:** `monochrome` enforces strictly 1 flat opaque ink layer per polarity (`ink.dark` / `ink.light`); `ink_plus_accent` resolves paired `accent_light` / `accent_dark` with `>= 4.5:1` WCAG contrast against `surfaces.light` / `surfaces.dark` and clear registry hue separation.
- **Standard deliverables (`og_card_surface` luminance `L < 0.5` selects dark tokens, else light):**
  - **Master marks (SVG + PNG):** `assets/<slug>-mark-dark.svg` + `.png` & `assets/<slug>-mark-light.svg` + `.png` (`requires_light_dark_variants: true`) or `assets/<slug>-mark.svg` + `.png` (`false`). SVGs use explicit `width`/`height` = `master_viewbox`, transparent ground, `role="img" aria-label="<escaped display_name>"`. PNGs export at `mark_png_size_px` (or `master_viewbox` size).
  - **Stacked lockups (SVG + PNG):** `assets/<slug>-lockup-dark.svg` + `.png` & `assets/<slug>-lockup-light.svg` + `.png` (`requires_light_dark_variants: true`) or `assets/<slug>-lockup.svg` + `.png` (`false`). Standard repo lockups are **stacked vertical book-plate lockups** (master mark centered above the outlined `<path>` serif wordmark, **zero live `<text>` nodes**, e.g., `viewBox="0 0 512 620"` or `512 × 640`, default `lockup_size_px: [512, 620]`, rather than a `1200 × 320` side-by-side horizontal banner), transparent SVG ground, `role="img" aria-label="<escaped display_name>"`. Keep `horizontal` lockups optional only if explicitly requested.
  - **Dark-ink PNG light backdrop rule:** Keep standalone SVGs transparent, but render **dark-ink PNG exports** (`*-mark-light.png`, `*-lockup-light.png`, or dark-ink single-variant PNGs) flattened onto an opaque light backdrop (`surfaces.light[0]`) so dark logos remain legible in dark viewers, file browsers, and avatars. Light-ink PNG exports (`*-dark.png`) keep transparent ground.
  - `assets/favicon.svg` (`favicon_viewbox`, `@media (prefers-color-scheme: dark)` token or layer switch) + multi-size `assets/favicon.ico` (`favicon_ico_sizes_px` on `og_card_surface`).
  - **MCP / connector avatar PNG (when shipping an MCP server or remote connector):** `assets/<slug>-icon-256.png` — `256 × 256` PNG strictly **`<= 10 KB`** (e.g., 8-color indexed PNG flattened onto `surfaces.light[0]` with `dither=NONE, optimize=True`), served at `/apple-touch-icon.png` (or `/icon.png`) and listed first in MCP `initialize` `serverInfo.icons` (`sizes: ["256x256"]`) so ChatGPT and Gemini accept it without hitting their `>= 256×256` / `<= 10 KB` upload ceiling.
  - `assets/og-card.svg` + `assets/og-card.png` (`og_card_size_px`, `og_card_surface`, outlined `<path>` typography with **zero live `<text>` nodes**).
  - Adaptive README `<picture>` (when `requires_light_dark_variants: true`) or `<img>` snippet pointing to the **stacked lockup** at `readme_mark_width_px` (e.g., `width="240"`–`280"`, `alt="<escaped display_name>"`, without a duplicate `# <Name>` heading directly underneath).

## 5. Mandatory Verification Gate Before Commit

1. **Deterministic Bundle & Hygiene Gate:** Run `ars verify-assets --brand <BRAND.md> --assets-dir assets --slug <slug>` to assert valid XML/`viewBox`/dimensions, `role="img"`, zero `<image>`/`<script>`/`<text>`/`<filter>`/`@font-face`/drop-shadows, zero full-canvas background `<rect>` traps on standalone marks/lockups, scoped hex palette compliance (`#fff`/`#000` inside `<mask>` only), and exact binary `favicon.ico`, mark PNG, lockup PNG, and `og-card.png` pixel dimensions.
2. **Actual Rendered Pixel & Rubric Sign-Off:** Render final SVGs against every `surfaces.light` and `surfaces.dark` swatch at master, `contact_sheet_check_sizes_px`, and `min(favicon_ico_sizes_px)` under both color schemes; inspect dark-ink PNG exports to verify opaque light backdrops and confirm every `BRAND.md` Section 6 checklist item passes before committing.
