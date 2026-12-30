# Web interface gates

Lock surfaces, type scale and spacing in project-local `tokens.css`. Document usage in `DESIGN-TOKENS.md`.

- Dense technical consoles • compact rows, tabular numerals, mono IDs.
- Research/docs • readable prose, 65ch measure, generous leading.
- Marketing • bold display type, spacious sections, clear action.

## Gate G1 before LLM review

Fix fixtures and fonts. Run Playwright at 390×844, 768×1024 and 1440×900. Require rendering, keyboard focus, Escape and task assertions. Require zero horizontal page overflow, console/page errors, styles outside declared tokens or axe-core WCAG 2.0–2.2 A/AA violations. Missing results fail. Repair and rerun until green.

Give a cold cross-family reviewer all three PNGs and G1 JSON (per-viewport checks and failures). Reopen visual work only for G1 failures or CRITICAL/HIGH findings.

## Host-to-Visualization Peer Contract

1. **Tokens.** Host exports `--surface-canvas`, `--fg-primary`, `--fg-muted`, `--border-subtle`, `--font-sans` and `--font-mono`. Host keeps InfoVis categories (`--viz-cat-1` through `--viz-cat-6`) disjoint from semantic alerts (`--status-error`, `--status-warn`). Canvas renderers check `matchMedia('(forced-colors: active)')` initially and on change. Redraw with system colors and redundant shapes when active. Restore theme on exit.
2. **Size.** Host supplies inline/block dimensions via `ResizeObserver`, locale and theme revision. Visualization owns internal layout, direct labels and semantic zoom.
3. **Coordination.** Send typed selection/brush events `{origin, entityId, filterScope}` over a shared bus. Apply once across panes, lists and charts without echo. Provide keyboard controls to reset filters and return to the source passage.
4. **Access.** Visualization provides title, description, arrow navigation with roving tabindex and a synchronized accessible table reflecting filters and selection. Host integrates both views into landmarks and focus order.
