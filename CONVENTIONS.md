# CONVENTIONS

Owner: LEAD. Technical questions are decided here; gameplay questions go to the project owner via LEAD.

## Workflow
- Repo: `~/Documents/babylove`, remote `github` = private GitHub repo `le0815/babylove` (owner, 2026-11-30; replaces the `~/cloudfly` folder). `origin` still points at the old cloudfly folder and is no longer pushed to.
- Team (owner, 2026-11-30): LEAD = Claude (main session: assigns, reviews, merges, reports); DEV = Codex (code tasks); ART = Claude subagent (Blender script tasks).
- One worktree + branch per task, created by LEAD from `main`: `git worktree add ../babylove-wt/<slug> -b <type>/<slug> main`. Members work only in their worktree and never merge or push `main`. DEV and ART may run in parallel (one task each at a time).
- Branch types: `feat/`, `fix/`, `art/`, `docs/`, `chore/`.
- Commits: Conventional Commits in English (`feat: add stat decay system`). Small, focused.
- "Done" = report to LEAD with: branch, commit, `npm run build` + `npm test` output summary, and screenshot(s) at 360×640 and a desktop window. LEAD reviews and merges into `main`; nobody else merges.
- Unclear requirement → stop and ask LEAD. Quality over speed.

## Stack
- three.js + TypeScript (`strict: true`) + Vite; UI in plain HTML/CSS. Tests: Vitest. Lint: ESLint + Prettier (2 spaces, single quotes, semicolons). Details under **3D renderer** below.
- Scripts: `npm run dev`, `npm run build` (tsc --noEmit + vite build), `npm test`, `npm run lint`, `npm run coverage`.
- Node 20+.

## Directory layout
```
src/
  main.ts            # entry: renderer, UI, game loop
  config/            # ALL gameplay numbers (stats, items, events, levels, economy) + render.ts / ui.ts
  core/              # pure TS game logic, no three.js / DOM imports (state, decay, leveling, events, save)
  game/              # three.js: loop, rooms, baby controller, interactions, fx, asset loader
  ui/                # HTML/CSS UI components (HUD, nav, tray, shop, dialogs)
  i18n/vi.ts         # all user-facing strings (Vietnamese)
tests/               # Vitest, mirrors src/core
public/assets/3d/    # optimized runtime .glb / .ktx2
assets/              # art source of truth: palette.hex, manifest.json, 3d/ (Blender scripts + sources)
docs/                # TECH_3D.md, ART_3D.md, playtest notes
```

## Code rules
- **No gameplay magic numbers** outside `src/config/`. Rates, prices, thresholds, durations, probabilities → config.
- `src/core/` is pure and deterministic: time and RNG are injected (`now: number`, `rng: () => number`) so logic is unit-testable. Every core module has tests.
- `src/game/` and `src/ui/` only render and forward input; they call core functions and read state.
- No user-facing string literals in code; use `t('key')` from `src/i18n`.
- Item / event / stat / animation keys are `snake_case` and must match GDD.md and `assets/manifest.json`.
- Save: single `localStorage` key `babylove.save`, JSON with `version: number`; add a migration when the shape changes.
- Core coverage: `npm run coverage` (`@vitest/coverage-v8`, same version as `vitest`) must stay ≥ 90% lines/functions/branches/statements for `src/core/**`.

## Stat simulation rules (decided by LEAD, T1.1)
- Multipliers stack multiplicatively (sleep ×0.5 × offline ×0.5 = ×0.25; sick mood ×2 × offline ×0.5 = ×1).
- Offline ×0.5 scales **reductions only**; recovery (health +2/h, sleep energy +25/h) is unchanged.
- Offline floor per stat = `min(value at tick start, 10)`: offline never pushes a stat below 10 and never raises one already below 10. Applied every simulation step.
- `asleep` is kept as-is across offline time (no auto sleep/wake).
- **Absence reset (owner, 2026-11-30, GDD §3.2):** elapsed = `now - lastSeenAt`. If elapsed > `STATS.absenceResetHours` (24) → set every stat to 0 and go straight to game over; no catch-up, no floor, no event. If elapsed ≤ 24 h → normal offline catch-up (replaces the 72 h cap). If `now < lastSeenAt` → elapsed = 0.

## Dev environment
- Source of truth and merges: `main` in `~/Documents/babylove`, pushed to `github`. LEAD merges task branches with `--no-ff`, pushes, then removes the worktree. Owner reviews at the end of each milestone.
- Each worktree needs its own `npm install`.
- 3D tooling (owner, 2026-11-30): Blender 5.3 via flatpak, driven headless by Python scripts in `assets/3d/scripts/` (`flatpak run org.blender.Blender -b --factory-startup -P <script> -- --out <dir>`). Scripts are the source of truth for models; render/export to a local temp dir first, then copy into the repo. Details: `docs/ART_3D.md` §13.1. Environment check: `docs/TECH_3D.md` §14.
- Any change to where or how the team works (folders, repos, tooling, environment) must be approved by the project owner first.

## 3D renderer (approved 2026-11-30, GDD v2.0 — applies to `src/game/`, `src/ui/`, `assets/3d/`)
Full design: `docs/TECH_3D.md` (tech) and `docs/ART_3D.md` (art). Rules that every task must follow:

### Stack
- three.js (pinned exact version) with `WebGLRenderer` (WebGL 2). No React/R3F. `WebGPURenderer` only behind a flag after device testing.
- UI is plain HTML/CSS + TS components in `src/ui/` (no framework), layered over the canvas inside `#stage`.
- Asset tooling: `@gltf-transform/cli` (meshopt + KTX2) via `npm run assets:3d`. **Never Draco** (breaks morph targets).

### Layering
- `src/core/` stays pure: no `three`, no DOM imports. New pure modules (`gesture.ts`, `animState.ts`, `bathCoverage.ts`) live there with tests (coverage rule unchanged).
- `src/game/` owns three.js objects; it calls core, never mutates save data directly.
- Render/UI numbers (FOV, fades, gesture thresholds, particle caps, quality tiers) go in `src/config/render.ts` and `src/config/ui.ts`. `src/config/layout.ts` (interaction thresholds) moves into `ui.ts` in T3.1.

### Display
- Stage is 9:16 portrait, centered; leftover space is CSS background. Continuous scaling (no integer scaling).
- Render size = CSS size × `min(devicePixelRatio, tierMaxDpr)`; dynamic resolution per `docs/TECH_3D.md` §4.1.
- UI layout designed in 360×640 logical units, implemented with container-query units of `#stage`. Touch targets ≥ 44 CSS px.
- No realtime shadows, no post-processing in the first release.

### Performance budget (per frame, checked with `?debug=1` overlay)
- ≤ 60 draw calls (hard cap 100), ≤ 80k triangles, 1 skinned baby, ≤ 8 active morphs, ≤ 48 MB GPU textures, ≤ 4 ms JS on a mid-range phone.
- Initial download ≤ 8 MB compressed. A PR that breaks a budget must say so and why.

### 3D assets
- Blender sources in `assets/3d/src/`; optimized `.glb`/`.ktx2` in `public/assets/3d/` (generated, committed).
- Names, bone names, morph names, clip names, required empties and `hit_*` colliders exactly as in `docs/ART_3D.md`. Clip names = animation keys in GDD §9.
- Base colors from `assets/palette.hex`; outlines dark same-hue, never black.
- `assets/manifest.json` schema v2: `{ "key", "file", "type": "glb" | "ktx2" | "audio", "room"?, "preload" }`. Code loads assets only via the manifest. A Vitest check validates each `.glb` against the required bones/morphs/clips/empties.
- Review previews (turntable video + 3 views + in-room screenshots) under `assets/previews/3d/`, not shipped.

### Testing
- Playwright smoke runs with WebGL (SwiftShader in headless Chrome). Assert on game state exposed as `window.__babylove` in dev builds, not on pixels. Screenshots at 360×640, 390×844, 1920×1080 still attached to "Done" reports.
- Every milestone: test on at least one real Android phone via `chrome://inspect` (adb) and record fps + draw calls in the task report.
