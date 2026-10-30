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

## What users can do today

- Cmd/Ctrl+K searches every menu now.
- The CVR (Reports) already has EAC, margin, earned value and cash; BOQ & building cost control
  exports XLSX/PDF.
- The project "Set-up checklist" walks through tender to budget.
- Studio is at JAKH ERP › Administration for Settings administrators.
