# Style Profile: `lowmagic`

Specification for project marks in the `lowmagic` (`github.com/lowmagic`, `lowmag.cc`) family. Load alongside `logos/workflow.md`.

## Core Principle

**Draw the mechanism in ink. Give the accent a job.**

Describe the tool in one short sentence with a concrete verb. Draw the smallest arrangement of geometric shapes that makes that verb visible. Assign the single accent color strictly to the active element—what changes, moves, responds, passes, or gets selected—never to decorative trim.

> **Org Mark Boundary:** The `lowmagic` organization lockup owns the melted candle with amber flame (`#C98A12` light / `#F2B33D` dark) above the lowercase `lowmagic` wordmark. Project marks use mechanical or diagrammatic metaphors—no candles, flames, occult motifs, or embedded wordmarks.

## 1. Canvas, Archetypes & Lockup Conventions

- **Canonical Grid:** `viewBox="0 0 120 120" width="120" height="120"`. Minor optical shifts (`-4 0 128 128` on `compa`, `0 6 120 120` on `chimera-tts`) are allowed when an asymmetric silhouette needs optical centering.
- **Two Construction Archetypes (matched optical weight at `30 × 30` px):**
  1. **Silhouette + Cutout:** One bold solid mass or interlocking pair (`compa`, `corral`, `chimera-tts`, `pen16`, `pigsty`) punctured by clean negative-space cutouts (`fill-rule="evenodd"` or `<mask maskUnits="userSpaceOnUse">`). An organic initial (`C` in `compa` and `corral`) is fine if it emerges naturally; never force lettering.
  2. **Compact Diagram:** Circles, arcs, straight segments, bars, and terminal nodes (`prometheus-tsdb-reader`, `ideamachine`, `hearsay`, `hypertrace`, `backtalk`, `beanmachine`, `smells`). Use `2.5–4` unit strokes (`stroke-linecap="round" stroke-linejoin="round"`) for multi-branch/radial diagrams, or `5–7.5` unit strokes for single-object line glyphs.
- **Tier 2 Lockup & Tile Defaults:**
  - Stacked README lockup: `viewBox="0 0 300 216"` (`width="600" height="432"` or `300×216`), mark centered above outlined `<path>` lowercase wordmark (zero `<text>` nodes).
  - App tile (`<slug>-icon.svg`): `#1A1918` rounded square (`rx="27"` on `120 × 120`), dark-theme mark inside.
- **Forbidden Ornament:** Tile frames on standalone marks, decorative rings/borders, gradients, drop shadows, faux texture, or generic AI sparkles. Opacity tints of the two base colors are rare exceptions tied to a specific mechanism (`hypertrace` `0.45` unverified edges; `ideamachine` `0.08`/`0.2` spark core).

## 2. Color Architecture & Verified Registry

Every standalone mark uses **strictly two colors per file**:

- **Light-theme ink (`*-mark-light.svg`):** `#1A1918` (tested on `#FFFFFF`, `#F6F3EC`, and `#FCFBF7`).
- **Dark-theme ink (`*-mark-dark.svg`):** `#E8E4DA` (tested on `#131211`, `#1B1A18`, and `#0D1117`).
- **Project Accent:** One hue pair tuned per background so dark-mode stays luminous without vibrating and light-mode holds crisp contrast on white and warm paper.

| Project | Surface | Archetype | Light Accent | Dark Accent | Ink Structure & Accent Job |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `lowmagic` (org) | `lowmag.cc` | Silhouette + lockup | `#C98A12` | `#F2B33D` | Melted candle + wordmark; accent lights flame and floating spark. |
| `compa` | `lowmag.cc` | Interlocking masses | `#119A79` | `#3FC4A0` | Two speech bubbles whose negative-space gap forms a `C`; accent is the responding bubble. |
| `prometheus-tsdb-reader` | `lowmag.cc` | Blocks + trace | `#1D6FD8` | `#5CA8FF` | Jagged time-series trace cutting across two TSDB blocks; accent pins the final sample dot. |
| `ideamachine` | `lowmag.cc` | Radial spokes | `#E09A00` | `#FFD15C` | Uneven dot-tipped spokes radiating from center; accent lights the core. |
| `hearsay` | `lowmag.cc` | Concentric arcs | `#FF5A1F` | `#FF5A1F` | Broken concentric acoustic rings; accent isolates center dot and innermost broken ring. |
| `corral` | `lowmag.cc` | Mass + cutouts | `#B7801C` | `#E0A83A` | Horseshoe `C` punched with 5 round slots; accent fills the one active slot near the opening. |
| `hypertrace` | `lowmag.cc` | Branching tree | `#2E8A3E` | `#8FD694` | Muted search branches (`0.45` opacity); accent traces the verified path to a square node. |
| `backtalk` | `lowmag.cc` | Mesh + horn | `#6B52F0` | `#8F7BFF` | Triangulated node-mesh head with ringed eye; accent fills the pupil and speaking horn/jaw. |
| `chimera-tts` | `lowmag.cc` | Profile + trace | `#D63F9E` | `#FF73CF` | Solid head profile with speech/input bars; accent traces the internal vocal-tract airway. |
| `pen16` | Repo only | Mass + trace | `#D33A52` | `#E8475F` | Round lock plate with keyhole + angled lockpick; accent marks the pick's grip dot. |
| `pigsty` | Repo only | Mass + cutouts | `#D4446A` | `#F27999` | Pig snout with ears and slot left nostril; accent fills the right-nostril checkmark badge. |
| `beanmachine` * | Repo only | Pegs + histogram | `#2563EB` | `#3B82F6` | Galton pegs over 5 distribution bars; accent highlights the single falling bean. |
| `smells` * | Repo only | Line glyph + fill | `#C026D3` | `#D946EF` | Benzene-ring atomizer flacon; accent fills the perfume pool and 3-dot mist triangle. |

*\*Known legacy drift to avoid repeating: `beanmachine` and `smells` used `128 × 128` + `#1A1A1A`/`#E5E2D9` without `role`/`aria-label`; `pen16` painted its keyhole in `#FFFFFF`/`#1A1918` instead of a transparent mask cutout.*

**Open accent hue zones** (well separated from all 13 above): **burnt rust/terracotta**, **slate-cyan / steel-teal**, **olive / chartreuse**, and **deep slate-indigo**.

## 3. Pre-Merge Review Checklist

- [ ] **Accent Sentence:** Finish *"The colored part is ___."* If the answer is *"trim"* or *"decoration"*, reassign it.
- [ ] **Grayscale Survival:** Render in monochrome (`#1A1918` only). Does the active feature still read via shape, position, scale, or negative space?
- [ ] **`30 × 30` px Parity:** Render beside `compa`, `hypertrace`, and `chimera-tts` at `30 × 30` px on `#FCFBF7` (light) and `#1B1A18` + `#0D1117` (dark). Visual weight must match—neither spiderweb nor heavy blot.
- [ ] **`120 × 120` & `16 × 16` Check:** Inspect `120 px` for clipped caps, stray vertices, or haloed cutouts; verify `16 px` silhouette survival (emit a thickened `favicon.svg` if diagram strokes drop under `1 px`).
- [ ] **Name-Swap Test:** Swap the slug with another `lowmagic` repo. If the drawing fits just as well, sharpen the mechanism.

## 4. Reusable Task Brief

> Design a `lowmagic` SVG mark pair (`<slug>-mark-light.svg` and `<slug>-mark-dark.svg`) for **`[slug]`**.
> The tool **`[concrete verb + object]`**.
> Show **`[physical silhouette or diagram]`** and assign the accent to **`[specific active element]`**.
> Match visual weight at `30 × 30` px against **`[two reference marks]`** on `#FCFBF7` and `#1B1A18`/`#0D1117`.
> Present a 3-logo monochrome contact sheet (`A`, `B`, `C` at `120 × 120` and `30 × 30` px) passing the grayscale and name-swap tests first, wait for selection, then emit `120 × 120` SVGs (`#1A1918` / `#E8E4DA` ink, `role="img" aria-label="..."`, transparent mask/`evenodd` cutouts) with one sentence stating what the accent does.
