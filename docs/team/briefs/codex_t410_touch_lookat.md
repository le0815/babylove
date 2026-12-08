# DEV T4.10 — touch on pose screens + readable look-at

Worktree: /home/max/Documents/babylove-wt/feat-four-screens (branch feat/four-screens). Don't commit (LEAD commits). Follow CLAUDE.md / CONVENTIONS.md: numbers in src/config, strings via t(), core pure + tested, coverage ≥ 90 % on src/core.
Context: motion QA assets/previews/3d/motion-review-2/lead/LEAD.md and codex/REPORT.md. An ART agent is working in the same worktree on assets/3d/scripts, assets/previews and assets/manifest.json — do NOT edit those or public/assets.

## 1. Touch on the pose screens (kitchen high chair, bathtub, changing table, bassinet)
src/main.ts (~line 1002) only handles baby touches when rooms.screen === 'home'. Make touches on the baby work on every screen, with screen-appropriate rules:
- kitchen, tub, changing table: same hit zones and reactions as home (laugh/giggle/grasp/kick/pet/soothe) unless a care tool is in use (bath scrub/rinse, wipe, diaper drag, feeding): tool gestures keep priority; a plain tap/pet without a tool reacts.
- bassinet: if the baby is asleep, a tap gives sleep_stir (no wake) and repeated taps within a short window wake the baby the way the game already defines waking (check core/sleep.ts rules; do not invent new gameplay — if waking-by-touch is undefined, only sleep_stir). If awake: normal reactions.
- Make sure hit_* colliders exist/track the baby in each pose (screenPointOf must return on-baby points on all screens; fix if colliders stay at the home pose).
- Mood/EXP gain from touches must follow the existing caps (CHARACTER.mood.maxTouchesPerHour etc.), no double counting.

## 2. Readable look-at
Following the finger is hard to see. Increase it so it reads at 390×844: head yaw/nod limits and gain (config), faster follow while a finger is down/moving, smooth return. Keep head within safe limits (no neck stretching on the Tripo skin — check visually; the T4.5 issue was procedural layers bending joints, so only the Head bone (+ a little Neck/Spine02 share) may rotate). Works on all screens incl. lying poses (adapt axis for lying on the changing table / bassinet).

## Tests / proof
- Unit tests for any new core logic (e.g. touch rules per screen).
- Extend scripts/smoke.mjs: for each screen tap hit_head and assert window.__babylove.reaction becomes non-idle (asleep bassinet → sleep_stir).
- npm run build, npm test, npm run lint, npm run coverage, npm run smoke must pass. Report results and changed files.