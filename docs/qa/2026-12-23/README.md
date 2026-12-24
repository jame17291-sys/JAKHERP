# JAKH ERP bilingual regression checklist

**[Latest retest and remaining release blockers](retest/README.md)** · The tables below preserve the original baseline.

**23 December 2026 · [Source 470d3769](https://github.com/jame17291-sys/JAKHERP/commit/470d3769) · Open findings**

All 16 application groups and all 459 actionable entries in the synthetic administrator menu were exercised in English and Arabic. The other 123 entries are folders. This is a desktop regression run. Individual business actions, record states and role combinations remain open where no direct test is recorded.

## Results

| Check | English | Arabic |
| --- | --- | --- |
| Menu destinations | 458 pass, 1 fail | 456 pass, 3 fail |
| Browser views including dialogs and client actions | 1,056 pass, 1 fail, 20 no data | 1,055 pass, 2 fail, 20 no data |
| Server view definitions, including 389 search definitions | 1,429 pass | 1,429 pass |
| Role-specific primary view and read checks, eight internal profiles | 1,187 pass | 1,187 pass |
| Filter and grouping queries | 2,738 pass, 26 open | 2,738 pass, 26 open |
| Browser create, edit and read-back | 31 of 31 pass | 31 of 31 pass |
| Restricted portal routes | 15 pass | 15 pass |
| Home tiles and dashboard KPI drill-downs | 16 and 17 pass | 16 and 17 pass |
| Documentation articles | 43 pass | 43 pass |
| Synthetic record and workflow cases | 39 pass | 39 pass |
| Browser print to PDF from quotation and RFQ HTML | 2 pass | 2 pass |
| Named button target resolution | 952 resolved, 3 client controls | 952 resolved, 3 client controls |

The counts overlap. Shared actions appear in more than one application. Navigation and view totals measure different things. A passing route does not certify its save, report, approval or downstream accounting behavior.

## Findings and retest list

- [ ] **QA-01 · Missing employee icons in both languages.** Open People & HR → Employees → Management in a fresh browser, then switch between Kanban and Activity. Seven optional module icon requests returned HTTP 404 under `/static/description/icon.png` for ai, documents, hr_appraisal, hr_payroll, hr_referral, planning and sign. The page rendered. Check the console and require no failed asset requests. The observed view varies with caching.
- [ ] **QA-02 · Arabic attendance kiosk.** Start in Arabic and open Kiosk mode and Onboarding under Attendance. Both loaded English LTR pages. Retest the destination document language and direction with Arabic selected. No attendance event was submitted.
- [ ] **QA-03 · Arabic menu labels.** Review [32 unchanged English labels](translation.md), including Cashflow analysis, Requests and Work locations. A different label only establishes that the string changed. A fluent reviewer should also check meaning, including the Finance & accounting heading.
- [ ] **QA-04 · Invoice PDF text extraction.** The native quotation and invoice print test generated a PDF but failed twice on the machine-readable invoice number. The text reader inserted spaces around a slash. Reproduce with `TestJakhOfflinePdf.test_quotation_and_invoice_print_through_the_sandboxed_browser`, inspect the rendered number and test copy/search before changing the assertion. A visual defect has not been established.
- [ ] **QA-05 · Existing-record forms.** The 24 denied blank forms per language were retested for existing records. Four opened successfully after fixture creation. The remaining 20 had no records in the fresh database. Seed each through its supported parent workflow and repeat with a permitted role. See NO DATA in the application tables.
- [ ] **QA-06 · Business buttons.** Verify expected outcomes, access denial, validation errors, audit entries and reversals for each open button in [part 1](buttons-1.md), [part 2](buttons-2.md) and [part 3](buttons-3.md). The binding test does not exercise the business effect.
- [ ] **QA-07 · Additional coverage.** Repeat state-dependent screens and hidden role-specific menus with populated data. Check remaining search filters, exports, print layouts, non-menu routes, mobile widths, assistive navigation and long Arabic text. Keep external delivery disabled.

## Application checklist

Follow an application link for each menu path, Arabic label, route result and browser view. The failure columns count routes. Label review is independent.

| Application | التطبيق | Menus | Routes | EN failures | AR failures | Labels to review |
| --- | --- | --- | --- | --- | --- | --- |
| [Commercial](app-596.md) | الشؤون التجارية | 14 | 13 | 0 | 0 | 0 |
| [Contract administration](app-702.md) | إدارة العقود | 21 | 21 | 0 | 0 | 0 |
| [Finance & accounting](app-199.md) | الفوترة | 48 | 35 | 0 | 0 | 2 |
| [My work](app-524.md) | عملي | 13 | 12 | 0 | 0 | 0 |
| [People & HR](app-522.md) | الأفراد والموارد البشرية | 122 | 90 | 1 | 3 | 18 |
| [Plant & equipment](app-598.md) | الآليات والمعدات | 59 | 42 | 0 | 0 | 1 |
| [Procurement](app-526.md) | المشتريات | 23 | 16 | 0 | 0 | 0 |
| [Productivity](app-523.md) | الإنتاجية | 35 | 29 | 0 | 0 | 4 |
| [Projects](app-525.md) | المشاريع | 55 | 44 | 0 | 0 | 2 |
| [Reports](app-535.md) | التقارير | 30 | 26 | 0 | 0 | 0 |
| [Sales & tenders](app-521.md) | المبيعات والمناقصات | 49 | 38 | 0 | 0 | 3 |
| [Settings & administration](app-542.md) | الإعدادات والإدارة | 38 | 33 | 0 | 0 | 2 |
| [Site, quality & HSE](app-528.md) | الموقع والجودة والسلامة | 19 | 16 | 0 | 0 | 0 |
| [Stores & inventory](app-527.md) | المخازن والمخزون | 40 | 29 | 0 | 0 | 0 |
| [Studio](app-693.md) | الاستوديو | 5 | 5 | 0 | 0 | 0 |
| [Subcontracts](app-597.md) | عقود الباطن | 11 | 10 | 0 | 0 | 0 |

## Evidence

- [Search and grouping](filters.md) covers 2,764 filter definitions per language, with repeated filters counted per action.

- [Save, edit and read-back in Chrome](forms.md)
- [Business workflows, portal, dashboard and help checks](workflows.md)
- [Roles, server views, search and export](access.md)
- [Native suite by addon and test method](native.md) with 1,376 passes and one failure in 1,377 cases. The 11-case focused rerun is excluded from totals. The 83 Assistant cases were selected explicitly because the default JAKH tag did not run them.
- [Assistant](jakh_assistant.md) and [AI Review](jakh_ai.md) cover synthetic and simulated provider paths. Jobs, Site Notes and Watches were also opened in both languages. New job input options, duplicate typed-note handling, empty-note validation and watch creation and stopping were exercised. No live AI response is claimed by this run.
- The portable Python suite ran 1,603 cases with 14 skipped, no failures or errors. All 42 frontend scripts passed. These suites are separate from the language columns.

## Method and interpretation

The run used fresh PostgreSQL 16 clusters and synthetic records, with scheduled workers disabled. Native tests used the clean packaged runtime. Browser tests used the pinned framework and the same revision of the addons in local staging. No production database, filestore or customer records were used. The restricted portal identity was disabled after testing.

At 1440 × 960, Chrome opened menu destinations through the web client and loaded individual action views. The checks covered controller identity or dialog, page content, language, text direction, viewport overflow, page errors and network responses. Server actions can redirect to another controller. Settings and both kiosk links were verified by their destination. The Warehouse form displays the expected storage-location warning. The documentation index was retested after loading. Blocking service workers in the initial harness caused a registration error, which cleared in the normal service-worker retest.

**PASS** applies only to the check described in its table. **FAIL** is an observed mismatch. **NO DATA** means the required record was absent. **OPEN** means no conclusive direct result. **REVIEW** is a language candidate. **Folder** is a non-action menu group. The native suite runs mixed-language scenarios and is not counted as two language passes.

For the next run, use a fresh marked synthetic target and the module set in [runtime-modules.json](../../../deploy/runtime-modules.json). Follow [native staging](../../../scripts/native_staging.py) and [the regression workflow](../../../.github/workflows/quality.yml). Match by menu XML ID, model and action name, since numeric IDs can change. Preserve this dated result, add the new source revision, and link each fix and independent retest. Never publish raw logs, screenshots containing records, session data, staging credentials or deployment receipts.
