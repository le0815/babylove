# CONVENTIONS

Owner: LEAD. Technical questions are decided here; gameplay questions go to the project owner via LEAD.

## Workflow
- Repo: local git at `~/cloudfly/work/Personal/babylove` (no remote yet). **Never edit the main checkout.**
- One branch + one worktree per task: `git worktree add -b <type>/<slug> worktrees/<slug> main`.
- Branch types: `feat/`, `fix/`, `art/`, `docs/`, `chore/`.
- Commits: Conventional Commits in English (`feat: add stat decay system`). Small, focused.
- "Done" = report to LEAD in the task thread with: branch, commit, `npm run build` + `npm test` output summary, and screenshot(s) at 360×640 and a desktop window. LEAD reviews and merges into `main`; nobody else merges.
- Unclear requirement → stop and ask in the channel. Quality over speed.

## Stack
- Phaser 3 (latest 3.x) + TypeScript (`strict: true`) + Vite. Tests: Vitest. Lint: ESLint + Prettier (2 spaces, single quotes, semicolons).
- Scripts: `npm run dev`, `npm run build` (tsc --noEmit + vite build), `npm test`, `npm run lint`.
- Node 20+.

## Directory layout
```
src/
  main.ts            # Phaser game config + boot
  config/            # ALL gameplay numbers (stats, items, events, levels, economy)
  core/              # pure TS game logic, no Phaser imports (state, decay, leveling, events, save)
  scenes/            # Phaser scenes: Boot, Preload, Title, CreateBaby, Room scenes, Shop, GameOver
  ui/                # reusable Phaser UI components (StatBar, Button, CoinCounter)
  i18n/vi.ts         # all user-facing strings (Vietnamese)
tests/               # Vitest, mirrors src/core
public/assets/       # runtime assets (copied from assets/ exports)
assets/              # art source of truth: palette.hex, manifest.json, sprites/, tiles/, ui/, mockups/
```

## Code rules
- **No gameplay magic numbers** outside `src/config/`. Rates, prices, thresholds, durations, probabilities → config.
- `src/core/` is pure and deterministic: time and RNG are injected (`now: number`, `rng: () => number`) so logic is unit-testable. Every core module has tests.
- Scenes only render and forward input; they call core functions and read state.
- No user-facing string literals in code; use `t('key')` from `src/i18n`.
- Item / event / stat / animation keys are `snake_case` and must match GDD.md and `assets/manifest.json`.
- Save: single `localStorage` key `babylove.save`, JSON with `version: number`; add a migration when the shape changes.
- Core coverage: `npm run coverage` (`@vitest/coverage-v8`, same version as `vitest`) must stay ≥ 90% lines/functions/branches/statements for `src/core/**`.

## Stat simulation rules (decided by LEAD, T1.1)
- Multipliers stack multiplicatively (sleep ×0.5 × offline ×0.5 = ×0.25; sick mood ×2 × offline ×0.5 = ×1).
- Offline ×0.5 scales **reductions only**; recovery (health +2/h, sleep energy +25/h) is unchanged.
- Offline floor per stat = `min(value at tick start, 10)`: offline never pushes a stat below 10 and never raises one already below 10. Applied every simulation step.
- `asleep` is kept as-is across offline time (no auto sleep/wake).

## Display
- Base resolution **360×640** portrait. `pixelArt: true`, `roundPixels: true`, `antialias: false`.
- Integer scaling only: scale = `max(1, floor(min(winW/360, winH/640)))`, canvas centered; leftover space filled by a page background (CSS). No landscape layout.
- Touch targets ≥ 44 px on the real screen.

## Assets
- One palette: `assets/palette.hex` (32 colors). Every pixel must be a palette color; no semi-transparent alpha (alpha 0 or 255 only).
- Sizes: baby **160×160** per frame; tiles 16×16; items 16×16 (optional 32×32 "held" variant); UI icons 16×16.
- Outline: dark same-hue color, never black.
- PNG, transparent background. Spritesheets: horizontal strip, frames equal size, no padding.
- File names: `<category>_<subject>_<action>.png`, e.g. `char_baby_boy_newborn_idle_happy.png`, `item_milk_bottle.png`, `tile_floor_wood.png`, `ui_icon_health.png`.
- Room backgrounds: `bg_<room>[_night].png`, 360×640, opaque, one frame; HUD band y 0–88 and nav band y 552–640 kept plain. Baby sprite anchor in rooms: (180, 500), origin bottom-center.
- Room nav buttons: `ui_btn_room_<room>.png`, 48×48, 2 frames (normal, pressed), icon baked in.
- `assets/manifest.json` lists every asset: `{ "key", "file", "frameWidth", "frameHeight", "frames", "fps" }`. Code loads assets **only** via the manifest.
- Previews for review: ×4 nearest-neighbor, under `assets/previews/` (not shipped).
- Until real art exists, DEV uses placeholder rectangles with the same key and size.

## Dev environment
- Approved by project owner 2026-11-28 (option a). Source of truth and merges: the repo at `~/cloudfly/work/Personal/babylove` (`main`).
- Code tasks (anything needing `npm install`, build, tests, browser): work in a **local clone** (DEV: `~/dev/babylove`), branch from `origin/main`, push the task branch back to the cloudfly repo for review.
- Never install `node_modules` or run npm on `~/cloudfly` (rclone FUSE mount: I/O errors and hangs).
- Docs/art tasks (no npm) may use worktrees under `~/cloudfly/work/Personal/babylove/worktrees/`.
- Any change to where or how the team works (folders, repos, tooling, environment) must be approved by the project owner first.
