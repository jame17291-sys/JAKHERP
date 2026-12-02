# Demo ERP: checked fixes live — 2 December 2026

Suggested GitHub Release: tag `erp-demo-20261202-checked-fixes` on commit `9d10b62a` (main). Claude's session may not create releases or push tags, so the owner can publish this text from GitHub → Releases → Draft a new release.

**Live on demo.jakh.net since 2 December 2026, 11:34:59 UTC.** Release `jakh-demo-20261202-checked-fixes`, app `jakh-demo-r47-checked-fixes-live`, on top of the native-PDF release `jakh-demo-20261201-native-pdf` (kept for rollback).

## What changed for people using the demo
- Project correspondence and transmittals: 84 messages, buttons and labels now in Arabic; the Correspondence buttons show a mail icon; status columns read "Status" / "الحالة".
- Role centres and the reports hub: "All quality & HSE actions" and "Document Control" read like the menus they open, in English and Arabic.
- Payroll periods keep their history in the chatter (prepared, approved, posted, reversed: who and when).
- Excel import lists 12 more data types as entered on their own screens, with the reason.
- Menus, users, access and data unchanged (checked before and after the upgrade, on a copy and on the live database).

Module versions: assurance 20.0.2.5.1, core 20.0.2.35.2, migration 20.0.1.2.2, operations 20.0.6.29.3, portal 20.0.3.3.6, resources 20.0.1.36.4.

## Owner run (Cloud Shell → VM, release files `7741c7e8`)
| Step | UTC | Result |
| --- | --- | --- |
| 1 inspect | 11:23 | 6 files verified; 32/32 live files as reviewed; PDF service healthy; 7.0 GB free |
| 2 backup | 11:25 | off-VM backup `2026-12-02T112421Z` restored: 78 users, 2 companies, 166 modules |
| 3 rehearsal | 11:26–11:30 | upgrade on a copy of the nightly baseline; fix checks passed; unchanged: 78 users, 429 group links, 2,625 access rules, 729 menus, 189 server and 68 scheduled actions, 138 parameters, 270 table counts |
| 4 go live | 11:31–11:35 | rollback copy, live upgrade, same checks on live data, switch; PDF service healthy |

Local checks before the run: all 1,212 JAKH database tests pass on a fresh install and on a database upgraded from the live baseline; 1,327 no-database tests pass (the full-history check needs a full clone).

**Rollback:** `rollback` step in the run book restores the pre-upgrade database copy and the native-PDF app (about 5 minutes).

**Not yet done:** the owner's browser check.

## Records
- Run book and evidence: `handover/erp-checked-fixes-2026-12-02/README.md`
- The fixes and how `main` caught up with live: `handover/main-live-sync-2026-12-02/README.md`
- Release log: `deploy/CURRENT-RELEASE.md`

---
🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01KLkZgtSxJshJWhRRzXRXJD
