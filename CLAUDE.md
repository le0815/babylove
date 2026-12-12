# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project state

Baby Love is a virtual-pet / baby-raising browser game (Vietnamese UI), now a three.js (WebGL 2) 3D game with an HTML/CSS overlay. Quality target (owner, GDD v2.3): graphics and character-interaction feel on par with top mobile virtual pets (technique only; all art is original). Soft 3D look (no outlines), the newborn sits in a bouncer in the bedroom and sleeps in the bassinet; no microphone features.

Read these before doing design-level work (most are written in Vietnamese):

- `CONVENTIONS.md`: binding workflow, code, 3D and performance rules. Follow it.
- `TASKS.md`: task board with IDs (T1.8, T3.0, A3.0…) used in branch names and reports.
- `GDD.md`: game design. Item, stat, event and animation keys must match it.
- `docs/TECH_3D.md`: 3D architecture (GameLoop, RoomManager, BabyController, InputRouter, Interactions, AssetLoader), budgets, migration plan.
- `docs/ART_3D.md`: rig, bone, morph, clip and empty names, plus the headless Blender pipeline (§13).

## Commands

Node 20+.

```sh
npm run dev        # vite on 127.0.0.1
npm run build      # tsc --noEmit && vite build
npm test           # vitest run (tests/**/*.test.ts)
npm run lint       # eslint . && prettier --check .  (Markdown is checked too)
npm run coverage   # v8 coverage of src/core/**, fails below 90% on any metric
npx vitest run tests/core/care.test.ts     # one file
npx vitest run -t "name of test"           # by test name
```

## Architecture

- **`src/config/`** holds every gameplay number (stats, decay, thresholds, items, prices, progression, save key/version). No gameplay magic numbers anywhere else.
- **`src/core/`** is pure, deterministic TS with no three.js or DOM imports. Time and RNG are injected (`now: number`, `rng`), and functions return new state instead of mutating it. Example: `care.useItem(save, key, now)` returns `{ save, result: 'ok' | 'refused' | 'empty' | 'cooldown', expGained, coinsGained, levelUps, milestones, soothe }`; the render layer only acts out that result. (`autosave.ts` is the one module that touches `document`/`window`, and they are injectable.)
- **State shape:** `SaveData` (`core/save.ts`) bundles `baby` (`BabyState`: six stats, `sick`, `asleep`, `lastTickAt`), `progress`, `inventory`, `profile`, `greeting` and `savedAt`. `babyState.tick(state, now, { offline })` steps the decay/recovery simulation in fixed sub-steps (`STATS.stepHours`). Loading a save runs migrations and then offline catch-up.
- **Save format:** one `localStorage` key `babylove.save` (plus `.bak`), JSON with `version` (currently 6). V5 saves migrate with `greeting: null`. New games initialize greetings with the local calendar day and streak 1. When the shape changes, bump `SAVE.version`, update the version literal in `SaveData` and the defaults in `newGame`, then add a migration in `core/save.ts`.
- **Strings:** UI labels go in `src/i18n/vi.ts` and are read with `t('key')`. Editable dialogue goes in `src/i18n/funLines.ts`. No string literals in UI code.
- **3D layer (`src/game/`):** `Bedroom.ts` loads assets via `AssetLoader` + `assets/manifest.json` (v2) and renders through the GLB's `cam_main`; `materials.ts` holds the soft shading; `baby/BabyController.ts` plays GLB clips (procedural fallback), springs and look-at, driven by pure `core/animState.ts`, `core/spring.ts`, `core/lookAt.ts`; `InputRouter.ts` turns pointer events into `core/gesture.ts` gestures and raycasts hidden `hit_*` colliders; `fx/` has particles and the contact shadow. `src/game/` never mutates save data. Render/UI/character numbers live in `config/render.ts`, `config/ui.ts`, `config/character.ts`.
- **Asset pipeline:** Blender scripts write `assets/3d/build/*.glb`; `npm run assets:3d` optimizes into `public/assets/3d/` (meshopt, never Draco; KTX2 waits for `toktx`). `tests/assets` checks every manifest GLB against the name/budget contract in `config/assets.ts`.
- **Dev hooks:** `?debug=1` shows fps, draw calls, triangles, gesture and reaction. Dev builds expose `window.__babylove` (ready, reaction, lampOn, lastGesture, lastBubble, screenPointOf(name), emit(kind), particleCount) for browser automation.

## Stat simulation rules (non-obvious, decided by LEAD)

- Multipliers stack multiplicatively (sleep ×0.5 × offline ×0.5 = ×0.25).
- The offline multiplier scales reductions only. Recovery is unchanged.
- Offline floor per stat is `min(value at tick start, 10)`, applied on every step. `asleep` is preserved across offline time.
- Absence reset (GDD §3.2): if `now - savedAt` is over `STATS.absenceResetHours` (24), `load()` zeroes every stat and returns `absent: true`; otherwise normal catch-up (no 72 h cap). A negative elapsed time counts as 0.

## Workflow rules (from CONVENTIONS.md)

- Team: LEAD = Claude (main session), DEV = Codex (writes all code; dispatch with `codex-companion.mjs task --write --cwd /root/babylove`; Codex does not commit, LEAD commits), ART = Claude subagent for Blender/Meshy. **Owner rule (2026-12-08): work only in `/root/babylove`, no git worktrees and no `babylove-wt` folder.** Work on `main` (or a short-lived branch in the same folder, merged back by LEAD). Remote is `github` (private GitHub repo `le0815/babylove`). Push right after every commit. Commit messages are Conventional Commits in English. Big assets outside git live on the network drive `~/cloudfly/work/Personal/babylove/assets/`. Read `HANDOVER.md` for the current state.
- A task is "done" when it is reported with the branch, the commit, the `npm run build` and `npm test` results, and screenshots at 360×640 and desktop size.
- For an unclear gameplay requirement, stop and ask instead of guessing. Changes to the environment or tooling need the owner's approval.
- 3D assets: Blender 5.3 (flatpak), run headless from scripts in `assets/3d/scripts/`; the scripts are the source of truth. Optimize with `@gltf-transform` (meshopt + KTX2). **Never Draco**, because it breaks morph targets. Code loads assets only through `assets/manifest.json`.
- Per-frame budget: ≤ 60 draw calls, ≤ 80k triangles, ≤ 4 ms JS on a mid-range phone, and an initial download ≤ 8 MB. No realtime shadows and no post-processing.
