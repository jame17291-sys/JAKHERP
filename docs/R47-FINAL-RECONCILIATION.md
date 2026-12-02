# R47 final source reconciliation — 23 November 2026

The payroll/WPS candidate and the completed company-localization/MCP branch are
combined in this release. Resources is 20.0.1.36.0 and MCP is 20.0.1.2.0.
The release retains payroll approval, accounting posting and reversal, payslips,
company-specific WPS settings and immutable synthetic exports, UAE/Saudi company
setup, workforce assessments, implementor assignments and selected-release rollout.
Primavera helpers remain synthetic-tested; real Oracle endpoint acceptance is pending.

The reconciliation also fixes WPS window-action metadata, payroll status labels
and translated validation formatting. Native leave-balance protections are retained.

Verification on fresh synthetic copies: 41 native tests passed on each of two
installations; original accounting records and attachments remained intact. Both
local test database processes stopped. Portable suite: 1,297 tests, zero failures
or errors, 57 skipped. Skips do not constitute browser or native acceptance.

This source checkpoint is not cloud-image, live-demo or customer acceptance. The
previous WPS-only image is superseded and must not be promoted. A new encrypted
image and exact-release rehearsal are required before live cutover. Production
WPS remains blocked until the chosen provider accepts a test file; no provider
was contacted and no payment was submitted. No live-demo changes were made by
these tests. Preserve a fresh matched database/attachments rollback pair.
