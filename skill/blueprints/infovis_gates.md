# Information Visualization & Media Gates

Load when generating, auditing, or integrating charts, slides, diagrams, or interactive visualizations across any medium. For full medium-scoped progressive guidance, load [skills/infovis-peer/SKILL.md](../skills/infovis-peer/SKILL.md).

## 1. Medium-Scoped Routing (Prevent Cross-Medium Bleed)

Load only rules for the active medium; never leak web widgets into static media:
- **Static Report / PDF:** Finding-led headline, 3-tier focal hierarchy, bounded dot/interval scale with explicit range note so 95% CIs stay legible; zero interactive filter/reset controls.
- **16:9 Slide:** Fixed `1280×720` canvas without clipping/scrollbars, zero-based bars, explicit threshold line + hatched overrun + winner highlight; isolate fallback table outside the slide frame.
- **Technical Diagram:** Straight primary spine (or 2-row serpentine when `>= 6` stages), zero node overlaps, distinct `stroke-dasharray` + color + text label + legend per relation type, non-color-only tri-state glyphs (`observed` / `known_absent` / `unknown`), plus Mermaid source and edge table.
- **Interactive Web:** Apply [host_to_visualization_contract.md](host_to_visualization_contract.md).

## 2. Universal Non-Negotiable Gates

1. **Data & Provenance:** Match principal `<svg>` and synchronized HTML `<table>` on every entity value, unit, denominator (`n`, `N`), uncertainty bound, source ID, and supplied revision (write `unspecified`/`unknown` if omitted—never fabricate revisions or label synthetic data as empirical). Distinguish `observed`, `known_absent`, and `unknown`.
2. **Accessibility:** Principal `<svg>` requires non-empty `<title>` and `<desc>`; meet WCAG 2.2 AA contrast; never encode status or category by color alone.
3. **Deterministic Gate First:** Run offline Chromium + `axe-core` + data/layout parity checks before multimodal review; cap repair at 1 bounded pass.
