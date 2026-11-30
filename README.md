# Baby Love

A cute baby-raising web game in the style of a virtual pet (Vietnamese UI).

- **Current build:** 2D pixel art (Phaser 3 + TypeScript + Vite).
- **Planned (GDD v2.0, approved 2026-11-30):** 3D in the browser with three.js (WebGL 2) + HTML/CSS UI, reusing the existing pure game logic in `src/core/`.

## Documents
- [GDD.md](GDD.md) — game design (v2.x: 3D, core care interactions, 24 h absence reset)
- [docs/TECH_3D.md](docs/TECH_3D.md) — 3D technical design, budgets, migration plan
- [docs/ART_3D.md](docs/ART_3D.md) — 3D art bible: style, rig, morph targets, clips, export
- [docs/PLAYTEST_MY_TALKING_TOM.md](docs/PLAYTEST_MY_TALKING_TOM.md) — reference playtest notes (internal)
- [CONVENTIONS.md](CONVENTIONS.md) — workflow and code/asset rules
- [TASKS.md](TASKS.md) — task board

## Browser smoke tests

Run `npm run smoke`. To use an installed Chrome instead of Playwright's browser, set `CHROME_PATH`, for example `CHROME_PATH=/usr/bin/google-chrome npm run smoke`.
