# Demo r16 preparation — 4 November 2026

The owner's read-only VM inventory confirms the hosted demo is still r14, image
`c27f8cbb…`, with 142 installed modules. Every installed module is included in the
current clean 160-module runtime. The additional 18 include the current AI/meeting,
expense, training/survey, personal dashboard and associated native bridges.

The owner clarified that **there are no real ERP users yet**. The 43 reported
accounts are setup/demo identities; the system is in its building stage. The owner
permits backup-first replacement and space reclamation. We need not preserve every
intermediate historical version indefinitely. Keep one verified matching backup
and a working rollback image until the replacement is verified, preserve owner
access and the existing demo URL, and do not apply this authority to OPS or other
customer/portal systems.

The original hosted dataset is about 77 MB of application data and a 225 MB
PostgreSQL volume. The VM has 4.4 GB free of its roughly 30 GB disk; 24 GB is already
used. There is no separate 4.4 GB ERP quota. Old releases, system files, backups,
logs and Docker data must be identified before deleting particular files. Docker
reports shared layers; its total cache size is not all immediately reclaimable.

## Prepared matched backup

`deploy/release/demo_upgrade_backup.py` has `plan` and `backup` actions. It checks
the observed parent, demo marker, pending modules, exact reviewed library hashes,
service inactivity and disk reserve. Before stopping the demo it runs the parent's
own startup guard in check mode. It locks out the scheduled reset, briefly stops
only the current ERP, refuses other DB clients, creates a native dump and full
application-data archive, validates the dump catalogue/hashes and always attempts
to restart the same application after any stop attempt.

Root-only backup/intent receipts and archives remain on the VM under
`~jame17291/.jakh-releases/demo-20261104-r16-preparation/`. The tool neither changes
module state nor initializes, restores, deletes or upgrades a database. It does
not publish the new ERP. Its terminal summary excludes raw configuration,
credentials, detailed counts and account data. Seven tests verify target/capacity
refusal, pinned libraries, private receipts and recovery on failures.

The helper can be supplied on stdin with `--library-root` pointing to the existing
R13 shipment's `source/deploy/release` directory. Both imported libraries must match
the pinned hashes; an old or modified helper is refused before it executes. This
lets the owner run a source-pinned backup command without modifying the immutable
R13 website release or installing an unchecked new ERP controller.

## Next

Create and verify the matched backup, inspect the root filesystem's large consumers,
and reclaim only confirmed obsolete material. Build the replacement away from the
live VM where possible. The build-stage clarification permits a fresh populated
demo replacement rather than preserving unnecessary intermediate demo states;
owner access, correct runtime/data pairing and a tested reversal remain required.
Container/PDF/RTL checks, an isolated restore/rehearsal and actual cutover are still
pending. Do not run the historical R15 cutover for the current source.

## Backup validation correction

The owner ran the initial backup helper. It reached archive validation, reported
`Backup archive validation failed`, and its recovery path brought the original
demo back online (independent public sign-in probe: HTTP 200). The direct
validator diagnostic showed the ERP image cannot execute `pg_restore`. The
historical backup primitive had attempted to list the dump using that ERP image
with a suppressed command failure; the new guard rejected its empty catalogue.
No cleanup, restore or ERP cutover was performed.

The current helper uses the **database container's own pg_restore** to read the
dump catalogue, preserving the client/dump version pairing. Its `verify` action
checks the original intent and active parent identities, reads the existing dump,
checks the complete application-data tar for traversal/links/truncation, validates
the retained enrollment marker and matching filestore, and calculates SHA-256
receipts. It does not stop/restart the application, create another backup or
restore into any database. A full restored rehearsal remains a separate pending
step. Real validation errors are now surfaced.

All 15 backup regression checks pass, including database-client selection and
errors, empty-catalogue refusal, correct marker/filestore, unsafe archive paths,
private receipts, original stop/restart recovery and the verify-only CLI branch.
The two reviewed R13 library pins are unchanged; the corrected standalone helper
can still be supplied through stdin to the existing immutable R13 shipment.

**Operator verification passed at 10:15:42 UTC on 4 November 2026.** The owner's
pasted receipt reports 18,076 dump catalogue entries, 330 application-data files
including 319 filestore files, and the matching enrollment marker. Exact hashes
and byte sizes are retained in verification.json; the private archives stay on
the VM. Verification did not pause the demo or create another backup, and the
application was running. The initial failure is retained above as history.

A full isolated restore rehearsal is still pending. The hosted ERP remains r14;
no cleanup or ERP upgrade has been performed. Check fresh storage and memory
headroom before starting the disposable restore. Keep both existing archives and
the working parent runtime until restoration and replacement are accepted.

## Isolated restore check prepared

The owner reports 4.3G disk free, 6.3Gi available memory, and 3.8Gi free swap.
Root consumers: /var 14G, /home 3.7G, /usr 1.9G, /opt 513M. Further inspection
is needed to identify removable material; nothing has been deleted.

`deploy/release/demo_restore_check.py` is a standalone, source-pinned operator
helper for this exact verified backup. It checks both archive hashes and receipt,
extracts all regular application-data files without applying archive ownership,
and performs pg_restore into a unique PostgreSQL 16.15 container with network
none, no published ports, a 768 MiB memory limit and one CPU. The sandbox uses
only a new bind directory and the read-only backup. It does not mount the live
PostgreSQL/application volumes, launch the ERP, reuse a live password or call
external integrations. The sandbox-only bootstrap role uses trust authentication
inside the network-disabled container.

Checks include recorded parent counts (43 setup users, 2 companies, 431 journal
entries, 1016 journal lines, 142 installed modules), no pending module operations,
the demo marker, and every database-backed filestore attachment's checksum.
Cleanup verifies a unique ownership label before removing only the sandbox
container and its newly created directory. Errors retain database diagnostics
in a root-only log without printing record values. Only a successful restore and
cleanup produce a success receipt. This is backup recovery evidence, not a new
ERP runtime/upgrade/PDF/browser acceptance.

Eleven restore-helper regression tests and all fifteen existing backup-helper
tests pass. Docker is unavailable on the authoring laptop; actual VM restore
execution remains pending. Run the pinned helper on stdin with sudo, without
modifying the immutable R13 release or repeating the backup.

## Parent backup restore passed — 4 November 2026, 10:32 UTC

The owner executed pinned helper commit `82d5a71` in Cloud Shell and supplied the
success receipt. PostgreSQL restored the dump with exit-on-error; all five
critical counts matched the recorded parent. All 330 application-data files were
extracted and verified. All 732 database attachment references passed file
existence/checksum checks (multiple attachment records may share the same stored
file). The matching original archive hashes remain recorded above/in verification.json.

The test used network none, did not start or change the live ERP, and removed its
disposable sandbox. This supersedes the pending restore-check status in the
historical preparation sections. The retained private backup is on the same VM;
this receipt does not establish a separate off-host copy or a new ERP deployment.

Next: inspect the large /var and release-directory consumers before targeted
cleanup; retain the verified archive pair and working parent runtime. The new
ERP runtime build, restored-data/owner-access validation, PDF/RTL/browser checks,
reset-baseline pairing and actual cutover remain pending.

## Initial storage cleanup completed

The owner ran journal rotation, archived-journal vacuum to 512M and apt-get clean.
The receipt reports 1.9G archived journals reclaimed; root now reports 29G total,
22G used, 6.6G available, 77% used. No ERP release, database, attachment archive,
Docker image or volume was removed. This one-time vacuum is not a persistent
journal retention policy. Active runtime directories and verified rollback remain.

The next build must use a pristine git archive of a pinned source commit in Cloud
Shell, outside the VM. The maintained multi-stage deploy/Dockerfile assembles the
160-module clean runtime with the verified official source, all thirteen JAKH
addons, native Linux dependencies, Chromium and the bundled RTL compiler. Build
and offline image verification are preparation only; do not run the generic
Compose/init path against the hosted demo. The image still needs a separately
guarded restored/replacement-data rehearsal, owner access and PDF/RTL/browser
acceptance, paired reset baseline and tested cutover/rollback.

Build hardening: deploy/Dockerfile now reserves JAKH UID/GID 101 before apt
installs packages that may allocate service identities. The final runtime UID/GID
and all existing ownership contracts remain 101. All 13 deployment tests pass
with the supported project Python environment; the first run under the system's
older Python failed its unsupported tarfile filter API and was repeated using
the declared Python version. Actual Linux Docker build/run remains pending.

## Candidate image built in Cloud Shell

The owner built source `36777ffb5839f3254752c02eb0160cf897774a8c` using the
reviewed multi-stage Dockerfile for linux/amd64. Build output reports the official
archive passed its checksum, 160 operational modules assembled, 546 optional
modules omitted, and a 158,403,622-byte clean runtime payload. RTL compiler 4.3.0
installation passed. The final image's byte-manifest verification and engine
import passed in a network-disabled container running as UID/GID 101.

Cloud Shell build folder: `/home/jame17291/jakh-demo-build-hP9Ftb`. Tag:
`jakh-demo-candidate:20261104-r16`. Cloud Shell image/index ID:
`sha256:12ff7651a7aef65f016eb4fd2c73452ce920fca6ff224b5dd7f36d0ee30d46d9`.
Platform manifest and image configuration digests are retained separately in
verification.json because Docker engines may report different index/config IDs
when the image is exported/loaded. Preserve the source label and exact archive
checksum at transfer; do not assume the tag alone identifies immutable bytes.

This is an image build/import success, not registry/schema or application
acceptance. Next check dependency consistency, export/checksum the candidate,
then stage it separately for guarded application/data/PDF/RTL/browser rehearsal.
No image was transferred to the live VM and no ERP cutover was performed.

## Dependency check rejected the first image; corrected rebuild pending

The owner ran pip check against the initial candidate. It reported `odoo
20.0.post20261012 requires pypdf, which is not installed`. The shell stopped
before image export. This image must not be promoted despite passing the earlier
byte-manifest/import check. The pip cache warning is incidental; the missing
distribution is the blocking result. No live VM changes occurred.

Inspection of the checksum-verified official archive found Python 3.12 source
requirements select PyPDF2 2.12.1, while setup.py/odoo.egg-info declare pypdf
without that version marker. The maintained JAKH dependency lock now additionally
pins pypdf 6.21.4 and its official universal wheel SHA-256 (source: official PyPI
release metadata, https://pypi.org/pypi/pypdf/6.21.4/json). PyPDF2 and the engine's
normal Python 3.12 backend selection are retained. No vendor metadata is hidden
or edited to silence the error.

The final Docker stage now runs pip check after the full runtime has been copied,
so the engine metadata on PYTHONPATH participates in the build gate. A check
only in the source-builder stage would miss this runtime metadata. Local checks
verified the new wheel hash/version, unchanged PyPDF2 backend selection, native
PDF create/read/merge and reading the merged PDF with the added pypdf package.
All 13 deployment and 10 SDK configuration tests pass. Actual corrected Docker
build and dependency check remain pending in Cloud Shell; rebuild under the new
`jakh-demo-candidate:20261104-r16b` tag, then export/checksum only after it passes.

## Cloud Shell disk exhaustion during corrected build

The owner ran the r16b rebuild from `27cd863`. Installation reached the new pypdf
package, but runtime assembly failed with Errno 28 (No space left on device)
while copying the lean tree into the canonical runtime. The final-stage pip
check, image export and transfer were not reached. This is the Cloud Shell
Docker filesystem, separate from the live ERP VM's reported 6.6G headroom.

The Dockerfile now removes /opt/odoo-source inside the disposable build stage
after both dependency installations, before build_clean_runtime re-extracts the
same checksum-verified archive. That avoids retaining a second 1,343,836,404-byte
full-source extraction during assembly; no maintained source or host directory
is removed. All 13 deployment tests pass. The archive checksum, clean assembly,
final dependency gate and runtime manifest checks remain in force.

Next the operator should remove only the rejected initial candidate tag
`jakh-demo-candidate:20261104-r16` and unused Docker builder cache in Cloud Shell,
then report disk headroom before the retry. Do not prune volumes, remove live VM
images, disable checks, or transfer the rejected first image. Corrected final
dependency consistency and application acceptance are still pending.

## Cloud Shell cleanup passed; retry source pinned

The owner removed the rejected r16 tag/image and pruned unused Cloud Shell
builder cache. Docker reports 5.744GB reclaimed, no remaining build cache,
containers or volumes; one unrelated 332.9MB image remains. df reports 11G free
on the root/build filesystem and 2.4G free on the separate 4.8G /home mount.
These figures describe Cloud Shell, not the hosted ERP VM.

Retry source is `1b03edaee80aa7db52b863d3e6d37b417333cec5`; use a new candidate
tag `jakh-demo-candidate:20261104-r16c` and a new source/output directory. The
source includes both the pypdf consistency correction and reduced peak source
extraction. The build's final dependency gate must pass before runtime verification
and image export. The operator has not run this retry yet.

## r16c baseline build and export passed

The subsequent owner transcript confirms the build from `1b03eda` passed pip
consistency, the 160-module byte manifest and unprivileged engine import. The
445M compressed image export passed gzip validation; exact archive, image and
configuration digests are retained in verification.json. No transfer, data
rehearsal or ERP cutover is established by that transcript. Keep it as a baseline.

The owner then authorized the project overview, guided billing, Finance-configured
WIP draft and PDF evidence improvements. Those later source changes are absent
from r16c. Build a new pinned candidate after the implementation checkpoint; do
not deploy r16c as the latest feature release or reuse the historical R15 cutover.
