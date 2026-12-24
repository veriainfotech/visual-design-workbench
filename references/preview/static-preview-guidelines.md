# Static preview guidelines

- Must open from disk (`file://`): relative paths only, no server, no module scripts, no `fetch`.
- No CDN, remote fonts or remote images. Copy each used asset into `preview/assets/` and list it in `design-system/asset-mapping.json`.
- Plain HTML and CSS; SVG where useful. No CSS framework. JavaScript only for a presentation toggle that CSS cannot express.
- Every page links `tokens.css` then `styles.css`. Do not redefine token variables or hard-code colors.
- Required: `index.html`, `design-system.html`, `components.html`, `screens/<id>.html`, `manifest.json`, `tokens.css`, `styles.css`, `assets/`.
- `index.html` carries `data-section` = overview, design-system, components, screens, references, and every page must be reachable from it.
- A screen page carries `data-screen="<id>"`; component instances carry `data-component="<id>"`.
- Controls are visual only. No form actions, no application logic.
- Use container queries or media queries so frames respond: mobile 375/390/430, desktop 1280/1440/1920. These are preview targets, not facts about the source.
- Use realistic, clearly invented sample content. Never copy personal data from screenshots.
- Images need `alt` text; use semantic elements.
