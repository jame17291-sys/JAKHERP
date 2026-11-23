# Owner-operated hardware test: current checkpoint

Historical public-dummy procedure. That fixture subsequently passed and was
retired; do not rerun its launchers or reuse its key/pool. The next actual-code
stage is [the new hosting-owner extraction evaluation](CLOUD-HOST-EXTRACTION-PLAN.md).
Its first command is read-only; actual-code hardware extraction is not yet tested.

19 November 2026. Budget: US$10 total for this one-off synthetic test. No actual
JAKH business code, customer records, production project or live server may be
used. This checkpoint does not certify hardware protection.

## Confirmed by owner output

- Cloud Shell can access project `jakh-protection-test-261119`, number
  `973623904233`, lifecycle `ACTIVE`.
- Cloud Shell Docker daemon is ready, version `29.9.3`.
- Enabling Compute Engine, Confidential Computing and Artifact Registry completed
  successfully (operation recorded in the cloud-project handover JSON).
- No workload VM or storage bucket has been created. The single software key
  version 1 is active and billable; cleanup must disable and schedule it for
  destruction when the test series finishes, including its 24-hour waiting cost.
- Owner verified regional C3 quota: 8 CPUs available and unused, enough for one
  c3-standard-4 (4 CPUs, 16 GiB). This is quota evidence, not a capacity reservation.
- Owner pulled the vendor-locked Python 3.12.14 slim Bookworm image successfully
  in Cloud Shell for linux/amd64; the printed digest matched the lock.
- The dummy code was encrypted using the separate key project. The public
  launcher, settings and encrypted payload image was built and audited: six
  layers, 6,684 entries; exactly one reviewed unchanged base-library match.
  GnuTLS contains published self-test keys; its complete library fingerprint
  matched the immutable public base. See `cloud_scan_fixture.py` for the narrow
  layer/path/digest exception, never a general private-key-marker bypass.
- Image pushed to the regional repository as the amd64 manifest
  `sha256:9b2c07a61cf60ff5097bf8bf1f4024b6477e1aae2464d9fb902b9c23a3ed9686`.
  Docker's omitted BuildKit provenance notice is unrelated to Google runtime
  hardware attestation; this is not a production signed-release pipeline.
- Dedicated workload SA has repository read and workload-token permissions.
  Author-side WIF provider is disabled, and Google compiled the exact test
  policy with an impossible instance-ID placeholder. Only an expiring image
  principal gets the one key's decrypt role; ordinary workload SA does not.
- Ordinary-SA REST decryption now produces the specific KMS useToDecrypt IAM
  denial. Earlier SERVICE_DISABLED responses were not counted; enabling KMS in
  the SA's workload project and propagation resolved that prerequisite.
- Production OS `confidential-space-261100`, image ID `2323236689190244499`,
  supports TDX. Custom `jakh-protection` VPC and regional subnet 10.47.0.0/28
  exist. No ingress allow rule was created; ignore Console's firewall examples.

## Native Google key authority for the next test slice

Use Google's documented direct Workload Identity Federation (WIF) and Cloud KMS
integration for the cloud test. Keep the earlier Python fixture broker as a local
test; do not expose it as an Internet service. Native managed key authorization
reduces the custom network/security infrastructure needed for the experiment.

The workload project simulates customer hosting. A separate key-authority project
simulates JAKH's controlled key service. A customer's project administrator must
not administer the latter. Putting both the workload and its key policy under
the same customer project-owner authority would not prove the requested boundary.

Owner created empty key project: `jakh-protection-keys-261119`, number
`862604638262`, lifecycle `ACTIVE`, name
`JAKH Protection Keys`, under the same verified owner organization as the existing
test project (`602292911964`). Owner output confirmed the same test billing account
was linked and KMS/IAM/STS service enablement completed successfully. Creating an empty project
does not create a KMS key or VM. Link only the existing approved test billing
account without displaying its identifier in chat. Prepare only the key container
with `--skip-initial-version-creation` until scope/cleanup are fixed. This creates
no usable key material or active-version charges. Use software protection and a
24-hour destruction waiting period for this disposable synthetic key only; an
organization-policy rejection must be reviewed, not bypassed.

Before any workload starts, finish and review the fixture-only bootstrap/build
and bounded launch/cleanup instructions. The key project's WIF policy must
require the production runtime, usable/stable supported image, secure boot,
approved hardware, exact container digest, allowed company project and workload
identity, and approved launch configuration. Pin the intended instance once its
immutable identity is available; do not grant broad customer service-account
impersonation or wildcard key access. Test denial from the ordinary customer's
cloud identity independently. Keep tokens, decrypted data and keys out of logs.

The public fixture bootstrap, exact policy and bounded positive launcher are
implemented, but no paid VM or real hardware test has run yet. API setup and a
second project must not be reported as a successful protected ERP install.
Do not start a VM merely to keep the sequence moving while the runtime is not
ready, and do not silently replace the full extraction/clone/replay test plan
with a successful KMS API request.

## Price and cleanup boundaries

Software-backed KMS is sufficient for this synthetic experiment; do not create
single-tenant HSM or GPU resources. KMS pricing lists software symmetric key
versions at US$0.06/month prorated and cryptographic operations at US$0.03 per
10,000. Disabled and scheduled-for-destruction key versions are still billable;
include their retention in cleanup, rather than declaring them free on disable.
These are key costs only, not the VM/build/network/storage estimate. Establish
the complete resource plan and fixed runtime/deletion deadline before launch.
Budget alerts alone are not hard expenditure caps.

Owner's current Catalog API quote (effective 19 November 2026 08:00 UTC) lists
C3 CPU at $0.03465/hour and RAM at $0.003938/GiB-hour in us-central1. Four vCPUs
and 16 GiB plus the documented TDX premium total $0.2224888/hour, or $0.1112444
for 30 minutes of compute. Budget small disk, IPv4, registry/network/KMS/logs and
any tax separately; the $1 planning allowance is not an invoice or hard cap.
`cloud_run_positive_fixture.py` sets an absolute 30-minute DELETE deadline,
requests one fresh 20 GiB auto-deleted disk, enrolls only the returned numeric
VM ID, polls sanitized events for at most 15 minutes, and disables verification
and deletes only the run-labelled VM in cleanup. An unconfirmed create is not
reported as confirmed deletion. No SSH, customer records, ERP business source,
public key broker, GPU, HSM, database or persistent IP is part of this test.

Cleanup target is 20 November 2026 10:30 UTC. Key binding and owner-only
TokenCreator binding expire then. Expiry does not destroy key material or remove
stored artifacts; finish explicit cleanup and verify it. If the Cloud Shell
process disappears, the VM's fixed deadline remains the fallback; provider/key
cleanup still needs confirmation. Never claim disabled WIF revokes already
issued federated bearer tokens; remove bindings/disable key at final cleanup.

References checked 19 November 2026:

- [Direct WIF/KMS authorization](https://docs.cloud.google.com/confidential-computing/confidential-space/docs/create-grant-access-confidential-resources)
- [Protected workload deployment](https://docs.cloud.google.com/confidential-computing/confidential-space/docs/deploy-workloads)
- [KMS price and billable key states](https://cloud.google.com/kms/pricing)

Commands are delivered one step at a time in Google Cloud Shell, with explicit
project identities and a live-server hostname guard. Never request passwords or
raw cloud tokens in chat.

## Later observed failures and recovery

Three dummy VMs were created; all three and their boot disks are now confirmed
deleted. Verification is disabled. None is a passing hardware-fixture result.
The first enrollment confirmation read stale IAM configuration; an independent
no-VM probe saw the update after two seconds. Bounded confirmation and cleanup
inventory retries replaced immediate reads. The second workload refused STS
federation. Google launcher source shows it adds HOSTNAME to the measured process
environment; Docker-config-only env matching could never pass. Google compiled
the disabled correction with exact same-VM short/global/zonal names, and optional
overrides normalized only to absent/null/empty. No nonempty override is allowed.
The third attempt disconnected from Cloud Shell; its stopped VM's serial output
was unavailable. Recovery saved an unconfirmed result and removed its VM/disk.

Google documents that get-serial-port-output is for running VMs; stopped-instance
results require Cloud Logging. Serial-only capture and end-only local reports
were therefore insufficient. Do not rerun v1/v2/v3 as acceptance procedures.
Before another paid VM:

- Prepare Cloud Logging API access and an expiring LogWriter grant on the
  workload project only; never grant this SA log-write access to the key project.
- Switch fixture stdout redirection to cloud_logging and read durable events
  scoped to the exact numeric VM ID, including after shutdown/deletion.
- Enable and verify KMS DATA_READ audit configuration in the key project while
  preserving existing IAM bindings, etag and unrelated audit settings.
- Require author-project successful Decrypt audit evidence for the exact mapped
  federated subject as well as the fixed dummy-result event. An ordinary customer
  project LogWriter can forge application events; these alone are not trusted
  hardware authorization evidence.
- Atomically checkpoint creation/enrollment/result before further network work,
  so reconnect recovery can identify the current run instead of the old report.
- Keep immediate cleanup and the fixed compute deadline. A stopped VM's disk can
  remain after a disconnected controller; do not promise the deadline removes
  every stopped resource. Verify final deletion separately.

Sources: [serial-output lifetime](https://docs.cloud.google.com/compute/docs/troubleshooting/viewing-serial-port-output),
[logging permission and redirect options](https://docs.cloud.google.com/confidential-computing/confidential-space/docs/deploy-workloads),
[KMS Decrypt DATA_READ audit](https://docs.cloud.google.com/kms/docs/audit-logging),
[Google HOSTNAME injection](https://github.com/google/go-tpm-tools/blob/main/launcher/container_spec.go).

Owner subsequently confirmed both Cloud Logging APIs enabled and the expiring
workload-project-only LogWriter grant. No new VM. The next helper enables only
KMS DATA_READ audit settings with REST updateMask=auditConfigs,etag; bindings
are deliberately excluded. Existing settings and exemptions are preserved
(exemptions require review); four local safety checks passed. Cloud execution
and read-back of this audit configuration are still pending.

Owner confirmed the author KMS DATA_READ setup succeeded. V4 controller source
is now prepared with atomic checkpoints, exclusive lock, Cloud Logging capture,
exact author-audit validation and recover-without-create. 76 isolated tests passed.
V4 installation/--check is pending owner execution; --start has not run. The
--check step can reset only the known disabled recovered third-VM rule, with
no existing test resources; it does not create a VM. Preserve v1/v2/v3 artifacts.

Publication review: the scanner and its six regression cases intentionally
contain public header-only PEM marker literals, with no key body. The publish
guard keeps those source literals intact and exempts only their exact complete
file SHA-256 plus path from the header category. Other categories still scan;
any edit or copied path restores the finding. Regression checks cover both.

Owner installed the exact v4 fingerprint and ran --check. It stopped with
TimeoutExpired, so cloud readiness has not passed and no new VM was started.
The next diagnostic wraps only gcloud command-family names and elapsed times,
without printing stdout/stderr, credentials, queries or IAM expressions. It
reuses the pinned v4 unchanged, keeps existing timeouts, and selects --check.
Two isolated checks verify token output and timeout arguments stay hidden.

Trace identified the first logging read as the timed-out call (40s); preceding
account/token/IAM reads took 0.7/0.8/2.0/1.9s. Google documents that --freshness
is ignored with ASC ordering; that original no-timestamp readiness query had no
time bound. V4.1 searches newest first, supplies an explicit last-five-minute
readiness bound, and preserves the original run timestamp for actual/recovery
evidence. Identity/evidence/hardware/cleanup gates and the 40s timeout are
unchanged. 80 isolated tests passed; exact installer reconstruction, idempotence
and differing-file refusal were checked locally. Cloud application/check pending;
no new VM. Reference: https://docs.cloud.google.com/sdk/gcloud/reference/logging/read

Owner applied v4.1, both recent log checks returned and readiness PASSED.
No server started by that check. Next command starts the exact SHA-pinned v4.1
controller detached with nohup, exclusive starter/controller locks, a private
log and saved PID receipt. It repeats all preflight gates and retains the
original 30-minute VM deadline; Cloud Shell VM loss still needs recovery.
No fourth VM or hardware-positive result is confirmed yet.

Owner started detached controller PID2983 at2026-11-19T17:27:04.228155+00:00;
v4.1 SHA9024149f08f9d581f68cef5c2a0f45efc8348461888f4fa9b2b79504c580ed2b,
private log durable-controller-1795109224227562550.log. Child claimed the run
lock. This confirms a controller, not VM creation or hardware success. Next
read only the checkpoint matching this launch and confirm cleanup separately.

Accepted public hardware milestone: owner read complete checkpoint for VM
7613811923054923630, started17:27:24.429236Z, finished17:29:49.725850Z. Both
workload result and author-project decryption audit were true (one entry each).
Controller stopped, provider disabled, VM and boot disk deleted. This accepts
only the public native WIF/KMS fixture, not ERP protection or hostile-owner
resistance. The new owner receipt preserves exact observed fields. Next retire
the fixed public fixture key/image/access/network, preserving evidence first.
89 local tests passed; no cleanup command has been run in the cloud yet.

First retirement owner output: evidence preserved, key version1
DESTROY_SCHEDULED until2026-11-20T17:44:43.322828Z, federated decrypt grant removed.
It stopped at artifacts docker images inventory; exact cause (missing versus
access/SDK error) is not yet known. Do not infer image deletion. Revised cleanup
uses direct typed HTTP status and strict repo package/version inventory; only
404 counts as absent, never403. It keeps the original key schedule, preserves
evidence, and confirms IAM/network deletion with bounded read-back retries.
94 isolated tests passed. Revised cleanup cloud execution is still pending.

Owner confirmed revised cleanup SUCCEEDED twice with identical receipts.
Direct registry inventory found0 remaining versions; image/repository, service
account, identity pool and network are deleted. Evidence was preserved. Key
version1 remains DESTROY_SCHEDULED for2026-11-20T17:44:43.322828Z, grant removed.
cleanup_actions_complete=true; cleanup_complete=false is expected solely while
key destruction is pending. No more Cloud Shell action is required now. Do not
claim actual destruction, zero account-wide charges or verified invoice totals.
Owner also reports backend source has stayed in private accounts and was not
made public or given to others. No licences/addons/live ERP were changed.
