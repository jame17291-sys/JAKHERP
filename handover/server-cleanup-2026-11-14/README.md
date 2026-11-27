# R31 server cleanup — ten VM copies and temporary offsite archives retired

Owner output confirms `jakh-retired-cleanup-20261114T191433.service` completed
successfully with exit status 0. All ten rehearsal copies were archived, fully
readback-verified and removed locally. Free space increased from 7,318,450,176 to
12,023,721,984 bytes: **4,705,271,808 bytes recovered**. No rerun is needed.
[Sanitized final result and exact temporary archive inventory](live-result.json).
Owner output also confirms all ten temporary offsite objects were removed from
live storage: **1,072,903,132 bytes**. All hashes/generations passed; essential
backups and bucket policy were unchanged. [Offsite result](offsite-live-result.json).
Seven-day soft deletion still applies; permanent erasure is not confirmed.

Remaining live storage is **26,842,893,601 bytes in 435 objects**, including
**21,110,626,071 bytes in 124 release-recovery objects**. This excludes soft-deleted
and noncurrent versions. Obtain a detailed read-only release-recovery inventory
and identify current recovery dependencies before further exact-object retirement.
Cloud minimization remains incomplete; do not rerun either completed cleanup.

The owner supplied a fresh inventory after successful R31 deployment. Root has
38G usable, 31G used, 6.9G available (82%). Release history occupies 8.6G;
Docker reports only 82.34 MB of reclaimable images and 46.48 MB of reclaimable
build cache. Eight containers run; both backup/reset timers are active.

The largest clearly bounded cleanup candidates are local copies inside five exact
failed rehearsal attempts, named in `deploy/cleanup/retire_r31_rehearsals.py`:

- `public-r28-live-09a6c4d3c6d5`
- `public-r30-live-75e7f1a2bc31`
- `public-r30-live-05deb0c32637`
- `public-r30-live-5caaab3d37a2`
- `public-r30-live-9da1539df6ce`

Only their `sandbox` and `preflight-before` directories are eligible. Directory
sizes in the owner output include other files, so recovered bytes are measured
by the cleanup receipt, not promised from those totals. Missing copies are a
safe no-op on replay. All metadata, diagnostic logs, controls, local matched
recovery archives, current release and older rollback releases remain.

## Owner storage priority — standing instruction

The owner explicitly requires minimal cloud storage even when spare capacity is
available. Disk-pressure thresholds are execution safeguards, not permission to
retain low-priority data. Apply this to both VM files and offsite objects.

Keep live business/demo data needed for operation, current deployed runtime and
configuration, the immediately preceding verified rollback with its matched
recovery material, and the essential backup/restore window. Preserve customer
retention agreements and original private recovery material until a verified
alternative exists. Canonical source, compact test results and sanitized recovery
receipts belong on GitHub, not as duplicate source trees on the VM.

Failed rehearsal databases, stale build outputs, abandoned source overlays and
redundant runtime exports are temporary, not permanent recovery assets. Their
offsite archival is an intermediate safety step. After the cleanup receipt and
current recovery/restore checks are verified, inspect the exact archived objects
and bucket lifecycle/retention/versioning/soft-delete settings, then retire
eligible copies with the owner's Cloud Shell identity. Do not extend the VM's
create/read-only backup identity with deletion permissions to perform cleanup.
Do not broaden a bucket-wide lifecycle change to unrelated/customer backups.

The currently published cleanup command does **not** delete offsite objects,
change retention or remove older rollback releases. It also does not establish
that the live bucket lifecycle matches the source runbook's documented 35-day
window. Those are explicit follow-up checks after its final receipt. Never label
cloud minimization complete merely because files moved from the VM to a bucket.

Source defaults currently retain two local daily backups, two golden demo copies
and three reset runs. These are source observations, not fresh host verification.
Keep one known-good rollback and verify recovery before reducing redundant older
release artifacts. Unreferenced technical logs/caches need bounded retention;
required audit evidence remains protected.

## Guarded operation

Use the full published commit's `deploy/cleanup/run_retire_r31_rehearsals.sh`.
It transports a single standard-library-only tool, verifies its SHA-256 and runs
it as `jakh-retired-cleanup-*` under systemd so Cloud Shell disconnection does not
interrupt the job. The exact R31 app, source, full image against its successful
receipt, observed image prefix, backup/reset acceptance and active timers are
rechecked. The demo-reset lock must be available. Active deployment, review,
backup or reset jobs refuse cleanup.

Every eligible attempt must have private ordinary metadata proving that it did
not commit, change the live database or stop the original app and was rolled
back, with the correct historical parent image. Successful release folders are
never eligible. All running and stopped container mounts/configuration and
systemd/cron/backup/reset configuration references protect their files.

Every copy is archived to the existing private backup bucket and downloaded to
verify its complete SHA-256 and size. All archives must pass before the first
local copy is removed. Content signatures, metadata and service/container identity
are rechecked after archival and immediately before each removal. A private
atomic receipt records archive recovery paths before deletion and every removed
copy. It preserves at least 2 GiB free headroom before each archival operation.

No container/image/volume pruning, service restart, log vacuum, disk resize,
source deployment or application/database writes are performed. Historic cleanup
recipes with October protection lists must not be used for current R31 cleanup.
The VM copy-removal and exact ten-object offsite retirement phases are complete
with owner receipts above. Broader storage review remains pending. No direct agent SSH: earlier automatic approval review
rejected it; do not bypass through another connection route.

Ten focused tests passed: success and no-op replay, archive/readback failure,
corrupt downloaded bytes, invalid recovery/source metadata, live image/restore
mismatch, mounts/configuration references, symlinks, concurrent data/container
changes and transport checksum/syntax/disconnect behavior. Tests use disposable
local fixture directories and mocked host/cloud operations, not the real server.

## Offsite retirement prepared after owner bucket inspection

The owner confirmed bucket metageneration 4, a 35-day object lifecycle and
604800-second (seven-day) soft delete, with public access prevention enforced
and uniform bucket-level access enabled. [Observed metadata](bucket-policy-observed.json).
No bucket settings have been changed. Google documents that deleted objects
remain recoverable until their soft-delete duration ends:
https://docs.cloud.google.com/storage/docs/soft-delete .

`deploy/cleanup/retire_r31_offsite.py` runs with the owner's existing Cloud Shell
identity, without VM SSH or expanded VM permissions. It defaults to read-only;
`--apply` authorizes only the exact ten objects from `live-result.json`. The full
current object generation is read back and SHA-256/size checked for every object
before the first deletion. Bucket policy and object generation are rechecked,
then each `gcloud storage rm` uses `--if-generation-match`. All remaining live
objects, backups and bucket rules are untouched. Absent live targets are safe
replay; unexpected policy, holds, metadata, checksums or generations stop work.
No wildcard, recursive deletion, all-version deletion, bucket update, backup
permission change or hard-delete-policy bypass is present.

The result verifies absence from live storage, **not immediate permanent erasure
or billing elimination**. With the unchanged policy, soft-deleted copies remain
for seven days. The result also aggregates remaining live storage by broad
category, without printing unrelated customer object names. This is a scoped
retirement, not proof that all remaining objects are essential. Review that
inventory before any further cleanup. Owner execution succeeded; the exact retired generations and remaining inventory
are recorded in `offsite-live-result.json`. No rerun is needed.

Eleven additional tests passed for read-only default, exact receipt inventory,
generation-conditional deletion, all-hashes-before-delete, policy/generation
changes, holds, safe absent-object replay, streaming hashing without disk copies,
and privacy-preserving usage summaries. Tests mock cloud commands; no real cloud
objects were deleted by the agent. Official CLI references:
https://docs.cloud.google.com/sdk/gcloud/reference/storage/objects/describe and
https://docs.cloud.google.com/sdk/gcloud/reference/storage/rm .

## Remaining recovery inventory — owner listing received 15 November

[Exact technical inventory](release-recovery-inventory.json) reconciles to 125
objects and 21,110,647,345 bytes. This is 21,274 bytes more than the preceding
aggregate listing; treat these as separate observations, not a deletion mismatch.
Ten known failed attempt folders contain 9,503,684,740 bytes in total, including small
control archives that may be retained as evidence. Their classification is a
cleanup candidate list, not proof of absent current configuration references.

The listing includes R32 `public-r32-live-838deb5877cd`, its result receipt,
runtime image export and matched recovery archives. The previous start index
still says R31 is live. Verify current running app, the R32 result's source/image,
restore/backup gates and timer state before preparing any further removals.
If R32 is accepted, preserve its current recovery set and immediate R31 rollback;
retain the R19 PDF runtime dependency unless separately replaced and verified.
Do not remove old successful recovery sets based on dates or matching sizes alone.
No additional cloud objects have been deleted by this inventory review.

## Exact failed-export retirement completed after R32 confirmation

The owner confirms R32 is running with image
`sha256:0b2ca326f227397b77c5ba41e4e48858a0c8af5c88619ebebd37190daa5ec6c4`
and actual deployed source `e3eb49c41696c723445b196ea2a4fc66345f1498`.
[Technical acceptance observation](r32-protected-recovery-observed.json) records
passed matched recovery gates, active timers and R31 rollback retention. This
receipt does not certify exhaustive browser/business-button acceptance.

`deploy/cleanup/retire_failed_exports_r32.py` is owner Cloud Shell only, read-only
by default. `--apply` conditionally deletes exactly 40 obsolete export objects,
**9,503,581,534 bytes**, inside the ten known failed-attempt folders in the
inventory. Ten small parent-control archives are retained. The current R32 and
immediate R31 successful recovery sets and R19 PDF runtime export are protected;
all other successful releases, daily/golden backups, history, permissions, bucket
policy and VM contents are untouched. This is the next scoped cleanup, not global
storage minimization or permission to remove all older releases.

Every candidate's expected size, identity, holds and generation is inspected
before the first deletion. Current/rollback receipts must match the observed
source and images and report passed backup/restore/rollback gates. All 17
protected archive generations must exist with the observed sizes. Protection is
rechecked before execution, every five targets and afterward. Each delete is
bound to the inspected generation, and live absence is confirmed. This phase
retires obsolete recovery files; it does not claim fresh full archive readback
or restore testing. It relies on the previously accepted current/rollback
recovery checks and preserves those recovery sets.

Removed generation IDs are printed immediately for partial-run evidence. If the
owner terminal disconnects, inspect output before retry; absent exact targets are
safe no-ops, changed generations/policies/protected recovery stop execution.
Seven-day soft deletion still delays permanent erasure. Owner execution has now completed successfully; do not rerun it. Eight new operation tests and 21 existing retirement
tests pass locally with cloud operations mocked (29 total).

## Owner result — failed exports retired, 15 November

[Exact removed generations and remaining usage](failed-export-live-result.json)
reconcile to all 40 planned objects, **9,503,581,534 bytes removed from live
storage**, no absent targets, 17 protected recovery objects, and unchanged bucket
policy. Combined with the earlier ten temporary objects, **10,576,484,666 bytes**
were removed from live cloud storage. These operations did not remove VM files
or establish immediate permanent erasure; seven-day soft deletion remains.

The latest measured live bucket is **17,339,333,341 bytes in 396 objects**:
release-recovery 11,607,065,811 bytes (85 objects), release-history 1,814,749,027
(27), historical-20261022 1,216,280,087 (68), daily 1,050,916,966 (102), other
1,650,321,450 (114). Noncurrent and soft-deleted versions are excluded.

Next review: older successful release checkpoints may be redundant with accepted
R32 and immediate R31 recovery, but original/private historical material and any
PDF/runtime dependencies must be distinguished before retirement. Obtain the
remaining history/historical inventory and top-level prefixes; no blind recursive
cleanup, lifecycle shortening or deletion of customer/original recovery material.
R33 preparation is concurrent work; do not assume it is deployed, and do not
overlap future destructive cleanup with its rollout. Global minimization is
still incomplete.

## Superseded export retirement prepared — 15 November

[Owner history inventory](history-inventory.json) reconciles to 27 release-history
objects (1,814,749,027 bytes) and 68 historical objects (1,216,280,087 bytes).
Top-level prefixes identify the earlier "other" usage as CRM, OPS and demo-golden;
those are protected operational recovery categories, not disposable unknown data.
The October historical database/filestore pairs and original/private R19 recovery
remain protected pending proof of redundancy; old names alone do not establish it.

`deploy/cleanup/retire_superseded_exports_r32.py` defaults to read-only; `--apply`
targets **49 exact files / 8,256,817,607 bytes**: 30 runtime and before/preflight
checkpoint exports from superseded R23, R24, R25, R28, R29 and R30 successful
releases, plus 19 obsolete maintenance/website exports. It retains all receipt
and control objects, R32 and immediate R31 recovery, R19 PDF runtime, daily/golden,
CRM, OPS, historical datasets, and the original R19 recovery exports.

The R19 cleanup source establishes the maintenance/website directories were
previously unreferenced and retired, rather than live website or ERP folders.
Before any deletion, the tool must read the exact existing private cleanup receipt
and find all 19 archive names/sizes, SHA-256 values and cloud-readback verification
in its `archived_folders`. Missing or differing evidence stops the entire phase.
The six superseded release receipts must also match their known sources/images
and successful backup/restore gates. Current/rollback protected objects and bucket
policies use the same generation checks as the completed failed-export phase.
Deletion is generation-conditional; absent targets are safe replay. There are no
bucket changes, VM actions, wildcard deletions, latest/current release removals,
or claims of immediate permanent erasure. Do not overlap with R33 deployment.

The phase has not run. If no other storage changes occur, its expected remaining
live bucket is **9,082,515,734 bytes**. This is a projection, not measured usage;
soft-deleted versions remain for seven days. Further reduction of the retained
original/historical or operational backups needs dependency/retention evidence.
Eight additional focused tests passed (37 retirement tests total), using mocked
cloud operations. Tests cover dry-run, exact target scope, generation conditions,
changed recovery proof, safe replay and mandatory history-receipt evidence.

### Interrupted owner attempt; progress reporting added

The owner interrupted source `65ca868541711f13c4de894b7b2006d29ee75c94` with
Ctrl+C during `retire` line 278, the final `recovery_proof()` check before entering
the deletion loop. No deletion was reached in this attempt. The 8.26 GB phase is
still pending; the last measured live storage remains 17.34 GB.

The revised tool retains the exact 49 targets and all safeguards. It prints four
phase markers, a progress count every ten cloud operations and a heartbeat when
an individual gcloud call waits over 20 seconds. Ctrl+C now prints an explicit
interruption result with whether deletion started and confirmed removal count.
No silent retry or background job is launched; one owner copy at a time. If no
deployment is running, use the newly pinned command instead of the silent one.
All 39 retirement tests pass, including subprocess progress privacy and heartbeat
cleanup on interruption. This is execution visibility, not a broadened scope.

### R33 completed; resume only with the R33-aware progress tool

[Owner service/journal observation](r33-completion-observed.json) confirms R33
completed with systemd result success / status 0 at 01:18:49 Dubai on 15 November.
The journal reports matched restore gates, timers and previous rollback retained;
it does not include the full current image or an exhaustive browser acceptance.
The second old cleanup attempt stopped in periodic recovery proof (old line 287)
with no deletion confirmations. Do not assume any absent objects without metadata;
the updated tool inspects each exact target before removal and handles absence.

The same `retire_superseded_exports_r32.py` filename is retained for continuity,
but it now additionally requires the exact R33 source, successful offsite receipt,
full image-hash format, backup/restore gates and all eight R33 runtime/control/
checkpoint objects. Their generations and sizes form part of the repeatedly
checked protection fingerprint. R32 is the immediate rollback; R31/PDF protections
are additionally retained. No target was added: still 49 objects / 8,256,817,607
bytes. Phase/progress/heartbeat messages remain enabled. All 41 retirement tests
pass, including missing R33 restore proof or missing R33 archive refusal.

Use only the newly pinned progress/R33-aware revision. Never overlap cleanup
with a new deployment. The prior 9.08 GB projection predates R33's new cloud
archives/backups and must not be presented as current measured storage; the final
cleanup result will report fresh aggregate live usage. Retirement remains pending.

## Superseded export phase completed — owner result, 15 November

[Exact final result](superseded-export-live-result.json) confirms all 49 planned
objects / **8,256,817,607 bytes** removed from live storage, no absent targets,
25 protected R33/R32/R31/PDF recovery objects verified, unchanged bucket policy,
and no current/immediate rollback sets targeted. This phase is complete; do not
rerun either its earlier silent command or its revised owner command.

Three offsite cleanup phases now total **18,833,302,273 bytes** removed from live
storage. Seven-day soft deletion still applies; immediate permanent erasure or
billing elimination is not established. VM copy cleanup separately recovered
4,705,271,808 bytes; do not add that to offsite object totals.

Latest measured live bucket: **10,457,349,052 bytes in 361 objects**, excluding
soft-deleted and noncurrent versions. Groups: release-recovery 5,479,015,601 bytes
(63 objects), release-history 893,553,556 (8), historical-20261022 1,216,280,087
(68), daily 1,091,817,296 (105), other operational prefixes 1,776,682,512 (117).
The result differs from the old projection because R33 created new recovery and
backup objects. Do not present 9.08 GB as measured usage.

Remaining original/historical recovery and operational retention still require
proof before any further retirement; global VM/cloud minimization is not claimed
complete. No cloud bucket policy or server disk allocation was changed here.
The active owner sequence is **R34 first, then R35 re-targeted to accepted R34**;
the recording-settings fix has not been deployed by this cleanup. Do not run its
old R33-based R35 command. Do not overlap future cleanup with deployment.
