---
name: session-state
description: Where work stopped (2026-12-07) on feat/four-screens and what comes next
metadata:
  node_type: memory
  type: project
  originSessionId: 0537409e-7bc6-4ef7-aaaf-5720eead89ce
  modified: 2026-12-08T01:51:37.107Z
---

2026-12-07: second motion QA (56fb274) said NOT acceptable (no facial expressions, touch reactions only particles, no touch on pose screens, abrupt sleep/wake, bottle floats, small idles, weak look-at). Owner approved the 3-step fix plan and said use Codex gpt-6.2-sol.
Done 2026-12-07 (pushed): T4.10 touch on all screens + gaze (6571637), A4.F1 face textures (bfd65c2), T4.11 faces/blink/sleep-wake (5095960), A4.G2 reaction clips + bottle_grip (24aa3fd, GLB limit 1.7 MB), T4.12 clips wired + bottle in hands (93fd331). Waiting for owner to try it.
2026-12-08: owner asked for both Blender and Meshy versions selectable by URL: ?meshy=false (default, Blender bassinet chain 37dbea1), ?meshy=true (Meshy sleep chain 0506de7), ?meshy=all (every clip from Meshy, 0551a08); switch in T4.13 b4de596. Meshy spent ≈413 credits total (balance ≈643). Meshy-all weak: head tips back hard in laughs, legs stretched on changing table.
Next: owner feedback; idle amplitude still small; Android adb test, M2 weather/medicine, merge.
Related: [[four-screen-demo]], [[meshy-animation]], [[codex-worktree-dispatch]].
