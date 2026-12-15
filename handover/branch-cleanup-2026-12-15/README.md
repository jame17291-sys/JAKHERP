# Branch clean-up — 15 December 2026

`branch-tips-backup.txt` is `git ls-remote --heads origin` for `jame17291-sys/JAKHERP`,
taken on 15 December 2026 before the planned deletion of 44 branches. Restore any
deleted branch with:

    git push origin <sha>:refs/heads/<branch-name>

GitHub's compare against `main` (not a shallow local clone) showed 39 of the 44
listed branches hold nothing beyond `main` or a kept branch. Five hold unique work
and are to be tagged before deletion:

| Tag | Commit |
|---|---|
| `archive/r45-search-panel-2026-11-18` | `1de3f1bd5bff5573fe263e5c432e37775c2d7194` |
| `archive/r44-view-as-dashboards-2026-11-18` | `d592575a92a8ae724bf5dc07bf7a7fb661dee4f1` |
| `archive/ai-arabic-labels-2026-11-15` | `05de186913af8a9f6c65fddbc856edac2e8fb6dd` |
| `archive/wip-s03-catalogue` | `7c8f1ef12a5c7bff552c2e86dea0c9a97276d260` |
| `archive/r45-search-arabic-layout-20261126` | `6eb10ffba665e53c3ecd74629c66f31e759afd71` |

## Completed — 15 December 2026

The owner ran the tagging and deletion from Google Cloud Shell (the cloud session
could push only its own branch). Checked on GitHub afterwards:

- all five `archive/*` tags exist at the commits above;
- all 44 listed branches are gone, and no other branch was removed;
- 20 branches remain: `main`, `archive/jakh-net-2026-09`,
  `claude/great-hawking-2xdq6t` and 17 `work/` branches.
