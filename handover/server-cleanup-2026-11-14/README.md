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
