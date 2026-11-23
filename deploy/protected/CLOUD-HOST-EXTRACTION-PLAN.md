# Hosting-owner extraction evaluation

**20 November boot-disk snapshot result:** the corrected evaluation restored
the exact boot-disk snapshot of a hardware-attested JAKH component. The
separate test-project Compute administrator confirmed the restored disk was
attached read-only and read its partition table. The scanner enumerated 12
partitions, mounted three readable filesystems and hashed 185 candidate
files. None matched the 371 non-boilerplate protected-source fingerprints.
Nine partitions were outside the file scan. The initial run checked zero
files because its partition listing omitted child rows, and it was counted
as inconclusive. The author verified the retry's calculation HMAC and a
matching KMS audit record. This is evidence for the readable files on the
restored test disk. Raw blocks, memory and a production owner's broader
permissions still require separate evidence.
[Snapshot and cleanup receipt](../../handover/protected-customer-prototype-2026-11-19/restored-boot-disk-snapshot-result.json).

**20 November hardware result:** a production Google Confidential Space TDX VM
unlocked the 417-file encrypted JAKH test bundle and ran the expected estimating
calculation. The author laptop verified the result's HMAC with its local key.
JAKH's separate key project independently recorded the successful
`AsymmetricDecrypt` for the exact enrolled VM and key version. Compute and IAM
read-backs verified the serving configuration before enrollment. The controller
removed the key grant, disabled federation and verified VM and disk deletion.
[Sanitized hardware receipt](../../handover/protected-customer-prototype-2026-11-19/actual-code-hardware-component-result.json).

The 26 entries of the exact uploaded archive were checked against the hardware
run's recorded checksum and the 417 protected Python files. The archive had
zero matching original-source files and zero raw author private-key matches.
The loader accepted the original locally and rejected each of five wrong-key,
wrong-signer, changed-ciphertext and changed-manifest cases. This evidence
covers the uploaded build input and local loader.
[Operator archive audit](../../handover/protected-customer-prototype-2026-11-19/actual-code-operator-package-audit.json).

The Docker export used to upload the confirmed hardware-test image was also
downloaded and verified by checksum. An inspection of all nine layers matched
all twelve component files to the reviewed context. The scan found no exact
nonblank source file, raw private key or selected embedded estimating-source
match. A boot disk or snapshot still needs a separate check.
[Image layer audit](../../handover/protected-customer-prototype-2026-11-19/actual-code-image-layer-audit.json).

Google IAM Policy Troubleshooter reported that a temporary Compute Instance
Admin could create VMs in the hosting test project. It reported no permission
for that identity to change the author project IAM, create a federation pool
there, change key IAM, or use the key to decrypt. The credential service refused
the impersonation attempt, so the result is a policy evaluation. The test
accounts and grants were removed. No VM, disk or new key was created.
[Hosting administrator IAM receipt](../../handover/protected-customer-prototype-2026-11-19/hosting-admin-iam-policy-result.json).




This tests a JAKH component on protected hardware. The separately scoped
hosting administrator, the whole ERP runtime including customization, and
customer distribution approval remain pending.

**20 November Cloud Shell image build:** Chrome's normal macOS file picker
transferred the encrypted archive after one retry, with no extension permission
change. The uploaded checksum matched. Docker built the non-root amd64 image
and it refused to unlock without attestation in a network-disabled container.
The nine saved layers matched all twelve expected evaluation files. The audit
also checked for the two private key filenames across the layers and the costing
source marker in the evaluation files.
[Build receipt](../../handover/protected-customer-prototype-2026-11-19/cloud-shell-image-build-checkpoint.json).

The build used a temporary local RSA public key, and its image stays in Cloud
Shell for build evidence only. No Google Cloud key, registry upload, or Compute
VM was created. For a hardware run, the author-key helper takes the fresh ring
and preparation deadline explicitly and refuses the retired ring. The image
builder and workload pin that ring's paired STS provider and version-1 KMS
endpoint. `cloud_host_policy.py` generates the condition for the pinned
production image and exact VM. Its local tests do not validate cloud deployment.

The earlier extension-based upload was blocked by Chrome's file-URL permission
check. The native file picker resolved that blocker. The retired test key stays
retired.

The evidence path now requires a per-image nonce and a key-bound HMAC result
statement, covering the exact VM, release, bundle, module count and calculation
digest. A workload-project log writer can forge an expected public result, even
if a genuine author-project decrypt also exists. The new proof prevents such a
writer from manufacturing an authenticated result without the AES key. It is not
attestation, a sandbox or proof against arbitrary execution inside the trusted
process. `host_evidence.py` independently checks author-project AsymmetricDecrypt
audit scope, explicit key version, federated VM subject, timestamps and result
proof. It deliberately keeps hardware/customer acceptance false until the
separate controller verifies policy/measurements and runs the attack matrix.

138 local component tests pass, including mocked STS/KMS execution, forged-result
rejection and cross-VM proof replay rejection. These are not new Google hardware
results. The previous image context/archive lacks the new nonce/proof format and
must not be reused. A future image must be rebuilt after fresh key/target review.
[Google audit method/permission reference](https://docs.cloud.google.com/kms/docs/audit-logging#asymmetricdecrypt).

**20November outcome:** the new RSA software key and encrypted image context were
prepared, but the archive transfer failed before any image build or VM launch.
The fixed02:00UTC window expired. Owner-approved cleanup disabled/scheduled
`source-unlock` version1 for destruction21Nov~06:05Asia/Dubai (Console minute
precision). Do not reuse/restore it or rerun the expired helper. All hardware
attack cases below remain **Not run**. [Recorded result](../../handover/protected-customer-prototype-2026-11-19/actual-code-browser-preparation-result.json).

19 November 2026. Owner explicitly requested the hosting-administrator extraction
test. Preparation is internal only; existing licence declarations remain intact.
No customer records, retained demo or production project may be used. The total
previously approved budget remains US$10; this is not a new US$10 allocation.
The existing public dummy key/pool/VM resources are retired and must not be reused.

## Current preparation

`prepare_host_eval.prepare` created a new encrypted bundle from exact addon source
commit `293854e`, containing417 backend/test Python files. Its fresh AES/signing
keys are owner-only files in the ignored author-private directory. The operator
package contains only ciphertext, expected manifest and public verification key.
It has no VM launcher or customer deployment capability. No raw private key or
actual private Python full-file hash occurs in its three files. This is a bounded
preflight audit, not hostile-owner extraction evidence.

The planned first hardware slice unlocks that actual-code bundle and executes a
real estimate calculation. This tests a component holding real source, not the
full155-module ERP service. Do not label it full-ERP hosting-owner acceptance.
The previous actual ORM/startup/attachment tests remain separate evidence.

`cloud_erp_readiness.py` is the next owner-run read-only step. It verifies the
two known project numbers/lifecycle, billing-enabled booleans, current compute
inventory, production Confidential Space image, C3 quota, retired dummy key state
and Docker. It neither creates resources nor changes APIs, IAM, keys or billing.
It suppresses billing identifiers, tokens and raw Google errors. The self-contained
Cloud Shell command is generated under the owner's local outputs directory.

## Key transport and authority design, not yet deployed

Use a NEW author-project asymmetric-decryption key and independent WIF provider.
The public RSA-OAEP3072/SHA256 key can wrap the32-byte local AES key on the author
machine. The raw AES/signing keys need not be uploaded to the operator project
or pasted into chat. Asymmetric Cloud KMS decryption would occur only after the
Google attestation/STS policy accepts the exact production hardware, digest,
argv/environment and enrolled instance. No metadata-OAuth fallback is allowed.
The hybrid envelope/actual-component workload and public-only Docker context are
now implemented and tested locally with substitute STS/KMS responses. Google
public-key export succeeded, but actual asymmetric hardware decryption was not
run; it is not established by either these local tests or the old fixture.

`host_key_wrap.py` binds the AES key to the encrypted bundle digest within an
RSA-OAEP3072/SHA256 envelope. `host_component_workload.py` consumes only the
fixed STS/KMS endpoints and measured image files; missing launcher credentials,
changed bundles and alternate/metadata endpoints fail closed. `prepare_host_image.py`
builds a context with deny-by-default ignore rules, source-free real-code loader,
nonroot entrypoint and no command/env/mount/memory-monitoring overrides. It has
not been Docker-built or cloud-accepted.131 component tests passed, including a
real encrypted estimate calculation behind local federation/KMS substitutes.

The Chrome extension rejected normal file selection until "Allow access to file
URLs" is enabled. That permission was left unchanged. A terminal alternative
exceeded the browser connection payload limit and timed out; its failed receiver
is archived only under ignored work/, not offered as an accepted transfer path.
The browser later allowed ordinary Console navigation, which was used to retire
the key and independently confirm zero workload-project VMs/disks. No plaintext
ERP source or raw author key was uploaded. Resume only with a supported transfer
path, a fresh bounded window, a new author-key target and finished launch/attack/
cleanup controller; do not treat enabling uploads alone as full test readiness.

[Google asymmetric encryption](https://docs.cloud.google.com/kms/docs/encrypt-decrypt-rsa),
[supported algorithms](https://docs.cloud.google.com/kms/docs/algorithms),
[attested resource access](https://docs.cloud.google.com/confidential-computing/confidential-space/docs/create-grant-access-confidential-resources).

## Required attack matrix

| Case | Evidence required | Current actual-code hardware status |
| --- | --- | --- |
| Approved production boot | Expected calculation plus independent author-project successful key-decrypt audit for the exact federated instance | Passed for the estimating component on 20 November |
| Customer project-owner identity | Verify workload-project administration and separation from author key authority | Temporary Compute admin permissions evaluated by Google. Live calls as a separate operator and project-owner scope pending |
| Copied image/disk | Confirm what a hosting administrator can access from image layers, disk and logs | Exact build export and readable files on restored test boot-disk snapshot scanned. Nine partitions, raw blocks and broader owner paths remain outside this check |
| Modified image/entrypoint/environment/mount | Key release refused; no plaintext source/key written | Not run |
| Debug boot/SSH/monitoring | Production-only attestation policy refuses key release | Not run |
| Clone/replay/relay | Exact instance/recipient policy and actual token/key transport tested; never inherit guarantees from a different prototype | Not run |
| Real ERP service | EN/AR, Designer, workers, PDF, attachments, migrations, restore and administrator paths operate without creating extraction routes | Partially tested offline; hardware pending |

The attacker must use a separately scoped workload-project administrator identity,
not the author's human account that administers both test projects. Application
events alone are forgeable by workload-project log writers. Require the author
KMS audit as separate evidence, as in the accepted public dummy flow.

Production Confidential Space disables SSH; its debug image enables it and must
never receive the protected-source key. This targets a customer Google Cloud
project owner, not an administrator of arbitrary unsupported hosting hardware.
[Google image differences](https://docs.cloud.google.com/confidential-computing/confidential-space/docs/confidential-space-images),
[security boundary](https://docs.cloud.google.com/docs/security/confidential-space).

The original hardware run's boot disk was deleted. A disk or snapshot check
needs a fresh, bounded component run with synthetic data. Record the boot disk
ID and tie any snapshot and restored disk to that exact disk. Use a read-only
inspection and a public marker that confirms the intended disk was inspected.
The gate is the absence of known protected plaintext and private-key material
in the inspected copy. Keep the component calculation and author-side KMS
record as the positive control for the source VM. If Google refuses the snapshot,
record the refusal and keep the inspection result pending. A failed snapshot
can affect source-disk deletion, so check the snapshot operation, disk, copy
and VM individually before closing the run.
[Google snapshot behavior](https://docs.cloud.google.com/compute/docs/disks/create-snapshots).

The full ERP adds independently launched web and evented workers, PDF
rendering, and state held in the customer database, attachments and backups.
The native evented worker starts a separate Python process, so it needs the
same verified bootstrap before it can import protected code. For that worker,
verify that the fixed launcher installs the signed policy before native CLI
startup. Exercise a real WebSocket connection, message delivery and worker
restart without persisting the key or sending it through arguments or the
environment. The component hardware result and offline registry rehearsal
leave those checks pending.

Before any VM, finish the image/authority/attack scripts and exact resource quote.
Use one bounded test VM at a time, persistent checkpoints/logging, fixed deletion
deadlines and ownership-checked cleanup. Remove key grants and retire fresh keys
afterward; disabling WIF alone does not revoke issued bearer credentials. Keep
actual bills and the old key's final destruction as unverified until observed.

## Component run controller

`cloud_run_erp_component.py` accepts an author-reviewed plan with `scope`,
`image_config`, `spec`, and `manifest`. The scope pins the fresh resource-name
suffix, registry manifest digest, start and deadline in UTC, and a unique run
label. Use the exact amd64 manifest, image config from that build, and component
spec and manifest from a package wrapped with the fresh author-project key.
The current Cloud Shell smoke image wraps to a local key and cannot be used.

Its `check` mode reads the intended test projects, private subnet, exact image,
untouched key IAM, disabled provider, and scoped logging access. Its `start`
mode writes an ownership checkpoint before requesting a VM. It reads back the
VM, disk, exact provider and expiring key grant. Compute carries a separate
30-minute maximum deletion deadline, regardless of the Cloud Shell connection.
If a create request times out before ownership is visible, an empty early
inventory is treated as inconclusive. `recover` reads the saved checkpoint,
collects existing evidence, and cleans up only resources it can identify. A
controller cleanup removes the exact grant and checks VM and disk deletion.
The registry, network, workload identity and software key version require a
separate retirement check.

For a run with evidence, bring the collected result receipt back through the
JAKH author's own session. Verify its proof with `cloud_host_log_receipt.py`
and the author's locally held AES key. The author's Google project must supply
the KMS audit independently. Do not accept a test receipt supplied by the
workload operator. These checks cover the hardware component stage. The separate
customer-admin identity and complete ERP protection evaluation are pending.

The earlier estimate for base C3 compute was about US$0.20/hour. The published
TDX premium adds about US$0.02/hour for four vCPUs and 16 GiB. Budget using
at most 30 minutes of compute plus disk, registry, KMS, and logging, and verify
billed amounts separately. Google bills an active software key version until
actual destruction. [TDX pricing](https://cloud.google.com/confidential-computing/confidential-vm/pricing)
[Key pricing](https://cloud.google.com/kms/pricing).

The snapshot extension is `cloud_run_erp_snapshot.py`. It calls the component
controller after workload proof and author KMS audit are present. Use the
component plan with an additional `hashes_by_size` map of file sizes to
protected-source SHA-256 fingerprints. The author verifies disk/snapshot
lineage from Google resource IDs and provisions a separate inspection VM
with a temporary Compute administrator identity in the test project. The
inspection code receives fingerprints and metadata, then reports only
aggregate counts and resource IDs. The recovered copy is the only data
disk attached. The controller checks that the snapshot, copy and reader VM
are gone, then performs ordinary component cleanup. Retirement of the registry,
test network, identities, provider and software key is a separate step.
