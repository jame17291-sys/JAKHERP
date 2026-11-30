# Arabic Training Library: live record — 30 November 2026

**Status:** LIVE on demo.jakh.net since 30 November 2026 (Codex's release; see the handover). Recorded in Git by
Claude on 30 November 2026 at about 12:45 UTC. Nothing in this folder was redeployed or re-run.

Codex's full handover is [codex-handover-2026-11-30.md](codex-handover-2026-11-30.md). Read it first. This
page says what the folder holds, what was checked when it was recorded, and what is still open.

## What is live

| Item | Value (from Codex's release records) |
| --- | --- |
| ERP release | `jakh-demo-20261130-learning-library`, container `jakh-demo-r47-learning-library-live`, `jakh_branding` 20.0.1.22.2 |
| Parent chain | R47 `jakh-demo-20261127-document-control` (image `e91d4725ef6a`) → `jakh-demo-20261130-arabic-training` (image `2ee26286e389`) → learning library |
| Training Library | ERP → Help & Product Information → Training Library (`/jakh/help/training`): 10 learning paths, 102 courses, 1,050 catalogue entries, 871 unique lessons, 12:02:10 unique. Dashboards is last. |
| OPS | "ERP Training Library" link; `jakh-crm-live`, image `sha256:e6779999afed…`; previous image `67e23293d0d1…` kept stopped |
| Media | 20 GiB disk `jakh-arabic-training-media`, host `/srv/jakh-training-media`, read-only in the app at `/opt/jakh-training-media` |
| Scheduled rule fix | Rule 2 "Plan the handover before a project ends": delegated server action 1034 given `base.group_system`; live run 30 Nov 11:55:52 UTC; captured in the nightly golden |
| Backups (restore-tested) | `daily/2026-11-30T090925Z`, `T112346Z`, `T114419Z` (ERP); `crm/daily/2026-11-30T100051Z` (OPS) |

## What this folder holds

The exact files Codex built and deployed with. Live ERP is the R47 runtime with these patches applied inside the
image; it was not built from a Git commit.

| Folder | What it is |
| --- | --- |
| `release-controls/1-initial-publication/` | First publication on the document-control release: ERP patch, `training.py` (catalogue and routes), overlay and rollout scripts, media transfer, OPS link and OPS rollout |
| `release-controls/2-learning-library/` | Learning-portal redesign on top of the first publication: ERP patch, `training_library.py`, overlay and rollout scripts |
| `release-controls/3-handover-rule-fix/` | The configuration-only rule fix: `handover.py` |
| `media-manifest.json` | The 1,050-entry media manifest (identical in both publications) |
| `evidence/` | Final review statistics, the local Chrome audit, the catalogue structure and the Dashboards Chrome playback proof |

The release archives are not in Git (the publish check refuses archives). Their contents were unpacked and
compared byte for byte with the files above; every file matched. Archive SHA-256 values:

| Archive (laptop, beside the files above) | SHA-256 | Holds |
| --- | --- | --- |
| `jakh-learning-control-v2.tgz` | `61935b131e1978c46dd2cb59ea0101cb24ea99bb1ecfe0caeb2fe91b89b09923` (matches the handover) | the six `2-learning-library` files plus `media-manifest.json` |
| `jakh-handover-rule-fix-v2.tgz` | `af5c6fbee8c9d9a32d91960b0f32984f3cb18a1c6c018483eed32e7e4673b3d2` (matches the handover) | `handover.py` |
| `jakh-training-ops-served.tgz` | `a9db11d05e990949334f5ee21ac92fafa87aacae4fc59c4fce78d8c0dc5978d1` | `ops-rollout.py` |

Not in Git: the media (on the attached disk; transfer shards under `gs://jakh-erp-backups-312916931539/training-stage-20261130/`,
subject to the bucket lifecycle), the Downloads library, and the larger review logs. They stay under
`/Users/jameelkhabaze/Documents/Codex/2026-11-24/in/work/jakh-training/` on the laptop.

## Checked when this was recorded (30 Nov, about 12:30 UTC)

- `https://demo.jakh.net/web/login` 200; `/jakh/help/training` 303 to sign-in (the access guard); `https://ops.jakh.net/` 200.
- The two archive SHA-256 values the handover gives match the laptop archives. The two media manifests are byte-identical.
- The evidence files contain no email addresses or passwords.

Not checked here: signed-in playback, the VM, the golden pointer, or the nightly reset.

## Still open

1. **Post-reset check.** The nightly reset runs 1 December 02:00 Dubai (30 Nov 22:00 UTC). Then confirm, as in
   the handover's "Next check" section, that rule 2 ran on its own with no permission error, and that the library
   and OPS link still work signed in.
2. **Live ERP source is not in Git.** Since 23 November the R47 demo releases (onboarding, Sandstone baseline,
   document control, then these two) were applied as overlays inside the image, from folders on the laptop
   (`Documents/Codex/2026-11-27/rel/work/…`, `2026-11-24/in/work/jakh-training/…`). No branch holds the live
   source. The laptop worktrees `wt-local-demo` (R44 base, uncommitted training files plus unrelated
   `jakh_operations` view edits) and `wt-training-library` (branch `work/training-library-2026-11-28`, one
   uncommitted file) are earlier drafts, not the live code. Rebuilding the live source in Git is its own task.
3. **Designer scheduled rules.** The root cause of the rule 2 failure is in the product: a delegated server action
   with no groups made the engine require write access on the read-only `jakh.designer.automation` model. Only
   action 1034 was fixed, in live data. Other scheduled Designer rules, and any rule a future demo reseed creates,
   can hit the same error until the product sets the groups itself.
4. **Media recovery.** No complete restore of the media disk has been rehearsed, and the transfer shards expire
   with the bucket lifecycle. A durable media copy is still to be set up.
