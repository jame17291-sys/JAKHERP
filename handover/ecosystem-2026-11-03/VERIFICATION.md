# Verification and resume record

3 November 2026. Pinned Odoo Community `20.0.post20261012`, macOS native Python/PostgreSQL, reviewed offline RTL compiler. This is engineering and fictional-preview evidence, not production/customer acceptance.

## Results

- **862 native tests, zero failures/errors, zero skip notices**, across all thirteen maintained addons. Final full log was validated with `scripts/check_native_test_log.py --minimum-tests 862`. The new workflows include both positive and rejected operations; earlier discovered integration failures were corrected before the passing full runs.
- **522 portable tests passed**, with the real pinned native source and RTL compiler configured. Loopback-server tests require the local execution permission; a restricted-sandbox attempt was not counted as passing evidence.
- **14 frontend regression files passed**, covering navigation, dashboard/overview races, reports, identity, language switching, designer, AI and recording controls. No frontend implementation was changed by this integration.
- Native views installed/upgraded successfully. Final Arabic view references and native-field translations were also checked through the native view API and actual browser rendering. Clear stale browser cache/reload after an upgrade.

## Workflow coverage

Expense tests cover receipt and independent-approval requirements, company/project/WBS scope, rejection of reused vendor bills, company-paid and employee-paid posting, exact native GL/project-ledger/CVR linkage, immutable posted evidence, native credits and rejection of over-crediting. An approval alone records no actual cost.

Stores/repair tests cover quantity-only products, tracked repair issues/returns, multiple issued lots requiring an explicit return lot, remaining-lot quantity caps, wrong-lot site returns, and exact native posting/cost reversal. Existing products and quants were not rewritten to tracked products in the retained preview.

Training tests cover own versus other learner access, company/project scope, independent reviewed completion, required notes and directly bound binary evidence, frozen reviewed attachments, immutable assigned material/questions/choices/scoring, bounded validity, native assessment attempts/reuse, and the real HTTP rejection of another employee using an answer link. Mobilisation completion rejects incomplete or expired linked inductions.

Existing catalogue, role-centre, Excel decisions, Arabic, read-only reports and cash-data restrictions were reconciled with the new native expense permissions. Native expense approvers gaining limited journal access must not receive construction cash records through dashboard aggregation.

## Retained local preview

The existing marked fictional preview remains at `http://127.0.0.1:10330/jakh/home`, served from the maintained checkout's addons with scheduled jobs disabled. All **160 installed modules exactly match** `deploy/runtime-modules.json`, including native auto-install bridges. Country libraries are available code; company country/chart/tax configuration was not changed.

A consistent pre-upgrade database and filestore backup was created privately. Its database was restored into a separate private verification database and compared against the upgraded preview:

| Original table | Rows | Result |
|---|---:|---|
| Project-control facts | 1,019 | Every original value unchanged; no added/deleted rows |
| Journal entries | 393 | Every original business value unchanged; no added/deleted rows |
| Journal lines | 931 | Every original value unchanged; no added/deleted rows |

The strict initial hash caught native installation updating journal `write_date` (393 rows) and `write_uid` (392 rows). Only these audit metadata differences were permitted after the restored-backup comparison identified them. They were retained, not overwritten to imitate an untouched upgrade. The original values remain recoverable in the private backup. No expense was posted, reimbursed or paid in this preview.

Seven existing fictional designation accounts were previewed/applied through Manage Employee Access, preserving company/project scope and recording the reason. A fictional site-induction course and project-manager assignment, plus an unposted travel-expense draft, were added idempotently. Real browser checks verified:

- Project Manager: own training is read-only, native assessment opens and records 100%; overall completion remains pending independent attendance/evidence review.
- Quality/HSE: separate Review completion control, no Start assessment button for somebody else's assignment.
- Employee expense: saved native draft with Project WBS/project and correct travel category; English and Arabic labels.
- Storekeeper: lot/serial, package and batch-transfer navigation appears in the existing stores workspace.
- Personal dashboard: native Actions menu → Dashboard → Add successfully saves My training; My Dashboard renders its scoped records and offers Change Layout.
- Desktop and phone form rendering checked; a course-field width fix bounds the title. The existing fictional View-as toolbar can remain slightly wider than a 390-pixel viewport; this is not evidence of universal device acceptance.

Screenshots, sanitized integrity receipts and the user-facing summary are in this chat's outputs. Database dumps, filestores, credentials, session state, raw HTTP logs and assessment links remain private and are excluded from GitHub. A final current-state backup is kept beside the pre-upgrade backup after browser verification; a different laptop still requires an authorized private transfer and restore.

## Continue safely

Read this directory, the relocation guide and current release handover. Use a fresh marked synthetic test target for native tests, not the retained preview. Existing real users do not gain new designation capabilities automatically: preview/apply their designation through the normal access wizard as an authorized administrator.

Build the expanded base runtime before a hosted overlay update; the old base may lack Expenses, Surveys, board or their automatic bridges. Native Mac tests do not validate Docker/image exports, a different host, public services, statutory training certification, payroll replacement, Saudi e-invoicing, or production finance/security/localization acceptance. The earlier walkthrough videos predate these new capability screens; they remain demonstrations of the prior verified workflow.
