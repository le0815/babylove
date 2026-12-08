---
name: third-party-3d-assets
description: Owner decided 2026-12-01 to stop hand-modelling 3D in Blender scripts; use third-party sources (text/image-to-3D API or downloaded/bought models)
metadata:
  node_type: memory
  type: feedback
  originSessionId: 0537409e-7bc6-4ef7-aaaf-5720eead89ce
  modified: 2026-12-02T15:35:59.199Z
---

From 2026-12-01 the team no longer builds 3D models itself with Blender scripts. Models come from a third party: a text/image-to-3D API, or ready-made model files that fit the project.

**Why:** After several rounds, the scripted models (baby, room) didn't look good enough for the MTT-quality target. Hands, feet and ears needed much more detail.

**How to apply:**
- Don't start new modelling work in Blender.
- Blender/gltf-transform may still be used to process third-party files: rename bones, add hit_* colliders and empties, decimate, export.
- Check the licence (CC0/CC-BY/paid) before using any file. Never Draco.
- Links: [[team-roles]], [[mtt-quality-direction]], [[visual-review-bar]].

**Owner choices (2026-12-01):**
- Hybrid: room and props come from CC0 libraries (Kenney, Poly Haven, Quaternius). The baby comes from a 3D-gen API with auto-rig.
- Budget: paid is OK but limited. Pick the cheap provider without losing much quality.
- Facial expressions use eye/mouth texture or decal swaps, not blendshapes.

**Baby looks (2026-12-01):**
- Owner picked boy-v1 and girl-v1 (Tripo HD v3.1, 2K texture, face_limit 14000) as the standard look.
- Plus 4 hair variants per sex (boy-h1..h4, girl-h1..h4), mixing cute and mischievous. The player chooses one style when creating the baby.
- Boy/girl v2–v4 are not used.
- Tripo model IDs and prompts are in /home/max/Documents/babylove-wt/_team/tripo/results.json.

**Pipeline learnings (2026-12-02):**
- Owner approved raising the baby triangle budget from 14k to about 30k. Decimating a 45k Tripo mesh down to 14k faceted the body.
- Best recipe so far: image_to_model from the approved thumbnail (HD v3.1, face_limit 45000) → tripo_texture_model with the same image (delight=true, original_image alignment) → rig_model biped → ART scripts (cleanup the base disc, light decimate, process weights, fix_hip_sit). Scripted recolouring looked worse; let Tripo retexture instead.
- Tripo's auto-rig sometimes collapses all finger bones of one hand into the wrist. Check finger bone offsets (Index1 should sit about 5 cm from the wrist) and re-rig with a new idempotency key if they're collapsed.
