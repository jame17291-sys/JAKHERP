# Protected customer installation — implementation checkpoint

19 November 2026. The owner approved an isolated US$10 total synthetic test of
customer-owned Confidential Space hosting with separate JAKH key authority.
No ERP release controller, addon, live demo, customer data or licence was changed.
Local-demo work remains paused. This is not customer deployment acceptance.

## Current cloud state

The owner operates Cloud Shell; this agent has no authenticated GCP control.
The simulated customer project is `jakh-protection-test-261119` (973623904233),
and the separate JAKH key project is `jakh-protection-keys-261119` (862604638262).
All resource identities, fingerprints and owner receipts are in
[cloud-project.json](cloud-project.json). Generic fixture code and commands live
in [deploy/protected](../../deploy/protected/CLOUD-SHELL-STEPS.md).

A pinned private amd64 image contains encrypted public dummy code, fixed public
bootstrap and settings. No actual JAKH code, customer database or credentials are
in the image. Ordinary container startup refused a missing hardware token. An
independently impersonated ordinary workload account received the specific KMS
useToDecrypt permission denial after an unrelated disabled-API error was fixed.
All-layer known-marker scanning passed with only an exact unchanged public
GnuTLS self-test-library exception. This does not prove arbitrary leak resistance.

Three bounded TDX VMs ran. The first exposed delayed IAM read-back; a no-VM probe
confirmed it and bounded convergence checks were added. The second refused STS
federation. Google source showed HOSTNAME is included in runtime claims; the
corrected exact-environment rule compiled. The third controller disconnected;
recovery found its stopped VM but could not read stopped-instance serial output.
Recovery confirmed all three VMs and boot disks deleted and the provider disabled.
**No hardware-fixture positive has been accepted.**

The key version and private fixture image remain; final billable-resource cleanup
is not complete. The software key lists at US$0.06/month prorated. Actual invoice
spend, including the suggested US$0.60 figure, is unverified. The US$10 approval
is not a Google billing hard cap. Temporary IAM expires 20 November at 10:30 UTC;
there is no unattended full-resource cleanup service. Do not extend the window
or start another VM after it expires without reviewing cleanup.

## Current next step

The owner confirmed both Logging APIs, an expiring workload-project-only
LogWriter grant, and unexempted KMS DATA_READ audit setup in the author project.
That audit-only REST update excluded IAM bindings and preserved the etag.

V4 is implemented and locally tested, but not installed/checked or run in Cloud
Shell yet. Install the fingerprint-checked helper and run **--check only** first.
It validates logging, owner private-log read permissions, the pinned v3 helper and
exact disabled policy. It can reset only the independently recovered dead-VM
rule, with no existing VM/fixture disk. It creates no VM.

A later separately started --start run will use Cloud Logging, atomic checkpoints,
an exclusive controller lock and exact instance enrollment. Acceptance requires
both the fixed dummy result and author-project successful KMS Decrypt evidence
for that VM's mapped federated subject/key/permission. Workload-project logs alone
can be forged with ordinary LogWriter credentials and are insufficient.
--recover collects durable evidence and cleans up without creating a VM.
The fixed runtime deadline and nohup do not guarantee stopped-disk deletion;
explicit cleanup confirmation remains required after interruption. Disabling a
provider does not revoke already-issued bearer access tokens.

## Local verification and remaining acceptance

76 isolated tests passed, zero failures/errors/skips. They cover cryptography,
JWT policy, known-marker scans, startup refusal, exact runtime environment,
IAM convergence, audit-only policy updates, independent author evidence,
checkpoint persistence, disconnect recovery and ownership-safe cleanup.
Google JWT keys are substituted by a local test authority in local crypto tests.
These checks do not establish a real Google-issued positive, hostile-owner
extraction resistance or ERP compatibility. The earlier 17 documentation tests
were historical checks, not a new run against every subsequent cloud helper.

The earlier local broker uses nonce/recipient-bound single-use challenges. The
native Google STS/KMS fixture is a separate experiment and does not inherit those
replay/relay guarantees. Complete independent hostile-owner, clone/debug,
command/env/mount, token/key relay, admin endpoint/log/core-dump and recovery
checks before considering actual application protection.

The owner reports sole development using official Community source and AI tools.
That is not clearance to relicense upstream/adapted LGPL code. Keep IP review,
full ERP runtime adaptation, customer-controlled databases/files, scoped MCP,
quarterly selected releases and operations acceptance open. The earlier
[14-item gap register](../customer-release-integration-2026-11-19/gaps.json)
remains open, including R44–R47, demo/customer parity, fleet control, P6 EPPM,
Primavera Cloud, Unifier and 4D. Existing file imports are not a live connector.
