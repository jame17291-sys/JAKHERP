# Authorized public R19 rollout and speed checks — 9 November 2026

## Public R19 is live — verified 10 November 2026

The final owner-run publication receipt reports `passed: true`, release
`jakh-demo-20261110-r19`, app `jakh-demo-r19-live`, accepted image
`sha256:68a508aaa469b616a831fa574e37774cf968016e736a6dd9a039695a1461440a`.
Public login and notification websocket passed; Studio and original business
preservation checks passed. Governed PDFs: English 70,941 bytes, Arabic 99,603.
Native warm dashboard median is 173.32 ms versus R14 172.34 ms; this is not a
browser speed or SLA claim. Daily backup restore and the matching nightly golden
restore passed. All three backup/reset/verification timers are active. Website
and OPS remain unchanged; the matched rollback checkpoint is retained.

Archive-first cleanup passed: 20 obsolete folders and 22 stopped historical
containers retired; old private preview retired. Named customer volumes were not
removed. Final owner `df` reports 6.5 GB available, 77% used on the 29 GB root.
The new public review location is https://demo.jakh.net/; retired private preview
URLs are no longer the acceptance target. No passwords were reset or printed.

Full signed-in browser acceptance remains pending; the final receipt explicitly
says `browser_acceptance_completed: false`. This technical demo cutover does not
establish customer/statutory or capacity/SLA acceptance. Private host recovery
controls and state are retained under `.jakh-releases/public-r19-live-1ecde7de5a73`.
Read the sanitized `public-cutover-20261110.json` in the rollout handover.


The owner has already authorized publishing the latest ERP demo to demo.jakh.net.
Do not ask for the same publication approval again. The readability private update
is complete; the actual public rollout still needs to be carried through. The
owner specifically reports slow public-demo speed and requires performance checks
as part of this release. Website R13 and OPS must remain in service.

Accepted candidate: patched R19 image
`sha256:68a508aaa469b616a831fa574e37774cf968016e736a6dd9a039695a1461440a`,
product source e9b54f34f2ae71900acfcbcee1db288a4c756327 plus readability source
2035dec4f0ef2aa418cd2787f602002325f3c17c. Do not rebuild/upload the 445MB base.
The retained private preview is a test configuration (one CPU cap, two workers,
cron disabled, isolated PostgreSQL/Unix socket); its settings are not the final
public runtime configuration. It also contains a preview-only review account
which must not be copied as a new public account.

## Concrete remaining work

1. Compare current public and preview performance, VM CPU/memory/disk and DB
   activity. Inspect actual mounted public gateway, backup and reset identities
   without printing secrets or customer data. `inspect_public_upgrade_readiness.py`
   is an owner-operated, read-only report for this purpose; its tests cover
   redaction, wrong-host rejection and bounded read-only SQL/HTTP behavior.
2. Prepare and rehearse a distinct R19 public release path using the accepted
   image and current public data, preserving original users/credentials, Studio
   records, native financial controls and original SQL role/ownership. The old
   R15 controller is not an R19 cutover controller. Private normalized-role
   restore evidence is not original-role recovery evidence.
3. Take a fresh matched final database/files checkpoint, verify the original
   application's restart and rollback path, then upgrade/switch the demo only.
   Existing customer/OPS/website data and routing must not be replaced.
4. Bind backups and the nightly reset golden copy to the new runtime/data so
   reset cannot restore the old R14 schema. Preserve the original backup/image
   until checks pass; source rollback alone does not roll back the database.
5. Check actual public login, core signed-in workflows, governed English/Arabic
   reports, access boundaries, websocket and response times after switch. A
   technical demo release is not customer/statutory/SLA acceptance.

## Initial measured baseline

Small anonymous GET sample from the agent machine through Cloudflare, 9 Nov:
login TTFB **534–1,356ms**, three concurrent logins **1,107–1,163ms**, no errors.
This includes WAN, TLS and edge overhead; it is not server-only capacity proof.
Two public font assets were served in 1,196–1,429ms and marked edge BYPASS despite
immutable public cache headers. That alone does not establish a cache defect.

The signed-in PUBLIC R14 dashboard refresh returned its native get_data request
HTTP 200 with **2,357ms** response-header timing observed through CDP. No cookies,
request headers, payloads or business record contents were saved. This is one
sample in its existing multi-company owner scope, not a statistical percentile.
Collect server-local and upgraded workflow measurements before asserting cause
or improvement. Do not solve speed by caching private/session/RPC responses,
weakening access rules, or guessing worker counts from an unrelated machine.

Direct agent SSH remains blocked by earlier automatic approval review. VM
inspection and final operations therefore need the owner-run Cloud Shell path.
This is an access limitation, not missing user authorization to publish.

## Owner-run host report at 17:02 UAE, 9 November

The sanitized evidence is in `host-readiness-20261109T130205Z.json`. Two CPUs
were nearly idle; available RAM was about 5.6 GiB. Warm server-local login was
41–66ms public and 25–49ms private; all six concurrent samples returned 200.
There were no active competing DB queries or reported DB deadlocks. This does
not explain the observed signed-in dashboard latency or prove production capacity.

Only 1.57 GiB disk remained, below the existing 3 GiB rehearsal floor. Reclaim
rebuildable build/package cache first and inspect remaining usage; do not delete
rollback images, matched checkpoints, data volumes, logs or customer material.
The active nightly golden remains R14. A new public release must replace that
golden consistently and prove the backup/restore path; active timers alone are
not successful-backup evidence. Do not increase workers to address an unprofiled
dashboard request when this host has only two CPUs.

## Original-role recovery rehearsal prepared 10 November

`rehearse_public_r19_recovery.py` is a distinct recovery stage, not the historical
R15 cutover controller. It briefly stops the original R14 application and its
PostgreSQL, takes matched physical PG/data archives, and restarts the originals
in a finally block. It checks the original launcher's restart guard before the
pause and confirms the original login through the gateway afterward. Reset is
locked for the operation. No external tablespaces or custom PGDATA are accepted.

After restart it uploads each archive to the existing private backup bucket and
reads it back for SHA-256 verification. The same PG image recovers an isolated
physical copy, preserving the original roles, passwords, database owner and ACLs.
The rehearsal compares original catalog/record fingerprints, upgrades that copy
with the accepted patched R19 image and the already-tested scoped module plan,
then compares retained business records, Designer records, manual field identities
and published custom views. The only permitted original-user field backfill is
onboarding tours true to false. No preview-only user is copied into public data.

Successful rehearsal deletes only its labelled sandbox containers, network and
extracted files; matched local/cloud recovery archives and private receipts remain.
A failure retains evidence and stops its owned sandbox DB. It never changes public
routing, public schema or the nightly golden pointer. The transport runs it under
systemd so an SSH disconnect does not stop the operation; progress-output pipe
failure is handled. Local checks: seven recovery-safety/transport tests, twenty existing scoped
R19-plan tests and transport shell syntax pass. Hosted recovery is still pending.

The public launcher/cutover, golden replacement, browser/PDF acceptance and speed
comparison remain dependent release work. Do not announce R19 live after a passing
recovery-only receipt. Broad historical-folder deletion still requires private
archival verification and current mount/reference checks; the 169 MiB interrupted
upload deletion alone does not constitute that broader cleanup.

The new `public_r19_launcher.py` is also prepared, separately from the R15
launcher. It checks the immutable accepted image facts, verifies the clean runtime
files, exact 160-module inventory and all thirteen JAKH versions, original
unprivileged PostgreSQL role/ownership, enrollment marker, owner membership and
native owner roles. It refuses private review/probe accounts and performs only
read-only SQL at startup. Two HTTP workers use the canonical evented entry point;
cron is explicit. Five targeted startup-guard tests pass locally. This guard has
not yet been run on the hosted candidate and is not public-cutover acceptance.

### Hosted attempt at 05:53 UTC / 09:53 UAE, 10 November

The owner ran the e7135ce recovery transport. Checksums passed, but preflight
stopped with TypeError before the demo-pause phase. No backup/upgrade was reached.
The old catch printed only the exception type, so the exact hosted line is not
proven. The Docker-subnet expression was independently reproduced failing on
`IPAM.Config: null`. Null IPAM/config arrays are now normalized; malformed
non-array metadata still blocks. Host route and occupied-subnet refusal remain.

Failure output now contains source basename, line, function, phase and whether
public stop/restart steps were reached. It omits exception values, locals and
source lines. Root-only failure receipts retain the same sanitized summary.
Ten recovery-tool tests pass, including null metadata, redaction and pinned
transport hashes. Hosted confirmation remains pending; do not claim this local
reproduction proves the precise cause of the earlier hosted failure.

### Hosted recovery and preservation stop at 06:02 UTC / 10:02 UAE

The corrected 276457c run passed runtime/subnet preflight, took the matched cold
checkpoint, restarted R14, verified both cloud archives by readback, restored
the original-role physical copy and matched its role/ACL and protected baseline.
The isolated upgrade process completed, then protected-record fingerprints
differed. The run correctly refused acceptance and retained its copy; its DB was
stopped. Token: `a9bf2208e7cd`. No public schema upgrade or cutover occurred.

The next tool `inspect_public_r19_records.py` recovers only PostgreSQL from the
verified retained archive into a temporary network-less comparison instance and
checks its original baseline. It briefly starts only the exact labelled failed
sandbox DB for read-only queries, then returns it to stopped state. It prints
only changed table/column names and row counts. Original values, identities and
field hashes remain private. The temporary comparison copy is removed in a
finally block. No guard override, extra public checkpoint, public service stop,
role normalization or second upgrade is performed. Four targeted tests pass,
including identifier/mount safety, value-free summaries and transport pins.

The first recovery check includes write_date/write_uid in its fingerprints; the
earlier normalized-role R19 rehearsal excluded those audit columns. This is a
possible explanation, not permission to ignore them. Inspect the actual
field-level evidence before accepting an expected migration or correcting a bug.

### Field comparison at 06:29 UTC / 10:29 UAE

The successful read-only review identifies only write_date/write_uid changes:
43 original users, one company, two partners, 431 journal entries and 52 PO lines.
No rows were added/removed and no other original protected column differed; the
other sixteen protected tables matched exactly. See the aggregate receipt in
`record-review-20261110T062905Z.json`. Credentials and original financial values
are included in the compared columns; tour_enabled is separately checked.
These are native upgrade audit stamps, not accounting postings. Preserve the
new audit fields rather than falsifying them to match pre-upgrade metadata.

`verify_public_r19_candidate.py` requires a fresh read-only re-comparison of
this exact token and its exact field/count summary. Any other table, field,
added/deleted row, count, archive or token refuses acceptance. No generic audit
column exclusion or silent business-field allowance is introduced. It then
checks installed versions, Studio manual fields/published view contents, the
new R19 startup guard with the original role/owner, two-worker HTTP/evented
readiness, five native owner forms and governed English/Arabic PDFs. Temporary
report creation rolls back. Dashboard timings use the original owner and all
retained companies, one warmup and three shared-process ORM reads on each source;
they are neither browser timings nor a capacity test. Password sign-in/browser
acceptance remain distinct. No public stop, upgrade, reset or routing change
occurs in this stage. Temporary readiness app/PDF containers are removed and the
failed-copy PG returns to stopped state; the matched checkpoint remains.

Five candidate-check tests, four record-review tests and five startup-guard tests
pass locally. Hosted confirmation is pending. The transport pins all seven
source/security inputs, uses the per-checkpoint review lock and runs under
systemd. No live R19 publication is claimed by these preparation checks.

The native timing regression screen blocks a candidate median above its paired
R14 baseline plus the greater of 250ms or 50%, using three warm reads each. This
is a conservative engineering comparison, not a browser latency or SLA promise.
Timings are saved privately before that check so a failed budget is inspectable.

### Candidate invocation at 06:47 UTC / 10:47 UAE

The 23b6075 hosted check repeated and matched the exact reviewed record audit
differences, then failed invoking the new guard. HTTP, forms, PDFs and timings
were not reached. No structured PROMOTION_START_REFUSED line was present in the
private command log; public services stayed running.

A transport permission defect is reproduced locally: git archive extraction
under the remote umask 077 yields a 0600 launcher owned by the transport user.
Binding that source directly does not make it readable by container UID101.
The checker now copies the exact pinned source bytes into its private control
directory, sets UID/GID101 and mode0400, hashes that actual copy and binds it
read-only. The original source and private configurations are unchanged.

The guard command wrapper can now forward only literal Hold messages present
in the pinned guard or a finite exception-class list; arbitrary log/record
values are never forwarded. A known launcher permission error receives a fixed
category. Seven candidate tests pass, including the 0600-source/0400-copy
ownership regression and diagnostic redaction. Hosted confirmation remains
pending; retry only the candidate check on the retained copy, not recovery or
the native schema upgrade.


## 10 November: hosted candidate passed; actual publication controller prepared

The owner supplied successful `f4e9380` candidate output (sanitized receipt:
`candidate-readiness-20261110.json`). Original SQL role, owner, startup guard,
five native forms, governed English/Arabic PDFs and custom-field/view preservation
passed. Warm native dashboard medians were R14 172.34 ms and R19 174.31 ms.
These are bounded server checks, not signed-in browser or capacity/SLA acceptance.
Public R19 publication has **not** yet been evidenced.

`run_public_r19_publish.sh FULL_COMMIT` packages eleven checksum-pinned files and
runs `publish_public_r19.py publish` under systemd on the exact VM. This is an
actual authorized publication job, not another rehearsal. It backs up and reads
back immutable R14/R19/PostgreSQL images and private launch controls before
maintenance. It then pauses only public ERP/PDF, takes and cloud-verifies a fresh
cold PostgreSQL/files pair, upgrades the original public volumes with the accepted
image, and tests preserved original values, custom stored fields/views, bounded
native audit backfills, owner forms, HTTP/evented, PDF authentication and timing.
Sample refinement uses only the marked sample company; it keeps existing tasks,
users and financial facts. The private review account is never copied live.

The job creates a matching R19 nightly golden copy, restores it on the disposable
original-role environment and checks its startup guard, then performs daily cloud
backup/restore. It attaches the public alias last and reloads the unchanged nginx
configuration to refresh Docker DNS. Website/OPS identities are checked and their
containers remain running. Original active timers resume; new app/PDF restart
policies and container log limits are explicit. Public result remains
`browser_acceptance_completed=false` until actual browser checks are recorded.

Failure before commit removes only this job's identified candidate containers,
retains failed-candidate state, physically restores the matched original pair
when the database changed, restores backup helper/golden pointer and starts R14.
It does not downgrade an upgraded database in place. The exact root printed as
`release journal` contains `state.private.json` and recovery files. If the SSH
viewer disconnects, do not start a second publication: the systemd unit continues.
Use `systemctl status UNIT --no-pager` or its journal to inspect the existing job.
For an interrupted uncommitted job, run the printed tools controller with
`rollback --work public-r19-live-HEX12`; a committed release refuses this rollback.
A future live-data rollback requires fresh review to retain later user writes.

After commit, `cleanup_public_history.py` privately archives, uploads and verifies
eligible old demo controls/container logs and cold preview/verification copies
before removing them. All remaining mounts, service/config references, active
services, named volumes and R14 fast rollback remain protected. The redundant
445 MB base-image transfer is removed only after verified offsite storage.
Unreferenced retired images and known empty test networks are eligible; OPS,
customer data and current logs are outside this cleanup. Cleanup failure retains
material and reports a warning; it never rolls back committed R19. The controller
supports `cleanup --work public-r19-live-HEX12` for a reviewed retry. Cloud recovery
archives contain secrets/data and must remain private; none belong in GitHub.


## GitHub run 42781564700: onboarding version assertion

The authenticated run summary showed five successful jobs, including native
regression. Customer onboarding ran for 5m59s and failed in its runtime version
assertion: actual `jakh_operations` 20.0.6.20.0, expected 20.0.6.19.0. This run
was not refused for a minutes quota or account lockout. Remaining account billing
allowance has not been verified; the owner's conditional repository relocation
has not been applied on the basis of this assertion failure.

The fresh-customer checker now compares every maintained addon version with the
exact checkout used to build the candidate image. The historical pinned R17
builder retains its original source/version expectations. Runtime closure,
engine/PDF versions, pip checks and mismatch rejection remain enforced. Portable
regressions cover source-version advancement and missing manifest refusal. Full
fresh-customer Docker acceptance still requires the next Linux CI run; local
portable tests are not that acceptance. The running VM publication job uses its
already packaged immutable source and is unaffected by this CI-only fix.
