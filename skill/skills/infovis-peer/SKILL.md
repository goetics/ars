---
name: infovis-peer
description: >-
  Medium-independent Information Visualization peer skill for static research reports,
  PDFs, 16:9 presentation slides, technical architecture diagrams, notebooks, and
  interactive web dashboards. Enforces evidence-backed encoding honesty, provenance,
  WCAG 2.2 AA accessibility, tabular fallbacks, and progressive medium routing without
  cross-medium UI bleed.
license: MIT
---

# Information Visualization Peer Skill (`infovis-peer`)

Medium-independent peer skill grounded in evidence-backed Information Visualization principles. Start with the reader's analytical task and output medium. Load **only** the single progressive reference matching the active medium below; never inject interactive web controls into static print or slide media.

## 1. Progressive Medium Router (Load Only One)

| Target Medium | Read Only | Forbidden Cross-Medium Bleed |
|---|---|---|
| Static research report, PDF, or print figure | [references/static-reports.md](references/static-reports.md) | No interactive filter/reset buttons or hover-only labels |
| 16:9 presentation slide or executive deck | [references/presentations.md](references/presentations.md) | No interactive filter/reset chrome, scrollbars, or dense footnotes on slide canvas |
| Technical architecture, pipeline, or Mermaid/SVG diagram | [references/technical-diagrams.md](references/technical-diagrams.md) | No identical unlabeled arrows across distinct relation types |
| Interactive web chart, notebook widget, or dashboard | [references/web-interactive-contract.md](references/web-interactive-contract.md) | No hardcoded alert/viz color collisions or mouse-only interactions |

## 2. Universal Non-Negotiable Invariants (All Media)

1. **Task-First Encoding & Scale Honesty:** Match representation to task—tables for exact lookup, dot/interval/forest plots for uncertainty comparisons, zero-based bars for magnitude comparisons, node-link diagrams for small-graph paths, linear timelines for time lookup. Preserve zero baselines on bar lengths; on dot/interval/scatter plots where values cluster away from zero, choose a tight, clearly bounded range with an explicit scale note or axis break (`//`) so intervals remain legible.
2. **Exact Data, Units & Denominators:** Display exact values, explicit measurement units, sample denominators (`n`, `N`), and uncertainty bounds directly on marks or aligned columns. Never round away decisive margins or omit denominators.
3. **Provenance & Tri-State Integrity:** Every artifact must visibly show its source identifier, revision/date (mark `unspecified` or `unknown` if not supplied—never fabricate revision tags or dates), and scope (`synthetic` vs. `empirical`, threshold/cap definitions—never label synthetic data as empirical or production measurements). Distinguish `observed`, `known_absent`, and `unknown` explicitly—never render missing or unknown data as zero.
4. **3-Tier Focal Hierarchy & Non-Color-Only Encoding:** Establish a clear focal hierarchy (highlight the primary finding or top eligible option via bold typography, subtle row/card tint, or distinct marker shape; mute reference rows and gridlines). Meet WCAG 2.2 AA contrast (`>= 4.5:1` text, `>= 3:1` graphical marks). Never encode status, category, or threshold breaches by color alone—pair shapes, hatching/dashes, or direct labels.
5. **Accessibility & Synchronized Tabular Fallback:** Every inline `<svg>` must include non-empty semantic `<title>` and `<desc>` elements (summarizing key findings and extrema) AND a synchronized accessible HTML `<table>` fallback (`tabular-nums`, right-aligned numerics, `<caption>` or `aria-label`) carrying the exact same values, units, and denominators.
6. **Deterministic Verification Gate:** Before finalizing, verify zero console/page errors, zero external network dependencies, zero `axe-core` WCAG 2.2 AA violations, zero viewport overflow, and exact data/denominator parity between chart and table.
