You are DEV (Codex) on Baby Love. Work in /home/max/Documents/babylove-wt/newborn-integrate (branch feat/newborn-v2). Don't commit, no deps, no dev server.

Bug found by LEAD in the browser: petting doesn't work in practice. core/gesture.ts only emits 'stroke' on pointer up, and InputRouter hit-tests the end (or start) point, so a slow stroke across the head (start/end off the head) hits nothing and pet never plays. Reference virtual-pet games treat stroking as a CONTINUOUS held state: eyes close while the finger moves over the character and reopen ~0.5–1 s after release.

Fix:
1. core/gesture.ts: while the primary pointer moves slowly (speed under strokeMaxSpeed averaged over a short window, config) and accumulated path ≥ a smaller start distance (new config, e.g. 40 logical px), emit 'stroke-start' once, then 'stroke-move' on each move (throttled by config ms), and 'stroke-end' on up/cancel or when the speed rule is broken. Keep the existing release 'stroke' only if nothing else depends on it; otherwise replace it. A stroke in progress must not also become a tap/hold/swipe. Tests for all new paths and boundaries.
2. InputRouter: hit-test stroke-start/move at the CURRENT pointer position.
3. Baby: pet starts on stroke-start/move over any baby hit_* zone (head, cheeks, chest, belly), stays active while stroke-move keeps hitting the baby (tilt toward stroke direction, eyes_closed + smile, pet clip loop, hearts via ReactionFx cadence), and ends on stroke-end or when the finger leaves the baby for > config ms, reopening eyes after the existing release window. Mood +1 via core interaction() stays capped as before. Look-at follows the finger while not petting.
4. Expose __babylove.petting (bool).
Verify npm run build, npm test, npm run lint, npm run coverage; report tails.