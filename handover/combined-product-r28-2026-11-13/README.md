# Combined R28 from accepted R25

Prepared for the owner's 13 November request to take all pending product work live.
**Not deployed until an owner-run receipt and hosted acceptance arrive.** Direct
agent SSH remains blocked by prior automatic approval review; do not bypass it.

## Catalogue permission correction after broad acceptance failure

Owner attempt `e5e505bb742188aeb7b08e61387c6de7c17bc691`, unit
`jakh-combined-product-20261113T154418.service`, stopped during isolated broad
acceptance after original business/menu preservation and primary forms passed.
Receipt directory: `public-r28-live-09a6c4d3c6d5`. The sanitized saved-log diagnostic
identified generated script line 270: every advertised catalogue dataset must be
readable by the actor. R25 was confirmed running; root free bytes were 2,856,214,528.
No live R28 cutover occurred.

Shared core **20.0.2.29.0** applies native model-read filtering to adapter-provided
entries before they are advertised or counted as covered. Module/guided entries
already did this; a director-only adapter (such as the complete setup workbook)
can reference HR/system datasets outside a particular director's actual rights.
Roles and model access are not broadened, and the acceptance assertion is retained.
Readable module/guided paths remain available. Fresh customer installations use
this same shared correction. Native tests cover both actual director/technical
catalogues in EN/AR and an extension trying to advertise an unreadable native model.

Capacity recovery additionally admits only the superseded failed
`public-r28-live-ac386edac69f` sandbox/preflight copies, with exact source
`c7da55e1ea6955965ba98b15cc40cd520a54ca34`, R25 parent identity and owner-observed
failed/rolled-back state. As before, every archive must pass cloud readback, all
running/stopped container references and signatures must be rechecked, and only
the two disposable subdirectories may be removed. Its logs/controls and the newer
`09a6c4d3c6d5` failure/evidence remain intact. The 3 GiB guard is unchanged and the
30 GB boot disk is not resized. No blanket image, volume, release or cache prune.

Transport checksum pins are refreshed for the changed core manifest; historical
pinned Git commits are immutable. Earlier R23–R27 or failed R28 commands remain
unsuitable for deploying this full product and must not be rerun.

## Saved comparison reviewed: conditional existing section

The owner's saved comparison for `public-r28-live-ac386edac69f` confirms 38
users checked, 14 affected, no removed triples, committed false, database_changed
false, original_stopped false and rolled_back true. Five new menu/action triples
were added, plus menu 638/client action 943 for seven users. A separate read-only
native metadata lookup identified that extra triple exactly as
`jakh_portal.menu_area_contract_administration` / `ir.actions.client` /
`jakh_portal.action_area_contract_administration`. R25 image `8378898b3326` was
running and root disk had 3.5 GB free (88% used).

The Contract administration heading becomes visible when a role gains its first
supplier child. The controller now admits that one exact existing heading only
for a user who lacked it in the canonical baseline and sees one of the two exact
approved new supplier child actions. Users who already had the heading retain
its original comparison, so deleting it still fails. A heading without its approved
child, any different heading/action, any unknown business shortcut and every
original shortcut removal still fail. Native acceptance verifies the heading is
the unchanged `jakh_area` section, has the exact section parameter and parents both
supplier menus. No business access or role grants are changed by this correction.

The native numeric-ID failure was reproduced, named comparison and the exact
conditional section case passed, and denial/removal cases are portable regression
tests. This replaces the earlier pending saved-comparison review below. A new
owner-run guarded rehearsal is still mandatory; no successful R28 receipt exists.

## Second attempt: cleanup completed, preflight identity mismatch

The owner supplied `jakh-combined-product-20261113T112751.service` output:
all six retired copies were archived, cloud-readback verified and removed. No
live volumes or images were removed. Free space at cleanup completion was
4,841,537,536 bytes; subsequent rehearsal files consume some of that headroom.
The isolated upgrade reached menu comparison and stopped before live cutover.
No success receipt exists; R28 must not be described as deployed.

Root cause in the additive-menu comparison: the shared `MENU_SNAPSHOT` emits
numeric database menu/action IDs, whereas the five approved additions are source
XML IDs. Therefore the additions were never stripped before strict comparison.
The correction normalises both parent and candidate snapshots from actual ORM
metadata to source XML IDs. Records without XML IDs retain stable explicit native
ID identities, so unknown/custom menu changes remain detectable. No menu, role,
grant or business record is changed by this mapping. Existing-user inventory and
every original action still must match; the five exact additions remain the only
exceptions, with separate native group/access-policy checks.

Native verification on marked synthetic data reproduced the old comparison
failure with all five real additive menus and passed with the named comparison.
The canonical hierarchy probe still verified its exact rollback. Twelve targeted
release/cleanup tests and all 812 portable tests pass. Business/application code
and the earlier 936 native product tests are unchanged. The owner has been asked
to read the saved mismatch's aggregate additions/removals before another rollout,
to check for any additional real existing-menu changes; do not assume this mapping
alone explains every difference until that saved evidence is reviewed.

## Initial owner attempt and transport correction

Owner execution of `5fddb1c7003713b2f93020607aeaf5f48e634190` failed in 500 ms
at `configure()` because the bundle omitted `scripts/verify_material_lifecycle_forms.py`.
Unit `jakh-combined-product-20261113T112043.service` exited with status 1 before
`U.main()`, parent preparation, cleanup, image build or service/database changes.
Do not rerun that original command. The corrected transport includes the script
and its exact checksum. A new regression extracts the actual `git archive`
payload into a temporary directory and starts the controller with `--help`,
without using the original checkout. It reproduced the missing file before the
fix and passed afterward; all 11 combined release/cleanup tests pass. Application
code, schema, permissions and all release/recovery gates are unchanged.

## Scope

`deploy/release/combined_product_candidate.py` lists all 53 operational files
changed since exact accepted R25 (16 new files). Tests remain in GitHub/CI.
Versions: branding 20.0.1.17.0, core 20.0.2.28.0, operations 20.0.6.24.0,
portal 20.0.3.0.0, migration 20.0.1.2.0, MCP 20.0.1.1.0.
This ships the shared table/header wrapping correction, budget/material
provenance and installation traceability, supplier/consultant workflows and
revocation, plus Implementation & Data Centre. Earlier R26/R27 commands do not
ship this combined scope and must not run first.

Shared customer product code is the same. Fresh customers initialise empty of
fictional business records (`--without-demo`), not by cloning the public demo.
No demo enrichment or synthetic business approvals are applied during this update.
The Data Centre still labels ready workbooks versus specialist, guided and
controlled paths; this release does not claim all-screen workbook coverage.

## Exact parent and capacity

Fresh owner inventory confirms R25 running with no maintenance job active:

- `jakh-demo-r25-live`, source `907265e1b1f37f6ab0d7122ccca6fd403b498ffb`.
- Image `sha256:8378898b332644e81665981cfc16156c08516dd0610697f2847a62fe2fb5d408`.
- Accepted directory `public-r25-live-fa9dde4515a2`.
- One 30 GB boot disk, e2-standard-2; 2,488,983,552 root bytes free.

Read-only helper `8771384f51e7293f0c25485fe7c185ecb41e8376` found six disposable
`sandbox`/`preflight-before` directories, totaling 2,371,784,704 allocated bytes,
in the exact failed R21/R22/R23 attempts listed in `cleanup_combined_rehearsals.py`.
All have matching failed-source identities, rollback true, database_changed false,
original_stopped false, committed false, and no running or stopped container
references. The helper returned two active shared/external accounts, one current
membership and one account without a current membership. This aggregate includes
the native public account; it is not proof an actual supplier lost access.

Cleanup rechecks those identities, exact R25 and all container references under
the reset lock. It archives all six copies to the existing private backup bucket,
requires cloud readback for every archive, rechecks signatures/references/state,
persists archive evidence, and removes only the six disposable directories.
It keeps release metadata/logs, current data volumes, images and rollback controls.
No boot-disk resize, account upgrade or machine-type change is requested. The
existing 3 GiB guard remains mandatory after cleanup; if it fails, stop and inspect.

## Release and acceptance

`run_public_combined_product.sh FULL_REVIEWED_COMMIT` transports an explicit,
checksum-pinned file inventory and runs `update_public_combined_product.py` as
`jakh-combined-product-TIMESTAMP.service`. It survives Cloud Shell disconnects.
Never launch a second copy after disconnect; read the existing journal instead.

The controller retains the established matched cold checkpoints, private cloud
readback, isolated original-role rehearsal, fresh final checkpoint, strict original
business/Designer/financial preservation, bilingual view checks, governed PDFs,
native timing comparison, database-and-files rollback, daily backup restore and
nightly reset restore verification. Exact parent/source/receipt must match.
It additionally fingerprints original project parties and external memberships.
No automatic grant backfill is allowed.

Existing internal-user menu/action triples must remain identical after permitting
only five exact new triples: the two material menus, two supplier menus and Data
Centre. New menu groups/read access and Data Centre catalogues are checked using
each existing user's real company permissions in EN/AR. External users must be
denied Data Centre. New operational tables must remain empty during upgrade.

Compiled/read checks do not execute every business button or complete hosted
browser acceptance. Native synthetic tests cover operational writes and external
role/cross-company denials. After owner execution, inspect the actual receipt,
current services/capacity and hosted EN/AR material/portal/Data Centre journeys
before calling R28 accepted. Preserve R25 rollback until those checks pass.

## Local verification

The latest correction passed 937 native tests with zero failures/errors, followed
by all 11 Data Centre tests including actual director/technical EN/AR catalogue
checks. The portable suite passed 817 tests and the final release/cleanup suite
passed 14. Existing frontend evidence covers 19 scripts; the Data Centre frontend
regression was rerun after this backend-only correction.

Fresh empty-customer assembled acceptance passed: 192 native models and 404
visible window actions compiled in EN/AR, RTL verified, all nine new operational
tables empty and six versions verified. Its result is recorded in
`verification.json`. Earlier assembled runs used a populated synthetic fixture
with empty-state adaptations; those runs are historical and are not the current
empty-customer acceptance evidence. No hosted acceptance guard is removed.
Linux image build, the exact retained R25 upgrade, matched backup/restore and
hosted browser acceptance remain host gates.
