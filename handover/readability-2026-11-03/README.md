# Readability redesign and replacement media — 3 November 2026

The user's direction is a simple, friendly contracting workspace with clear reading order and useful figures. The local synthetic preview has this redesign. No live deployment was performed.

## Implementation

- All six construction dashboards now open a readable overview: one horizontal dashboard selector, selected-company context, accessible-project filtering, KPI cards, comparisons, searchable/paged rows and native record drilldowns. The spreadsheet remains available through **Spreadsheet detail**. Other upstream dashboards retain their native presentation.
- The overview uses the same portfolio, cost-analysis, plant-utilisation, stock and assurance models as the existing reports. There is no parallel costing engine, privileged business-data read, new business table or changed approval/accounting workflow. Model access, field access and record rules apply; only the active company contributes. Stock quantities stay in separate product/unit rows with no misleading combined quantity.
- Shared layouts refresh Home, area landing pages, the report catalogue, sidebar, lists, forms and role-centre cards. Form titles inherit their heading size; the desktop chatter aside is compact. Report topics compose with the existing search and open the original native actions.
- Arabic translations and RTL are retained. Arabic text uses the vendor-bundled, OFL-licensed Tajawal files through local static URLs; no remote font service or copied font distribution is introduced.
- Browser review caught a wrong overdue-action summary. The new overview uses explicit open-state/due-date domains for both its count and drilldown, rather than relying on the older computed-Boolean search adapter. Regression fixtures assert one past-due action within two open actions. The retained demo shows 6 overdue within 16 open actions.

Versions: `jakh_core 20.0.2.21.0`, `jakh_operations 20.0.6.17.0`, `jakh_branding 20.0.1.14.0`. Release expected-version guards match. Existing dependency closure and licensing remain intact.

![Previous construction dashboard](02-dashboards-before.jpg)
![Readable construction overview](06-dashboard-after.jpg)
![Arabic construction overview](13-arabic-after.jpg)

## Verification and retained preview

`verification.json` records the final results: 849 native tests across all 13 maintained addons, 522 portable tests with real RTL compilation, and 14 frontend suites with pinned-native-source checks. All passed. New coverage checks selected-company and project isolation, plant-role access, quantities with unlike units, overdue-card domains, request races, search/pagination and native action routing. RTL layout checks now compile the new Home, readability and overview styles too.

Native tests used a newly initialized, marked synthetic target, never the retained practice database. The first portable run caught outdated expected versions; these were synchronized. Expanding RTL coverage exposed the test parser's inability to read `@font-face`; it now compiles font registrations but excludes them from directional-geometry parsing. Final complete runs passed.

The existing localhost preview was backed up and stopped for the three-module offline update, then restarted with cron disabled and the reviewed RTL compiler. Exact hashes of every project-control entry, account move and account move line matched before and after. No practice data was reset. Browser checks covered the six dashboards, project selection, no-match search, source drilldown, spreadsheet fallback, report topics, connected forms/lists, Arabic, 390 CSS-pixel phone layouts, Project Manager and Plant Manager. The plant designation's construction navigation contains only its permitted plant dashboard. The final browser console check had no captured errors.

Review scope is representative visual/engineering regression, not every possible unique form or customer business UAT. Existing historical diaries still lack machine links, so the plant-hours dashboard intentionally shows a helpful empty state. Hosting, localization acceptance, real customer imports, production scheduler delivery, second-machine state restore and live cutover remain separate acceptance work.

## Replacement media and relocation

The previous media is superseded. All screen footage was recaptured after the redesign; the old files were archived locally before replacement.

The local task output package contains:

- `JAKH-ERP-captioned-walkthrough.mp4`: approximately 3:08, 25 explanatory chapters, all six construction dashboards and the connected workflow.
- `JAKH-ERP-clean-screen-master.mp4`: same screen sequence without explanatory captions for future editing.
- `JAKH-ERP-promotional-screen-tour.mp4`: 1:39 promotional edit from fresh actual-ERP stills.
- Caption SRT, chapter/storyboard JSON, source-screen ZIP, rendered-video contact sheet, before/after `Design-review.html`, test/integrity/RTL receipts and SHA-256 manifest. The combined `JAKH-ERP-demo-review-pack.zip` was replaced too.

All three videos are silent H.264, 1920×1080, 30 fps, marked as fictional demonstration data. All were fully decoded and rendered chapter frames visually reviewed. Hashes are in `verification.json`. No public promotional publication took place.

GitHub stores source, verification metadata and these small fictional screenshots. Video binaries, raw recording frames, database/filestore state and credentials remain outside Git. To continue on another laptop, clone this repository, read `deploy/RELOCATION.md`, and privately transfer the output media plus the consistent authorized ERP state/attachments if the same practice records are required. A Git clone alone does not restore the running ERP or its records. The portable native-source and RTL compiler setup remains required.
