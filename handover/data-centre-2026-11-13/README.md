# Implementation & Data Centre — source candidate, 13 November 2026

Shared customer product: core 20.0.2.28.0, migration 20.0.1.2.0, MCP 20.0.1.1.0.
Not deployed. Last owner evidence shows R25 live, with 2.5 GB free (below the 3 GiB rollout guard).
Pending portal changes from 3f99c82 are also source-only. Do not use the older R23–R27 transports to publish this candidate.

## User flow

Productivity → Implementation & Data Centre. Choose an area/dataset, download its bilingual workbook,
fill from row 3, upload, validate, download row corrections if needed, review and import. Each module is
one job, all rows or none. Template headings, source keys and dependencies are in Workbook guide.
Current records require the native export permission; blank templates require dataset read access.
Import requires current write/create permissions and an allowed company. Changing the file or selection
invalidates review. Approvals, posting, opening stock validation and payments retain native controls.

The full synthetic owner catalogue exposes 10 ready workbook entries (nine module groups and the
existing setup engine), four specialist routes, 74 guided datasets and 82 controlled/generated paths.
These are permission-dependent counts, not 170 completed Excel templates. Missing dedicated templates
are labelled honestly. Specialist BOQ, CRM and P6/Jisr review engines remain separate; they open from
this library but are not silently bundled into an unattended import.

Existing Excel and OAuth/MCP imports now record successful results in the same owner/company-scoped
history. MCP reuses the existing module-row engine; setup and specialist importers remain explicit UI
routes. No claim of a real external AI-provider live connection or complete template coverage is made.
Completed history is immutable; uploads and row messages stay private to the preparing user/company.

## Preservation and rollout

No customer/demo rows are seeded by this feature. New customer installation still starts without
fictitious business data. Existing ordinary Excel entry points remain. Blank optional cells preserve
existing values; use the normal form to clear a value. Archived code matches do not create duplicates.
Unexpected populated worksheets, formulas, oversized files and nonfinite numeric values are refused.

A new exact-parent transport must include all pending portal/Data Centre files, test existing external
grants, and pass capacity, isolated upgrade, preservation, bilingual browser, PDF, performance and
matched backup/reset/restore gates. Recheck current host state; do not remove active PDF dependencies,
rollback images or release directories solely by age. Archive/readback verification and reference checks
must precede any targeted retained-rehearsal cleanup. Local acceptance does not prove hosted acceptance.

## Verification

794 portable tests passed, including native RTL compiler checks; all 19 frontend scripts passed.
The full native run exercised 936 tests with zero assertion failures and one new test-fixture error.
After correcting that fixture, the complete 10-test Data Centre group passed with zero failures/errors;
the other 926 full-suite checks passed. English browser acceptance covered download, invalid-row
correction, replacement, preview, confirmation and import. Arabic library/guide rendering, RTL and
mobile scrolling were verified; synthetic owner language and viewport were restored. Logs remain
private outside Git. This is scoped evidence, not a guarantee of zero errors across all future use.
