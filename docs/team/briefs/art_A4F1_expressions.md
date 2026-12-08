# ART A4.F1 — facial expression textures for the Tripo boy (boy-v1)

Worktree: /home/max/Documents/babylove-wt/feat-four-screens (branch feat/four-screens). Do NOT commit; LEAD commits. Do not touch src/ or tests/.
Owner's binding decision (docs/ART_3D.md §13): expressions on the Tripo baby are done by TEXTURE swap (eyes/mouth painted on the baby's own 2048 texture, same UVs), NOT morphs/shape keys. No remodelling.

## Why
Motion QA (assets/previews/3d/motion-review-2/lead/LEAD.md, codex/REPORT.md): the face never changes — laugh, giggle and cry all keep the baked smile. This is the biggest gap vs top mobile virtual pets.

## Existing work to build on
- assets/3d/scripts/tripo_eyes_closed.py already makes boy_v1_tex_eyes_closed (surface-space painting: texels get their 3D rest position, eye cover ellipse with skin IDW fill, lash line, gutter for seams). Read it fully and reuse its approach (refactor shared parts into a module if useful; keep eyes_closed output byte-compatible or regenerate it identically-looking).
- Source: assets/3d/build/tripo/boy-v1-tex.glb (texture inside), output used in game: public/assets/3d/boy_v1_tex_eyes_closed.jpg (manifest key boy_v1_tex_eyes_closed).

## Deliver: one script assets/3d/scripts/tripo_expressions.py producing these full textures (same size/UVs as the base):
| key (file public/assets/3d/boy_v1_face_<name>.jpg) | eyes | mouth | used for |
|---|---|---|---|
| happy | happy arcs ^ ^ (closed, curved UP) | big open smile (dark mouth, hint of tongue) | laugh, giggle, pet |
| cry | squeezed shut (> <-like, curved lids, crease lines) + brows sad (inner ends up) | wide open wailing mouth, corners down | cry, refuse |
| pout | open eyes, brows sad | small pout/mếu, lower lip pushed, corners down | hungry, sick, fussy |
| sleepy | half-lidded (upper lid covers ~50% of iris) | neutral small mouth | drowsy, waking |
| yawn | shut (relaxed) | tall open O | yawn |
| suck | open, relaxed | small round O pursed (bottle) | eating |
| surprise | wide open eyes (slightly larger iris highlight), brows up | small open o | first moment of a touch / tickle start |
| blink? not needed — eyes_closed is reused for blinks. |
The baked smile mouth must be fully covered where the mouth changes (cover with skin fill like the eye cover), so no double mouth.
Style: soft cute chibi, dark brown lines matching the existing brow/lash colour, anti-aliased, no hard pixel edges; readable at phone size (390×844) — exaggerate shapes a bit.

## Size
Each JPEG quality ~82, 2048². Report sizes. These load lazily (not in the initial ≤ 8 MB), but keep total extra ≤ ~3 MB; if a face-region-only approach is clearly smaller and simple for the runtime, propose it in the report but still deliver full textures.

## Manifest
Add entries to assets/manifest.json, same shape as boy_v1_tex_eyes_closed: key boy_v1_face_<name>, type texture, preload false (omit "room"). Run npm test (tests/assets) and npm run lint (prettier on JSON/MD) and fix.

## Review (mandatory, self-critique before reporting)
Render with Blender (EEVEE) the base GLB with each texture: face close-up front + 3/4 at 3×, and a contact sheet of all expressions side by side (neutral, eyes_closed, and the 7 new) at in-game-like framing. Put renders in assets/previews/3d/expressions/. Look at every image yourself (Read tool); fix seams, double features, smears, asymmetry, colour mismatch. Iterate until each expression reads clearly at small size.
Blender: flatpak run org.blender.Blender -b --factory-startup -P <abs script> -- ... (one Blender at a time).
Credit: no third-party assets needed; if any used, add to assets/LICENSES.md.

## Report back
Files created/changed, texture sizes, contact sheet path, known weaknesses.