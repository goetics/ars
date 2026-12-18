# Project Logo Design Workflow

Read this file together with **exactly one** style profile (`logos/<style>.md`) before sketching concepts.

## 1. Style Routing

- `logos/lowmagic.md` — Default for `github.com/lowmagic/*` and `lowmag.cc`. Geometric silhouettes with cutouts or compact diagrams on a `120 × 120` grid; warm ink + one functional accent hue.
- `logos/engraving.md` — Default for `github.com/nathancurry/*` (`goetics`, `tape`, `doppelganger`). 19th-century wood-engraving / *Dictionnaire Infernal* vignette; monochrome bone/lampblack ink.
- **Adding a new style:** Create `logos/<style-name>.md` defining its canvas, construction grammar, color registry, reference table, and size benchmarks, then add one row to `SKILL.md`.

## 2. Core Design Workflow

1. **State the Mechanism in One Verb:** Summarize what the tool actually does in one sentence with a concrete physical or structural verb (e.g., *"replays series across damaged blocks"*, *"traces one verified branch to a terminal source"*, *"yields GPU slots around a heavy queue"*).
2. **Present a 3-Logo Contact Sheet:** Draft 3 structurally different metaphors (`A`, `B`, `C`) in the active style profile's exploration mode (e.g., monochrome ink for `lowmagic` and `engraving`, or chromatic if a style's grammar depends on color)—apply the **Name-Swap Test** (if another repo's name fits the drawing just as well, discard it). Render all 3 side-by-side onto a single contact sheet PNG showing each candidate at master size plus its small-size legibility check (e.g., `30 px` or `64 px` on real light/dark surfaces). Pause for selection before final coloring, full-resolution refinement, tracing, or building Tier 2 assets (unless the user asks to auto-pick). Keep contact sheets in scratch/artifact storage, not committed to the target repo.
3. **Check Palette Neighborhood (Accented Styles Only):** If the active style uses an accent color, consult its color registry so the new accent separates cleanly from neighboring marks.
4. **Raster-Check Final Deliverables:** Render both final light and dark SVGs against the style's real page surfaces (using `resvg_py` or headless Chromium) and inspect balance, stroke weight, clipping, and contrast before committing.

## 3. Deliverable Tiers

Default to **Tier 1** unless the request asks for README lockups, app tiles, or favicons.

- **Tier 1 — Standalone Marks (Default):**
  - `<slug>-mark-light.svg` — For light backgrounds (dark ink, plus light-theme accent if the style uses one).
  - `<slug>-mark-dark.svg` — For dark backgrounds (light bone ink, plus dark-theme accent if the style uses one).
  - **Naming Rule:** The suffix names the **page theme**, not ink brightness. Keep geometry and `viewBox` identical across the pair; change only color values.
- **Tier 2 — Full Repo / Web App Bundle (On Request):**
  - **Adaptive favicon (`favicon.svg` / `icon.svg`):** Uses `<style>` with `@media (prefers-color-scheme: dark)` to switch ink (and accent, if used); simplify or thicken strokes so nothing drops below ~1 px at `16 × 16`.
  - **App tile (`<slug>-icon.svg` + PNGs `180`, `192`, `512`):** Dark-theme mark centered inside a dark rounded square tile (`rx` ~22.5% of side), scaled to ~76–80% so iOS corner rounding and Android maskable safe-circle crops (middle 80%) never clip the mark.
  - **README lockups (`<slug>-lockup-light.svg`, `<slug>-lockup-dark.svg`):** Stacked (and optional horizontal) mark + lowercase wordmark converted to outlined `<path>` geometry, embedded via GitHub `<picture>` with `prefers-color-scheme: dark`.

## 4. Universal SVG Hygiene

- **Pure self-contained vectors:** No `<image>` bitmaps, `<script>`, external `@font-face` loads, live `<text>` nodes in final deliverables, CSS drop shadows, or `<filter>` blurs.
- **Transparent ground & real cutouts:** Never paint a solid white or dark background rectangle inside standalone marks. Punch interior holes with compound `<path fill-rule="evenodd">` or `<mask maskUnits="userSpaceOnUse">` (`#fff` reveals, `#000` conceals)—never fake holes with background-colored fills (they halo on tinted surfaces like `#FCFBF7` or `#0D1117`).
- **Accessibility & sizing:** Include `role="img" aria-label="<Name>"` (and explicit `width`/`height` on standalone marks). When placing a mark beside a visible heading that already names the project, use `alt=""` on the `<img>` tag.
