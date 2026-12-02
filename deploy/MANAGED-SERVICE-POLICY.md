# JAKH managed customer service

Owner requirements recorded 5 November 2026. This is the target service policy
and implementation backlog, not a claim that the controls below are deployed.
It supplements CUSTOMER-ONBOARDING.md and CUSTOMER-SETUP-PLAN.md. Customer data
remains isolated even when all customers run the same maintained product release.

## Named users and device sessions

Every person has their own account and permissions in their customer's ERP.
Subscription seats count people, not their permitted devices. Customer accounts
and credentials are never copied between customer databases.

Owner confirmed 5 November 2026: one computer session plus one mobile/tablet
session per user. A successfully authenticated new
computer login revokes the previous computer session only; a successfully
authenticated new mobile/tablet login revokes the previous mobile/tablet session
only. Laptop plus phone/tablet therefore works concurrently. Failed logins and
an unfinished MFA challenge must never revoke a working session. Multiple tabs
sharing a browser session do not count as additional logins; another browser or
private window is a new session in its category.

Device type is a classification, not proof of who is using a device. IP address,
screen size and browser user-agent alone cannot establish that it is the same
person. Use a reviewed device-registration flow, verified new-device enrollment
and strong authentication; unknown classifications must not gain an extra slot.
Changing a classification must not let a browser evade the slot limit. Treat
service/API credentials separately with explicit scopes, audit and rotation;
they must not acquire extra interactive-user seats or bypass suspension.

Implement a database-backed, customer/user/category session registry, with
atomic replacement after complete authentication and keyed session identifiers
(never raw session cookies in audit logs). Enforce revocation server-side on
every protected request, including file downloads and long-lived connections.
Notify an open revoked screen promptly; a suspended screen is rejected when it
resumes or sends a request. Already delivered data cannot be remotely erased.
Provide device history, logout-other-devices and an understandable replacement
message. Password reset, account suspension and incident revocation must expire
the relevant sessions consistently across workers. Preserve native CSRF,
password hashing, MFA and database isolation.

Acceptance: computer A then B rejects A; computer plus mobile works; mobile A
then B rejects mobile A; tabs continue; failed login leaves sessions intact;
simultaneous logins resolve to one winner per category across workers; revoked
RPC, download and websocket access fails; classification spoofing does not gain
slots; sessions cannot cross customers. Test real HTTP authentication, not only
helper functions.

Current gap: native individual accounts exist; this specific device-slot policy
has not been implemented or accepted.

## Backups and the 24-hour recovery-point target

The maximum acceptable recovery-point age is 24 hours. This measures how much
recent data could be lost, not how long restoration takes. Restoration time
needs a separately measured target. A scheduled daily job alone cannot guarantee
the recovery-point target when jobs fail or take too long.

Store recoverable customer backups in private object storage with the same
cloud provider, outside the ERP VM and disk, in the customer's approved project
and location. A separate region is subject to the customer's residency needs.
Backups contain a consistent database and matching attachments, custom models,
Studio definitions and values, permissions, approved configuration and exact
release/migration identity. Keep secrets in their approved recovery mechanism,
separate from source control and general evidence.

Proposed operating margin: two completed backup opportunities per day, daily
remote integrity checks, prompt failure retries, a warning at 18 hours and a
critical incident before/at 24 hours. An independent cloud monitor must observe
the last successful *recoverable snapshot time*, not merely the most recent job
start or upload time. Monitoring must still work when the ERP VM is unavailable.
Record and report an actual missed target; do not silently advertise compliance.

Retain 35 days as the initial existing deployment policy, subject to the signed
customer agreement. Restrict backup deletion separately from the ERP identity,
encrypt data, verify uploaded contents and restore into isolation monthly and
before a significant upgrade. A storage lifecycle rule is not immutable backup
protection. Review retention protection and its costs before enabling it; a
locked Google Cloud Storage retention policy cannot later be reduced/removed.

Current gap: per-customer daily cloud backup, alerts and monthly database
restore tooling exist. The legacy backup helper dumps an online database and
archives files afterwards; its assertion that files can never be missing is not
sufficient recovery evidence under concurrent deletion/garbage collection. Use
coordinated writes/garbage-collection control or a proven matching snapshot
method, verify every referenced attachment, and prove permissions and owner
access after restore. Fresh-customer acceptance already proves a quiesced matched
restore; it does not certify every scheduled live backup. Independent freshness
monitoring and a strict fleet-wide 24-hour target remain unaccepted.

## JAKH-controlled releases

JAKH owns the release decision. Customer application administrators have no
permanent opt-out or version selector. Customer onboarding must specify managed
updates, maintenance windows, notices and the required hosting permissions.
Because current hosting is in customer-owned cloud projects, a project owner can
revoke JAKH's infrastructure access. Software cannot override that ownership;
report that customer as blocked/non-current and resolve access operationally.
The optional support login is separate from narrowly scoped deployment identity.

All customers target the same immutable, tested JAKH release. Roll out through
an internal acceptance environment and a small first batch, then the remaining
customers in bounded batches. Track desired versus installed image, schema and
addon versions for every customer, with success/failure receipts and bounded
retries. Brief version differences during rollout or incident recovery are
expected; the objective is convergence without permanent customer forks.

Before each cutover: compatible per-customer upgrade rehearsal, fresh verified
database/files backup, customer-specific Studio compatibility checks, controlled
writes, and health/owner/workflow/PDF tests. Customers receive notice and a managed
maintenance window, rather than an approve/reject button. A failed rehearsal
blocks that customer's cutover and alerts JAKH; mandatory updates never justify
forcing a known broken migration. Fix it and resume rollout.

Never run an old image against an incompatible newer database. Use reviewed
forward recovery or a matched pre-upgrade restore, accounting for later writes.
Preserve data and incident evidence. A failed update must not delete customer
customizations, reset their database, or activate subscriptions as a side effect.

Per-customer plan, rehearsal, cutover and backup-based recovery exist.
For a quarterly review, record the approved release and exact image ID for
each tenant. On each authorized customer host, export the quarterly status.
The observation contains the tenant name, timestamp, recorded and running image,
recorded release and service availability.

```sh
umask 077
sudo python3 deploy/release/tenant.py --tenant customer-a release-observation > /private/customer-a.json
```

```sh
python deploy/release/fleet_release_plan.py \
  --selection /private/quarterly-release-targets.json \
  --observations /private/customer-host-observations.json \
  --max-observation-hours 24
```

The selection has a `campaign` such as `2027-q1` and a `targets` list. Each
target contains `tenant`, `release`, `image_id` and numbered `wave`. The
observations can come from one file listing all observations or from repeated
`--observations` options for individual files. Use the image ID from the
accepted build receipt. Keep the files private and transfer them through
authenticated customer-approved channels.

The report identifies the first incomplete wave and holds it when a status is
missing, stale, unavailable or conflicts with the exact image recorded on the
host. Add `--target-for customer-a` to the same planner command to export only
that eligible customer's selected target. Share that one file with the
customer's authorized deployment operator.

```sh
sudo python3 deploy/release/tenant.py --tenant customer-a --selected-target /private/selected-target.json release-plan
sudo python3 deploy/release/tenant.py --tenant customer-a --selected-target /private/selected-target.json release-rehearse
```

Use the same file when running `release-cutover` in the authorized maintenance
window, after the individual rehearsal passes and its evidence is reviewed. The
host tool checks that the tenant, release and image match the file and that the
campaign and wave agree with the previous phase's receipt. Collect a new host
observation after cutover before advancing to the next wave. Central scheduling,
deployment identities and a live fleet rehearsal still need their own acceptance.

## Studio and a common core

Keep one maintained product image. Customer changes live in their own database
as bounded metadata and manual fields/models, not edits to JAKH/native source.
JAKH Designer already stores revisions, creates inherited form views and manual
custom fields, and creates separate custom-screen models, views, menus and access
rules. Preserve these records and their business data during upgrades.

Protect stable extension points and field identities. Inventory and export
customizations before upgrade; capture definitions, revisions, permissions and
record/field-value fingerprints. Rehearse the actual customer's copy. Verify
menus, forms, custom fields and values, screen records, company restrictions,
reports and automation after migration. When a core model/view changes, supply
an explicit compatibility migration and repeat these checks. Never silently
disable/delete a page or drop fields to get an upgrade to pass.

Separating metadata from code protects the shared core, but does not guarantee
that every customization is compatible with every future change. Compatibility
is JAKH's responsibility as release operator. Arbitrary uploaded executable code,
Python/SQL and core security/accounting overrides are outside the bounded Studio
contract; review genuine product extensions centrally.

Current gap: customization separation exists. A repeatable customization
preservation/compatibility gate on populated customer upgrades remains required.

## Implementation order and evidence

1. Implement the confirmed computer plus mobile/tablet session rule and the
   session registry and native HTTP/MFA/revocation regressions in isolated fixtures.
2. Harden and rehearse scheduled matched backups; add independent cloud
   freshness monitoring and tested escalation before claiming the 24-hour target.
3. Add the Studio inventory/preservation gate to the existing per-customer
   upgrade rehearsal, covering populated custom screens and forms.
4. Add central release inventory and deployment orchestration using those gates;
   rehearse two separate fictional customers, including a blocked/failing upgrade
   and safe resumption. Accept a real customer's permissions/maintenance record
   before enabling their agent/job.

Keep R19's accepted immutable candidate unchanged. These are subsequent release
requirements; no live service was changed when this policy was recorded.

References: [OWASP session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
for server-side session revocation and simultaneous login handling;
[Google Cloud Storage retention](https://docs.cloud.google.com/storage/docs/bucket-lock)
for retention controls and the irreversible lock boundary. JAKH's current behavior
above is based on its checked-in source, not claims about Enterprise Odoo Studio.
