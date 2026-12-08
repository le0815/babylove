---
name: meshy-animation
description: Meshy CLI (paid plan since 2026-12-04) used for rigging + text-to-motion of boy-v1; how to make it accept the model
metadata:
  node_type: memory
  type: project
  originSessionId: 0537409e-7bc6-4ef7-aaaf-5720eead89ce
  modified: 2026-12-04T12:36:14.602Z
---

Owner upgraded Meshy (2026-12-04, 1100 monthly credits) to replace hand-keyed Blender clips that the owner rejected. Prices: rigging 5, text-to-motion prime 10, animate 3/action.
Rigging needs the mesh in T-pose facing glTF +Z: the unrigged Tripo source faces +X with arms down and fails with "failed to invoke pose estimation"; export the rest-pose mesh from boy-v1-tex.glb instead (script _team/meshy/tpose.py). Meshy rig has 24 bones, NO finger bones.
Trial files in ~/Documents/babylove-wt/_team/meshy/ (rig task 01a2410c-a9d5-72f1-a168-d0485eb40b26; apply motions within 3 days).
Related: [[priority-base-model-first]], [[third-party-3d-assets]].
