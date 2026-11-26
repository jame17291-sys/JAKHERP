# JAKH R47 protection evidence

24 November 2026 · Review of saved engineering records

**Decision: full ERP protection against a customer hosting administrator remains unverified.** The records support approval of specific engineering checks. They do not support a customer-facing claim that an administrator cannot recover the backend.

| Evidence | What it establishes | Limit |
|---|---|---|
| 20 November actual-code hardware component | A JAKH estimating component ran in Google Confidential Space. The result and the corresponding key-use audit were verified. | Demonstrates component execution and controlled key release. |
| 20 November restored boot disk | The scoped scan checked 185 files against 371 source fingerprints and found no exact matches. Three of 12 partitions were readable by the scan. | Nine partitions and runtime memory were outside scope. |
| 21 November protected R46 to R47 rehearsal | Two synthetic installations passed signed upgrade, restart, payroll and PDF checks. An unapproved server was denied. | The rehearsal used a JAKH-owned test project and an earlier image. |
| 23 November final R47 package | Source commit `faa5875f70d55f3b2d2008e6e8c11f877a2b787b`, registry manifest ending `c878bc1`. The image audit, HTTPS proxy and non-attested startup refusal passed. | The final checkpoint marks cloud runtime and production target acceptance as false. |
| 24 November PostgreSQL 18 hardware candidate | The author audit and registry readback passed for the corrected evaluation image, manifest ending `2b84a7`. | This was a different image. The pause record explicitly marks hardware acceptance false. |

## Release decision

Keep the full ERP protection claim on hold. For release acceptance, require a signed result for the exact customer delivery image on the intended production hosting configuration, independent confirmation of its deployed IAM and key policy, and records of normal ERP serving, restart, and backup restoration on synthetic data. Have an independent reviewer sign off on the residual risk from customer hosting privileges before making the customer-facing claim. Treat the claim as bounded to the reviewed configuration and administrator roles.

The pause record says the test window expired, the test identity provider and temporary Owner account were disabled, and the test disks and encrypted image were retained. Its billing checkpoint reported US$5.44 before credits against a US$10 cap. Current spend and cloud inventory were not independently checked for this report. The review itself used local records and incurred no new cloud test spend.

## Source records

- `handover/protected-customer-prototype-2026-11-19/actual-code-hardware-component-result.json`
- `handover/protected-customer-prototype-2026-11-19/restored-boot-disk-snapshot-result.json`
- `handover/customer-release-integration-2026-11-19/r47-protected-cloud-rollout-result.json`
- `handover/customer-release-integration-2026-11-19/r47-final-image-20261123.json`
- Hardware trial records dated 24 November: `pg18-author-audit.json`, `hardware-paused.json`, `budget-preflight.json`
