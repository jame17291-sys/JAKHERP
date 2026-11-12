---
name: worktrees-outside-erp-work
description: "Owner's settings deny reading erp/work/**; put new worktrees at JAKH-ERP/wt-<name> (short path), and framework/ cannot install the full ERP"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 78758ada-4eeb-478b-a575-1c7454a811a1
  modified: 2026-10-26T13:58:16.533Z
---

The workspace `.claude/settings.json` (since 21 Oct 2026) denies `Read(./erp/work/**)`, plus `.venv`, `.local-tools`, `.cache` and `private-recovery`. Running the tools there is fine (`.venv/bin/python`, `.local-tools/postgresql`, `.local-tools/rtlcss/node_modules/.bin/rtlcss`), but don't list or read inside them. Bash commands naming paths under `erp/work/` are refused.

**Why:** `erp/work/` holds staging clusters, their secrets and possibly retained practice data; the owner keeps Claude out of it. Earlier Studio slices used worktrees in `erp/work/` before the rule was noticed.

**How to apply:**
- Make each new worktree at `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-<name>`. Its own `work/` is where `native_staging.py` puts the staging root.
- Keep the path short: the scratchpad path is too long for PostgreSQL's 103-byte socket limit.
- Remove the worktree after the merge.
- `JAKH-ERP/framework/` is not a usable `--source`: it lacks `base.module_category_services_timesheets`, maintenance and fleet.
- Use the verified pinned source at `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/engine-source/odoo-20.0.post20261012`: the owner approved the 422 MB download on 26 Oct 2026, and it matched the `vendor.lock.json` size and SHA-256. Pass it as `--source` for `native_staging.py prepare` and as `JAKH_NATIVE_SOURCE` for the unit tests.

Related: [[release-command-handoff]], [[publish-check-test-secrets]]
