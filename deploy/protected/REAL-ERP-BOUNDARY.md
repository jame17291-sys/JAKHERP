# Actual ERP protection — boundary review after the hardware fixture

Historical inspection baseline,19 November 2026. Subsequently implemented and
tested the separate [internal offline rehearsal](INTERNAL-ERP-REHEARSAL.md);
its evidence supersedes the inspection-only status below. Customer/hardware
acceptance remains pending. At the inspection stage, no ERP
process, database, licence, permission or live service was changed. The local
ERP demo stays paused; the retired public cloud fixture must not be reused.

## Confirmed milestone and its scope

The public dummy hardware flow passed native Google WIF/STS and independent
key-project KMS Decrypt evidence. All immediate test cleanup actions passed
twice; only scheduled key destruction remains (20 November17:44:43UTC).
[Receipts and limitations](../../handover/protected-customer-prototype-2026-11-19/README.md).
This demonstrates the key-release mechanism; it does not demonstrate protection
of the actual ERP or extraction resistance against a hostile customer owner.

## Distribution boundary

The owner reports sole development from official Community using OpenAI/Claude,
private backend accounts only, and no backend source given to others. This
resolves the reported contributor/distribution questions; it is not verification
of every file's originality, copyright status or third-party rights.

Current source facts: root COPYRIGHT and all13 JAKH manifests declare LGPL-3.
The upstream fork builder modifies engine files. The meeting recording controller
contains an explicit upstream LGPL adaptation notice. Browser JavaScript/XML
assets are delivered to users by design. No bulk proprietary relabelling is
justified by the absence of other human developers or public repositories.
[File-level IP input](IP-REVIEW.md) remains the source boundary register.

LGPLv3 section4 addresses combined works and modification/relinking rights.
Pinning an entire combined ERP image so only JAKH-approved engine versions can
unlock must be reviewed against those conditions; an encrypted image is not
itself licence clearance. Review both distribution obligations and actual file
boundaries before adding real business code to the fixture-only builder.
[Primary LGPL terms](https://www.gnu.org/licenses/lgpl-3.0.en.html).

Two architecture candidates remain to assess: a protected combined runtime with
a legally/technically accepted mechanism for required upstream rights; or a
separate protected JAKH service with reviewed API boundaries and an independently
modifiable ERP foundation. Process separation alone does not decide legal status.
Do not claim either candidate already fits the full existing ERP or that every
original addon is automatically eligible for a proprietary licence.

## Customer database and administration are outside the code-authority boundary

The customer is intended to own its database. Database superuser changes do not
pass through ERP UI permissions. Treat database content as input, not as proof
that code, administrators, subscription state or keys are JAKH-authorized.

In the inspected native20.0 local source, ir_actions.py:1015-1018 executes stored
server-action code with safe_eval; its evaluation context includes the ORM
environment at1129 onwards. ir_model.py:54-59 creates computed functions from
stored code. QWeb also compiles templates. These are intended extensibility
features, not proof of a vulnerability. They create additional trust boundaries
for a customer who can change SQL data while trying to extract protected code.
No extraction or sandbox escape was executed or established in this review.
Odoo's own security guidance reserves evaluation for trusted privileged users.
[Primary security guidance](https://www.odoo.com/documentation/20.0/developer/reference/backend/security.html).

Existing JAKH Designer has reviewed JSON schemas, approved business-model targets,
controlled writes and version checks. Its automation builder does not accept
user-authored Python; it uses bounded action types. Preserve these business
features. The present general Settings-admin guard is not a substitute for a
restricted implementor role, nor a defence against a database superuser.

MCP entitlement status/dates and client-registration secret are currently read
from ir.config_parameter. That is application authentication/configuration, not
an independent source-key or commercial-release authority. Customer-controlled
DB values must never become sufficient authority to unwrap proprietary code.
The current MCP tool catalogue also says setup/specialist workflows use the UI;
full implementation by a team without source access is not accepted yet.

## Acceptance work before real-source packaging or onboarding

| Boundary | Required concrete evidence |
| --- | --- |
| Eligible code | Selected release/file inventory, adapted/upstream/browser split, notices, approved distribution and commercial terms; existing licences retained until a reviewed change. |
| Authority | JAKH-owned signing/unlock authority outside customer administrator and SQL control; signed customer/release assignment; bounded revocation/replay/relay design. |
| Executable inputs | Inventory server actions, computed fields, templates, developer tools, module installs, uploads and exposed object methods; demonstrate that allowed configuration cannot read files/keys or substitute executable code. |
| Hostile owner | Attempt image/disk copies, clone/debug boot, altered args/env/mounts, metadata changes, SQL/admin paths, logs/core dumps/cache and key/token relay on synthetic data. No claim from static inspection alone. |
| Full runtime | Native workers, web/PDF/websocket paths, scheduled tasks, attachments, migrations and restart/restore operate with no plaintext proprietary source in images, disks, backups or logs. |
| Implementor MCP | Separate limited role, narrow setup operations, preview/diff, approval/audit/version checks, temporary authentication and revocation; preserve ordinary permissions and two-customer isolation. |
| Product release | One accepted demo/customer code/configuration contract; clean customer initialization without fictitious records, preserved customizations and matched DB/files backup/restore. |
| Upgrade fleet | Desired/observed customer release pins, chosen rollout targets, compatibility/migrations and failure recovery; four planned releases a year is not yet a deployed service. |

Database and attachment ownership remains with the customer. Source-protection
keys and customer-data encryption/backup keys have different purposes and owners.
Avoid promising zero legal/data responsibility solely because hosting is owned
by a customer. Actual responsibilities depend on the implemented access/support
model and agreements.

The first next implementation work is to map these boundaries against the chosen
release and define a restricted runtime/configuration contract. Do not switch
off legitimate business features, change manifests globally, package actual ERP
source or launch another paid test as a shortcut. The earlier14-item
[gap register](../../handover/customer-release-integration-2026-11-19/gaps.json)
retains R47, customer parity, MCP/fleet, P6 EPPM, Primavera Cloud, Unifier and4D.
