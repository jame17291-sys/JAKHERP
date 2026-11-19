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

Four bounded TDX VMs ran. The first exposed delayed IAM read-back; bounded
convergence checks fixed it. The second refused federation; a missing measured
HOSTNAME was corrected. The third controller disconnected and stopped-instance
serial output was unavailable. Recovery removed those VMs/disks without accepting
an unproven result. Cloud Logging, exact author audit evidence and atomic
checkpoints replaced serial-only observation; explicit timestamp bounds fixed
an ASC/freshness readiness-query bug.

**The fourth public hardware fixture PASSED.** Owner-observed controller output
for VM `7613811923054923630` shows the expected dummy result and author-project
KMS Decrypt audit both confirmed (one event each). It started at17:27:24.429236Z
and completed at17:29:49.725850Z. The controller stopped, provider was disabled,
and VM/boot disk were deleted. The exact v4.1 source SHA and observed fields are
in [hardware-positive-owner-receipt.json](hardware-positive-owner-receipt.json).
This is a native Google WIF/KMS hardware-flow result for public dummy code only.
It does not accept full JAKH ERP protection or hostile-owner extraction resistance.

The key version and private fixture image remain; final billable-resource cleanup
is not complete. The software key lists at US$0.06/month prorated. Actual invoice
spend, including the suggested US$0.60 figure, is unverified. The US$10 approval
is not a Google billing hard cap. Temporary IAM expires 20 November at 10:30 UTC;
there is no unattended full-resource cleanup service. Do not extend the window
or start another VM after it expires without reviewing cleanup.

## Current next step

Preserve the sanitized accepted report before cleanup. The prepared retirement
helper checks the exact accepted VM/time/result, both project IDs/numbers,
absence of workload-project VMs/disks, disabled final enrollment and the one
software fixture key version. It then disables/schedules version1 destruction,
removes only the exact dummy digest, deletes an otherwise empty fixture repo,
removes scoped temporary grants/account/pool and the isolated network. Unexpected
resources stop the affected cleanup. Projects and audit evidence are retained.

No retirement command has been run in the cloud yet. Even scheduled key
versions remain billable until actual destruction (configured wait24h). Keep
actual destruction/invoice confirmation separate from completed cleanup actions.
Do not start another old helper against the retired resources.

V4.1 used an exclusive controller lock, a detached starter/receipt, durable Cloud
Logging, atomic checkpoints and exact instance enrollment. Acceptance required
both the fixed dummy result and author-project successful Decrypt for that VM's
mapped federated subject/key/permission; ordinary workload LogWriter output alone
is forgeable and was insufficient. Disabling a provider does not revoke an
already-issued bearer token; key retirement and binding removal close this fixture.

## Local verification and remaining acceptance

89 isolated tests passed, zero failures/errors/skips. They cover cryptography,
JWT policy, known-marker scans, startup refusal, exact runtime environment,
IAM convergence, audit-only policy updates, independent author evidence,
checkpoint persistence, disconnect recovery and ownership-safe cleanup.
Google JWT keys are substituted by a local test authority in local crypto tests.
Local checks alone do not establish real hardware acceptance; the separate
owner-reported native hardware flow passed. Hostile-owner extraction resistance
and ERP compatibility remain unaccepted. The earlier 17 documentation tests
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
