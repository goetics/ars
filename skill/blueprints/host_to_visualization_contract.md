# Host-to-Visualization Peer Contract (~250 Tokens)

Peer contract between Web Interface Design (host) and Information Visualization. Neither loads the other's corpus.

1. **Token Bridge (12 Tested Tokens):** Host exports `:root` `--surface-canvas`, `--fg-primary`, `--fg-muted`, `--border-subtle`, `--font-sans`, `--font-mono`, `--viz-cat-1..4`, and disjoint `--status-error`, `--status-warn`. *(Optional: `--viz-cat-5..6`, `forced-colors`.)*
2. **Responsive & Axis Honesty:** Zero overflow or label collisions at `1440`/`768`/`375px`; mark non-zero axes with `//` and state uncertainty (`observed`/`unknown`).
3. **Keyboard Bus:** Focusable SVG marks (`tabindex="0"`, `role="button"`, `:focus-visible`) cross-filter host table on click/`Enter`/`Space`; keyboard `"Reset filter"` restores all rows.
4. **Accessibility:** Principal `<svg>` `<title>`+`<desc>`, non-color-only shapes+labels, zero `axe-core` WCAG 2.2 AA violations, synchronized `<table>`.
