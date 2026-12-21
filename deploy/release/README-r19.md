# R19 ERP candidate and private-preview continuation

Latest product correction: [9 November readability patch](../../handover/readability-2026-11-09/README.md).
The hosted private correction is confirmed by the owner saved passed receipt,
running derived image and authenticated overview. All 13 patch hashes match Git.
Full browser/PDF acceptance and public replacement remain pending. Do not rebuild/recreate the preview or
confuse the original R19 image with the later presentation patch. Public remains r14.


## Current status — private preview passed and retained

Owner receipt: **9 November 2026, 10:35:58 UTC** (14:35 UAE), transport
`f8286cabbb9321487d574b220f4cfe18fff26f05`. The review copy is running; do not
rebuild, retransfer or rerun preview creation. Public ERP remains r14.

VM checks passed: 160 modules; 20 protected tables reconciled (19 unchanged,
only the exact two-user tour-flag backfill); unchanged users/credentials/marker
and source archives; owner groups/five forms; app and gateway login 200; evented
ready after 3 probes/5.57s; unauthenticated PDF requests 403; English and Arabic
governed reports rendered (70,974 and 99,640 bytes). Original SQL ACLs, actual
owner-password/browser workflows and visual PDFs are not accepted by these checks.

Active preview token `11930ae619fb4154ae0a75420ac10bcd`; private gateway
`<private-ip>:8080`, internal subnet `<private-subnet>`, no published ports. Snapshot
is the fixed 06:22 UTC matched backup, not a fresh final cutover backup. Data is
operator-home-relative `.jakh-releases/demo-20261109-r19-preparation/r19-rehearsal-lpm4wzn0`;
tools are `.jakh-releases/r19-rehearsal-tools-08H8XH/deploy/release/`.

The owner has now created the SSH forward from Cloud Shell 8819 to that private
address. The in-app browser independently reached the branded JAKH login page
via [Cloud Shell Web Preview](https://docs.cloud.google.com/shell/docs/using-web-preview).
The owner has signed in with the private review account; authenticated checks
and findings are recorded in the latest section below. Do not recreate
the preview or duplicate the active local forward. Review edits
are disposable and are not merged into live ERP. Keep the copy running through
review; its root-only private-preview receipt contains the exact stop action.
Before public replacement, complete owner/browser/visual PDF checks, original
SQL owner/ACL recovery, a fresh matched checkpoint and review of the old r14
nightly reset baseline. Website/OPS releases were unchanged.

The sections below preserve dated build/test history, including earlier failures
and their reproduced fixes. Historical build/start instructions are not the
next action for this already-running preview.

## Historical build/export procedure (completed)

Source: `e9b54f34f2ae71900acfcbcee1db288a4c756327`.
All six [acceptance jobs passed](https://github.com/JameelKhab/JAKH/actions/runs/41993769501),
including fresh enrollment, owner access, isolation and a matched database/files
restore with recovered owner sign-in. CRM and ERP images were built from source
extracted with private permissions. R17/R18 predate the complete packaging fixes
and are superseded. The hosted ERP is still r14 at the last operator observation.

The owner can run the following in Cloud Shell.
It does not change a VM, database, route or live service. It uses a new tag and
work folder and refuses an existing candidate tag. Docker build storage needs at
least 8 GiB free and export storage at least 1 GiB; the helper checks both.

```sh
(
  set -e
  umask 077
  cd "$HOME/jakh-publish-dcwaWA/source"
  git fetch origin main
  JAKH_R19_TOOLS=$(mktemp -d "$HOME/jakh-r19-tools-XXXXXX")
  git show ebc4cf40eac6b17acb253d422a49277713fd251a:deploy/release/build_demo_candidate.py > "$JAKH_R19_TOOLS/build_demo_candidate.py"
  git show ebc4cf40eac6b17acb253d422a49277713fd251a:deploy/release/build_demo_candidate_r19.py > "$JAKH_R19_TOOLS/build_demo_candidate_r19.py"
  printf '%s  %s\n' '8793c4ce5b0b2cc309bfa72370768e8f28d0768ac7bf5216d73bc94ff31a4986' "$JAKH_R19_TOOLS/build_demo_candidate.py" '133d8017f15d8135141204ce0fad5e0bc9b8d165a5f3888161990b9654a1f348' "$JAKH_R19_TOOLS/build_demo_candidate_r19.py" | sha256sum --check -
  python3 -B "$JAKH_R19_TOOLS/build_demo_candidate_r19.py" --checkout "$PWD" --work-parent "$HOME"
)
```

The receipt must show `candidate-export-verified`, source `e9b54f3`, tag
`jakh-demo-candidate:20261105-r19`, immutable image identity and archive SHA-256.
The checks run as UID/GID 101 without networking: pip dependencies, byte manifest,
160 included modules, engine/PDF imports and the four reviewed addon versions.
The gzip export is verified and published without overwriting an archive.
Keep the complete receipt and archive, together with the retained r16c baseline.

After export, transfer to a new VM release folder and rehearse the existing demo's
matched parent database/files on an isolated copy, including module upgrade,
owner access, browser workflows, PDF output and rollback. Fresh-customer CI is
not evidence that a populated demo upgrade or Cloudflare cutover has happened.
Do not reuse historical launcher/image facts as if they describe R19. Keep the
verified parent backup and working rollback image until VM acceptance passes.

For a real customer, follow `deploy/CUSTOMER-ONBOARDING.md`: their own hosting,
reviewed release facts, fresh enrollment, private owner access, implementation
configuration and actual customer acceptance remain required.

## Owner build/export receipt received 5 November 2026

The owner completed the Cloud Shell build from the pinned source above. The
receipt reports image
`sha256:45271849babf30fbf8a954c083628068b5b9c14f138f438ebfd738b3f2620140`
and a 465,908,414-byte archive with SHA-256
`c80e5ed064a0e267c46ec5ca57283dd9bb2607dda34201475c0360c1be6517f1`.
The sanitized owner-reported receipt is retained in
`handover/customer-readiness-2026-11-05/r19-build-receipt.json`.
The subsequent owner-pasted transfer output confirms VM SHA-256 verification
in `.jakh-releases/demo-r19-transfer-dqq2iT` under the operator home. The VM
reported 5.3G free at transfer. The subsequent image import is recorded below.
Isolated populated-demo upgrade and live cutover remain pending; the build receipt
says `deployed: false`.

On 9 November the owner supplied VM `docker load` output with the exact R19
image ID above. The image was exported by immutable ID, so the archive does not
retain the Cloud Shell tag; verification and subsequent guarded operations must
use the ID directly or explicitly check a newly assigned tag. No rebuild/re-upload
is needed. The next owner receipt confirms the exact image via inspect (1,909,334,753
bytes), r14 still serving, OPS/website/gateway healthy and 3.9G free. The fresh matched
backup is recorded below; populated-demo rehearsal and cutover remain pending.

## Fresh R19 backup preparation, 9 November 2026

The earlier verified parent snapshot is dated 4 November and must not be treated
as a current cutover backup. The reviewed `demo_upgrade_backup.py` now accepts
`--preparation demo-20261109-r19-preparation`, retaining its original default for
historical verification. This is a bounded folder name, not a filesystem path.
No earlier archive or intent is overwritten. Its 19 targeted guard tests pass,
including release-specific target isolation and preservation of the older archive.

The next owner-operated action is `backup` with this preparation name and the
existing R13 library root. Before a brief demo-only stop it checks the running
r14 identity, marked database, pending operations, scheduled reset/backup state,
disk headroom, and the original launcher's restart guard. It holds the reset lock,
checks for remaining database clients and always attempts to restart r14 after
a stop attempt. Dumps are catalogued with the running PostgreSQL container's
client, never with the ERP image. Files and the enrollment marker are checked.
The backup/intent and counts remain private on the VM. This step does not upgrade
modules, seed/reset data, or replace website, OPS, gateway, or the demo image.

A successful backup receipt establishes archive validation only. The isolated
restore/upgrade, attachment/permission reconciliation, owner/browser/PDF checks
and recovery rehearsal must still pass before any live cutover.

### Fresh backup receipt received

At 06:22 UTC (10:22 UAE) on 9 November, the owner supplied a successful
`matched-parent-backup` receipt. The r14 ERP restarted after a 113.6-second
pause; `erp_upgraded` and `website_changed` are false. The private backup is in
the R19 preparation folder above: 14,852,833-byte database dump, 78,233,600-byte
data archive, 18,076 dump entries, 327 files, 322 filestore files and the matching
enrollment marker. Hashes and sanitized evidence are retained in the R19 receipt.

Next is `demo_restore_check.py --snapshot r19-20261109`. The explicit snapshot
selector pins these new hashes and 327-file expectation without weakening the
older 4 November snapshot checks. It reads the stopped parent's private table
inventory, requires every restored public table and row count to match, checks
the demonstration flag/pending modules and hashes every referenced attachment.
An independent, resource-limited PostgreSQL container has no networking, no
published ports and no live data volumes mounted. Only its labelled sandbox is
removed; original backups remain read-only and are rehashed after verification.
17 targeted tests passed before the owner ran it. The subsequent VM result
is recorded below. It deliberately restores without database ownership/ACLs, so
permission/owner-login recovery and the actual R19 upgrade remain later gates.

## Restore passed; actual R19 copy-upgrade rehearsal is next

At 06:29 UTC (10:29 UAE) on 9 November the owner supplied a passed
`parent-backup-restore-check` for `r19-20261109`: 823 public-table row counts
match, all 732 database attachment references pass checksum verification, 327
archive files were restored, source archives are unchanged and the sandbox was
removed. The retained data has 43 users, two companies, 431 journal entries,
1,016 journal lines and 142 installed modules. No app was started or upgraded.

The next operator tool is `demo_r19_rehearsal.py`, shipped with its hash-pinned
`demo_restore_check.py` companion. It uses only the pinned fresh backup, exact
R19 image and a new labelled sandbox. It checks 3 GiB free before creation.
The clone database and unprivileged application communicate over a private Unix
socket with `--network none` and no published port, live volume, cron, gateway or
production configuration. The original restored enrollment marker stays unchanged.
Sandbox DB grants/ownership are deliberately normalized to its new restricted
application role; this does not prove recovery of the original SQL ACLs.

After validating the restore again it refuses installed modules absent from the
reviewed R19 inventory; it never silently uninstalls them. It upgrades installed
modules and installs only missing modules in that inventory, without demo data.
It checks all installed JAKH versions, financial/project/sales/stock/customer and
custom-screen/form records using original-column fingerprints (excluding audit
write timestamps/actor), retained password hashes and the authentic marker.
It compiles five forms using the retained owner's permissions and starts a
network-less HTTP login-page smoke test. Credentials, full logs and data-change
diagnostics remain private. Long operations emit safe 20-second heartbeats.
Only its token-labelled containers and temporary copy are removed.

108 demo-tool regression tests passed, including 11 runner guard tests. The actual
fingerprint SQL also passed on a newly created, Unix-socket-only PostgreSQL 16
fixture: added columns and audit timestamps did not change it; a changed business
amount did. The fixture was removed. Tooling checks were completed before VM execution; the first owner attempt
is recorded below. Do not call it an accepted R19 upgrade yet.
A successful runner receipt still leaves real owner-password sign-in, browser
workflow/PDF checks and populated recovery/cutover acceptance as explicit gates.

### First R19 copy upgrade stopped; diagnosis pending

The owner ran the pinned `f46bd5e` rehearsal. It restored the matched backup and
started the copy's upgrade, then stopped after about 100 seconds with a failed
operation. This is a failed rehearsal, not an accepted ERP release. No live
cutover code ran. The private log token is
`a79164cd8076411ba7bfcc1f978c3184`; the original backup remains the source.
Do not rebuild, retry the same mutation or weaken guards before diagnosis.

Next is `inspect_demo_rehearsal.py --token <that token>`, a read-only log and
container-status diagnostic. It emits only allowlisted exception classes, bounded
source-code locations, XML IDs, quoted database/model identifiers and signals.
Raw lines, exception arguments, SQL parameters and XML record values stay private.
It checks only the fixed preparation directory and an exact 32-hex token, and
requires an ordinary root-owned private log on the recorded VM. Six privacy and
refusal tests pass. The cause remains unknown until the owner supplies its JSON.

### Diagnostic returned; scoped-upgrade correction ready

SSH succeeded on the next attempt. The owner diagnostic shows ParseError while
loading native `stock_move_views.xml:4`, with KeyError at
`ir_access.py:383` in `groups_satisfying`. r14, OPS, website and gateway were all
running. This is distinct from the earlier transient SSH closure.

The broad rehearsal command `-u all` was inappropriate for this same-engine
maintenance release: native stock XML reload happens before JAKH's added stock
fields are registered, while stored JAKH access domains refer to those fields.
On separate new native restore fixtures, `-u all` reproduces KeyError on
`jakh_material_request_id` (exit 255, 18.3 seconds); the targeted JAKH addon update
passes (exit 0, 13.6 seconds). The retained synthetic backup stayed unchanged;
only new fixture clusters were used and both were stopped/removed.

The corrected `demo_r19_rehearsal.py` updates the existing maintained JAKH addon
set and installs only missing reviewed runtime modules. It compares the installed
native module versions to the immutable candidate's normalized manifests and
refuses a native-version change requiring a separate core migration plan. This
matches the targeted update approach already used by the native regression job.
It never disables access rules, bypasses view validation, changes enrollment or
resets credentials. Before any new sandbox is created it requires the old private
VM log to contain the exact reproduced KeyError/stock-view/access-group signature;
if the original error is different it stops instead of applying a guessed fix.

118 demo-tool tests pass. The candidate runtime inventory/version probe also ran
against the reviewed native runtime: all 160 module versions normalize correctly,
including all 13 JAKH addons. Native fixture proof is summarized in the sanitized
R19 receipt. The R19 image itself is unchanged: no rebuild or transfer is needed.
The corrected runner still needs actual VM acceptance on the populated backup,
and owner-password/browser/PDF/recovery/cutover gates remain pending.

The owner transport is `run_demo_r19_rehearsal.sh <full-reviewed-source-commit>`.
It builds only the two-file tool archive, checks both payload hashes on the VM
before sudo, uses a new tools directory and calls only the copy-only runner.
A full immutable Git source commit is mandatory. The pinned R19 image is not
rebuilt, re-exported, loaded again or retagged. The transport passes the bundle on
a separate stdin redirect so authentication cannot consume the helper source.

### Corrected attempt: candidate inventory probe failed before upgrade

The owner ran `98e2b7e`. The prior log passed the exact reproduced failure-signature
guard. After restoring/validating the copy, the candidate module-inventory/version
probe (`docker run --rm`) failed. The actual upgrade phase did not start. Its
private diagnostic token is `3e0e3d13869e4907b32290a72e5d5e98`. Do not rebuild or
retry before inspecting this new error.

`inspect_demo_rehearsal.py` now accepts an explicit bounded `--kind` (`upgrade`,
`rehearsal-error`, `forms`) and also recognizes bare StopIteration/NameError lines
and standard-library source frames. Unknown kinds/traversal are refused before
filesystem or Docker access. Eight diagnostic privacy/refusal tests pass. The
next owner command uses `--kind rehearsal-error` for this token; it still reads
only the fixed private log and current live-container status.

### Inventory failure diagnosed: writable temporary directory missing

The owner's new filtered diagnostic confirms FileNotFoundError in Python's
`tempfile._get_default_tempdir`, reached during native framework configuration
initialization. The inventory container's read-only filesystem had no writable
temporary directory. All four live services were still running.

The probe now receives only a bounded 64 MiB `/tmp` tmpfs (noexec/nosuid), retains
read-only root, UID101, no network, no capabilities and no live mounts. The check
runs before a database sandbox is created; failure preserves a private diagnostic
and stops without a restore attempt. All 160 versions and the JAKH subset must
be returned completely. The transport checksum was updated. 123 demo-tool tests
pass, including a preflight-failure test proving no database work directory is
created. Workflow YAML and embedded Python parse successfully.

The customer-container CI job now runs the identical inventory probe on its real
Linux image, with a negative control that omits tmpfs and must reproduce
FileNotFoundError, followed by the corrected positive probe. Wait for that
regression before another VM retry. This changes tooling/workflow only; product
image inputs, the pinned R19 image and live services are unchanged.

### Read-only runtime regression passed on Linux

The new container regression step at source `729b273c2ae594fa1821e406d671851c5db64b5e`
passed in [run 42579628459](https://github.com/JameelKhab/JAKH/actions/runs/42579628459).
The negative control reproduced FileNotFoundError without writable temporary
storage. The corrected UID101/read-only/network-none container returned all 160
module versions and 13 JAKH addons using the bounded tmpfs. The broader CI run
was still in progress at this checkpoint; this is the specific probe step's
acceptance, not a claim that every job has finished or a VM upgrade occurred.

A separate new native restore fixture also passed targeted JAKH update and the
retained-owner group/five-form-check payload. Its database and server were removed;
no retained native customer database was modified. This does not prove the real
owner's password, browser workflows or governed PDFs on the VM.

The next owner action is the immutable transport from `729b273` with that same
full source commit argument. The archive/image and fresh backup are retained;
there is no rebuild, transfer or live-service replacement in this step.

### Tmpfs-corrected VM attempt reached protected-data review

The owner ran `729b273`. Runtime inventory preflight and the restored copy's
validation passed. The upgrade operation emitted progress through 100 seconds
and returned zero (the data-review branch is after `logged` completes), but
existing-table/credential fingerprints differed. The runner stopped before
native owner forms and login-page checks. This is not full upgrade acceptance.

The next read-only owner action is to read only the tool-generated
`data-review-*.private.json` files in this R19 preparation directory. Their
known schema contains `changed_tables` and `credentials_changed`, never row
values or passwords. Table names/that flag are not yet known. The guard remains
in force; expected module seeds/backfills must be distinguished from unintended
data changes with specific evidence before any acceptance or retry.

### Protected-user review: scope narrowed, exact migration rule tested

The owner read review token `8b132ef2a78149ac8f6e13bc46947974`: only `res_users`
changed and `credentials_changed` is false. The original report contains no
column details, so the change is not assumed harmless.

The source's existing branding 20.0.1.12.0 migration executes exactly
`UPDATE res_users SET tour_enabled = FALSE WHERE tour_enabled`. This disables
obsolete native tours in favor of JAKH documentation; it does not change access.
The next runner can recognize only this exact transform when installed branding
is older than 20.0.1.12.0 and the candidate crosses that boundary. It computes a
read-only expected projection before upgrade, then requires the full original
user-column/row fingerprint to match that projection and passwords to remain
unchanged. Null tour flags stay null. Added/deleted users and changes to any
other original field cannot match. No general res_users exception was added.

If it matches, the receipt records the reviewed migration and affected-row count;
that table is reconciled, not falsely counted as unchanged. Otherwise the guard
still stops and its private JSON adds field-name/count diagnostics (including
added/removed users), never original values, names or credential hashes. The
source SQL itself is pinned by a regression assertion. 127 demo-tool tests pass.
A newly created PostgreSQL 16 fixture verified the projection and null semantics,
and rejected login, active, MFA and extra null-to-false changes. It was removed.
The VM's exact difference still needs confirmation by that guarded comparison.

Separately, [run 42579628459](https://github.com/JameelKhab/JAKH/actions/runs/42579628459)
completed all six jobs successfully on `729b273`; the exact UI-migration guard
refinement above is tested locally and remains pending VM rehearsal. Product
image inputs and the loaded R19 image are unchanged; no rebuild is needed.


### Populated-copy rehearsal passed on the VM — 9 November, 08:04 UTC

The owner ran transport `92ab7e283933c600ee1798e4390f49e348ee92ee` successfully.
All 160 modules are installed, including all 13 maintained JAKH addons. All 20
protected tables reconcile: 19 stayed unchanged and the exact reviewed tour
migration changed two existing tour flags only. No users were added/removed;
credentials, the original enrollment marker and source archives stayed unchanged.
The retained owner identity/groups and five native forms passed; login returned
HTTP 200. The sandbox was removed; live services and routes stayed unchanged.

This accepts the technical copy-upgrade, not live cutover or the existing owner's
password. Original database ownership/ACL recovery is not proved by a normalized
sandbox role. Browser workflows and visual PDF acceptance are still outstanding.

### Next prepared owner step: private browser preview

`run_demo_r19_preview.sh FULL_REVIEWED_COMMIT` transports hash-pinned helpers and
the reviewed PDF seccomp profile. It reuses the loaded R19 image and matched
backup, runs the same guarded upgrade on a NEW copy, then retains that copy.
The normal `run_demo_r19_rehearsal.sh` still cleans its disconnected sandbox.
No ERP rebuild/re-upload, password reset, live mount, live routing, public port,
host-security relaxation or scheduled business job is involved.

The preview app uses two native workers and the canonical executable (including
its evented listener); its PDF renderer keeps UID101, sandbox, AppArmor and
reviewed seccomp. A new internal-only Docker network contains only this copy's
app, PDF service and private gateway. PostgreSQL remains network-less via a
private Unix socket. The gateway blocks database-management routes. Automated
checks require login HTTP 200, evented listener, unauthenticated PDF denial and
real governed English/Arabic PDF bytes. Failures clean only token-labelled owned
resources; diagnostics stay private. Existing private previews block a second
start rather than silently replacing a review session.

On success, paste the result. Run its `cloud_shell_tunnel` command in Cloud
Shell, then open Web Preview on port 8819 (or `https://8819-$WEB_HOST`). Cloud
Shell requires your Google account for that HTTPS preview. Sign in using your
existing ERP owner credentials; never paste them into chat. This is a disposable
copy: review edits will not be copied to live ERP. Review dashboards, project
workspace, customer-to-cash, procurement, stock, approvals, WIP draft policy,
Designer customizations, documentation, Arabic/RTL and downloaded report layout.
Automated PDF bytes are not visual PDF acceptance. A root-only receipt records
the preview token and exact cleanup identity. After review, its `stop_command`
may be run on the VM to remove only this copy; retain anything needed beforehand.

VM private-preview execution remains pending. Before public replacement: prove
original owner/ACL recovery, collect browser/PDF acceptance, take another fresh
matched backup and review the legacy r14 demo-reset/baseline schedule. The
website and OPS retain their current releases. Future session-limit, fleet-update
and monitored backup-service requirements are separate unfinished work.

### Preview image identity correction (before any VM preview execution)

The full CI run `42586403872` passed source checks, native ERP regression,
CRM, website/gateway and PDF service. Its real customer journey step passed fresh
provisioning, owner login and backup/restore. The newly added private-gateway
step then stopped at the image assertion: its initial pin had been copied from
a synthetic gateway test fixture, not an observed host image. No private gateway
container was launched and no VM state changed.

The preview now uses the official NGINX 1.30.6 Alpine Linux/amd64 manifest
`sha256:bb8f722b4be005fcd7827816a136ab779fd40185d85b5171be915cc7fc0575c7`,
verified against the official registry and image config
`sha256:1390db6b01a8b0c865b157c7f036b0772534418b1701f598737de546d208b6e4`.
It pulls this small preview image by immutable manifest only if absent. The
existing live gateway is neither retagged nor replaced. See the
[official image source](https://hub.docker.com/_/nginx). The ERP image stays pinned
and does not need another build/transfer.

137 local demo-tool tests pass. A focused manual Linux workflow,
`.github/workflows/r19-preview.yml`, tests the corrected private gateway with
synthetic HTTP/evented workers, UID101, read-only roots, an internal network and
no published ports. It avoids repeating the already passed unchanged native ERP
and customer journey tests for an image-pin-only correction. Its execution is
pending at this checkpoint. The normal full quality workflow retains the new
private gateway regression for future complete runs.

### Corrected private gateway accepted on Linux

Focused [run 42589049505](https://github.com/JameelKhab/JAKH/actions/runs/42589049505)
on `25e5dc6400dfad99cf9cf9942c2e191598efcd52` passed 32 release-guard tests and
the real NGINX proxy regression: internal network, no published ports, UID101,
read-only root, login HTTP 200, database-management HTTP 403 and evented websocket
HTTP 101. Local demo-tool suite: 137 passed. This is combined with the passed
native/source/CRM/website/PDF jobs and real customer journey step of full run
`42586403872`; that full run itself is accurately retained as failed at the
superseded gateway assertion, not relabelled successful.

The next owner transport is `run_demo_r19_preview.sh` from the full immutable
source `25e5dc6400dfad99cf9cf9942c2e191598efcd52`. VM preview execution, actual owner
password sign-in, browser workflows/visual report review and original SQL ACL
recovery remain pending. Live demo is still r14; no cutover has occurred.

### Owner VM preview stopped at image inspection

The owner ran the corrected `25e5dc6` transport. All four payload checksums
passed and the known prior upgrade failure matched. It then stopped with
`Sandbox command failed: docker image inspect`, before the runtime-inventory
phase and before creating a database sandbox. The terse failure does not say
which of R19, PostgreSQL or the private gateway image inspections failed, or
whether the daemon itself returned an error. No preview/cutover was established.
Next is a read-only owner diagnostic of those three immutable IDs, current
container status/free space and the already transferred archive's presence.
Do not rebuild, re-upload, prune images or restart services based on a guess.

### Read-only owner diagnostic and store-independent gateway correction

Owner output confirms R19 and PostgreSQL are present (linux/amd64), existing
live services run, the candidate archive remains (445M) and root has 3.6G free.
Only inspection by the gateway configuration digest `1390db6...` says no image.
The gateway repository reference and VM Docker storage backend were not queried.

The prior helper assumed config IDs work as image lookups everywhere. As the
[containerd runtime documentation](https://github.com/containerd/nerdctl/blob/main/docs/command-reference.md)
explains, containerd uses target manifest/index IDs while the classic Docker
store uses config IDs. The observed failure is consistent with that mismatch;
it is not evidence that the ERP needs another build or transfer.

The corrected helper inspects AND runs the exact same immutable official NGINX
repository manifest reference. It verifies its RepoDigest, linux/amd64 and one
of the two already verified manifest/config identities; it does not substitute
a floating tag. It pulls that reference only if it is not present. The receipt
will include the resolved gateway identity. A focused Linux matrix now tests
classic and containerd and reproduces the old config-ID failure as a negative
control on containerd. Storage selection/restarts occur only on disposable CI
runners; the VM helper never edits/restarts Docker. 138 local demo-tool tests
pass; matrix acceptance is pending at this checkpoint.

### Docker-store matrix passed; updated owner retry ready

[Run 42591791455](https://github.com/JameelKhab/JAKH/actions/runs/42591791455) on
`dbab48db33b4714b75ea38e4d0d0179103927b8d` passed classic and containerd.
Each ran 33 release-guard tests. The old config-ID lookup succeeds on classic
but reproduces “no such image” on containerd; the same immutable repository
reference resolves on both, to the expected config/manifest identity respectively.
Both actual NGINX regressions passed UID101/read-only/internal networking, zero
published ports, login 200, blocked database-management 403 and websocket 101.

The updated owner preview transport is from that full source commit. It reuses
R19 and the existing backup/archive. No VM daemon configuration, storage backend,
live container or route is changed. VM retry, retained-owner password login,
browser/visual PDF checks and original SQL ACL recovery remain pending.

### VM retry passed application gates; private network creation stopped

Owner run `dbab48d` passed all four payload checksums, image/runtime preflight,
parent-copy restore, targeted copy-upgrade and retained-owner form compilation.
During preview preparation, `docker network create` failed, before the app HTTP
server was started. Token `fb8747bd63a34bcd8515b50c884568dc` identifies its retained
root-only `rehearsal-error-<token>.private.log`. By the source exception handler,
this file contains stderr of the failed Docker network command only, not the
separate native upgrade/forms logs. The actual reason has not been returned.

Next: owner reads this exact network error and existing network/subnet inventory.
No ERP rebuild/upload or repeat upgrade is justified. Do not prune networks,
restart Docker or change daemon address pools based on a guess. This is not
browser/PDF acceptance and no live cutover was performed.

### Confirmed network cause and explicit subnet fix

Owner returned the exact Docker error: automatic address pools are fully
subnetted. Its network inventory covers the default allocation ranges. This
failure is separate from disk capacity. No network has been pruned.

The new preview network explicitly uses `<private-subnet>`, which is absent from the
reported Docker subnet inventory. Before restoring/upgrading a copy, the helper
reads all current Docker subnets AND non-default IPv4 host routes and refuses
any overlap, including a wider VPC/VPN route. It checks again immediately before
creation. Docker also refuses racing overlaps. The resulting network must be
new, empty, internal and match the exact requested subnet; no ports are published.
See [Docker's explicit subnet option](https://docs.docker.com/reference/cli/docker/network/create/).
No VM Docker configuration/restart, automatic pruning or live network change is
part of the fix. Host-route safety still needs the VM's actual preflight result.

141 local demo-tool tests pass, including broad/subnet/host-route collision
refusal before mutation. The two-backend Linux matrix now gives each disposable
runner exactly one automatic pool, consumes it, requires the SAME automatic-pool
failure as the VM, then creates/tests the explicit-subnet gateway. This changes
only disposable CI daemon settings. Matrix acceptance is pending here.

### Exhausted-pool reproduction and explicit-subnet fix accepted on Linux

[Run 42597430882](https://github.com/JameelKhab/JAKH/actions/runs/42597430882) on
`769a82fbe5a6dba347357a963e5640718db606ac` passed classic and containerd. Each
ran 36 release-guard tests, consumed the disposable automatic pool and reproduced
the exact VM pool-exhaustion error, then created the explicit `<private-subnet>`
internal network and passed actual private gateway 200/403/101, UID101/read-only
and zero published ports. Local demo-tool suite: 141 passed. The old image-ID
negative control remains covered on both stores.

The next owner transport is `run_demo_r19_preview.sh` from that full source.
It reuses the loaded ERP image and existing matched backup, checks Docker AND
host-route overlaps before the copy operation, and does not prune networks,
restart/reconfigure VM Docker or change live routes. VM retry and its host-route
check, owner-password/browser/PDF visual acceptance and original SQL ACL recovery
remain pending. Public ERP is still r14.

### VM passed explicit subnet stage; technical container probe stopped

Owner transport `769a82f` passed payload/runtime preflight, restored-copy upgrade,
owner forms and explicit network creation. It stopped at a direct application
`docker exec` before the governed-PDF phase. Token:
`c206d0f8737849a5acf70ef45964582f`. By source branch, the direct probes here are
the evented-port TCP check and unauthenticated PDF-service HTTP request, after
application and private-gateway login-page guards. This is not owner browser
sign-in evidence. The exact probe/error has not yet been returned.

Read ONLY the matching root-only `rehearsal-error-<token>.private.log` next.
This file holds stderr of the Python socket/urllib technical probe, not the
separate native application/upgrade log or customer records. Do not read general
Docker application logs, guess a fix or rerun the copy upgrade before diagnosis.
No successful private preview or live cutover has been established.

### Confirmed evented refusal; bounded readiness and real-worker regression

Owner returned a socket-only traceback: errno 111 on the single 8072 connection
probe. The app/private-gateway HTTP checks had passed. This does not distinguish
a later-starting child from a permanently crashed child. A fresh local fixture
using the real canonical native entry point, two HTTP workers, cron disabled,
an empty data directory and no accessible database observed HTTP at 1.37s and
evented readiness at 2.51s. Its processes were stopped; no exceptions or retained
database access occurred. The one-shot guard was insufficient for separate
process startup.

The new guard waits up to 90s and still fails if the native listener never starts.
Before failure cleanup it captures only token-owned worker logs in a root-private
file and writes allowlisted exception/source/state diagnostics; raw logs/record
values are not emitted. Its diagnostic companion is hash-pinned in the transport.
144 local tests pass, including delayed readiness, hard deadline failure and
privacy/ownership checks. The focused Linux workflow now also builds unchanged
ERP product inputs and starts actual native prefork/evented workers, including
a deliberately delayed child to reproduce the old guard's failure. These cases
have no database, no published ports, UID101/read-only/network-none and empty
private data. This is serving-process coverage, not owner login/PDF acceptance.
Linux acceptance is pending here; do not retry on the VM yet.

### Real native readiness fix accepted — restored fixture and Linux container

A new isolated PostgreSQL fixture restored from the retained synthetic backup
passed targeted upgrade (exit 0), retained-owner forms (exit 0), login HTTP 200,
and reproduced the old evented refusal immediately after login. The new helper
then reached real native evented readiness in 2.41 seconds (8 local probe attempts).
Its servers stopped, PostgreSQL directory was removed and source backup stayed
unchanged. The fixture's serving-total timing is not represented as an HTTP-only
timing; only the verified login status and readiness wait are recorded here.
No actual retained owner password was used.

[Linux run 42600087190](https://github.com/JameelKhab/JAKH/actions/runs/42600087190)
on `f8286cabbb9321487d574b220f4cfe18fff26f05` passed the actual native worker job
and both gateway jobs. The native job built unchanged ERP product inputs and
started the canonical native processes under UID101/read-only/network-none,
empty data, no database access and zero published ports. Both canonical and
artificially delayed child cases reproduced one-shot refusal; bounded waits
passed at 2.52s and 10.49s, with the real engine announcing evented startup.
Each gateway backend passed 39 release guards and the existing exhausted-pool,
pinned-image and 200/403/101 routing checks. Local demo-tool suite: 144 passed.

Next owner preview transport is from that full source. It reuses the VM's
existing R19 image and matched backup; no product rebuild/upload, live changes
or VM Docker reconfiguration. Five payload hashes are checked, including the
private-log diagnostic companion. The VM preview result, actual owner browser
sign-in, governed/visual PDF acceptance, SQL ACL recovery and a fresh final
cutover checkpoint remain pending. Public ERP is still r14.

### Owner tunnel and browser entry verified

The owner returned successful SSH forwarding on Cloud Shell 8819 to the private
gateway. In-app browser tab 11 independently reached JAKH ERP `/web/login`, with
the branded page, email/password controls, login button and language links.
This establishes browser reachability through the secure proxy, not ERP owner
password authentication or authenticated workflow/visual PDF acceptance. Owner
sign-in is next. The Cloud Shell proxy hostname is ephemeral; the running VM
copy identity and forwarding port are the durable continuation facts.

### Private review access prepared for owner who has no preview credentials

The owner reports no private-preview credentials and repeated tab closure. The
GitHub checkout has no ERP account; the running copy inherited the hosted backup.
Tabs created by the assistant are temporary unless retained: preview tab 15 is
now explicitly marked for handoff. This fixes the earlier assistant tab-lifecycle
mistake; it is not an application crash. Re-mark retention in subsequent turns.

The owner-operated `open_preview_review_access.py --source FULL_REVIEWED_COMMIT`
driver must be saved to a temporary file and run in an interactive Cloud Shell
terminal. It checks the root tool's SHA-256 before prompting via getpass for a
16–256-character password and confirmation. The username is
`review.owner@jakh.test`. The secret crosses encrypted SSH stdin and container
stdin only; it is never printed, saved, placed in argv/environment or sent to chat.
The driver itself is selected by the full immutable Git commit.

Root tool `preview_review_access.py` targets ONLY active preview token
`11930ae619fb4154ae0a75420ac10bcd`, verified against its root-owned successful
receipt, exact app/image/label/UID and private data/socket/control bind mounts.
Native ORM creates one review user with the retained owner's groups/companies.
It verifies the password, all existing user records/groups and zero new mail
before commit. A preexisting login without the exact review marker is refused.
Repeating the tool verifies the SAME password; it never resets or rotates any
account's password, never re-enrolls or touches live ERP/OPS. The copy's account
addition is an explicit review action after the unchanged-user migration proof,
not a migration difference or a customer account to copy into production.

151 local demo tests pass (wrong targets, secret handling/transport/schema and
hash guards included). A new isolated native restore fixture passed actual
creation and repeat password verification, owner permissions, unchanged original
accounts and no mail. It also passed login-page/worker startup; all owned PG/app
processes stopped, PG directory removed, source backup unchanged. This is native
local-fixture evidence, not VM execution or real original-owner password proof.
At this historical preparation checkpoint VM setup was pending. It subsequently
passed; see the authenticated review below. Never ask for the password.

### Authenticated private review — 9 November 2026

Owner executed the pinned `8e3ef446637a424aa674125e38e48cb168e00e9e` access
driver successfully: the review account was created with owner permissions,
password verification passed, existing accounts stayed unchanged, no mail was
queued and no live service changed. The password was entered privately and is
not recorded. The owner then signed in. Browser tab 15 independently displayed
authenticated home and business screens; retain it between turns. Original
owner password authentication remains untested.

Read-only browser checks passed: home/category navigation; six connected
construction projects after selecting the sample contracting company; project
form and linked overview; approval decision opening the correctly project-filtered
application list; submitted application form. No approval, posting, email or
business-record edit was performed. The initial My Company session showed a
separate retained practice project; do not overwrite it.

**Acceptance remains incomplete.** At the observed approximately 888px browser
width, overview currency figures break across lines. Legacy company/client
Demo labels remain. The reviewed project has zero actual tasks and displays native
empty-board example cards. Its submitted application shows zero period gross/net
values, requiring sample measurement review. The inherited nightly reset banner
is not evidence of a running reset in this cron-disabled private copy. These
findings are recorded as R19-BROWSER-01 through 05 in the sanitized build receipt.
No new product build or public replacement has been performed. Next: scoped
responsive/sample-data corrections, remaining workflow/RTL/visual PDF review,
original SQL owner/ACL proof, and a fresh final backup/reset-baseline review.
