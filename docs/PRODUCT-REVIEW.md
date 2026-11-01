# Product review, 30 October 2026: what is hard, weak or missing

The owner's verdict after using ERP r14: the system is hard to understand, search is unclear,
reports are hard to produce and miss key elements, approvals, budget lines, cost breakdown and
variations are unclear, inventory is weak, cost distribution is missing, Studio is hard to find,
the tender → BOQ → cost report journey is unclear, and P6/CANDY integration is absent. The owner's
reference was a screen recording of Odoo's home screen (every app as a labelled icon) and its
command palette (Cmd+K, "/purcha" lists "Purchase / Orders / Purchase Orders" and so on).

This review checked each point against the code (r14, `f1028b2`). Every claim below has been
confirmed in the source; file references are relative to `addons/`. It is a code review, not a
usability study with real users.

## Verdict

The owner is right. The control plumbing is substantial (project-control ledger, certificate
routes, audit, valuation, portal), but three kinds of problem make the product feel incomplete:

1. **Hidden:** things that exist but cannot be found (search, Studio, reports, set-up steps).
2. **Shallow:** things that exist but stop short (approvals, budget lines, variations, reports).
3. **Missing:** things a contractor expects that are not there (site stores, cost allocation,
   landed costs, P6/MS Project/CANDY files, tender register).

## Findings

### Navigation and search (hidden)

- JAKH hides Odoo's app switcher and section menus (`jakh_branding/static/src/sidebar.scss:26`) and
  moves every app under one root "JAKH ERP" (`jakh_core/models/foundation.py:152-181`). Users land
  on the KPI dashboard; its module shortcuts are text-only and collapsed (`jakh_core/static/src/dashboard.js:14`).
- The sidebar is one flat list under "Modules" with generic icons: about 44 entries for an
  administrator, about 20 for a Project Manager (`jakh_core/models/workspace.py:27-70`). Five
  subcontract items, for example, are separate top-level entries.
- Cmd/Ctrl+K still works, but nothing shows it, and every menu result reads "JAKH ERP / …".
- No search filters or group-bys on contracts and measured BOQ, payment certificates, purchase
  requests, resource bookings, material returns, budget revisions, forecasts and final accounts.
  No JAKH list uses a search panel. Only tender studies have a good search view.
- Help is one static page; no JAKH tours; few empty-state messages; 0 of 153 estimating fields
  have a tooltip.

### Studio (hidden)

- Form Designer, Report Builder, Automation Builder and Screen Builder sit under JAKH ERP ›
  Administration, Settings administrators only (`jakh_designer/views/designer_views.xml:6-12`), with
  no "customise this form" entry from any form.

### Approvals (shallow)

- No shared approval engine: each document has its own buttons and hard-coded roles
  (`jakh_operations/models/procurement.py:123`, `project_control.py:508`). Only certificates have a
  configurable route (`jakh_operations/models/certificate_completion.py:18-41`).
- No amount limits or authority matrix, no delegation, and the same person can submit and approve
  requisitions, variations and budget revisions.
- "My Approvals & Activities" lists activities, but submitting a document creates none, so the
  approver is not told and the inbox stays empty.

### Budget lines and cost breakdown (shallow)

- Handover makes one flat WBS line per BOQ item with one cost code and a lump sum
  (`jakh_estimate/models/estimate.py:323-329`). The estimate's material/labour/plant/subcontract
  build-up is not carried into execution.
- The WBS screen shows only the budget and an unused manual forecast field; committed, actual and
  forecast appear only in generated reports (CVR per WBS; BOQ cost control per BOQ item).
- Cost codes have no overhead/preliminaries type; the CVR has no cost-code or resource column.
- Purchases and bills raised outside a requisition create no commitment or cost fact
  (`jakh_operations/models/project_control.py:780`); the budget check is WBS-level, at requisition
  approval only.

### Variations (shallow)

- One model with two types, owner and subcontract (`project_control.py:419`), each a single
  quantity × rate. No instruction, request, claim or EOT types; no time impact; no cost estimate
  on owner variations; no multi-line variations; documents only through the chatter.
- An approved variation does not change the budget; only a post-award BOQ revision does
  (`jakh_operations/models/contract_revision.py:189-264`). No variation register.

### Tender → BOQ → cost report (hidden and shallow)

- The steps exist (CRM opportunity → BOQ workbook intake → estimate → "Create quotation & project"
  → contract finance approval → WBS release → CVR), but there is no tender register (dates, bond,
  bid/no-bid), WBS release is one record at a time, building budgets and the consolidated BOQ have
  no menu, and only the project set-up checklist ties the journey together.

### Reports (shallow)

- The CVR has budget, commitments, actual, EAC/ETC, revenue, margin, earned value, CPI/SPI and cash,
  but only at one as-of date, without a cost-code breakdown or a direct export.
- Missing: period movement (this month vs last), comparison with the previous forecast or the
  original estimate, a variation register, a commitment report by supplier, BOQ-line forecasts.

### Inventory and cost distribution (missing)

- No site or project stores: purchase orders receive into the company's default warehouse
  (`jakh_operations/models/procurement.py:164-167`); nothing reports stock by project.
- One product per material request (`jakh_operations/models/material_workflow.py:61`); no material
  quantity budget, so consumption vs budget is money only.
- Every cost is 100% to one project (`material_workflow.py:368-372`); no allocation of overheads,
  site indirects or shared plant by rule. Landed costs are not installed. Timesheet hours do not
  reach project cost; plant cost is typed by hand (hire rate is "later").

### Integrations (missing)

- Primavera: only a JSON intake for progress figures that an external adapter would push; no XER
  or P6 XML import or export (`jakh_operations/controllers/integrations.py`). MS Project: none.
  CANDY: none; BOQ intake is Excel only. Excel import covers 10 screens; bank statements none.

## Plan

Each phase is a release on its own, rehearsed and shipped like r14, in English and Arabic, with
native tests and an upgrade rehearsal on existing data. Sizes are relative (S, M, L).

**A. Find everything (M), first.** No business-logic change; the biggest effect on first impressions.
1. Home screen of labelled icons grouped by area (Tender & Estimating, Projects & Contracts,
   Commercial, Procurement, Subcontracts, Stores, Plant & Fleet, Site & Quality, Finance, People,
   Reports, Studio), filtered by designation; each icon opens its area with section menus across the
   top, as in Odoo. The dashboard becomes one icon, "My dashboard".
2. A visible search box (top bar and home) that opens Cmd/Ctrl+K, with menu paths named by area
   ("Procurement / Purchase requests") and record search by number for projects, contracts, orders.
3. Search filters, group-bys and a search panel (project, status) on every core list.
4. Studio as a home icon for administrators, and "Customise this form" on every form.
5. Short JAKH tours for the three main journeys, empty-state help on every core list, tooltips on
   estimating fields.

**B. Approvals (M).** One approval engine for requisitions, orders, variations, budget revisions,
certificates and payments: rules by document type, amount band and project; approval sequence;
delegation while away; submitter ≠ approver everywhere; an activity and email to the approver; a
real "Waiting for my approval" inbox; approval history on every document.

**C. Budget lines and cost breakdown (L).** Carry the estimate build-up into execution as budget
lines per WBS by resource type (material with quantities, labour, plant, subcontract,
overhead/preliminaries); show budget, committed, actual, forecast and variance on the WBS and BOQ
item; make project/WBS/cost code mandatory on every purchase, bill and subcontract line; budget
check at order as well as requisition; cost-code breakdown in the CVR.

**D. Change control (M).** Variation types (instruction, request/proposal, approved variation,
claim, EOT, provisional sum, dayworks, internal budget transfer), multi-line with BOQ items, cost
and sell, time impact, links to drawings, RFIs and site instructions, and on approval the budget
revision, revenue and commitment changes together; a variation register.

**E. Tender journey and reports (M).** A tender register (dates, bond, bid/no-bid, outcome), a
journey bar on each tender and project (Tender → BOQ → Estimate → Award → Budget → Procurement →
Cost report), bulk WBS release with hierarchy from BOQ groups, menus for every step; period
movement and forecast comparison in the cost report, a commitment report, direct XLSX/PDF everywhere.

**F. Stores and cost distribution (L).** A store per project/site with receipts to it, multi-line
material requests, quantity budgets from the estimate, stock and consumption by project, site
transfers and counts; landed costs; an allocation run for overheads, indirects and shared plant
(by %, hours or value) prepared as draft entries for finance; timesheet labour cost and a plant
hire rate into WBS cost.

**G. Integrations (M each).** P6 XER/XML import (WBS, activities, progress) and WBS export;
MS Project XML import; CANDY import once a sample export is available; the remaining Excel slices.

## Delivered (30 October 2026, for r15)

Each step is in the tree with native tests on a fresh synthetic database (478 tests, 0 failures,
0 errors), the portable suite (500 tests) and the frontend suites, and was checked in the browser
on the seeded demo database, in English and Arabic and at phone width. An independent code review
of phases F and G found 12 problems (double-counted landed cost, deletable posted shares,
unprotected journals and others); all were fixed with regression tests. Nothing is deployed yet.

| Phase | What is now in JAKH ERP | Where |
|---|---|---|
| A | Home of labelled app icons by area; areas open a landing page; the sidebar shows the current app with "All apps"; a search box (top bar and home) opens Cmd/Ctrl+K with menu paths and record search by number across 24 document types (`prefix:` narrows it, Arabic digits work); filters, group-bys and a search panel on the core lists; pickers and search find WBS lines, BOQ items, locations, cost codes and documents by code as well as name; project pickers on new documents list the company's projects; empty-list help; Studio as an app plus "Customise this form" and "Build a report from this list" in every cog menu; seven guided journeys; Odoo's own onboarding tours are off (they pointed at Odoo screens JAKH replaces) | `jakh_core` home, search, guides; `jakh_designer`; `jakh_branding/models/onboarding.py` |
| B | One approval engine: rules by document type, amount band and project, ordered steps (group, named people or the project manager, all or any), submitter ≠ approver, delegation, reminders, history on the document and a "My approvals" inbox, on 19 document types | `jakh_core/models/approvals.py`, `jakh_operations/models/approval_bindings.py` |
| C | Budget lines per WBS by cost type (from the estimate's resources at handover, or entered), budget check at order as well as requisition, cost type and WBS on every purchase line, cost control by cost type on the WBS | `jakh_core/models/budget_lines.py`, `jakh_operations/models/cost_control.py` |
| D | Change events (instruction, RFI, drawing, letter) with contract basis, scope and time, owner and subcontract variations with cost, margin and budget adjustment on approval; claims register with the 28/84-day time bars | `jakh_operations/models/change_control.py` |
| E | Tender register (deadline, estimator, bid/no-bid with reasons, bid bond against validity, clarifications); journey bar on tenders and projects; month-end cost snapshots with period movement and forecast change; commitments by supplier; building and location budgets | `jakh_estimate/models/tender.py`, `jakh_workflow/journey.py`, `jakh_operations/models/cost_snapshot.py` |
| F | A site store per project (a native warehouse) that requisitioned goods are received into and site materials are issued from; multi-item material requests; material budget against issues per WBS line with a wastage allowance (project managers and buyers link the products after release; amounts still change only by budget revision); landed costs (freight, customs) into stock value or straight to the WBS; overhead allocation by direct cost, labour hours, equal or fixed shares with one journal and project cost per project; timesheet labour charged to WBS lines as verified labour feeds; internal hourly rates for plant and crews | `jakh_operations/models/stores.py`, `landed_costs.py`, `cost_allocation.py`; `jakh_resources/models/labour_costing.py` |
| G | Schedule import from Primavera P6 (XER and XML) and MS Project (XML): WBS matched by code or created as drafts, activities with float, critical flag and finish variance, and draft progress updates for earned value; WBS export as MS Project XML (P6 and MS Project both import it); BOQ intake accepts CSV and CANDY headings; Excel import/export for WBS budget lines, change events, claims and tender clarifications | `jakh_operations/models/schedule_import.py`, `jakh_estimate/models/boq_intake.py`, `jakh_core/excel_registry.py` |

Limits to know:

- P6 and MS Project files were tested with synthetic exports written to their published formats,
  not yet with a customer's own schedule. The WBS export has not been opened in P6 or MS Project
  here. CANDY headings were added from its usual export layout; no CANDY sample was available.
- Landed costs join stock value only while all received goods are still in store at an average or
  FIFO cost; otherwise the share is charged to the WBS line as project cost.
- Odoo 20 Community has no landed-costs app; this one is JAKH's, on the engine's own valuation hook.
  A bill line already charged to a WBS line cannot be spread again, and its journal changes only
  through a vendor credit note allocation.
- P6 XML stores percentages as fractions; a file whose activities are all at or below 1% is read as
  fractions. Estimates handed over before r15 have lump-sum material budget lines (quantity 1), so
  their "material budget against issues" figures need real quantities first.

## Fixed after r15 (31 October 2026)

A gap analysis of plant and tools, mobilisation and reports (the plan with 17 owner decisions is a
separate document) found three defects that were wrong whatever the plan decides. Each is fixed with
native tests on a fresh synthetic database. They are on `main` after r15's release commit, so r15
does not carry them.

| Defect | Fix | Where |
|---|---|---|
| A purchase-order line charged straight to a WBS line recorded its commitment, but its receipts and supplier bills never reached the project, so the CVR understated cost | Receipts and bills follow the same rules as requisition lines (company currency, stocked goods billed to inventory, expense accounts only); lines without a WBS line reach no project | `jakh_operations/models/cost_control.py` `_jakh_cost_target`, `project_control.py` |
| Any internal user could publish a dashboard to a public link, carrying a copy of its figures to anyone with the link | Only dashboard administrators can publish; the Share button is hidden from everyone else; links published earlier by other users are closed on upgrade | `jakh_branding/models/dashboard_sharing.py`, `data/dashboard_sharing.xml` |
| The "My approvals" inbox showed amounts, read with full rights, to people without financial-data rights (a site engineer saw the priced value of their own requisition) | The amount is sent only to users with financial-data rights | `jakh_core/models/approvals.py` `_row` |

## Plant, mobilisation and reports (31 October 2026, branch `plant-reports`)

The plan in `docs/PLANT.md` is built in slices on its own branch, each with native tests on a fresh
synthetic database. Nothing here is released yet.

| Slice | What is now in JAKH ERP | Where |
|---|---|---|
| S01 Foundations | Cost source on new ledger facts (old facts are never rewritten), judged by what is bought even on a preliminaries WBS line; returns, releases, service reversals and corrections take the cost type, source and machine of the fact they reverse; the machine on plant facts, through a dimension hook dependent addons can use; cost type and site tracking on product categories, with stock issues costed by category and a preliminaries WBS line winning; equipment categories and types with tracking, cost type, operator licences, capabilities and finance-only default accounts (the plant register entry's own accounts win); a seeded category tree in English and Arabic; preliminaries flags on WBS lines and a Preliminaries filter on budget lines; jakh_resources declares Stock Maintenance, Employee Skills and HR Maintenance | `jakh_operations/models/project_control.py`, `cost_control.py`; `jakh_resources/models/plant_categories.py`; `jakh_core/models/foundation.py` |
| S02 Reports clean-up | Reports grouped into sections and holding reports only (data entry and set-up moved to their documents, Finance or Administration; four duplicate menus removed; one Schedule progress menu); an Analysis card in every area; written pivot and graph views for sixteen document types, never adding up forecast revisions or cumulative schedule updates, with Cost forecast analysis reconciling to the CVR; one name per report on menus, role-centre shortcuts, PDFs, exports and the demo walkthrough, in English and Arabic; native project margins (menus, tabs and form buttons) for finance only; purchase analysis for procurement officers, within their project scope; workspaces updated so every designation keeps its reports or their replacements, customised ones included | `jakh_core/views/core_views.xml`, `models/workspace.py`, `models/foundation.py`; `jakh_operations/views/analysis_views.xml`; `jakh_assurance/views/assurance_views.xml` |
| S03 Catalogue and datasets | A report catalogue of all 87 reports of the plan, shipped by each module (native reports included; the 32 not built yet are never shown); Reports opens a hub with search, subjects, purpose, who uses it, where it lives and Open, showing each person only what their groups, the report's own rights and their workspace allow; Budget vs committed vs actual by cost type over a cost-analysis dataset that adds up to the CVR's revised budget and the ledger (unbroken budget and untyped revisions under "Not by cost type"; cost source derived for older facts); Portfolio health refreshed every hour; ledger-to-accounts reconciliation; data-quality exceptions; VAT summary by return box as working figures; `board` in the next base image, integrated softly | `jakh_core/models/report_catalogue.py`, `static/src/home.js`; `jakh_operations/models/report_datasets.py`, `report_controls.py`; each module's `data/report_catalogue.xml` |
| S04 Equipment register and where-is | Where each machine is, from the bookings that hold it by the capacity check's rule (never its typed location): project, share, booked until, and status (available, on a project, idle on a project by its hour meter, overdue return, down for repair, hired in and not booked, scrapped; in transit reserved for transfers); Plant & Equipment › Register holds the where-is list (list, kanban by status, pivot) with the plant register and Site resources, which Directors and project managers keep; a shared machine shows on each of its projects, project managers and planners see only their own projects' rows, the plant team and auditors keep every machine even on a members-only project, and no project is named to someone who may not read it; ownership and owner on the plant register (hired-in and borrowed units start at a zero internal rate, which only people who keep rates clear); the stock location of a registered machine is locked and hidden; catalogue entry Q01 available | `jakh_resources/models/whereabouts.py`, `views/whereabouts_views.xml`; `jakh_operations/models/resource_workflow.py`; `jakh_core/models/workspace.py` |
| S05 Internal rate cards and booking commitments | Internal rate cards (per hour, day, week or month; rate, standby rate, minimum quantity, fuel, dates in force, an information-only breakdown) for a machine, an equipment type or category, or a product category, which Finance approves through the approval engine (binding 47) or its own approval, never by whoever submitted them, with one approved card per key on a day; a booking freezes the most specific card in force on its first day (machine, type, category; type and category cards for owned and leased plant only), or the plant register entry's hourly rate; working hours and days on the company calendar without public holidays, calendar months (each day on site counts whole) or a 26-day month by company setting; plant bookings commit planned quantity x rate on their WBS line after the budget check shared with direct purchase-order lines, and cancelling, ending early or completing for less appends the negative change; a booking's actual cost lands in its commitment's cost source (hired in, borrowed or internal hire); only Finance (Directors included) sets hourly rates and changes an actual cost, in its dialog, with a reason; the plant team sees quantities, never amounts; bookings allocated before the upgrade get one opening commitment each and keep an actual cost typed before | `jakh_resources/models/plant_rates.py`, `views/plant_rate_views.xml`, `migrations/20.0.1.8.0/`; `jakh_operations/models/resource_workflow.py`, `models/cost_control.py`; `jakh_core/models/workspace.py` |
| S06 Monthly internal hire charges and site diaries that name their machines | Plant bookings charged month by month (`jakh.resource.charge`, one per booking and calendar month, the final month on completion with the rate's minimum): month rates the share of the calendar month or a 26-day month, day and week rates working days on the company calendar without public holidays, every day on site; hourly rates the hours of approved site diaries plus confirmed standby at the standby rate, never idle time for lack of work or breakdowns; a monthly run and the plant team's "Prepare internal hire charges" (no new rights: role checked, written as superuser, real user recorded and audited); each charge prepares one verified plant feed Finance accepts (Dr project cost with its analytic account / Cr the recovery or clearing account; a recovery on an expense account carries the plant cost centre, never income); facts name the machine, cost type and internal hire; charges in a locked period post on the next open day; late approvals, causes decided again and holidays loaded later are appended as further charges or credits; completing a booking sums its charges, a charged booking is not cancelled and hired-in or borrowed bookings take no typed cost; site diary lines name a machine, its booking, operator, worked and idle hours and why; the plant team or the project manager confirms idle causes from Plant hours from site diaries (whoever prepared the diary does not); client-caused standby links to its claim or gives the project manager a to-do; approved diaries move hour meters and drive where-is idle; unlinked diary plant is a data-quality exception (Z09). Review fixes: each month of an hourly booking takes its own evidence (approved diaries, else the actual hours entered at completion less the diary hours); Finance's cost set after a rejected charge is charged, and its reason stays off the charge; Finance's feed corrections and rejections move a completed booking's cost and commitment; "Returned early" ends a booking with charges at the unit's return; internal hire credits a recovery (expense) account where one exists, and bookings without one are listed for Finance (Z09); what Finance rejects stays rejected until its month changes, or Finance prepares it again; the day count is frozen with the rate; diary lines follow the booking that holds their machine; at most 24 hours a day per machine over all diaries; read-only users prepare and decide nothing | `jakh_resources/models/resource_charges.py`, `models/diary_plant.py`, `views/resource_charge_views.xml`; `jakh_operations/models/resource_workflow.py`, `models/actual_workflow.py`, `models/execution_controls.py`; `jakh_core/models/workspace.py` |
| S07 Transfers between sites and returnable items | Transfers (`jakh.equipment.transfer`, Plant & Equipment › Requests): machines of the plant register and returnable items or tools move between projects, from the yard or back to it; consent on the transfer by the releasing and receiving project managers and the plant team (a Director stands in; the submitter consents to none, the plant team's and the projects' consents by different people); the receiving bookings pass the capacity and budget checks at approval, so arrival always books (the plant team is told which WBS line lacks budget, never the amounts); dispatch ends the releasing booking (audited early close), charges its final month and releases its unused commitment, its earlier facts unchanged; arrival allocates the receiving booking at the rate in force, the day in transit charged to neither project; the plant team runs it without rights on bookings or stock (role checked, superuser writes, real user recorded); in transit shows in the where-is; transport by haulier purchase order or the supplier delivers, inbound to the receiving project and the return to the yard to the releasing project, reported as transport through a new haulage and transport product category; borrowing from a sister company refused (another legal entity). Returnable items on site: a location per project created with its store, beside its stock location, so material requests never count or issue them; material requests refuse returnable and serialised products; items charged month by month by quantity and working days from their dated stock moves at the product category's approved rate card, tools counted by quantity once on arrival (a share of value, capped; Finance settings); lost and damaged items (`jakh.returnable.writeoff`) charged to the project that held them, confirmed by the plant team and approved by Finance (lost: stock value via Finance's loss location; damaged: assessed repair cost credited to the recovery account), cost source loss; a monthly write-down of returnable stock over the category's useful life (Finance-only), prepared by a monthly run and posted by Finance as a lower unit cost and a journal from stock valuation to the write-down account; catalogue Q08 available. Review fixes (1 November): a machine moves on one open transfer at a time and an approved transfer holds it in the capacity check; dispatch refuses a machine its releasing project does not hold; the plant team or a Director cancels a transfer in transit to the yard when its arrival cannot book; approval counts the other approved transfers onto the same WBS line, and arrival checks only what costs more than approval checked (an early arrival, a higher rate); budget amounts only for people who may read the receiving line; hours worked before leaving entered on the approved transfer up to dispatch, added to the diary hours, charged and metered; Finance links the haulage order line, and a haulier transfer dispatched without one is a Z09 exception; serial and lot numbers on transfer and write-off lines; moves dated into a month already charged for items refused; write-downs one month at a time, refused at posting when cost or quantity changed (Prepare again), linked only to their own valuation record, with a value-weighted life so restocked items get a new one; returnable items on site per readable project for project managers and planners, and for inventory managers; transfers and write-offs duplicate | `jakh_resources/models/transfers.py`, `models/returnables.py`, `models/resource_charges.py`, `models/whereabouts.py`, `views/transfer_views.xml`; `jakh_operations/models/stores.py`, `models/resource_workflow.py`, `models/cost_control.py`, `models/project_control.py`; `jakh_core/models/workspace.py` |
| S08 Equipment and tool requests | Equipment and tool requests (`jakh.equipment.request`, Plant & Equipment › Requests; a button on the project form and on the site diary): site and technical engineers, project managers and Directors ask by equipment category or type with capabilities (at least 50 t) or for returnable items and tools, with dates, operator, fuel and WBS line; consumables refused (site material requests issue them); availability computed as superuser within the company (units of the category and its types with the capabilities, where each is, free from, breakdowns; yard stock, items on loan, site stores), other projects' names for the plant team, stores and Directors only, a count for the requester, and a snapshot frozen at sourcing for those readers (critique 19); the plant team sources machines and stores tools and items, internal first, hire, lease and purchase needing the reason internal options were rejected. Approval engine: optional step conditions only (checked when the route reaches the step, skips in the approval history), a step nobody else may decide escalates to a Construction Director and is never skipped, a route never approves at once (the last step runs while nobody but the submitter approved, or when the last approver lacks the document's rights), the final decider must hold the document's own approval rights; documents without conditions route as before. Recommended request rule: project manager (skipped for low-value tools below a company limit), plant sourcing, stores sourcing, Director for plant purchases and leases (decision 1: all while the capital threshold is empty), loaded with a company's first request; without an applicable rule a Director who did not raise it approves. Fulfil (decision 3, no new rights): company units booked and allocated with their commitment, transfers from the yard or other projects asking only the releasing project's consent, requisitions per WBS line and supplier marked as approved needs so the recommended requisition rules skip the project manager and Finance approves the price (critique 12, 44), and purchases and long leases as company purchase orders to the plant yard charged to no project (critique 21); the real user on each document and in the audit trail; catalogue Q02 available. Review fixes (1 November): neither the submitter nor the requester decides a step (the `_jakh_approval_originators` hook, nobody by default); where every Director decided an earlier step the only one left decides the escalated step too, and a step nobody at all may decide is refused when the route reaches it (a request only its own Director could approve is refused at submission where no rule applies); requisitions from Fulfil stay in draft for procurement to price and submit, so their rule follows their value, and when the project manager or a Director approved the request their products, quantities, project and WBS line cannot change; a low-value request stores alone approved raises ordinary requisitions the project manager reviews and transfers from other projects that ask every consent; a request-born transfer sent back to draft asks every consent again and is cancelled, not deleted; company purchases buy the request's lines only (no other product, quantity or line), at the expected price, received into the plant yard itself, and a Director confirms one that is a capital purchase no Director approved at that price; the capital threshold compares the request's purchases and leases together; request rules take no amount band; server values cannot be set through context defaults; Fulfil runs line by line, a refusal names its line, lines of an approved request are cancelled by the requester, project manager or a Director, and cancelling a booking, transfer, requisition or company purchase opens its lines again; a requisition cancelled before approval releases no commitment; only the budget refusal is reworded for the plant team | `jakh_resources/models/equipment_requests.py`, `models/transfers.py`, `views/equipment_request_views.xml`; `jakh_core/models/approvals.py`, `models/workspace.py`; `jakh_operations/models/approval_bindings.py`, `models/procurement.py`, `models/cost_control.py` |
| S09 Hire-ins and off-hire | Requisition lines say how they acquire (purchase, hire, a lease of up to 12 months, a borrowing fee); hire, lease and borrowing carry hire terms (units, first and last day, the supplier's rate basis, minimum per unit, wet or dry, fuel), and their quantity is the units times the period in that basis, counted as internal rates count (decision 6), so the price is the supplier's rate and the commitment the rate times the period; procurement sets the basis and minimum with the price; Fulfil fills the terms the request approved; commitment, exposure and bills report hired in, leased or borrowed. Leases over 12 months refused on project requisitions (decision 12, critique 41). Hire-ins (`jakh.hire.order`, HIR-; Plant & Equipment › Requests › Hire-ins) made when the order is confirmed: the plant team puts the unit on hire (a machine type makes each unit a maintenance machine and plant register entry owned by the supplier at a zero internal rate, booked to the project, so diaries name it and internal hire never charges it), requests the off-hire with the supplier's reference (bookings end and complete), records the collection (the units leave the registers); the project manager, Finance or a Director closes it, releasing what its terms committed beyond what they cost. Extensions only on a new requisition raised from the hire-in for the days after its last day (critique 22). A monthly run records the days on hire to the month-end as received cost exposure, appending only the change and never reversing it for a bill, with no accrual journal (critique 23); the order line's received quantity follows the days on hire. Hire lines are checked on their hire-in, not by service entries: bills beyond the days on hire after the off-hire (or beyond the days on hire and the hire ordered before it) flag the hire-in, warn on the draft bill, give the project manager a to-do and appear in Z09, which also lists plant hire ordered onto a project outside hire-ins (critique 45, 59). Daily off-hire reminders (due, overdue, not collected) for the project manager and the plant team; final project closure counts closed hire-ins; catalogue Q04 available. Review fixes: hire quantities counted to the order line's two decimals (part weeks and months confirm and bill like for like); hire bills keep the order's supplier, rate and taxes and credits link to their bill; an off-hire counts once requested, never in the future, and collection follows it; a hire-in closes once its posted bills cover its days on hire, or by Finance with a reason, and its orders are not cancelled after that (by order or requisition); an extension cannot take a lease past 12 calendar months (a 12-month lease over 29 February passes); the day count is frozen when the order is confirmed; month-end runs never go back on a later day; a cancelled extension shortens the booking through its days; Z09 no longer lists haulage and does list plant hire on preliminaries lines | `jakh_resources/models/hire_orders.py`, `views/hire_order_views.xml`, `models/equipment_requests.py`, `models/resource_charges.py`; `jakh_operations/models/hire_terms.py`, `models/project_control.py`, `models/subcontract_workflow.py`, `models/execution_controls.py`, `models/material_matching.py`, `models/closeout_workflow.py`; `jakh_core/models/workspace.py` |
| S10 Preliminaries in the estimate and at handover (M1) | Estimates give their construction period and price preliminaries as an indirect cost pool (the default, and every existing study, calculated, versioned and handed over exactly as before) or itemised (`jakh.estimate.prelim`, the Preliminaries tab): lines by NRM2 heading, a fixed, time-related (per month or week, for their own months or the study's duration) or removal charge, with quantity, unit cost, cost type, cost code and the product or equipment category needed, recovered as a priced BOQ item of the client's BOQ (which then costs what its lines cost) or spread into the measured lines' rates as the indirect cost pool; each line shows its cost and what it sells for; the lines, mode and duration are in every study version and the approved snapshot, compared between versions, audited, locked on approval and copied to revisions (critique 50). Handover of an itemised study makes a WBS section "Preliminaries & site establishment" (a summary line, in every installed language) with a line per heading for the lines spread into rates, each with its budget lines, and the client's priced preliminaries items inside it, so their contract lines and cost facts share WBS lines (critique 48); no site indirects are spread over the measured lines. Summary WBS lines (critique 52; the preliminaries section, or a draft line without budget marked so) hold no budget, are never released and take no cost fact (a reversal of an older fact still nets); their figures roll up from the lines under them, and the CVR lists the lines that carry cost with the line they sit under; set-up and the project journey count those lines; lines with sub-lines from Excel or P6 imports keep their own budget and cost. Old projects keep their WBS and "Allocated site indirects" (critique 51). Material requests and multi-item requests on a preliminaries WBS line need no BOQ item or building (critique 54). Review fixes (1 November): costs on a preliminaries line take a cost type that line budgets (the product's own when budgeted, else the line's only one, else preliminaries), so budget and cost meet by cost type; requests on a client's priced preliminaries item keep its BOQ item (filled in, and required); itemised handovers keep the client's BOQ groups as summary lines and their names as each contract line's BOQ section, and leave the heading lines out of physical progress; handover and activation compare the study's exact rates at the contract line's six decimals, so a rate that does not divide (a priced item over 18 months, or a pool's spread indirects) no longer refuses the handover; pool calculations restored to every digit of their exact selling rates; a priced item that preliminaries lines recover through cannot be deleted; version counts include preliminaries; the AI review treats summary lines as steady | `jakh_estimate/models/estimate.py`, `services/costing.py`, `views/estimate_views.xml`; `jakh_core/models/foundation.py`, `models/budget_lines.py`; `jakh_operations/models/cost_control.py`, `models/project_control.py`, `models/reporting_workflow.py`, `models/material_workflow.py`, `models/stores.py`; `jakh_workflow/onboarding.py`, `journey.py` |
| S11 Contract measurement methods (M2) | Each contract item is measured one of five ways (remeasured, the default and every existing item; lump sum by milestones; time-related; % complete; reimbursable), with its preliminaries charge, mobilisation flag, start date and duration, and markup, set by the QS before Finance approves the contract and checked then. Preparing a certificate proposes each item's cumulative quantity by its method (milestones achieved by the certificate date; months elapsed over the duration, or the project's physical progress where the contract says so; accepted progress of its WBS line; actual cost plus markup over its rate) and says how, without amounts; "Propose quantities" proposes again on a draft; the QS can still change them within the existing checks. Proposals stop at the contract quantity and flag "Needs a variation" for reimbursable items past their value and time-related items past their duration (critique 49), and never go below what was certified. Owned or leased plant on a reimbursable item is billed at the client rate of its internal rate card (new optional client rate and client standby rate), never at the internal cost rate. Milestones (`jakh.contract.line.milestone`) are set in Finance configuration, confirmed with date and evidence by the PM, QS or a Director, audited, and frozen once a certificate includes them. A contract's mobilisation cap warns, without blocking, when a certificate's mobilisation items pass it before the final account is approved. Handover gives a client's priced time-related preliminaries item its duration. Review fixes (1 November): each internal hire and returnable charge keeps the card it was priced with, so retiring or adding cards re-prices nothing already billed, and Finance's own corrections of a charge's feed are billed in proportion; head-office overhead is never billed on a reimbursable item, and a draft contract on the same WBS line changes nothing; reimbursable quantities round down, so the client is never billed above cost plus markup; how a quantity was proposed names no markup or cost ratio, and the mobilisation note in the certificate's history carries no figures; milestone evidence is locked once confirmed, a certificate's approval certifies only the milestones its quantity bills, and a milestone is not reopened while a submitted certificate waits; time-related items following progress leave out preliminaries lines and lines paid by time or cost; an item stops asking for a variation once approved owner variations cover what it passes | `jakh_operations/models/contract_measurement.py`, `models/construction_reporting.py`, `views/contract_measurement_views.xml`; `jakh_resources/models/reimbursable_plant.py`, `models/plant_rates.py`, `models/resource_charges.py`, `models/returnables.py`; `jakh_workflow/handover.py` |
| S12 Mobilisation templates and plans (M3) | Mobilisation templates (`jakh.mobilisation.template`, Projects & Budgets › Mobilisation): tasks by stage (pre-mobilisation, site establishment, readiness, demobilisation) with the team that does them, evidence and how they complete, and the items a site needs (machines by equipment category or type, items lent to projects, products bought for the site) by preliminaries heading and charge; "Villa / low-rise" and "Multi-storey" seeded in English and Arabic, their Dubai permit tasks marked "verify with the authority". Mobilisation plans (`jakh.mobilisation.plan`, one per project at a time, MOB-) prepared by the project manager, a planner or a Director from a template, each item charged to the preliminaries WBS line of its heading (else the plan's), with its client BOQ item and an estimated internal cost (financial data); approved through the engine (binding 44: the project manager reviews a plan someone else prepared, by a new step condition, Finance above 250,000, then a Construction Director, whose approval is the plan's own; rules loaded with a company's first plan). "Create requests" raises one equipment and tool request from the plan, submitted at once, whose project manager review is skipped by its step condition while sourcing, the capital step and releasing consent still run, and draft requisitions for what is bought (services never through an equipment request; permits are tasks; removal items wait for demobilisation). Tasks complete themselves from the site store, an issued performance bond or advance guarantee, the invoiced advance and the team applied on the set-up checklist; the others are marked by their team with evidence (locked once marked) and permit references (no permit register: roadmap phase 3), or marked not applicable with a reason. The set-up checklist's sixth step "Mobilise" follows activation and the journey shows Mobilisation after Contract (critique 53); projects from before the upgrade, and those a Director marks "No plan needed", show it as not applicable and keep 100% set-up progress; requests show their origin. Review fixes (1 November): a plan's request skips the project manager only while it asks for what the plan approved (sent back to draft, it loses the exemption, and the project manager reviews it and what Fulfil raises); every item is costed before submission, so leaving costs out never skips Finance; what a plan raised is cancelled, never deleted, so no plan is left mobilising for an item that lost its request; the team task completes from a set-up started from the won tender; only a Director's button marks a project as needing no plan; marked tasks are reopened before they are removed, open ones take their evidence; rule names carry no amount; an item's months stop at the plan's; machines carry their operator and fuel to the request; Quality / HSE reads plans and gives the evidence of its tasks | `jakh_workflow/mobilisation.py`, `onboarding.py`, `journey.py`, `views/mobilisation_views.xml`, `views/onboarding_views.xml`, `data/mobilisation_templates.xml`, `migrations/20.0.2.6.0`; `jakh_core/models/workspace.py`, `excel_registry.py` |

## On main after r15: portals, meeting recording and AI review (31 October 2026)

Three features the owner asked for on 30 October. Each was built on its own branch, reviewed by
independent reviewers from four angles with each finding checked against the code, fixed with
tests, then merged. r15 stays pinned at `5dff807` and carries none of them.

| Feature | What it does | Before it works in production | Guide |
|---|---|---|---|
| Consultant and owner portals (`jakh_portal` 20.0.2.0.0) | Project parties and portal contacts invited per project with an expiry; consultants answer RFIs, code submittals (A/B/C/D/R) and verify NCRs from "My court"; owners see a project overview built from that project's own certificates, invoices, retention, advance, guarantees and progress; a new internal "Contract administration" area (RFIs, submittals, ball in court, responses, parties) | A normal overlay release; existing client logins keep their access | `addons/jakh_portal` |
| Meeting recording in video mode (`jakh_meeting`, new) | Consent from every participant before they are recorded, notice approved by a second administrator, project and company scope, 90-day retention with legal hold; off until every readiness check passes | An Odoo SFU server pinned to the bundled client (v1.3.3), the key mounted as a file, an internal upload listener, counsel review of the notice, release-tool changes, and a two-browser live check | `docs/MEETING-RECORDING.md` |
| AI review on every screen (`jakh_ai`, new) | A button on every screen: fixed checks at once, then Claude writes a summary and ranks the risks from what the person's role can see; people sent as pseudonyms, personal data redacted, every number checked against the data; never approves or changes anything | A new base image carrying the pinned Anthropic SDK, a key (Settings or a mounted file), the switch on, an active subscription report (or valid demo access), and legal review of the disclosure; until then it runs checks only | `docs/AI-REVIEW.md` |

Verified on the merged tree: portable suite 518 tests OK and all frontend suites; native tests on a
fresh synthetic database with all thirteen addons, and a browser check on seeded demo data of the AI
panel (English and Arabic), the consultant's "My court" and RFI pages, and the owner overview at
phone width. The browser check found three display issues, fixed the same day: the AI panel's check
details now show names and plain words in the person's language instead of pseudonyms and codes,
the owner's attention list says "Overdue with the Engineer: 1" instead of "1 items", and the View-as
banner names the persona in the page's own language.

Fixing the first exposed a wider Arabic defect: the engine loads a Python string's Arabic text only
from catalogue entries marked `odoo-python`, and about 400 entries across eight modules lacked the
mark, so Arabic users read those messages (errors, notices, labels raised in code) in English. All of
them are marked now, and `tests/test_arabic_catalogs.py` fails when a translated Python string's
entry is not.
