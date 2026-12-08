---
name: codex-worktree-dispatch
description: How to dispatch Codex (DEV) tasks into a per-task worktree so it can write; Codex cannot commit there
metadata:
  node_type: memory
  type: feedback
  originSessionId: 0537409e-7bc6-4ef7-aaaf-5720eead89ce
  modified: 2026-12-04T13:12:19.967Z
---

Dispatch Codex DEV tasks by running the plugin directly, not via the codex:codex-rescue subagent:
`node ~/.claude/plugins/cache/openai-codex/codex/<ver>/scripts/codex-companion.mjs task --write --fresh --cwd <worktree> --prompt-file <brief.md>` (run from the worktree, as a background $ with a short timeout).

**Why:** the rescue subagent may start the Codex broker with cwd = main repo, so the workspace-write sandbox doesn't cover `../babylove-wt/<task>` → "Read-only file system" (happened on T3.0, 2026-11-30). Also the worktree's git metadata lives in the main repo's .git, outside the sandbox, so Codex can never `git commit`; and the sandbox can't bind a dev server port.

**How to apply:** tell Codex not to commit or run the dev server; LEAD reviews the diff, commits, and takes screenshots (headless Chrome via CDP script — plain `--screenshot` mode reports wrong canvas size/0 fps). Team setup: [[team-roles]].

**Codex as reviewer (owner, 2026-12-02):** after LEAD's own review of ART output, call Codex with `--model gpt-6.2-astra` in read-only mode to critique the output and the animation/deformation against the standard. This is a review, not a hand-off for coding. LEAD and Codex discuss back and forth (resume the same thread) until they agree on a good result, then LEAD routes the fixes to ART.

**Effort (owner, 2026-12-03):** run Codex with `--model gpt-6.2-astra --effort medium` (was high). Owner also allows LEAD to spawn a small Codex team (several DEV threads + one read-only reviewer), quality first.

Model choice (owner 2026-12-03): don't default to gpt-6.2-astra. Use gpt-6.2-sol for simple, low-complexity tasks (small fixes, pings, quick reviews); keep astra for complex multi-file or tricky work.

**Model (owner 2026-12-04): do NOT use gpt-6.2-astra for now; dispatch with gpt-6.2-sol.** Earlier note: sol for simple tasks, astra not default.
