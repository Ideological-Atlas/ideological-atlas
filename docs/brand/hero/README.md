# Atlas hero illustration

The home and About pages share `/images/ideological-atlas-hero.webp`, bundled with
the frontend. The old `NEXT_PUBLIC_HERO_IMAGE_URL` remains optional for backwards
compatibility, but no longer selects their illustration. The previous configured
media URL returned HTTP 403.

Created with the built-in `image_gen` tool. The original PNG is retained here;
the public WebP is encoded with Sharp at quality 85 and effort 6. Its 4:3 framing
fits the home card and its central composition supports the About page's 16:9 crop.
The home card remains hidden below the existing desktop breakpoint.

## Validation

Validated locally on 2026-09-14 against the production build. Build (also with
`NEXT_PUBLIC_HERO_IMAGE_URL` empty), TypeScript, ESLint and formatting checks passed.
The eight Playwright cases in `e2e/ui/tests/hero-image.spec.ts` cover both pages in
Spanish and English, light and dark themes, at 375 and 1440 px. They verify decoded
images, successful same-origin image responses, translated alternative text,
mobile visibility, horizontal overflow, keyboard navigation and no page errors.

Spanish captures are saved alongside this file as
`{home,about}-{light,dark}-{375,1440}.png`. The original PNG is
`ideological-atlas-hero-original.png`; the 1448 × 1086 WebP is 158,198 bytes.
This change has not been deployed.

## Generation prompt

```text
Use case: stylized-concept.
Asset type: website hero illustration for Atlas Ideológico, a bilingual educational project to explore political ideas and discover one's position across multiple ideological dimensions.
Primary request: Create a refined editorial illustration of an open atlas whose pages become a sculptural cartographic landscape. A few winding routes and small connected circular waypoints cross the page contours, suggesting exploration and diverse paths of thought. A recognisable open-book silhouette, crafted paper layers and subtle topographic contour lines. No actual geographical borders or claims about political positions.
Style/medium: sophisticated tactile paper relief illustration with restrained dimensional depth, crisp elegant contours, soft natural shadows, fine paper grain. Finished publication quality.
Composition/framing: landscape 4:3, 1600x1200 if possible. The entire open atlas centrally framed and clearly recognisable, occupying about 75 percent of the width. Keep the main subject comfortably inside the central horizontal 16:9 area so it also crops well for a second page. Minimal supporting detail, generous margins.
Scene/backdrop: uniform deep midnight navy #071323 background, subtly lit behind the subject. No extra props.
Color palette: emerald green #16a34a, teal, midnight navy, pale mint and warm ivory paper; very small muted blue and ochre accents on routes. Clearly illuminated pale page edges and layered contours so the image stays highly legible on a dark website. Avoid a muddy or nearly black subject.
Lighting/mood: thoughtful, curious, calm, credible and inviting.
Constraints: image only, no typography, letters, numbers, labels, logos, watermark, flags, party symbols, people, UI, charts with misleading numeric data, neon effects or excessive decoration. Do not render a screenshot or website mockup.
```
