# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project state

Baby Love is a virtual-pet / baby-raising browser game (Vietnamese UI). The 2D Phaser build was removed (commit `7db04eb`); the 3D rewrite (three.js + HTML/CSS UI) has **not started yet**. What exists today is only the pure game logic in `src/core/` + `src/config/` with tests, and a stub `src/main.ts`. `src/game/`, `src/config/render.ts`, `src/config/ui.ts`, `assets/manifest.json`, `assets/3d/` and `public/assets/3d/` are planned but don't exist yet; `three` isn't installed yet.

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
- **State shape:** `SaveData` (`core/save.ts`) bundles `baby` (`BabyState`: six stats, `sick`, `asleep`, `lastTickAt`), `progress`, `inventory`, `profile` and `savedAt`. `babyState.tick(state, now, { offline })` steps the decay/recovery simulation in fixed sub-steps (`STATS.stepHours`). Loading a save runs migrations and then offline catch-up.
- **Save format:** one `localStorage` key `babylove.save` (plus `.bak`), JSON with `version` (currently 4). When the shape changes, bump `SAVE.version`, update the `version` literal type in `SaveData` and `newGame`, and add an entry to `migrations` in `core/save.ts`.
- **Strings:** every user-facing string goes in `src/i18n/vi.ts` and is read with `t('key')`. No string literals in UI code.
- **Planned 3D layering (TECH_3D §3):** `src/game/` owns three.js objects and calls core but never mutates save data directly. `src/ui/` is framework-free HTML/CSS over the canvas inside `#stage` (9:16). New pure logic (`gesture.ts`, `animState.ts`, `bathCoverage.ts`) goes in `src/core/` with tests. Render and UI numbers go in `config/render.ts` / `config/ui.ts` (`config/layout.ts` moves into `ui.ts` in T3.1).

## Stat simulation rules (non-obvious, decided by LEAD)

- Multipliers stack multiplicatively (sleep ×0.5 × offline ×0.5 = ×0.25).
- The offline multiplier scales reductions only. Recovery is unchanged.
- Offline floor per stat is `min(value at tick start, 10)`, applied on every step. `asleep` is preserved across offline time.
- Absence reset (GDD §3.2, task T1.8, not implemented yet): if `now - lastSeenAt` is over 24 h, all stats go to 0 and the game is over. Otherwise do normal catch-up (this replaces the current `offlineMaxHours: 72` cap). A negative elapsed time counts as 0.

## Workflow rules (from CONVENTIONS.md)

- Team: LEAD = Claude (main session), DEV = Codex (via the `codex:codex-rescue` subagent), ART = Claude subagent for Blender. One worktree per task at `../babylove-wt/<slug>` on a `feat/ fix/ art/ docs/ chore/` branch from `main`; members never merge. Remote is `github` (private GitHub repo); `origin` is the obsolete cloudfly folder. Commit messages are Conventional Commits in English. Only LEAD merges.
- A task is "done" when it is reported with the branch, the commit, the `npm run build` and `npm test` results, and screenshots at 360×640 and desktop size.
- For an unclear gameplay requirement, stop and ask instead of guessing. Changes to the environment or tooling need the owner's approval.
- 3D assets: Blender 5.3 (flatpak), run headless from scripts in `assets/3d/scripts/`; the scripts are the source of truth. Optimize with `@gltf-transform` (meshopt + KTX2). **Never Draco**, because it breaks morph targets. Code loads assets only through `assets/manifest.json`.
- Per-frame budget: ≤ 60 draw calls, ≤ 80k triangles, ≤ 4 ms JS on a mid-range phone, and an initial download ≤ 8 MB. No realtime shadows and no post-processing.
