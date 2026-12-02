# R45 demo data: presentable partners, thin screens, dashboards for every company (18–19 November 2026)

**Status: source prepared on branch `work/r45-demo-data-2026-11-18` (R44 branch merged). Not deployed, not pushed.
No R45 release controller yet** (it comes after R44's live receipt). Nothing here ran on the live demo.

Owner, 18 November 2026: "always display demo data"; "vendor screen is empty, no examples, no filled data, no logs,
no email history, etc, make it presentable"; "procurement has no dashboards". Release choice: "Separate release right
after R44".

## What changes

| Piece | Files | What the owner sees |
|---|---|---|
| Partners phase | `scripts/demo_r45_partners.py` | 35 organisations (10 clients, 15 suppliers, 6 subcontractors, 2 consultants, 2 banks) with company type, UAE address, phone, email, website, TRN, payment terms, salesperson or buyer, AED purchase currency, incoterm, tags (EN/AR), 66 contact people with positions, notes, a DEMO bank account for those paid, a history of about five entries each (RFQ sent and quotation received from their real orders with the order amount, tender kick-off from their real tenders, calls, meetings, emails received), 45 calendar meetings (12 upcoming, kept current by the demonstration calendar) and one planned activity each. |
| Thin screens phase | `scripts/demo_r45_screens.py` | 23 screens from 0–2 to 3–8 records (list below), each through its own workflow, by the named colleague who does that work. |
| People phase | `scripts/demo_r45_people.py` | 9 HR screens handed over by the employee 360 session: mandatory days, training courses and assignments (half reviewed complete with an uploaded attendance sheet), training attendances on the résumé, two scored knowledge assessments answered by four colleagues (surveys, questions, suggested answers, participants, detailed answers). |
| Procurement dashboard (D7) | `jakh_operations` 20.0.6.28.0: `models/procurement_dashboard.py`, `data/construction_dashboards.xml`, `data/dashboards/D7.osheet.json`, `i18n/ar.po` | Procurement › **Dashboard** (the only new menu) and the Reports hub. Cards: ordered (12 months), open RFQs, open orders, late deliveries (red), requisitions waiting, requisition to order (days), on time (%), projects committed above budget (red); a headline sentence; suppliers table and chart; spend by month; committed against budget by project (red when over). Every card opens its records. |
| Subcontracts › Agreements | `views/subcontract_agreement_views.xml`, `i18n/ar.po` | Walkthrough finding 13: the subcontract agreements (the purchase orders placed with subcontractors from project requisitions: subcontracted work, never hire, lease or borrowing) in their own list, "Agreements" / "الاتفاقيات", at the top of Subcontracts. The demo shows its five agreements (Skyline MEP, BlueShield, Apex Façade, Greenline, Precision Joinery). No "New" button: agreements come from requisitions. |
| Every construction dashboard (D1–D7) | `models/construction_overview.py`, `models/report_distribution.py`, `static/src/construction_overview.*` | A dashboard reads the companies the user has switched on that hold its records, in one currency (the current company's when they differ), never converted (the database holds no exchange rates). Before, it read the current company only, which for the demo Administrator can be the empty Fit-Out company (asked by the R44 coordinator, 19 Nov). Also: no sideways scroll on a phone; "Construction dashboards" label in Arabic. |

Fictional data rules (enforced by `tests/test_demo_r45_phases.py`): emails and websites on `.example` (RFC 2606); phones
`+971 <area> 000 <nnnn>` (no UAE subscriber number starts with 0); TRN `1000000000nnnn3` (ten zeros, never issued);
bank accounts `DEMO 0000 …` at the demo's fictional banks; district names are real, units and buildings invented; no
contact shares a name with a named colleague. Only empty fields are written; a value someone typed is never
overwritten. The Administrator's own employee record is never written.

## Owner decisions recorded

- 18 Nov 2026 (via the R44 coordinator), verbatim: **"Yes, add the menu (Recommended)"**: one menu "Dashboard" /
  "لوحة المعلومات" at the top of Procurement. Built narrower than approved: visible to **managers and procurement only**
  (`jakh_core.group_manager`, `jakh_core.group_procurement`), because storekeepers are not a financial role and the
  dashboard shows budgets. Storekeepers keep "Procurement & stores" (D4). The R45 release's menu comparison must carry
  this as its one reviewed exception: menu `jakh_operations.menu_procurement_dashboard` (action
  `jakh_operations.action_dashboard_d7`), added for exactly the internal users in those two groups; nothing removed.
  `deploy/release/demo_data_r45_candidate.py` records it (`MENU_EXCEPTION`).
- The Reports hub entry is named "Dashboard" like its menu (the catalogue rule "one name per report").
- 19 Nov 2026, walkthrough finding 13 (relayed): **"Yes, add in R45 (Recommended)"**: menu
  `jakh_operations.menu_subcontract_agreements` (action `jakh_operations.action_subcontract_agreements`), the second
  reviewed menu exception, for the Subcontracts area's groups that may read purchase orders: managers, finance and
  procurement (`jakh_core.group_manager`, `group_finance`, `group_procurement`). Project managers, commercial and
  commercial reviewers see the Subcontracts area but cannot read purchase orders, so they do not get it, and **the
  Subcontract Manager designation (commercial + commercial reviewer) does not either**.
- 19 Nov 2026, owner's decision on that (relayed): **"Leave access as is (Recommended)"**. No new purchase-order read
  access; the Agreements menu shows only to the groups that can already read purchase orders.
- Menu delta measured on the rehearsal copy (58 internal users): Dashboard added for 7 (director, procurement, purchase
  manager, their View-as accounts, the Administrator), Agreements for 13 (also CFO, accountant, project accountant and
  their View-as accounts). Nothing removed. Both are in `MENU_EXCEPTIONS` of `deploy/release/demo_data_r45_candidate.py`.
- 19 Nov 2026 (relayed): "always enable" Margin Analysis, Expiration Dates, Landed Costs, Dropshipping. **Stopped, not
  in R45**: they install `product_margin`, `product_expiry`, `stock_landed_costs`, `stock_dropshipping` and, with them,
  the bridges `project_stock_landed_costs` and `sale_stock_product_expiry`. None of these six is in the clean runtime
  (`scripts/build_lean_runtime.py` packages only the dependency closure of the 160 modules in
  `deploy/runtime-modules.json`), so the live image has no code for them. They need a runtime rebuild (a new base image,
  like R41's) with a reviewed module-count change and a rehearsal; copying engine modules into the overlay would bypass
  the runtime manifest and its verification. (`sale_margin`, the margin on sales orders, is already installed.)
- 19 Nov 2026, owner's decision on that (relayed): **"Small release after R45 (Recommended)"**. R45 ships as built.
  The four modules (`product_margin`, `product_expiry`, `stock_landed_costs`, `stock_dropshipping`) and the two
  bridges go to **R46**, a separate runtime release right after R45: a rebuilt and verified base image, the recorded
  module-count change, a full rehearsal and demo examples. Nobody copies modules into the overlay.
- Release numbers from 19 Nov 2026: **R45** = this branch's parts (with the other R45 sessions' work); **R46** = that
  runtime release; **R47** = payroll (payslips, WPS, gratuity).

## R45 data rehearsal and remaining hosted checks

The combined local draft runs these steps through
`deploy/release/r45_demo_plan.py`. It expects an exclusive disposable demo
copy with the verified R43 and R44 phase records. The caller supplies a
fresh offline ERP shell for each operation and the exact candidate's addon
versions. Keep the database and matching filestore snapshot together.

Use the accepted R44 live receipt and observed image as the starting point
for a hosted run. Rehearse only on its isolated matched copy and keep
outbound delivery disabled. Each data phase commits independently on the
copy, so use a fresh restore after a failed phase or failed verification.
Keep this demonstration recipe away from new customer databases.

1. Upgrade `jakh_operations` to 20.0.6.28.0 with `--i18n-overwrite` (D7, its menu, the hub entry, the Arabic).
2. Run the demo phases in this order, each in its own process (exclusive database), `run(commit=True)` then `verify()`
   read-only: `demo_r45_partners`, `demo_r45_screens`, `demo_r45_people`, **then** the pictures phase
   (`demo_r45_pictures`, other session): partners creates contact people who need portraits. The employee 360 phase
   (`demo_r45_employee`, branch `work/r45-employee-360-2026-11-18`) verifies that every employee of Sandstone
   Contracting LLC has a complete contract: it must run after any phase that creates employees. These three phases
   create none (partners adds contact people, not employees), so it may run before or after them.
3. Require for each: `mail_queued is False`, `invitations_sent is False`, `accounting_and_project_facts_unchanged is
   True`; verification `new_rows_created == 0`, `read_only_transaction is True` (R44's `require_feature_phase`).
4. Re-verify R43's and R44's phases afterwards (done here: all pass).
5. The combined draft verifies R45's own phases again after the inherited
   checks. The walkthrough runs last, after the preceding R45 data changes.
6. The hosted controller still needs to prove the expected menu changes and
   company access, English and Arabic browser coverage, governed PDF output,
   and a matched backup/restore with the chosen release before cutover.

Employee 360's schedule examples compare the stored calendar entries linked
to approved leave as well as leave totals, allocations and attendance. Keep
an employee's existing schedule if changing it would replace or change one
of those entries.

## How accounting stays untouched (worth knowing)

Writing a partner's email, TRN, emirate or company type makes the engine re-save every invoice of that partner (same
values, new "last updated" stamp); adding a tag re-computes all its invoice and payment totals. The partners phase
proves each re-saved value would be identical (display name; Saudi invoice type, empty outside Saudi Arabia) and then
skips the re-save; tags are linked in their relation table, refused if any cash-rounding rule exists. Result: 442
identical re-saves skipped; `account_move`, `account_move_line` and `jakh_project_control_entry` byte-identical. The
screens phase adds R44-style history (`jakh_core/chatter_history`) to the documents it creates and puts the 5% purchase
VAT on new order lines, so R44's history check and R43's VAT check still pass.

## Evidence (local, new synthetic clusters; native runs through the shared three-slot helper)

- `work/d2` (19 Nov): seeded like live with `tests/native_r44_rehearsal.py` (seed, as-live, R43) at the merged code,
  then all of R44's demo phases (approvers, team, leave, delegation, setup, studio, automation, clock, history, budgets,
  settings, expenses): all verified. Snapshot, then `-u jakh_operations`, then partners, screens and people: each run
  and verified. Then all 17 verifications re-run on top (R43 walkthrough, R44 View as and its 12 features, R45's
  three): all OK.
- As the Administrator with both companies active and Sandstone Fit-Out LLC current: D2–D7 show Sandstone Contracting
  LLC's AED figures (D2 budget 80.5 M, D5 certified 67.5 M, D7 ordered 25.2 M). D1 shows Fit-Out's own portfolio row
  (zero), because Fit-Out holds one in USD; R44 (8d7283f) now opens the demo with Sandstone Contracting LLC current.
- Native tests on `work/t1`: `TestSubcontractAgreements` (2), `TestProcurementDashboard` (5, incl. storekeeper refused
  and multi-company), `TestReportCatalogue`, `TestReportDistribution` (cross-company cases updated): 31/31.
- Portable suite: the final count is in the commit message; frontend 35/35. Files older transports pin
  (`construction_overview.*`, `report_distribution.py`) are frozen at their R29 bytes under `tests/fixtures/r29/`; the
  version bump is declared by `deploy/release/demo_data_r45_candidate.py`, listed in the version-chain test.
- Headless Chrome (fresh profile, local server, 18 Nov): vendor form, D7, purchase agreements, change events in EN and
  AR at 1280×800 and 390×844: no sideways scroll, no error dialog.
- `scripts/verify_publish_tree.py`: ok.

## Screens filled (before → after, Administrator, both companies)

Procurement: purchase agreements 1→5 · vendor price lists 1→7 · requisitions waiting 0→3 · RFQs 1→3. Sales and tenders:
CRM tags 1→5 · sales teams 1→3 · CRM activity plans 1→3 · quotation templates 1→3 · price lists 2→3 · tender
clarifications 2→5. Projects and commercial: project tags 1→5 · project roles 1→5 · project activity plans 1→3 · change
events 1→4 (priced, submitted, approved) · claims 1→4 (notice, detailed claim, agreed). Productivity and stores:
calendar tags 1→4 · cities 1→8 · Discuss categories 0→3 · Discuss roles 0→4 · canned responses 1→5 · package types 1→4 ·
storage categories 1→3 · maintenance teams 2→3. People: mandatory days 1→4 · courses 2→5 · training assignments 27→39 ·
training attendances 0→3 · assessments 1→3 · participants 1→9 · questions 1→7 · suggested answers 2→20 · detailed
answers 1→25.

## Not filled, and why (for the owner to decide)

- Next step posts accounting or project-control rows (needs a reviewed exception): fixed assets (the daily cron
  prepares depreciation), salvage credits, landed costs, overhead allocation, hire-ins, fuel issues, returnable
  write-downs and write-offs, subcontract cash documents, amendments and work corrections, labour charged to projects,
  scrap and returns, material plans and request batches beyond submission, BOQ revision approval, final accounts.
- Created only by the server or a portal: scheduled report inbox, recording consents and events, subcontractor
  applications, project exceptions (from threshold policies), plant recovery and custody (reports), goals history
  (generated by the challenges' scheduled job, with rights the platform owner does not have; never as superuser).
- "My …" screens (attendance, time off, training) count the signed-in person's own records: the Administrator's own
  employee record is left alone; View as opens named colleagues, who have their own records.
- Other sessions: contracts, working schedules and fleet (employee 360); budgets, expenses and CRM leads (R44). Lead
  mining is a paid external service.
- Requisition to order shows **0 days**: the seed approved and ordered every requisition on the same day; honest, but a
  realistic figure needs dated orders, which commit budget (an accounting/project-control exception).

## Findings outside this release's scope

1. A calendar named "OdooBot" (the system user's) appears under Calendar › Configuration › Calendars ("no Odoo
   anywhere users can see").
2. Technical wording in earlier demo data: products "Hydraulic filter - fictional spare", "Fictional W01 maintenance
   handle kit"; contact "Maya Karim — supplier demonstration contact"; mandatory day "Fictional glazing handover day -
   designated team only" (on a Saturday, 2 January 2027); assessment "Glazing traceability — fictional induction
   assessment"; résumé type "Fictional assessed site training"; challenge "Fictional learning challenge - complete one
   reviewed induction".
3. Procurement › Requests for Quotation: the list header counter "Late RFQ" stays English on Arabic pages (engine text
   without an Arabic translation).
4. Calendar tag names cannot be translated in this engine (English on Arabic pages).
