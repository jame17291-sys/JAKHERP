# Functional navigation groups — 10 November 2026

The owner requested fewer standalone left-hand apps, grouped by the work people do.

| Group | Sections |
| --- | --- |
| Sales & tenders | CRM & Opportunities; Sales & Quotations; Tender & Estimating |
| Projects | Project register; WBS/budgets; Timesheets; existing project planning and controls |
| People & HR | Employees; Time Off; Attendance; Expenses & reimbursements; My training; Training & induction |
| Productivity | Contacts; Team Discussions; Calendar; My Tasks |

Timesheets record time against projects. Expenses belong to employee services;
Finance retains its existing approval, posting and payment controls. Sales teams
remain in CRM, while Team Discussions means messaging. Customer/supplier views
remain available in their business areas. Procurement, Stores, Commercial,
Plant, Finance and the other existing functional areas remain separate.
Studio stays available to its own authorized design roles.

Twelve former standalone app roots move into these groups. The restored fixture
owner sees 16 top-level areas. Ordinary users see their designation workspace and
existing native permissions; empty group headings are hidden. Native menu IDs,
actions and group restrictions are retained. Customized HR workspaces explicitly
retain the training section that used to be under the HR root. No access groups,
record rules, financial workflows or existing records are changed.

English/Arabic labels and the in-product knowledge handbook explain the new paths.
Source versions: core 20.0.2.25.0, resources 20.0.1.19.0 and estimate 20.0.2.7.0.
Operations 20.0.6.21.0 / workflow 20.0.2.11.0 carry the previous form simplification.

## Verification and hosted execution

A newly restored synthetic database passed 11 native navigation, workspace and
resource translation tests. The exact hosted read-only check compiled eight owner
forms across English/Arabic and checked group labels, map placement and direct
CRM actions. A rolled-back old-to-new hierarchy comparison checked all 27 active
internal fixture users: their existing business action menus match exactly after
excluding only the four affected grouping/landing actions. The shared navigation
and handbook frontend suites also passed. These checks use no retained/live data.
See verification.json for the sanitized evidence.

The R21 owner-run package combines these groups with the earlier form changes.
It accepts the exact verified R19 public parent or the exact completed R20 update
from commit 1a4e120e26fd04bd1b14c04f020cc02cdc295692. An unfinished or unexpected
R20 is refused. The same reset/release lock prevents concurrent execution.
Twenty-five product files across five addons are overlaid on the accepted image;
37 product/control files are transported with checked hashes. The native engine,
PDF image, website and OPS remain the accepted versions.

The controller verifies the parent guard/config/versions, builds without network,
takes a cloud-verified matched cold checkpoint, restarts the parent and rehearses
on an isolated physical clone. It checks original business/custom fields, Studio,
credentials, menu action visibility for existing users and audit changes. A fresh
matched recovery pair precedes the real upgrade. HTTP, websocket, governed PDFs,
scoped native response times, daily backup restore and matching nightly golden
restore gate public routing. The job journals to systemd and survives SSH loss.
It preserves the old app and final recovery pair; pre-commit failures recover the
matched parent when necessary. A source rollback alone must not downgrade the DB.

Use the current commit's deploy/release/run_public_form_navigation.sh with the
same full commit as its argument. Do not run the older separate R20 command.
If disconnected, inspect the printed service journal instead of launching again.

**Hosted application is pending the R21 owner-run receipt.** Last confirmed public
release is R19. Signed-in browser acceptance remains a separate check after the
hosted update. Direct agent SSH was rejected by automatic approval review, so
execution on this VM remains owner-operated in Cloud Shell.

## Hosted preflight stopped — 10 November 2026

The owner returned the actual journal of `jakh-form-navigation-20261110T103602`.
It exited 1 in `upgrade_checked`, on the isolated menu/action comparison. The
original business/custom-value and audit checks before that line passed. The
public database upgrade and public routing step were not reached. Parent restart
and rollback safety ran; signed-in public status is not independently reaccepted.
See hosted-preflight-stop.json. A collected transient unit can show not-found /
inactive and default Result=success; those properties do not override the saved
journal's explicit failed exit. The earlier full native test results remain valid
for their synthetic fixture but did not reproduce this hosted difference.

Do not bypass or broaden the access guard. The next owner-run helper is
`deploy/release/run_form_navigation_review.sh`: it only copies the existing cold
checkpoint and stopped failed sandbox into disposable private comparison folders.
It runs the original and candidate native menu loaders without live data mounts,
prints source menu/action XMLIDs and aggregate affected-user counts, and removes
only its new comparison containers/folders. It does not update or restart public
services. Raw menu snapshots stay in private operation logs; no user identities,
credentials or customer values are printed. The failed sandbox/checkpoints remain.

### Diagnostic startup correction

The first owner-run diagnostic (`jakh-menu-review-20261110T110624`) exited in
257 ms, before its first Docker inspection: shared R.run logging had no WORK
path. Initialize R.WORK to the validated private failed-release root before any
host probe. A full mocked-controller regression reproduced the missing path,
then passed after correction, including private-copy cleanup and no public
container stop/start/restart. All five diagnostic tests and transport hashes pass.
The initial diagnostic created no comparison database and changed no public ERP.
Its startup failure does not resolve the original menu-access difference; rerun
only the corrected diagnostic, not the publication controller.

### Hosted menu comparison and focused layout review

The corrected diagnostic completed successfully. The owner-returned summary
shows only removals, including tender/estimating, employee services, timesheets,
calendar and discussions for multiple role sets. The local 27-user old-to-new
parent comparison was insufficient to establish hosted acceptance. A second
fresh native test now explicitly initialized all installed JAKH addons from R19
source 2035dec, captured menus, replaced source, upgraded only the five R21 addons
and captured menus again. It still reported 27 users / zero differences; see
local-phased-upgrade.json. Do not infer a hosted fix from this local result.

The extended diagnostic reports the affected headings' active status, parent,
action and group XMLIDs, plus aggregate native-visible/blacklisted flags. Its
read-only payload was executed successfully on the fresh native fixture. Output
is compact to avoid another journal-tail truncation. No permissions, access
guards or product behavior were changed while this difference remains unresolved.

### Guarded hierarchy-index correction — core 20.0.2.26.0

The full hosted layout output reports 38 internal users, 36 affected. The new
headings exist, are active, have actions and no restrictive menu groups. Many
existing child actions disappear and the tender heading becomes blacklisted.
See hosted-layout-review.json. The stored subtree path is used by workspace
child/ancestor searches; it must agree with the actual parent links. The native
subtree move uses text-range ordering, which can vary by database collation.
The exact hosted trigger has not yet been proven: do not claim the next release
accepted until the hosted rehearsal succeeds.

Core now verifies the derived menu parent_path index after native moves and menu
configuration. If inconsistent, it invokes the native full index calculation,
verifies consistency and invalidates transaction menu caches. It does not change
actual parents, action links, menu groups, users, ACLs or record rules. Valid
paths need no rebuild. This also protects subsequent menu moves made by Studio.
A native regression deliberately damages one descendant path, moves its branch
and checks exact corrected paths plus unchanged actions/groups. All 14 native
navigation/workspace tests pass. The R19-to-five-addon synthetic sequence still
preserves all 27 test users' action menus. Eight bilingual forms and the exact
read-only hierarchy check pass; see menu-index-repair-verification.json.

The R21 controller additionally requires consistent menu paths, still compares
all existing users' action menus exactly, and now retains private before/after
menu snapshots on a refusal. It reports the checked user count on success. No
access-difference allowlist was broadened. The original four group-landings are
the only comparison exclusions. Publication wrapper progress now reads the
systemd journal every ten seconds using cursors while preserving the actual
service exit status. Job output remains in the journal and independent of SSH.
The latest owner-run publication command supersedes earlier attempts; it must
first pass an isolated fresh checkpoint rehearsal before reaching public upgrade.
