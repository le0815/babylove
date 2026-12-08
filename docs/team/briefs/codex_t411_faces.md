# DEV T4.11 — facial expressions, blinking, sleep/wake transitions

Worktree: /home/max/Documents/babylove-wt/feat-four-screens (branch feat/four-screens). Don't commit (LEAD commits). Follow CLAUDE.md / CONVENTIONS.md (numbers in src/config, core pure + tested, coverage ≥ 90 %).

## Assets (already in assets/manifest.json, lazy, same UVs as the baby's base texture)
boy_v1_tex_eyes_closed, boy_v1_face_happy, _cry, _pout, _sleepy, _yawn, _suck, _surprise. Contact sheet: assets/previews/3d/expressions/sheet_closeup.png (order: neutral, eyes_closed, happy, cry, pout, sleepy, yawn, suck, surprise).
Owner decision: expression on the Tripo baby = swap the baby material's map (RoomManager.ts already does this for eyes_closed via loadEyes/eyes()). Generalise that into one expression layer (e.g. src/game/baby/FaceTextures.ts) used on every screen, not only sleep.

## Behaviour
1. Pure core module (e.g. core/face.ts) choosing the face from state: reaction key + phase, asleep, needs/crying, eating, blink timer, transitions. Priority (high→low): asleep/closed → transition (yawn/sleepy) → cry → reaction face → need face (hungry/sick/fussy = pout) → blink (eyes_closed ~120 ms, reuse core blink timing) → neutral.
   Mapping (put in config): laugh, giggle, pet, grasp(end) → happy; kick → happy; tickle start / first 250 ms of a tap on head/cheek → surprise then happy; soothe → happy (eyes closed calm) or sleepy if energy low; cry, refuse → cry; hungry, sick → pout; eat (bottle/spoon in mouth) → suck; yawn → yawn.
2. Blinking: random natural blinks (incl. occasional double blink) on every awake screen using eyes_closed.
3. Lamp off (sleep screen) / going to sleep: no snap. Sequence ≈ sleepy 0.6 s → yawn 1.2 s (play a yawn reaction/head tilt if one exists) → sleepy 0.5 s → eyes_closed (+ keep existing sleep clip blend). Lamp on / waking: eyes_closed → sleepy 0.6 s → blink → yawn (optional) → neutral. Timings in config.
4. Preload: after the first frame, load the expression textures in the background (cache Texture objects, copy flipY/colorSpace/wrap/filters from the base map as loadEyes does). Missing texture → keep neutral, warn once in dev. No visible hitch on swap; no texture disposed while in use.
5. Dev hooks: window.__babylove.face (current face key) and a setter for QA (e.g. __babylove.forceFace(key|null)).

## Tests / proof
- Unit tests for core/face.ts (priority, transitions timing, blink).
- smoke.mjs: tap hit_head → face becomes surprise/happy within 400 ms; setLamp(false) on sleep screen → face goes sleepy→yawn→eyes_closed in order; setLamp(true) → back to neutral.
- Screenshots at 390×844 of each face in-game (home + kitchen suck + sleep transition frames) into playwright-report/t411/.
- npm run build, npm test, npm run lint, npm run coverage, npm run smoke must pass. Report results + changed files.