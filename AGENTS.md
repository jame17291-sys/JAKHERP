## Demo releases are built only from pushed source — 15 December 2026

Merge the source commit into `main` before making a release package; `scripts/make_release_package.py` and the
Step 1 of every runbook it writes refuse otherwise. Never hand-make release files or send them to the VM from a
commit that exists only on one machine (10 December 2026: `229cdaa` went live that way and its tests were lost),
and record every release that goes live in Git the same day. `tests/test_release_sources_in_git.py` fails if a
recorded package names a source that is not in Git history (the one listed exception is `229cdaa`).

## Demo releases must not fill the server — 28 November 2026

Before preparing or running any demo (ERP) release, read `handover/demo-retention-2026-11-28/README.md`.
Keep only the newest two golden copies and `/var/lib/jakh-<release>` folders (archive-first), fix the
name-sorted `prune()` in `deploy/release/demo_reset.py`, confirm which golden the 02:00 reset restores, refuse
to release below 5 GB free, and send website changes through Git and the website release tooling.

## Current cross-device handover — 13 November 2026

Read `START-HERE.md` first, then the instructions below. It is the current navigation
index for any developer or AI; historical handovers retain their original dates.

# JAKH ERP maintenance handover

This is a standalone repository. Read README.md, deploy/RELOCATION.md,
deploy/DEPLOYMENT.md, vendor.lock.json and the requirements registers before
changing the implementation. The user wants a full contracting ERP, not a module
launcher: preserve linked documents, approvals, actual accounting and source traceability.

## Scope and structure

- Thirteen maintained addons live in addons/. Operational module/dependency closure
  is deploy/runtime-modules.json. Native framework source is acquired from the
  verified vendor.lock.json URL, not a path on the original laptop.
- Keep one unified dashboard/Modules column, native Arabic/English translation
  and RTL, and the established teal/white JAKH presentation.
- Preserve Odoo security/transactions, original licenses/notices, audit, migration
  provenance and private accounting integrity. Branding is not source authorship.
- Do not delete dependency code because it has no visible menu. Superseded
  translation fragments, caches and retired legacy applications are not the
  operational source of truth.

## State and authority

- GitHub contains code, not the running ERP, database, attachments, credentials or
  earlier chat context. Existing state transfer to private hosting is unfinished
  until an authorized destination and restore evidence exist.
- Never print, commit or ask for API keys, passwords, private invitations, tokens,
  encryption keys, customer dumps or filestores in chat/GitHub. Use approved secret
  files or a secret manager outside the checkout.
- One database/filestore/runtime per customer. Companies belong inside that
  customer. Cross-customer access must be explicit and audited.
- Do not overwrite a populated database, forge enrollment/staging/demo markers,
  remove volumes, reset practice data or delete the original laptop installation.
  A source rollback does not revert a database. Ask for exact destination/cutover
  authority when missing.
- P6 and Jisr remain specialist masters. Synthetic integrations must not contact
  live payroll, bank, email or vendor services.

## Verification

- scripts/verify_publish_tree.py checks staged/tracked publication candidates;
  run it after staging and again before push. Review Git history separately.
- Run the portable tests and frontend regressions documented in README.md.
  Actual RTL tests require verified native source and the bundled reviewed
  compiler; skips are not passing RTL evidence.
- Native database tests run only in a marked, stopped synthetic acceptance target,
  not over retained demo/customer data. Preserve users' practice changes.
- Container definitions remain unaccepted until built/run/export-tested on the
  selected host. init is empty-database only; it is not restored-data enrollment.
- Keep production/customer/SOW acceptance unsigned until its required evidence
  and authorized finance, security, identity, residency and localization approvals
  exist. Historical paths/counts in staging-verification.json are context only.

## Build-stage demo clarification (4 November 2026)

The owner confirms the hosted ERP demo has no real users yet and authorizes
backup-first replacement and removal of confirmed obsolete demo material to free
space. Keep a verified matched database/files backup and working rollback image
until the replacement passes. Preserve owner access and the existing sign-in URLs.
This scope does not authorize deleting OPS CRM, customer portal or other customer
data. The general customer-data protections above continue to apply elsewhere.

## One product, clean customers (owner instruction, 12 November 2026)

- Every reusable business feature, screen, workflow, report and correction developed
  for the public demo belongs to the shared customer product. Do not maintain a
  reduced customer edition or a demo-only business implementation.
- Demo and customer installations must use the same accepted application release,
  full reviewed module inventory and schema/migrations. Feature defaults in demo
  setup must also be covered by scripts/customer_product.py and its parity tests.
- New customer databases start without fictitious business records or approvals.
  Initialize with --without-demo from the accepted verified image; never clone and
  scrub the public demo database. Retain required native reference/setup records.
- Demo visitor access, sample banners, sample enrichment, nightly demo reset and
  demo outbound-mail containment are demonstration infrastructure, not customer
  operational defaults. Customer roles, company/tax/accounting setup and external
  service credentials are configured during implementation, not copied from demo.
- Database-only reusable Designer/custom field/view changes are not automatically
  shared product code. Package/review them in the common release before claiming
  customer parity. Preserve customer-specific customizations during upgrades.
- A source audit or demo deployment does not prove fresh customer acceptance.
  Require the selected customer image's module/version checks, empty-data gate,
  owner access, bilingual UI and matched backup/restore evidence before onboarding.
