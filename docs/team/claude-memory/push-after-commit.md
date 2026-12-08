---
name: push-after-commit
description: "After every commit (any branch), push it to the github remote right away"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 0537409e-7bc6-4ef7-aaaf-5720eead89ce
  modified: 2026-12-03T01:13:14.612Z
---

Whenever LEAD commits (feature/art branches too, not only merges to main), push to the `github` remote immediately (`git push -u github <branch>`).

**Why:** owner asked 2026-12-03 ("lần sau có gì commit thì push lên git luôn nhé"); branches had been left local.

**How to apply:** chain commit && push in the same script; mention pushed branches in reports. Related: [[codex-worktree-dispatch]], [[team-roles]].
