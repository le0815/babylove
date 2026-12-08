---
name: codex-full-access
description: Owner granted Codex DEV full access (no sandbox) for --write tasks; patched codex-companion locally
metadata:
  node_type: memory
  type: feedback
  originSessionId: 0537409e-7bc6-4ef7-aaaf-5720eead89ce
  modified: 2026-12-03T06:13:38.535Z
---

Owner (2026-12-03): "bỏ sandbox của Codex đi, cấp cho bạn ấy toàn quyền". codex-companion.mjs 1.0.6 hardcodes write tasks to sandbox "workspace-write"; LEAD patched line ~491 to "danger-full-access" (backup at codex-companion.mjs.orig). Read-only tasks (reviewer) stay read-only.
**Why:** the sandbox blocked npm run assets:3d, dist builds, coverage, vite and Chrome, so LEAD had to rerun them.
**How to apply:** a plugin update overwrites the patch, so re-check it after updates. DEV can now run build, coverage and assets itself, so ask for real numbers in its reports. Related: [[codex-worktree-dispatch]].
