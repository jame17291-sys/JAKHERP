> Superseded delivery package: the immutable R20 command remains historical.
> Use the combined R21 navigation/form update described in
> [the functional grouping handover](../navigation-groups-2026-11-10/README.md).
> It includes all changes below and the new left-hand groups in one execution.

# Simplify opportunity, contract and project forms — 10 November 2026

Owner requested removal of duplicate smart navigation, a compact contract approval
explanation, and moving the large project map off the opening screen. The owner
also confirmed direct links from an opportunity to its order, contract and project.

## Product behavior

- Native smart buttons remain the primary record shortcuts. Existing order and
  estimate links remain. Contract and awarded-project buttons now appear on the
  opportunity only when the caller can read linked records. One readable record
  opens directly; multiple records open a filtered list. Searches keep native
  ACLs, record rules and company scope; no sudo, new grants or approval shortcuts.
- CRM and project journey cards move from the title area into a secondary
  Workflow tab. The process remains available without a duplicate opening row.
- Project Description opens before the secondary Location tab. The existing map
  remains available there with a 280 px height instead of filling the page.
- Contract approval route and independent-review setting occupy a full-width
  Certificate approvals group. The explanation spans the group as ordinary text,
  replacing the narrow orange warning. The long general finance explanation moves
  into Finance policy with concise wording. The approval rules, frozen fields,
  required roles and accounting controls are unchanged.
- English/Arabic labels and actual native Arabic Workflow/Location strings verified.

Versions: operations 20.0.6.21.0, estimate 20.0.2.6.0, workflow 20.0.2.11.0.
Other maintained addon versions and the native engine remain unchanged.

## Verification

See `verification.json`. A new local restored fictional fixture upgraded and
ran two native shortcut/ACL regressions with 0 failures/errors. It compiled eight
English forms/lists, then the exact hosted acceptance payload compiled four forms
in each of English and Arabic, checked actual Arabic labels, secondary journeys,
map ordering and full-width guidance. No retained or live database was changed.
SCSS compiled with libsass and the bundled reviewed rtlcss 4.3.0. Existing project
workspace frontend suite passed. Portable view and release/rollback checks passed.
This is source/fixture evidence; actual browser screenshots and hosted acceptance
are pending the owner-run update and subsequent signed-in review.

## Hosted update and recovery

`run_public_form_navigation.sh FULL_COMMIT` transports 25 individually pinned files
and starts a systemd R20 update on the exact VM. It derives a thirteen-file image
overlay from the accepted R19 image without network access; runtime inventory is
verified before and after. Python imports are transformed with the same reviewed
framework builder. Only the three modified modules are updated.

Before changing live data it takes a matched cold PostgreSQL/files copy, restarts
R19 and rehearses the upgrade on an isolated original-role copy with no network.
Native compiled bilingual forms and existing business/Studio/audit invariants are
checked. After that passes it takes a fresh matched cloud-verified final recovery
pair and upgrades the adopted public volumes. New original-owner startup guard,
HTTP, notification websocket, PDF authorization and English/Arabic reports,
scoped native dashboard timings, matching nightly golden restore and daily cloud
backup/restore all gate public routing. The existing gateway config is reloaded
for DNS only; website, OPS, original users and passwords remain unchanged.

A pre-commit failure restores the matched original R19 pair if required and
restarts R19. The old R19 app, PDF and final checkpoint remain available after
success. Source rollback alone must never downgrade an upgraded database.
A committed release refuses old-data rollback. Interrupted uncommitted recovery:
use the printed tools controller with `--source FULL_COMMIT --rollback public-r20-live-HEX12`.
The maintenance lock prevents duplicate reset/release jobs. Do not launch a second
copy when SSH disconnects. Progress is now in the systemd journal rather than an
SSH-owned output pipe, so a second terminal can retrieve it.

The host prints its exact unit and private release root. The final sanitized
result is `public-r20-live-HEX12/public-result.private.json` under `.jakh-releases`.
Store only sanitized receipts in GitHub. Original-role cold archives, filestores,
configuration, tokens and raw private diagnostics remain private/offsite.

**Hosted status: pending.** The live release remains accepted R19 until a successful
R20 receipt is supplied. Signed-in browser acceptance is a separate remaining check.
