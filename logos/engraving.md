# Style Profile: `engraving`

Specification for personal `nathancurry` (`github.com/nathancurry`) marks adopting a 19th-century Ars Goetia / *Dictionnaire Infernal* wood-engraving aesthetic. Load alongside `logos/workflow.md`.

## Core Principle

**Stage the software's pathology as a grimoire woodcut. Let one sickly accent mark the live anomaly.**

Where `lowmagic` reduces a tool to a precision geometric diagram, `engraving` dramatizes what the software wrestles, scrapes, or clones as an eccentric 19th-century occult wood-engraving (after Louis Breton's plates for Collin de Plancy's *Dictionnaire Infernal*). The tone is wry, uncanny, and faintly sickly—deadpan medieval/Victorian absurdity rather than heavy-metal horror or corporate clipart.

> **Namespace Boundary:** Keep figurative woodcuts separate from `lowmagic` (`lowmag.cc`) repos. `lowmagic` uses abstract silhouettes and diagrams without occult creatures; `engraving` owns the beasts, daemons, parasites, and carved contour hatching.

## 1. Canvas, Composition & Two Production Modes

- **Master Grid:** `viewBox="0 0 512 512" width="512" height="512"`. High path density from directional contour hatching and organic silhouettes.
- **Frameless Vignette:** Float the figure directly on transparent ground with an irregular, dynamic outer silhouette (triangular or diagonal thrust). Avoid medallions, boxed borders, or background scenery unless requested.
- **Physical Comedy Over Clichés:** Prefer bizarre anatomical specificity—gaunt monarchs on awkward mounts, panicked imps wrangling parasites, plump daemons in a clumsy clinch—over skulls, pentagrams, or glowing eyes. Carve any diegetic lettering (e.g., `AAPL` segments on a ticker-worm) upright into the object rather than setting modern UI text.
- **Two Modes:**
  1. **Raster-to-Vector Master (`512 × 512`):** Draw or generate a flat-ink woodcut with hard binary thresholds (zero airbrushing, washes, or gray halftones), then quantize and trace into strictly 2 opaque color layers (`ink` + `accent`) on transparent ground, stripping 1–2 px speck noise.
  2. **Distilled Favicon / Badge (`120 × 120` / `16 × 16`):** Fine hatching clogs below `48 px`. Isolate one defining silhouette (crown, head, or single coil) with bold contours and zero fine cross-hatching.

## 2. Color Architecture & Planned Registry

Every mark uses **strictly two opaque flat ink layers** (`fill-opacity="1"`, zero grays or gradients):

- **Dark-theme ink (`*-mark-dark.svg`, primary surface `#0A0A0A` / `#0D1117`):** `#E8E4DA` (aged bone / rag ink).
- **Light-theme ink (`*-mark-light.svg`, on `#FFFFFF` / warm parchment):** `#1A1918` (dense lampblack ink).
- **Sickly Accent Ink:** One muted, oxidized, or bilious mineral pigment covering roughly **5%–20%** of the area (regalia, live feed markings, dividing seam). Avoid clean Tailwind neon primaries.

| Project | Vignette & Physical Gag | Target Light Accent | Target Dark Accent | Accent Job |
| :--- | :--- | :--- | :--- | :--- |
| `goetics` | Jester-crowned grumpy toad pulling a single index card from a card-catalog drawer in its mouth (monochrome committed) | `#9E3E26` | `#C85A3C` | Monochrome ink (`#1A1918` / `#E8E4DA`); optional burnt-sienna card accent. |
| `tape` | Market ticker tape as a segmented tapeworm (upright `AAPL` segments) wrangled by a manic figure | `#A64B2A` | `#D46A43` | Burnt-orange live feed markings. |
| `doppelganger` | Plump twin daemons locked in a clumsy chest-palm clinch while splitting by mitosis | `#6B7F1E` | `#A3B83B` | Chartreuse-bile dividing fissure/membrane. |

*(Status: `goetics`, `tape`, and `doppelganger` master SVGs are committed under `docs/assets/`. Open antiquated pigments: oxidized verdigris `#3B7A6C` / `#64B5A2`, bruised plum-madder `#6E2C4F` / `#A84B7D`, sulfurous ochre `#9C7A1C` / `#D1A834`, arsenic slate-teal `#2F5D6E` / `#5C97AD`.)*

## 3. Woodcut Craft Rules

- **Directional Contour Hatching:** Wrap parallel curved strokes along the form's volume; avoid random cross-hatch scribbles or mechanical stipple.
- **Breathing Room:** Pair hatched areas with solid unhatched ink pools and wide negative-space gaps between limbs, wings, and coils so the silhouette reads at `64 px`.
- **Polarity Guard:** Swapping `#E8E4DA` to `#1A1918` must not turn a white-on-black wood-engraving into a photo negative. If dark-mode relies on dark interior shadows, preserve an explicit dark silhouette hull with light cutouts or author a dedicated light-ground line-cut variant.

## 4. Pre-Merge Review Checklist

- [ ] **Goetic Tone:** Reads like a deadpan 19th-century *Dictionnaire Infernal* plate, not metal album art or vector clipart.
- [ ] **Two-Ink Audit:** Strictly 2 fill hexes on transparent ground; zero anti-aliased gray halos, zero trapped `#000000` background rectangles, zero 1–2 px quantization specks.
- [ ] **`64 × 64` & `32 × 32` Check:** Preview on `#0D1117` and `#FFFFFF`; outer silhouette and limb/coil gaps stay legible.
- [ ] **Light/Dark Polarity:** Confirm `*-mark-light.svg` does not look photo-inverted.
- [ ] **Gag Specificity:** The physical gag identifies the exact repository without reading the name.

## 5. Reusable Task Brief

> Design an `engraving`-style mark pair (`<slug>-mark-dark.svg` and `<slug>-mark-light.svg`, plus a simplified `favicon.svg` crop if needed) for **`[slug]`**.
> The tool **`[concrete verb + failure mode or data payload]`**.
> Stage this as a 19th-century Ars Goetia / *Dictionnaire Infernal* wood-engraving showing **`[specific uncanny creature, rider, or physical gag]`** with deadpan/sickly charm rather than generic horror.
> Use `#E8E4DA` bone ink (dark) / `#1A1918` lampblack ink (light) with directional woodcut hatching, and assign one antiquated/sickly accent (**`[pigment family]`**) strictly to **`[active anomaly, seam, or payload]`**.
> Propose 3 vignette concepts first, select the clearest physical gag and outer silhouette, then deliver clean 2-color `512 × 512` SVGs with zero gray artifacts.
