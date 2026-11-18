# R45 demo data: presentable partners, thin screens, Procurement dashboard (18 November 2026)

**Status: source prepared on branch `work/r45-demo-data-2026-11-18` (from the R44 branch). Not deployed. No R45
release controller yet** (it comes after R44's live receipt). Nothing here was run on the live demo.

Owner, 18 November 2026: "always display demo data"; "vendor screen is empty, no examples, no filled data, no logs,
no email history, etc, make it presentable"; "procurement has no dashboards". Release choice: "Separate release right
after R44".

## What changes

| Piece | Files | What the owner sees |
|---|---|---|
| Partners phase | `scripts/demo_r45_partners.py` | 35 organisations (10 clients, 15 suppliers, 6 subcontractors, 2 consultants, 2 banks) with company type, UAE address, phone, email, website, TRN, payment terms, salesperson or buyer, AED purchase currency, incoterm, tags (EN/AR), 66 contact people with positions, notes, a DEMO bank account for those paid, a history of ~5 entries each (RFQ sent and quotation received from their real orders with the order amount, tender kick-off from their real tenders, calls, meetings, emails received), 45 calendar meetings (12 upcoming, kept current by the demonstration calendar) and one planned activity each. |
| Thin screens phase | `scripts/demo_r45_screens.py` | 23 screens from 0–2 to 3–8 records (table below), each through its own workflow, by the named colleague who does that work. |
| Procurement dashboard (D7) | `jakh_operations` 20.0.6.28.0: `models/procurement_dashboard.py`, `construction_overview.py`, `data/construction_dashboards.xml`, `data/dashboards/D7.osheet.json`, `static/src/construction_overview.*`, `i18n/ar.po` | Procurement › **Dashboard** (the only new menu) and the Reports hub (Procurement › Dashboard). Cards: ordered (12 months), open RFQs, open orders, late deliveries (red), requisitions waiting, requisition to order (days), on time (%), projects committed above budget (red); headline sentence; suppliers table and chart; spend by month; committed against budget by project (red when over). Every card opens its records. |

Fictional data rules (enforced by `tests/test_demo_r45_phases.py`): emails and websites on `.example` (RFC 2606); phones
`+971 <area> 000 <nnnn>` (no UAE subscriber number starts with 0); TRN `1000000000nnnn3` (ten zeros, never issued);
bank accounts `DEMO 0000 …` at the demo's fictional banks; district names are real, units and buildings invented; no
contact shares a name with a named colleague. Only empty fields are written; a value someone typed is never overwritten.

## Owner decisions recorded

- 18 Nov 2026 (via the R44 coordinator), verbatim: **"Yes, add the menu (Recommended)"** — one menu "Dashboard" /
  "لوحة المعلومات" at the top of Procurement. Built narrower than approved: visible to **managers and procurement
  only** (`jakh_core.group_manager`, `jakh_core.group_procurement`), because storekeepers are not a financial role and
  the dashboard shows budgets. Storekeepers keep "Procurement & stores" (D4). The R45 release's menu comparison must
  carry this as its one reviewed exception: menu `jakh_operations.menu_procurement_dashboard` (action
  `jakh_operations.action_dashboard_d7`), added for exactly the internal users in those two groups; nothing removed.
- The Reports hub entry is named "Dashboard" like its menu (the catalogue rule "one name per report"), in the
  Procurement section.

## What the R45 release controller must do (not written yet)

1. Upgrade `jakh_operations` to 20.0.6.28.0 with `--i18n-overwrite` (loads D7, its menu, the hub entry, the Arabic).
2. Run the demo phases in this order, each in its own process (exclusive database), `run(commit=True)` then
   `verify()` read-only: `demo_r45_partners`, `demo_r45_screens`, **then** the pictures phase (`demo_r45_pictures`,
   other session): partners creates contact people who need portraits, and organisations become companies.
3. Require for each: `mail_queued is False`, `invitations_sent is False`, `accounting_and_project_facts_unchanged is
   True`; verification `new_rows_created == 0`, `read_only_transaction is True` (R44's `require_feature_phase`).
4. Re-verify R43's and R44's phases afterwards (done here: all pass, see evidence).

## How accounting stays untouched (worth knowing)

Writing a partner's email, TRN, emirate or company type makes the engine re-save every invoice of that partner (same
values, new "last updated" stamp); adding a tag re-computes all its invoice and payment totals. The partners phase
proves each re-saved value would be identical (display name; Saudi invoice type, empty outside Saudi Arabia) and then
skips the re-save; tags are linked in their relation table, refused if any cash-rounding rule exists. Result: 442
identical re-saves skipped, `account_move`, `account_move_line` and `jakh_project_control_entry` byte-identical.

## Evidence (local, new synthetic cluster `wt-r45-demo-data/work/d1`)

- Seeded like live (`tests/native_r44_rehearsal.py` seed: sales demo, expansion, showcase, 7 readiness phases, names,
  grants, as-live, R43 phase) then R44's demo phases: all 9 verified, final verifications ok.
- Snapshot of that R44 state, then `-u jakh_operations`, partners run + verify, screens run + verify: all OK.
  Replayed twice from the snapshot. Then R43's and R44's 10 verifications re-run on top: all OK.
- Native tests on a fresh cluster `work/t1`: `TestProcurementDashboard` (5, incl. storekeeper refused, multi-company),
  `TestReportCatalogue`, `TestReportDistribution`: 29/29 passed.
- Portable: full suite 1,181 OK, 4 skipped (includes `tests/test_demo_r45_phases.py`, 8 tests). The three overview
  files pinned by older transports are frozen at their R29 bytes under `tests/fixtures/r29/`, and the version bump is
  declared by `deploy/release/demo_data_r45_candidate.py` (listed in the version-chain test), as for earlier
  source-only changes. Frontend: 32 of 33 files pass, with D7 cases added to `test_construction_overview_frontend.mjs`;
  `test_list_alignment_frontend.mjs` fails at the R44 tip `c697f92` too (R44 work in progress, not R45).
- Headless Chrome (fresh profile, local server): vendor form, D7, purchase agreements, change events in EN and AR at
  1280×800 and 390×844: no sideways scroll, no error dialog. D7 for the Administrator with both companies active shows
  the AED figures of Sandstone Contracting LLC.
- `scripts/verify_publish_tree.py`: ok (D7's template added to the reviewed dashboard templates).

## Thin screens filled (before → after, Administrator, both companies)

Purchase agreements 1→5 · vendor price lists 1→7 · requisitions waiting 0→3 · RFQs 1→3 · CRM tags 1→5 · sales teams
1→3 · CRM activity plans 1→3 · quotation templates 1→3 · price lists 2→3 (company) · tender clarifications 2→5 · project
tags 1→5 · project roles 1→5 · project activity plans 1→3 · change events 1→4 (priced, submitted, approved) · claims 1→4
(notice, detailed claim, agreed) · calendar tags 1→4 · cities 1→8 · Discuss categories 0→3 · Discuss roles 0→4 · canned
responses 1→5 · package types 1→4 · storage categories 1→3 · maintenance teams 2→3.

## Not filled, and why (for the owner to decide)

- Next step posts accounting or project-control rows (needs a reviewed exception): fixed assets (the daily cron
  prepares depreciation), salvage credits, landed costs, overhead allocation, hire-ins, fuel issues, returnable
  write-downs and write-offs, subcontract cash documents, amendments and work corrections, labour charged to projects,
  scrap and returns, material plans and request batches beyond submission, BOQ revision approval, final accounts.
- Created only by the server or a portal: scheduled report inbox, recording consents and events, subcontractor
  applications, project exceptions (from threshold policies), plant recovery and custody (reports).
- Other sessions: HR, training, attendance, time off, surveys, goals and fleet (employee 360); budgets, expenses and
  CRM leads (R44). Lead mining is a paid external service.
- Requisition to order shows **0 days**: the seed approved and ordered every requisition on the same day; honest, but a
  realistic figure needs dated orders, which commit budget (an accounting/project-control exception).

## Findings outside this release's scope

1. **Every construction dashboard D1–D6 is empty for the Administrator in the demo**: they read only the current
   company, which is Sandstone Fit-Out LLC. D7 reads the active companies that have purchases (one currency, never
   converted: the database has no exchange rates). Reported to the R44 coordinator.
2. The "Construction dashboards" label above every dashboard title was English on Arabic pages; fixed in `ar.po`
   (shared).
3. On a phone every construction dashboard with a table scrolled sideways (a screen-reader label escaped the table's
   scroll box); fixed in `construction_overview.scss` (shared).
4. A calendar named "OdooBot" (the system user's) appears under Calendar › Configuration › Calendars ("no Odoo
   anywhere users can see").
5. Product names "Hydraulic filter - fictional spare", "Fictional W01 maintenance handle kit" and the contact "Maya
   Karim — supplier demonstration contact" show technical wording.
6. Procurement › Requests for Quotation: the counter "Late RFQ" in the list's header stays English on Arabic pages
   (engine text without an Arabic translation).
