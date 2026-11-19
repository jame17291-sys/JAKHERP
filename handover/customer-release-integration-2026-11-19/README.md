# Customer implementation, protected distribution and releases

19 November 2026. This is a continuation audit and proposed architecture, not a
deployment or acceptance certificate. No running application, database, cloud
policy, licence, source visibility or customer identity was changed. Local demo
work is paused by the owner's latest instruction. Historical local-demo requests
do not authorize further refreshes or paid AI calls.

## What the owner requires

1. Highest priority: protect JAKH's code against extraction, rebranding and resale,
   while the customer or an independent provider owns customer hosting. The owner
   wants to minimize customer-data responsibilities; do not promise that a hosting
   choice eliminates legal or software-security responsibilities.
2. Same shared product and reusable configuration for demo and clean customers.
   Customers receive their own isolated databases, files, credentials and accounts.
   Never clone and scrub the populated public demo to create a customer.
3. Implementors can implement from any laptop using MCP without receiving source,
   registry, SSH, Docker, database-owner or cloud-administrator access.
4. Four managed upgrades per year, with JAKH selecting each customer's release.
   The example fleet of 15 subscribers is a planning scenario, not 15 real customers.
5. Correct bidirectional Primavera integration, project cost tracking and 4D
   planning, ready for onboarding. The owner asked us to research and select the
   first Oracle product rather than naming an existing test environment.
6. Continue R44/R45/R46/R47 without losing prior decisions or bypassing gaps.

## Recorded release state

Latest fetched canonical remote on this review: private `jame17291-sys/JAKHERP`.
Authenticated repository metadata confirmed `private: true`, `archived: false`.
Base handover branch `work/demo-readiness-2026-11-14` is `011f60a`.

| Release | What is supported by the handover | What remains |
|---|---|---|
| R43 | Last recorded confirmed live release; image `sha256:28b6ac06c6211f031709060f2b7d04fef41c9873c9923134a591ca417b7bca9c`; receipt `public-r43-live-5f788cf5b093`; first reset passed | Fresh authenticated host inspection was not done in this audit |
| R44 | Combined dashboards, Studio, UI, workflow and demo work; latest Claude coordinator reported a passing practice release and ongoing browser sweep | Resolve every sweep finding; final pinned handover, hosted rehearsal/cutover, owner receipt and live browser checks |
| R45 | Separate demo-data `ffb4c52`, employee `c8ee166`, pictures `cdfc93b`, and search work; these are parts, not a combined released image | Deliberate merge after R44's accepted result, final tests/controller/rehearsal/receipt |
| R46 | Planned runtime rebuild: `product_margin`, `product_expiry`, `stock_landed_costs`, `stock_dropshipping` and dependency bridges | Build verified base; record inventory delta; customer defaults and demo examples; complete acceptance |
| R47 | Planned payroll: payslips, WPS and gratuity, renumbered from R46 on 19 November | Implementation, reviewed payroll rules/formats and full release acceptance; no prepared R47 controller or live receipt found |

Claude's 19 November 05:44 UTC coordinator update reported the HR sweep with
18 failures and portals with 3 failures; later local fixes were committed and
other role sweeps were rerunning after sleep interrupted them. These are a dated
checkpoint, not proof those failures remain today or that the sweep has passed.
Do not use an old R44 README's command/pin as the finished combined release.

There is no evidence-based R47 publication date yet. Preserve the agreed sequence;
any consolidation needs a newly reviewed controller and compatibility evidence.
Do not replay old release commands against an unknown/current host.

## Highest-priority finding: distribution licence

`COPYRIGHT` explicitly says JAKH custom addons and deployment tools are LGPL v3.
All thirteen `addons/*/__manifest__.py` declare `LGPL-3`. This is an existing
distribution posture, not a proprietary no-resale licence. The GPL/LGPL family
permits redistribution and commercial sale subject to its conditions. A private
repository does not cancel rights granted to recipients of covered copies.

Before customer distribution, complete a file-level ownership/provenance review:
JAKH-original code, upstream modifications, copied material, dependencies and
third-party contributions. Establish who holds rights and whether contributors
assigned them. Review which genuinely owned, separable code can be offered under
a compatible proprietary commercial licence. Preserve upstream licences, notices
and recipients' existing rights; do not simply replace the root licence or assume
past grants can be revoked. Obtain an IP lawyer's review of the resulting licence,
distribution model and customer/implementor terms. No licence was changed here.

Relevant primary sources: [combined LGPL/GPL v3 text](https://www.gnu.org/licenses/lgpl%2Bgpl-3.0-standalone.html),
[GNU licence FAQ](https://www.gnu.org/licenses/gpl-faq.en.html), and
[upstream module licence compatibility table](https://apps.odoo.com/apps/upload).
The compatibility table permits proprietary modules with compatible dependencies;
it does not establish ownership or automatically relicense JAKH's current modules.

## Hosting design that best matches the new requirement

Recommended research/prototype target: customer-owned cloud and customer-owned
database/files/backups, with a locked confidential application workload. JAKH
owns the build/signing and code-unlock keys in a separate account; implementors
use only ERP/MCP permissions. A hosting provider can operate the customer's
infrastructure. This is a candidate architecture, not proven JAKH functionality.

Ordinary Docker, private registries, Python bytecode, obfuscation, disk encryption
and a licence-check URL are insufficient protection from the administrator of the
machine running the current Python application. A plain Confidential VM also
does not solve a customer guest administrator's access to plaintext files.

The candidate needs all of the following together:

- An attested, production confidential runtime with measured boot, no debug/SSH,
  no arbitrary command overrides, no unapproved mounts, and memory protection.
- A bootstrap containing no plaintext proprietary JAKH payload. Encrypt protected
  modules before shipment; an ordinary base image must not expose them in any
  layer, cache, build context or recovery bundle. Google explicitly assumes the
  workload container image may be viewable by others: confidential execution
  alone does not protect code already included in that image.
- JAKH-controlled key release only to the exact authorized workload configuration,
  accepted production measurements, selected release, customer/project identity,
  fresh attestation and approved code payload digest. The customer must not be
  able to change the key-release policy in JAKH's separate account. Protect tokens
  from replay and keys from logs, crash dumps and persistent disks.
- Decryption only inside the protected workload; no plaintext JAKH code in customer
  backups, object storage, public images, application downloads or support exports.
- Separate customer control of database credentials, file storage, residency and
  backup/export. The application necessarily processes their data while running;
  do not say data never enters application memory.
- Harden ERP administration: no arbitrary Python/server actions, addon upload,
  shell, unsafe report expressions or file-read path that could let an ordinary
  ERP administrator export decrypted application code. Treat customer-controlled
  database contents as hostile input. Existing application vulnerabilities remain
  inside the threat model; hardware encryption does not repair them.
- Exact approved releases per customer; cloning a disk/image to another customer
  must not unlock it. Plan signed key rotation, revocation and availability with
  agreed recovery/grace arrangements that do not destroy or hold customer data
  hostage. Customers retain independent backups and usable export/recovery paths.

Start the technical evaluation with Google Confidential Space because current
JAKH operations are on Google Cloud. Its production image disables remote access,
protects the workload from operators and supports attestation. It has no durable
local state; external database/filestore, PDF sandboxing, multiple workers,
websocket traffic, logging, patching and unattended restart need a real design
and compatibility test. Inbound application ports are supported when declared.
Do not assume the existing Docker/socket/AppArmor release scripts can be reused.

Azure confidential containers with attestation, secure key release and encrypted
filesystem support are a documented alternative if the GCP prototype fails the
required protection/operations tests. No provider or region/cost has been selected
for customer purchase, and no cloud resource was created by this review.

Primary sources: [Google security model](https://docs.cloud.google.com/docs/security/confidential-space),
[production/debug images and storage limits](https://docs.cloud.google.com/confidential-computing/confidential-space/docs/confidential-space-images),
[workload networking/configuration](https://docs.cloud.google.com/confidential-computing/confidential-space/docs/create-customize-workloads),
[Azure confidential containers](https://learn.microsoft.com/en-us/azure/container-instances/container-instances-confidential-overview).

Fallback: JAKH-controlled application hosting with only database/files on customer
hosting. This avoids delivering server code to the customer, but the owner has
not accepted JAKH as the application host. Treat this as an alternative only.
Independent ordinary hosting transfers operations to that provider, but its
privileged operators remain able to inspect code unless equivalent controls exist.

No architecture makes theft or imitation impossible. Browser-delivered JS/CSS,
screen designs and exposed schemas cannot all be kept secret from users. Protect
server-side business logic, credentials and build assets; prevent trademark use
through appropriate commercial/IP terms. Do not promise an unbreakable product.

Not being the hosting owner does not itself remove JAKH's software, support or
data-processing duties. Assign roles, access, incident response, backups and
liability contractually based on actual activities and applicable law. Plan no
standing JAKH access to customer records; customer-approved time-limited support
sessions and scrubbed logs. Implementation through an AI provider also processes
customer data and needs a separately approved scope. See the
[UAE official overview](https://u.ae/en/about-the-uae/digital-uae/data/data-protection-laws).

Before calling this solution ready, prove extraction resistance from a test
customer project-owner account: image pull, disk/snapshot export, debug-mode boot,
policy/command/env change, cloned deployment, token replay and attempts through
ERP administration, logs and crash dumps. All must fail to reveal protected code.
Then prove two-customer separation, EN/AR workflows, PDF/websockets, restart,
matched backup/restore, signed upgrade and failure recovery. Independent security
review is required evidence; no such test was performed in this audit.

## MCP implementation without code access

Each customer has `https://<customer>/jakh/mcp`. The AI app signs in using that
implementor's named, customer-scoped account. The server uses application access
rules, not direct SQL. An active subscription report is required on customers.
OAuth consent gates drafts; API keys are read-only. Business approvals, posting
and payments remain explicit actions by authorized users.

Current source supports reads, preview/import drafts and limited Designer drafts.
The Data Centre explicitly lists guided/UI-only and specialist setup routes.
Full implementation exclusively through MCP is not built. Add narrowly scoped
configuration tools only after defining a dedicated implementation role:
temporary per-customer assignment, allowed companies/modules, reviewable diff,
preview/validate/apply with a version check, before/after evidence, expiry and
revocation. Avoid technical Settings administrator access as a shortcut. Keep
configuration tools separate from deployment keys and ordinary financial approval.

Real acceptance must cover consent, reads, one reviewed draft import, expired and
revoked credentials, role removal, subscription expiry and a second customer's
inaccessible data from an actual supported AI client. Demo staff/owner are
intentionally refused MCP on the public demo; a valid CRM demo lead is required.

## Shared configuration and clean customers

Package reusable demo settings, Designer fields/screens/reports and defaults as
versioned shared configuration. Same image, module inventory, migrations and
reusable profile for fresh customers; customer legal entities, accounting/taxes,
approval limits, identities and external credentials are implementation inputs.
Do not copy sample transactions, approvals, lead access, nightly reset or mail
suppression into customers. Each selected release needs a clean-customer test and
a restored-customer upgrade test; preserve intentional existing customer settings.

Specific gaps: R44's `demo_r44_settings.py` enables additional analytic/stock/CRM,
route, company and AI settings absent from the older shared `customer_product.py`
profile. Existing parity tests compare older showcase/profile sources and do not
prove R44 parity. `tenant.py stage_init` follows an older provisioning route and
does not invoke `apply_fresh_product_defaults`; its launcher is still release-bound
to R15. Reconcile both supported enrollment paths with the selected release.
Do not enable demo sample creation or hardcode a customer's financial policies to
make a parity test pass. Define and test a reusable configuration contract first.

## Four upgrades per year and 15-customer operation

Per-customer plan/rehearsal/cutover/rollback tooling exists. Central orchestration
and desired-versus-installed reporting are explicitly unaccepted in the managed
service policy. Four upgrades is a cadence, not a reason to push a failed image.

Build a JAKH-controlled release catalogue and fleet register: customer ID,
deployment identity, region, desired release/digest, observed release/digest,
schema/addon versions, configuration profile, supported migration path,
maintenance window, backup/restore evidence, customization inventory, last
rehearsal/cutover result and incident state. Never store record contents or database
credentials in that catalogue. Keep deployment agents separate from implementors.

Workflow: choose customer/cohort and target -> validate compatibility -> rehearse
on an isolated matched copy -> confirm backup and freeze writes -> deploy signed
immutable image and migrations -> verify owner/roles, customer customizations,
critical workflows and PDF -> record actual versions. One internal acceptance
target, then a small first batch, then bounded batches. Failed customers stop and
remain visibly non-current; fix and retry rather than forcing through. Rehearsal
copies must have no live mail, bank or external integration side effects.

Rollback must respect schema compatibility and writes after cutover. An older
image alone is not a database rollback. Quarterly application updates can be
selected centrally even when each customer's database lives in their own project.
Customer cloud owners can revoke operational access; technical controls cannot
override their ownership. No fleet-wide update or scheduler was run or created.

## Primavera selection and actual integration coverage

Select **Primavera P6 EPPM first**, with a REST adapter, and preserve P6 XER/XML
file exchange for customers using standalone P6 Professional. This is an
engineering/commercial recommendation: established contractor use and the fit
with JAKH's existing schedule importer. We did not find audited, comparable
current sales totals proving that any one product is numerically the best seller.
Do not confuse standalone P6 Professional with an EPPM REST server.

Evidence: Oracle says thousands of organizations use P6; its 2026 Red Sea Global
announcement describes a P6/Aconex deployment covering over 23,000 users. These
support choosing P6 first, not a global market-share ranking. Primavera Cloud and
Unifier remain required separate adapters rather than aliases for P6.

| Requested capability | Found in JAKH | Acceptance still needed |
|---|---|---|
| P6 XER/P6 XML/MS Project XML import | Schedule parser, WBS matching, activity/float/critical information, draft progress | Current selected-release regression and representative customer files/calendar/percent-complete cases |
| Export | WBS as MS Project XML | Not a full P6 bidirectional activity/resource/cost synchronization |
| Inbound P6 progress | Scoped, versioned JSON integration inbox; duplicate identity/hash checks, source mapping and business review | A live Oracle adapter, credentials, polling/checkpoints and outbound reconciliation |
| Project cost/earned-value tracking | Existing JAKH project control and progress workflows | Actual Oracle-to-JAKH-to-Oracle currency, cost-code and period reconciliation |
| P6 EPPM live two-way | No complete live transport found | Build and test P6 REST adapter, customer/version capability discovery and operational monitoring |
| Primavera Cloud | No dedicated connector found | Separate REST/OAuth mapping and acceptance |
| Unifier | No dedicated connector found | Customer shell/business-process mappings and supported REST workflows |
| 4D | No BIM element-to-activity model/timeline synchronization found | Select compatible BIM/4D system, stable element IDs, model revisions, schedule links and playback acceptance |

The UI itself describes progress as synthetic imported snapshots, not a live
Primavera connection. No Oracle tenant, account or licensed sandbox was supplied;
research selects a product but cannot produce real end-to-end acceptance.

Define schedule master as P6, accounting master as JAKH, and an explicit owner for
every shared field. Use stable external IDs and WBS/cost-code mappings, supported
calendars/timezones, currency/rate/period rules, idempotent outbox/inbox, conflict
review, revisions, loop prevention, rate limits/backoff, dead-letter/replay and
visible last-success/error/reconciliation reporting. External updates prepare
reviewable operational facts; they never silently approve or post money.

Tests before first-customer readiness: P6 schedule import, authorized JAKH progress
writeback, P6 readback, approved cost totals/currency reconciliation, repeated
messages, partial failure, timeout/retry, changed credentials, outage/recovery,
cross-company/customer denial and the chosen release's upgrade. Cloud, Unifier
and 4D need their own acceptance; completing P6 does not accept the others.

Sources: [P6 EPPM integrations](https://docs.oracle.com/en/industries/construction-engineering/primavera-p6-project/26/integration.html),
[P6 adoption description](https://docs.oracle.com/cd/F37378_01/English/install_upgrade_planning/analytics_planning_sizing/81681.htm),
[2026 Red Sea Global announcement](https://www.oracle.com/news/announcement/oracle-to-help-improve-construction-visibility-and-results-for-red-sea-global-2026-01-27/),
[P6/Cloud differences](https://docs.oracle.com/cd/E80480_01/English/admin/p6_eppm_migration_guide/246407.htm),
[Unifier integration guide](https://docs.oracle.com/en/industries/construction-engineering/primavera-unifier/26/integration-interface/introduction-10280474a.html).

## Checks actually performed in this audit

- Fetched origin and inspected worktree/branch state without editing Claude's work.
- Read current Claude coordinator/release discussions and relevant preserved
  decisions; checked code, handover and policy claims against each other.
- Ran 79 existing customer-product, tenant-record, tenant-tool and gateway tests
  on `wt-r45-demo-data` at `ffb4c52`: all pass, no skips. The first sandboxed run
  failed one local HTTP bind; rerun with loopback permission passed all 79. These
  are portable/mocked checks, not native/live/first-customer acceptance.
- Fresh unauthenticated live checks at 07:06 UTC: browser-style login 200,
  protected-resource metadata 200, authorization metadata 200, MCP 401 with the
  resource challenge. Generic Python client receives 403. Actual cause of that
  response and real AI-provider sign-in remain unverified. No consent or data read.
- Corrected the stale flat-$10 onboarding sentence to the existing approved packs;
  recorded per-customer selected release targets and MCP implementation limits.
- No local-demo refresh, paid provider call, cloud purchase, source licence change,
  source reclassification, live database write or deployment occurred.

## Next work in priority order

1. Ownership/licence audit and protected customer-hosting prototype. Do not ship
   plaintext proprietary code or claim exclusivity before these gates are resolved.
2. Close clean-customer configuration/provisioning gaps and prove both enrollment
   paths; define the delegated implementor role and controlled MCP setup tools.
3. Continue the accepted R44 -> R45 -> R46 -> R47 work, preserving all existing
   safeguards, real browser checks and exact-parent release evidence.
4. Build and accept P6 EPPM two-way integration on an authorized licensed test
   environment; keep Cloud, Unifier and 4D gaps explicit until independently tested.
5. Implement the fleet release register/operator and rehearse a multi-customer
   quarterly rollout with safe partial failures and recovery.

Existing managed-service gaps (session policy, matching live backups/freshness,
customization compatibility and recovery targets) remain in
`deploy/MANAGED-SERVICE-POLICY.md`. Nothing here marks them accepted. See
`gaps.json` for the complete compact continuation register.
