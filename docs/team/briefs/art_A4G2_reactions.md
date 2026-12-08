# ART A4.G2 — authored touch/care reaction clips for the Tripo boy

Worktree: /home/max/Documents/babylove-wt/feat-four-screens (branch feat/four-screens). Do NOT commit (LEAD commits). Do not touch src/ or tests/ (a DEV is editing src now). One Blender at a time.

## Why
Motion QA (assets/previews/3d/motion-review-2/lead/LEAD.md, codex/REPORT.md): touch reactions are only particles; the body stays still (procedural bone layers were disabled on the Tripo rig because they bent joints). Only grasp has an authored clip. Faces are now done by texture (A4.F1); this task is the BODY.

## Build on the existing pipeline
assets/3d/scripts/tripo_gestures.py (A4.G1: IK arms with hinge elbows, monotone cubic channels, contact anchors, per-pose base clips, merged with tripo_gestures_merge.mjs into public/assets/3d/char_baby_boy_newborn_tripo_v1.glb via the committed GLB). Read it, tripo_poses.py, tripo_grasp.py and src/game/baby/TripoClips.ts (how clips are consumed: base idle per screen + additive overlays built from arm/digit tracks) before starting. Reuse, don't fork.

## Clips to author (additive, layered on top of whatever base pose is playing)
Author each as a delta from frame 0 = rest of the base (start and end at zero delta, no pop). Name react_<key>. Bones allowed: Spine01/02, Neck (small), Head, clavicles, arms, hands, fingers, thighs/calves/feet (for kick). Keep deltas within safe ranges so no skin stretch (check close-ups like the old QA close_joints.jpg).
| clip | dur | content |
|---|---|---|
| react_laugh | 1.4 s | shoulders bounce up 3×, head tilts back a bit and side-to-side, hands come up toward chest/clap-ish, fingers open |
| react_giggle | 1.4 s | tickle squirm: torso twists/curls in, elbows pull in to the sides, head ducks to a shoulder, knees lift a little (if standing: small weight shift only) |
| react_kick | 1.2 s | alternating leg kicks (thigh/calf/foot) 3× — clearly visible; for standing pose this must be a small happy bounce instead (DEV will pick by pose; deliver react_kick and react_kick_stand) |
| react_pet | 1.0 s, loopable | lean head into the hand (tilt + slight eyes-closed contentment posture), shoulders rise slightly |
| react_soothe | 2.0 s | big slow relax: breath in/out, shoulders drop, head settles |
| react_refuse | 1.2 s | head turns away side-to-side, one hand pushes forward |
| react_cry | 2.0 s, loopable | fists up near face, shoulders shake, head back slightly, legs kick slowly (lying/sitting) |
| react_yawn | 1.8 s | arms stretch up/out, back arches, head tilts back, then settles |
| react_wake | 1.6 s | stretch + rub one eye with the back of the hand, then settle |
| react_bottle | 2.0 s, loopable | both hands come up to hold a bottle in front of the mouth (hands meet around a cylinder ~4.5 cm diameter, 8–10 cm in front of the mouth, tilted up 30°), small rhythmic suck motion of head/jaw |
For react_bottle, add an empty/bone-attached helper "bottle_grip" (child of R_Hand or a point between the palms, documented) so DEV can attach the milk bottle prop; report its local transform.

## Review (mandatory, self-critique)
Render key frames of every clip on top of EACH base pose (stand_idle, highchair_idle, tub_idle, lie_idle; sleep_idle only for react_wake/yawn) at a game-like camera, into assets/previews/3d/reactions/<clip>_<pose>.jpg sheets (6–8 frames per row). Look at every sheet yourself: arms through body/tray/tub, hands through face, broken elbows, stretched joints, feet through floor/mattress → fix. Readability at phone size matters more than subtlety: exaggerate.

## Size
The committed meshopt GLB must stay ≤ ~1.8 MB (currently 1.42 MB); thin keys like tripo_gestures_merge.mjs does. Run npm run assets:3d if that is the pipeline, then npm test (tests/assets) and npm run lint. If config/assets.ts lists required clips, report what to add rather than editing src/.

## Report back
Clip list with durations, which bones each uses, bottle_grip transform, GLB size, sheet paths, known weaknesses.