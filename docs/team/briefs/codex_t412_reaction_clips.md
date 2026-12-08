# DEV T4.12 — play the authored reaction clips (body) + bottle in hands

Worktree: /home/max/Documents/babylove-wt/feat-four-screens (branch feat/four-screens). Don't commit (LEAD commits). Follow CLAUDE.md / CONVENTIONS.md.

## Context
ART A4.G2 (commit 24aa3fd) added 27 additive reaction clips to public/assets/3d/char_baby_boy_newborn_tripo_v1.glb. Read assets/3d/scripts/tripo_reactions.py docstring and assets/previews/3d/reactions/reactions_report.json (bones, durations, variants). Sheets: assets/previews/3d/reactions/*.jpg.
- Clips store deltas from the base pose (frame 0 = identity). Use AnimationUtils.makeClipAdditive(clip) (reference frame 0) and play additively on top of the current base idle. KEEP ALL TRACKS of these clips (TripoClips currently filters to arm/digit tracks for older overlays — don't apply that filter to react_* clips; react_kick_stand and react_giggle need Pelvis translation).
- Name resolution per screen pose: react_<key>_<seat|tub|lie|sleep> if present else react_<key> (unsuffixed = standing/home). Pose map: home→(none, standing), kitchen→seat, tub→tub, changing table→lie, bassinet→sleep (fall back to lie for clips without _sleep). Kick on home uses react_kick_stand; kick on kitchen/tub uses react_kick_seat; lying uses react_kick.
- Loops react_pet, react_cry, react_bottle start in their held pose: fade in/out ~0.3 s (config). Others start/end at zero delta.
- Reaction → clip: laugh, giggle, kick, pet, soothe, refuse, cry, yawn (incl. the sleep transition yawn from T4.11 — replace the procedural head tilt), wake (lamp on / waking on the sleep screen), eat with bottle → react_bottle. grasp keeps its existing clip. Keep the T4.11 face textures in sync (face changes with the reaction). Where no clip exists for a pose, fall back to particles only (current behaviour) — never the disabled procedural bone layers.
- reactionPath dev hook should report 'clip' when a react_* clip plays.

## Bottle
bottle_grip is a new node, child of R_Hand (see report for transform; +Y along the bottle toward the mouth). When feeding with the milk bottle in the kitchen, attach the bottle prop to bottle_grip during react_bottle (instead of floating to the mouth), scale if needed so it fits between the palms and the nipple reaches the mouth; return the prop to the tray/hide after. Face = suck (T4.11). Check visually at 390×844 that the bottle sits in the hands and points at the mouth.

## Proof
- Unit tests for the clip-name resolution (pure function, config-driven).
- smoke.mjs: on each screen tap/stroke/hold to trigger laugh, pet, soothe, kick and assert reactionPath === 'clip'; kitchen bottle → react_bottle plays and bottle parented to bottle_grip.
- CDP-screencast or screenshot sequences (6+ frames) for: laugh home, giggle changing table, kick changing table, cry kitchen, bottle kitchen, yawn+wake sleep → playwright-report/t412/. Look at them yourself and fix intersections/pops (base↔overlay blend must not snap).
- Check no skin tearing at the game camera; per-frame budget unchanged.
- npm run build, npm test, npm run lint, npm run coverage, npm run smoke must pass. Report results + changed files.