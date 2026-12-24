---
name: assets
description: >-
  Org-agnostic visual asset production engine. Consumes any valid BRAND.md (schema_version: 1)
  plus per-repo caller inputs to generate, verify, and wire a standardized assets/ bundle
  (master SVGs, adaptive favicon, OG card, and README markup) with zero hardcoded org styles.
---

# Org-Agnostic Asset Production Engine

Engine-only workflow for producing repository visual assets. All aesthetic grammar, palettes, grids, reference registries, and review rubrics come **exclusively** from the loaded `BRAND.md`—never hardcode org styles, colors, or dimensions.

## 1. Inputs & Preflight Validation

Resolve inputs before generating anything:

- **Required caller fields:** `slug` (kebab-case filename stem), `display_name` (human-readable name; XML/HTML-escaped in `aria-label` and `alt`), `description` (1-line summary for OG card), and `mechanism` (1 concrete physical/structural verb + object or failure mode).
- **Optional caller fields:** `brand_spec` (local path or URL to `<org>/.github/BRAND.md`; defaults to target repo's org `.github/BRAND.md`), `auto_pick` (boolean, default `false`), and `accent_light` + `accent_dark` (paired hex overrides when `color_mode: ink_plus_accent`; reject partial overrides).

Parse `BRAND.md` YAML frontmatter and **fail fast** unless all schema invariants hold:
- `schema_version == 1`, non-empty strings `org` and `style_id`.
- `construction_mode` ∈ `{raster_to_vector, pure_svg}`; `color_mode` ∈ `{monochrome, ink_plus_accent}`.
- `requires_light_dark_variants` is boolean `true` or `false`.
- `master_viewbox` and `favicon_viewbox` are valid 4-number SVG `viewBox` strings with positive width/height.
- `surfaces.light` and `surfaces.dark` are non-empty hex arrays; `ink.light`, `ink.dark`, and `og_card_surface` are hex colors.
- `contact_sheet_check_sizes_px` and `favicon_ico_sizes_px` are non-empty arrays of positive integers; `og_card_size_px` is `[W, H]` positive integers; `readme_mark_width_px` is a positive integer.

Read Sections 1–7 of `BRAND.md` as authoritative brand data; fail fast and report any missing Section 1–4 constraint (e.g., construction rules or OG layout/typography) rather than inventing undocumented defaults.

## 2. Frontmatter-Driven Dispatch

### A. Concept Exploration & Contact Sheet
1. Draft **3 structurally distinct concepts** (`A`, `B`, `C`) staging `mechanism` under `BRAND.md` Sections 1–3. Apply the **Name-Swap Test**: discard any concept that fits another repository equally well.
2. Render all 3 candidates onto a single **contact sheet PNG** in scratch/artifact storage (never committed to the target repo) at master scale plus every size in `contact_sheet_check_sizes_px` on real `surfaces.light` and `surfaces.dark` swatches.
3. **Selection gate:** When `auto_pick: false`, pause for user selection (`A`, `B`, or `C`) before final refinement, coloring, or bundle assembly. When `auto_pick: true`, pick the highest-scoring survivor passing both the Name-Swap Test and `BRAND.md` Section 6 rubric—ranking by *(1)* silhouette legibility across `contact_sheet_check_sizes_px`, *(2)* mechanism specificity, *(3)* geometry/cutout hygiene, breaking ties `A → B → C`. If zero candidates pass both checks, regenerate (max 2 retries, then halt and ask the user).

### B. Construction Mode (`construction_mode`)
- **`raster_to_vector`**: Generate 3 rough concept rasters for the contact sheet; refine **only** the selected winner solo at master resolution derived from `master_viewbox`, then quantize and vector-trace onto `master_viewbox` with transparent ground following `BRAND.md` Section 3 thresholds, speck-cleanup, and line/mass rules.
- **`pure_svg`**: Author clean vector primitives directly on `master_viewbox` obeying `BRAND.md` Section 3 geometry, archetype, and stroke rules—never raster-trace. Keep geometry and `viewBox` identical across variants; vary only color tokens.

### C. Color Mode (`color_mode`)
- **`monochrome`**: Enforce strictly one flat ink layer (`ink.dark` / `ink.light`, per Section 2 opacity rules) and reject all accent colors.
- **`ink_plus_accent`**: Follow `BRAND.md` Section 2 for exploration color mode and accent role. If `accent_light` + `accent_dark` were not supplied by the caller, pick the first unused open hue zone from `BRAND.md` Sections 2 & 5 and choose concrete light/dark hexes with `>= 4.5:1` WCAG contrast against `surfaces.light` / `surfaces.dark` and clear hue separation from Section 5 (Reference Registry). If no open hue zone exists or the registry is exhausted, halt and request explicit `accent_light` + `accent_dark` hexes from the user.

## 3. Standard Output Bundle (`assets/`)

Compute `og_card_surface` polarity via WCAG relative luminance (`L < 0.5` → dark ground using `ink.dark` + `accent_dark`; `L >= 0.5` → light ground using `ink.light` + `accent_light`, unless Section 4 overrides). Emit the complete bundle into `assets/`:

| Deliverable | Path | Specification |
|---|---|---|
| **Master mark(s)** | `assets/<slug>-mark-dark.svg` & `assets/<slug>-mark-light.svg` *(when `requires_light_dark_variants: true`)*, or `assets/<slug>-mark.svg` *(when `false`)* | `viewBox` = `master_viewbox` with explicit `width`/`height`; transparent ground; `role="img" aria-label="<escaped display_name>"`. Suffix names the **page theme**. When `requires_light_dark_variants: false`, embed `@media (prefers-color-scheme: dark)` switching `ink` (and `accent` when `ink_plus_accent`) between light/dark tokens, or use the single Section 4 token set if identical. |
| **Adaptive favicon** | `assets/favicon.svg` + `assets/favicon.ico` | Author on `favicon_viewbox`; simplify or thicken strokes per Section 4 so details stay `>= 1 px` at `min(favicon_ico_sizes_px)`. `favicon.svg` switches light/dark ink (and accent, if used) via `@media (prefers-color-scheme: dark)`. `favicon.ico` bundles multi-size renders for every size in `favicon_ico_sizes_px` on `og_card_surface` using its contrasting ink/accent tokens. |
| **Social / OG card** | `assets/og-card.svg` + `assets/og-card.png` | Canvas = `og_card_size_px` (`[W, H]`, `viewBox="0 0 W H"`), background = `og_card_surface`, contrasting ink (+ accent if `ink_plus_accent`), mark + `display_name` + `description` per Section 4. Convert all typography to outlined `<path>` geometry (**zero live `<text>` nodes**). Export crisp `W × H` PNG. |
| **README wiring** | Snippet for `README.md` | Width = `readme_mark_width_px`. Use `alt="<escaped display_name>"` when standalone, or `alt=""` adjacent to a visible heading naming the project. |

*Optional Tier 2 deliverables* (e.g., app tiles or lockups) are emitted only when requested and defined in `BRAND.md` Section 4.

**README `<picture>` snippet (`requires_light_dark_variants: true`):**

```html
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/<slug>-mark-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="assets/<slug>-mark-light.svg">
    <img alt="<display_name>" src="assets/<slug>-mark-light.svg" width="<readme_mark_width_px>">
  </picture>
</p>
```

*(When `requires_light_dark_variants: false`, emit a centered `<img alt="<display_name>" src="assets/<slug>-mark.svg" width="<readme_mark_width_px>">`.)*

## 4. Universal SVG Hygiene

Every generated `.svg` must satisfy all hygiene invariants before verification:
- **Pure self-contained vector:** Zero `<image>` bitmaps, `<script>`, external `@font-face` loads, live `<text>` nodes, CSS drop shadows, or `<filter>` blurs.
- **Transparent ground & real cutouts (standalone marks):** Never paint a solid background rectangle inside standalone marks; punch interior holes with `<path fill-rule="evenodd">` or `<mask maskUnits="userSpaceOnUse">` (`#fff` reveals, `#000` conceals).
- **Accessibility & explicit sizing:** Include `role="img" aria-label="<escaped display_name>"` and explicit `width`/`height` matching `viewBox` dimensions.

## 5. Verification Gate (Mandatory Before Commit)

1. **XML / Hygiene Check:** Programmatically assert zero forbidden tags (`<image`, `<script`, `<text`, `<filter`, `@font-face`), valid `viewBox`, `role="img"`, and scoped palette compliance: standalone marks allow only resolved `ink` (+ resolved `accent` when `ink_plus_accent`, plus `#fff`/`#000` strictly inside `<mask>`), while `og-card.svg` additionally allows `og_card_surface` and any opacity tokens specified in Section 4.
2. **Raster Render Check:** Render all final SVGs (`resvg` / `resvg_py` or headless Chromium) against every surface in `surfaces.light` and `surfaces.dark` at master scale, every size in `contact_sheet_check_sizes_px`, and `min(favicon_ico_sizes_px)`. Emulate both light and dark `prefers-color-scheme` for `favicon.svg` and (when `requires_light_dark_variants: false`) `assets/<slug>-mark.svg`.
3. **Polarity & Decode Check:** Verify both dark and light mark polarity/contrast against `surfaces.dark` and `surfaces.light` (no photo-inversion on light surfaces, no haloed cutouts on tinted surfaces) and confirm `favicon.ico` + `og-card.png` decode at exact target pixel dimensions.
4. **Rubric Sign-Off:** Enforce every checklist item in `BRAND.md` Section 6 (Review Rubric). Do not commit until every item passes.
