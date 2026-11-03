# Resume JAKH ERP from another laptop

**Later checkpoint, 3 November:** the interrupted S16 fixes and S17 source were continued and verified at `5fda543`. Read [the completed continuation](../continuation-2026-11-03/README.md) first. The original design and critique have now been recovered in full. The stopping point and missing-file notes below describe the earlier backup audit, not the latest development state.

Checkpoint: 3 November 2026 (Asia/Dubai). This is a development backup and handoff, not a release approval.

## Exact stopping point

- Main was synchronized with GitHub at `746df31`. All 13 registered worktrees were clean.
- The newest development is **plant-reports**, tip `5f277a1`, not main. It contains S01–S16 of the plant, mobilisation and reports plan. The full unpublished commit list is in `unpublished-commits.txt`.
- S01–S15 have build, review and fix commits. S16 has a build commit but its fix step failed on Claude's weekly usage limit. The workflow notification says stopped_after=16; it does NOT mean the plan finished successfully.
- S16 review findings are retained in the final two result records in `workflow-results.json`. Confirm and fix these before proceeding: advance/guarantee default-context permission bypasses, cancelled or unpaid advance handling, report visibility and default filters, recovery formula/claims, missing demobilisation streams, export-domain handling and inconsistent guarantee reduction figures. Read the full findings for exact cases and proposed fixes.
- S17 (dashboards and scheduling) did not build. The final upgrade rehearsal from `746df31`, complete final regression and bilingual/mobile browser review remain outstanding. Do not merge this branch merely because it is backed up.
- `wip-s03-catalogue` preserves the earlier interruption checkpoint at `7c8f1ef`. Keep it until reconciliation is complete.

## Start on the new laptop

Authenticate to the private GitHub repository using the device's credential manager, then:

```sh
git clone https://github.com/JameelKhab/JAKH.git
cd JAKH
git fetch origin
git switch main
git pull --ff-only
# Read this handoff before switching; it is on main.
git switch --track origin/plant-reports
```

If plant-reports already exists locally, use `git switch plant-reports` and `git pull --ff-only` instead. Do not reset, force-push or overwrite another machine's work.

Read `CLAUDE.md`, `AGENTS.md`, `deploy/RELOCATION.md`, `deploy/CURRENT-RELEASE.md`, then this handoff, `decisions.md`, and the plant branch's `docs/PLANT.md` and `docs/PRODUCT-REVIEW.md`. Use `.github/workflows/quality.yml` and the relocation guide to rebuild Python 3.12+, verified vendor source, reviewed RTL compiler, Node dependencies and PostgreSQL. Do not copy the Mac virtual environment or compiled database binaries.

`workflow-reference.js` preserves the slice specifications and review/fix/rehearsal prompts. It requires the old Claude Workflow API and original scratch paths; it is reference material, not a portable executable. Work can continue with any assistant by following these instructions directly. The original temporary design and critique files were not found on disk; do not assume the old scratch paths resolve. Owner decisions were recovered from recorded Write/Edit inputs. The committed PLANT guide, recovered decisions, slice specifications and detailed reviewer reports preserve substantial context; validate any unresolved requirement rather than inventing it.

## Development versus deployment

The recorded live ERP is r14. r15 is prepared at `5dff807`, not recorded as deployed. Later main includes portals, meeting recording and AI review; plant-reports adds further work. Follow dated sections of CURRENT-RELEASE, then observe the server freshly before any deployment. This backup task did not access or change the live service.

The next developer should finish S16 fixes, implement and review S17, rehearse upgrading a fresh synthetic copy from `746df31`, run the full portable/frontend/native suites for all 13 addons, inspect actual test summaries, and review English/Arabic/mobile UI. Then reconcile main, review, merge and push. Production deployment is a separate operation with matched backup, restore and cutover evidence.

## What is backed up and what needs separate handling

GitHub carries source/history, all local development branches preserved by this task, and these handoff records. `inventory.json` records the original branch tips and clean worktrees. `workflow-results.json` retains 63 historical build/review/fix results, including reported test outcomes; these are historical reports, not tests re-run by this task. Raw private chats, credentials, runtime logs, database dumps and filestores are excluded.

Business records, attachments, server secrets and recovery keys require a separate encrypted private backup and matching restore procedure. See deploy/RELOCATION.md and the existing offsite/recovery runbooks. A Git clone lets development continue; it does not restore ERP records. No current production database/filestore backup or restore was verified during this task. Keep the original laptop and private recovery material intact until that has been proven separately.

## Prompt for the next assistant

> Continue JAKH ERP from branch plant-reports. First read the handoff on origin/main at handover/continuity-2026-11-03/RESUME.md and its sibling files, then the repository instructions and the branch's docs/PLANT.md. The interruption occurred after S16 build 5f277a1, before S16 review fixes; S17 and final rehearsal are unfinished. Preserve the source and accounting/access controls. Address the retained S16 findings, finish S17, verify on synthetic data, and document and push verified progress. Do not treat backed-up source as deployed or reset live data.
