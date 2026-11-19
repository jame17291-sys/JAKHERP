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

All immediate cleanup actions are now confirmed twice. The image/repository,
service account, identity pool and test network are removed; accepted evidence
was preserved. The first cleanup had already scheduled key destruction and
removed its decrypt grant; the revised typed API check found zero remaining
image versions and finished resource retirement. Repeating the helper produced
the same successful result. See [retirement-owner-receipt.json](retirement-owner-receipt.json).

The remaining key version is DESTROY_SCHEDULED for **20 November2026 at
17:44:43.322828UTC (21:44Dubai)**. That scheduled version remains billable until
actual destruction. The receipt's cleanup_complete=false is expected while
key_destruction_pending=true; cleanup_actions_complete=true confirms the owner
steps are done. Google executes the schedule independently of Cloud Shell.
Actual destruction/invoice totals have not been verified; US$0.60 is unconfirmed.
The original US$10 budget was authorization, not a Google billing hard cap.
Projects/audit logs remain for evidence. No more Cloud Shell command is required now.

## Current next step

Review [the real ERP boundary](../../deploy/protected/REAL-ERP-BOUNDARY.md) before
packaging actual JAKH code. The owner reports sole development from official
Community with AI tools and no backend distribution outside private accounts.
Original-code eligibility, existing LGPL/adapted parts, relinking/modification
rights and browser assets still need distinct treatment; no licence was changed.
A hardware-locked full combined runtime must not be assumed LGPL-compatible.

Source inspection also found native database-held executable actions/computed
fields and DB-controlled MCP settings. These are trust-boundary review items,
not a demonstrated exploit. Do not treat customer-owned SQL data or broad ERP
Settings access as trusted signing/key authority. Keep business configuration
available through reviewed interfaces while accepting the full runtime against
hostile hosting-owner and database-owner tests.

## Actual ERP continuation — internal offline build

The subsequent [actual-ERP rehearsal](../../deploy/protected/INTERNAL-ERP-REHEARSAL.md)
inventories all13 addons, encrypts417 backend/test Python files and initializes155
native/JAKH modules in a new synthetic database with HTTP/schedulers disabled.
Ten actual ORM checks and five signed-startup checks passed. The latter activate
the signed allowlist before registry load and reject customer-supplied startup
modules. The test database is stopped; existing demos/customer data are untouched.
The expanded component suite passes116 tests with no failures/errors/skips.
[Receipt](real-erp-offline-receipt.json), [source split](real-erp-distribution.json).

This uses local private test keys, not actual-ERP hardware key release. No new
cloud compute was launched. Current LGPL notices/manifests are unchanged; no
customer-distribution approval is implied. Complete runtime coverage and hostile
hosting-owner extraction/relay tests still remain, as do the original14 gaps.

## Earlier dummy-fixture verification and remaining acceptance

94 isolated tests passed, zero failures/errors/skips. They cover cryptography,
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
