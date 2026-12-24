# Design system guidelines

- Name tokens by role (`color.text.secondary`), not appearance (`color.grey2`).
- `tokens.json` is the single source. `preview/tokens.css` is generated from it: `color.primary.main` becomes `--color-primary-main`, `fontSize.md` becomes `--font-size-md`.
- Required groups: color, fontFamily, fontSize, fontWeight, lineHeight, spacing, borderRadius, borderWidth, shadow, zIndex, breakpoint, containerWidth, component. Required tokens: `color.primary.main`, `color.background.default`.
- The shipped preview stylesheet also uses `color.text.primary`, `color.border.default`, `color.focus.ring`, `fontFamily.body`, `fontSize.md`, `lineHeight.normal`, `spacing.sm/md/lg/xl`, `borderWidth.thin/thick`, `borderRadius.lg` and `containerWidth.wide`; define them or edit the stylesheet.
- `$provenance` maps a token path or group prefix to an evidence class.
- Values are plain CSS values. `;`, braces, `url()` and `@import` are rejected.
- CSS custom properties do not work inside `@media` conditions; repeat the breakpoint value there and comment which token it mirrors.
- Font stacks must end in a generic family. Ship a font file only if the user supplied it and may use it.
- Component ids are kebab-case and identical in the manifest, specifications and `data-component` attributes.
