You are ART on the Baby Love team (LEAD = Claude). Fix a collider export bug in your A3.0 blockout. Work ONLY in the git worktree /home/max/Documents/babylove-wt/collider-fix (branch fix/blockout-colliders, node_modules installed). Don't merge or push.

Bug found by DEV in the exported GLBs (three.js world positions):
1. room_bedroom.glb: hit_lamp has the lamp's translation applied twice (it sits away from lamp_shade). It should be centred on the lamp shade/lamp.
2. char_baby_boy_newborn.glb: hit_chest, hit_belly, hit_cheek_L, hit_cheek_R keep pre-recentre Blender coordinates — in the baby's glTF scene space they are off by roughly (0, +0.07, +0.277) m (glTF Y-up) from where they should be. hit_head, hands and feet are fine.
DEV worked around it at runtime in src/game/Bedroom.ts (the lampCollider.position.copy(shade.position) line and the babyColliderCorrection loop) and src/config/render.ts (babyColliderCorrection).

Do:
- Fix the root cause in assets/3d/scripts/ (bl_common.py / build_*.py — likely parenting/recentring order or parent-inverse matrices for bone/object-parented colliders). Add an assert in each script that every hit_* collider's world-space bbox centre is within a small tolerance of its intended target (bone head/tail midpoint, empty, or the lamp shade), checked on the re-imported .glb.
- Re-run both build scripts headless (see docs/ART_3D.md §13.1; use --no-previews unless the visual changed), then run `npm run assets:3d` to regenerate public/assets/3d/*.glb.
- Remove the runtime workaround in src/game/Bedroom.ts and RENDER.babyColliderCorrection in src/config/render.ts (only those lines — nothing else in src/).
- Run npm run build, npm test, npm run lint, npm run coverage — all must pass.
- Browser check: start `npx vite --host 127.0.0.1 --port 5177 --strictPort` in the background, then run `node /tmp/claude-1000/-home-max-Documents-babylove/0537409e-7bc6-4ef7-aaaf-5720eead89ce/scratchpad/cdp_scene.mjs http://127.0.0.1:5177/?debug=1 390 844 <outdir>/fix.png` and confirm afterHead.r = laugh/target hit_head, afterBelly target hit_belly, afterLamp lamp=false/target hit_lamp, afterSpam = cry. Also tap the cheek and chest screen points (you can adapt a copy of that script) to confirm they hit hit_cheek_L/R and hit_chest. Stop the dev server after.
- Commit on the branch (Conventional Commit, e.g. "fix: export blockout colliders at their intended positions") ending with:
Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Report: root cause, files changed, the assert results, and the browser check output.