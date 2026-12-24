# Implementation handoff guidelines

- Read design files only from `approved/releases/<version>/final-design/`. The working `preview/` and `design-system/` may have moved on.
- One handoff describes one release. Every document keeps the `Release:` and `Manifest-SHA256:` header written by `handoff.py prepare`.
- A reader without the screenshots must be able to build the design: give exact values with token names, all variants and states, and behavior at each breakpoint.
- Carry evidence classes forward so the implementer knows what was assumed. State unknowns plainly.
- Refer to files inside the release as `approved/releases/<version>/final-design/...`.
- Acceptance criteria are measurable, for example "primary button height equals component.button.height, tolerance 0px, check computed style".
- Specify appearance only: no application architecture, API, data model or authentication.
