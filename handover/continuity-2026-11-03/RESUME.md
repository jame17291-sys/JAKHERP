# Resume JAKH ERP from another laptop

**Current repository instruction — 21 November 2026:** use `main` in the private
[`jame17291-sys/JAKHERP`](https://github.com/jame17291-sys/JAKHERP) repository.
`plant-reports` has been deleted; its recorded continuation commits are ancestors
of `main`. Read [START-HERE](../../START-HERE.md) before treating any dated status
below as current. This handover preserves the 3 November backup history, not a
requirement to recreate old branches or repeat work already completed.

**Later checkpoint, 3 November:** the interrupted S16 fixes and S17 source were continued and verified at `5fda543`. Read [the completed continuation](../continuation-2026-11-03/README.md) first. The original design and critique have now been recovered in full. The stopping point and missing-file notes below describe the earlier backup audit, not the latest development state.

Checkpoint: 3 November 2026 (Asia/Dubai). This is a development backup and handoff, not a release approval.

## Historical stopping point — 3 November backup, superseded

- Main was synchronized with GitHub at `746df31`. All 13 registered worktrees were clean.
- At that backup checkpoint, the newest development was on the former **plant-reports** branch, tip `5f277a1`. It contained S01–S16 of the plant, mobilisation and reports plan. The then-unpublished commit list is in `unpublished-commits.txt`; it is historical provenance, not today's branch inventory.
- S01–S15 have build, review and fix commits. S16 has a build commit but its fix step failed on Claude's weekly usage limit. The workflow notification says stopped_after=16; it does NOT mean the plan finished successfully.
- S16 review findings are retained in the final two result records in `workflow-results.json`. Confirm and fix these before proceeding: advance/guarantee default-context permission bypasses, cancelled or unpaid advance handling, report visibility and default filters, recovery formula/claims, missing demobilisation streams, export-domain handling and inconsistent guarantee reduction figures. Read the full findings for exact cases and proposed fixes.
- S17 (dashboards and scheduling) did not build. The final upgrade rehearsal from `746df31`, complete final regression and bilingual/mobile browser review remain outstanding. Do not merge this branch merely because it is backed up.
- `wip-s03-catalogue` preserves the earlier interruption checkpoint at `7c8f1ef`. Keep it until reconciliation is complete.

## Start on the new laptop

Authenticate to the private GitHub repository using the device's credential manager, then:

```sh
git clone https://github.com/jame17291-sys/JAKHERP.git
cd JAKHERP
git fetch origin
git switch main
git pull --ff-only
git status --short
```

For an existing clone, inspect `git status --short` first, fetch `origin`, and
continue on `main`. Preserve uncommitted work. Do not recreate deleted feature
branches, reset, force-push or overwrite another machine's work.

Read `START-HERE.md`, `CLAUDE.md`, `AGENTS.md`, `deploy/RELOCATION.md`,
`deploy/CURRENT-RELEASE.md`, then this handoff, `decisions.md`, `docs/PLANT.md`
and `docs/PRODUCT-REVIEW.md` on `main`. Use `.github/workflows/quality.yml` and the relocation guide to rebuild Python 3.12+, verified vendor source, reviewed RTL compiler, Node dependencies and PostgreSQL. Do not copy the Mac virtual environment or compiled database binaries.

`workflow-reference.js` preserves the slice specifications and review/fix/rehearsal prompts. It requires the old Claude Workflow API and original scratch paths; it is reference material, not a portable executable. Work can continue with any assistant by following these instructions directly. The original temporary design and critique files were not found on disk; do not assume the old scratch paths resolve. Owner decisions were recovered from recorded Write/Edit inputs. The committed PLANT guide, recovered decisions, slice specifications and detailed reviewer reports preserve substantial context; validate any unresolved requirement rather than inventing it.

## Development versus deployment

At the 3 November backup checkpoint, the recorded live ERP was r14 and r15 was
prepared at `5dff807`, not recorded as deployed. Those statements are historical;
they do not establish today's live release. Start with the latest handover and
dated CURRENT-RELEASE records before any separately authorized deployment. This
backup task did not access or change the live service.

The original continuation checklist called for S16 fixes, S17, an upgrade rehearsal
from `746df31` and the portable/frontend/native and bilingual/mobile reviews. Read
the completed continuation linked above and the current START-HERE before deciding
what remains; do not repeat that historical checklist automatically. Production
deployment is a separate operation with matched backup, restore and cutover evidence.

## What is backed up and what needs separate handling

GitHub carries source/history, all local development branches preserved by this task, and these handoff records. `inventory.json` records the original branch tips and clean worktrees. `workflow-results.json` retains 63 historical build/review/fix results, including reported test outcomes; these are historical reports, not tests re-run by this task. Raw private chats, credentials, runtime logs, database dumps and filestores are excluded.

Business records, attachments, server secrets and recovery keys require a separate encrypted private backup and matching restore procedure. See deploy/RELOCATION.md and the existing offsite/recovery runbooks. A Git clone lets development continue; it does not restore ERP records. No current production database/filestore backup or restore was verified during this task. Keep the original laptop and private recovery material intact until that has been proven separately.

## Prompt for the next assistant

> Continue JAKH ERP from `main` in the private `jame17291-sys/JAKHERP` repository.
> Read START-HERE.md and AGENTS.md first, then the latest handover and release
> evidence. This 3 November handover and its continuation preserve historical
> context; `plant-reports` is no longer a checkout target. Preserve source,
> accounting/access controls and private state. Verify outstanding work on
> authorized synthetic targets. Do not treat backed-up source as deployed,
> reset live data, or deploy without the required authority and recovery evidence.
