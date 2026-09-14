# Atlas brand mark

The mark combines an open book and a folded map in two green planes. The central
gap remains visible at favicon sizes. It uses the existing light-theme primary
colour (`#16a34a`) and a transparent background in both themes.

## Assets

- Source: `frontend/public/logo.svg` (32 × 32 viewBox).
- Generated PNGs: `logo.png` (512 px), `logo-64.png` (64 px), `favicon-32.png` (32 px).
- Presentation: [logo-preview.html](logo-preview.html) and [logo-preview.png](logo-preview.png).
- Integration captures: `home-{light,dark}-{375,1440}.png` and `login-{light,dark}-{375,1440}.png`.

Edit the SVG, then run `node frontend/scripts/prepare-icons.mjs` from the repository
root. Both frontend build commands also regenerate the PNGs. Keep the SVG geometry
as the single source; do not edit the generated PNGs independently.

The header and authentication screens load the SVG directly. Browser metadata
offers the SVG and a 32 px PNG fallback. The translated brand name remains text,
using the existing interface typography; it is not baked into the artwork.

## Validation

Production build, TypeScript, ESLint and formatting checks passed. Chrome checks
covered home, login and registration in Spanish and English, light and dark themes,
at widths of 320, 375, 414, 768 and 1440 px. All 60 combinations loaded the mark at
32 × 32 px with no horizontal overflow or JavaScript page errors. Keyboard focus,
the localized home link and favicon responses were also checked.

See [verification.json](verification.json) for the viewport results. Screenshots
were taken from the local production build; this change has not been deployed.
