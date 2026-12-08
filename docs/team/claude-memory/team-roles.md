---
name: team-roles
description: "Owner's team setup for Baby Love — Claude lead, Codex dev, Claude subagent for Blender art; owner reviews per milestone"
metadata:
  node_type: memory
  type: project
  originSessionId: 0537409e-7bc6-4ef7-aaaf-5720eead89ce
  modified: 2026-11-30T15:36:52.822Z
---

Since 2026-11-30 the owner runs Baby Love as a team: LEAD = Claude main session (assigns, reviews, commits/merges to main, pushes to the private GitHub remote `github`), DEV = Codex, ART = Claude subagent (opus) writing headless Blender scripts. One worktree per task at `~/Documents/babylove-wt/<slug>`; DEV and ART may run in parallel. Owner reviews only at the end of each milestone (M3D-0, M3D-1).

**Strict split (owner reminder 2026-11-30):** ALL code (src/, tests/, scripts/) is written by Codex — even small fixes; Claude subagents only do Blender/art work and research; LEAD only reviews, commits/merges and edits docs. Never let the ART agent edit src/.

**Why:** owner's explicit choice in the planning session, reaffirmed after the ART agent edited src/ during the collider fix.
**How to apply:** don't ask the owner to approve individual tasks; stop for review at milestone ends. See [[codex-worktree-dispatch]].
