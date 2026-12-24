# Visual quality criteria

Use these to review a candidate. They are checks to reason about, not automated tests.

- Hierarchy: one clear focal point per view; heading levels differ visibly.
- Typography: every size, weight and line height comes from the scale; body text at least 16px on mobile unless the reference dictates otherwise.
- Whitespace: spacing follows the scale; related items sit closer than unrelated ones.
- Reuse: the same element looks the same on every screen.
- Contrast (WCAG 2.2 AA): 4.5:1 for body text, 3:1 for large text and for control boundaries and focus indicators. Compute ratios, do not judge by eye.
- Touch targets: at least 24x24 CSS px (WCAG 2.2 AA); 44x44 is the comfortable target.
- Color: accent is used sparingly and never as the only carrier of meaning.
- Imagery: correct aspect ratios, no stretching, consistent treatment.
- Proportion: screens are designed for their stated viewport width.
- Restraint: remove decoration that the reference does not support.
- Direction: for Persian or other RTL content use `dir="rtl"`, logical CSS properties and a font that covers the script; letter spacing stays 0 for Persian.
