// HISTORICAL REFERENCE: requires Claude workflow APIs and missing original scratch files. Adapt paths; do not run as a standalone Node script.
export const meta = {
  name: 'plant-mobilisation-reports-build',
  description: 'Build the plant, mobilisation and reports plan slice by slice in wt-plant, with two-lens review and fixes per slice, then an upgrade rehearsal and final tests',
  whenToUse: 'Owner accepted the default decisions for the plant/mobilisation/reports plan',
  phases: [
    { title: 'Build', detail: 'one builder per slice, sequential, commits on branch plant-reports' },
    { title: 'Review', detail: 'correctness/security and construction/spec reviewers per slice' },
    { title: 'Fix', detail: 'fixer verifies and fixes confirmed findings, reruns tests' },
    { title: 'Rehearse', detail: 'upgrade a seeded database built from main to the new code' },
    { title: 'Final', detail: 'full native, portable and frontend suites on a new database' },
  ],
}

const S = '<OLD_SESSION_TMP>/scratchpad'
const W = '<WORKSPACE>/wt-plant'
const BASE = 'f89580a'
const A = args || {}
const MAIN = A.rehearsal_base || BASE

const COMMON = `You are one builder in a sequence that implements JAKH ERP's plant, mobilisation and reports plan (an English/Arabic contracting ERP on an Odoo 20 Community fork). The owner accepted all default decisions.

Work ONLY in the git worktree ${W} (branch plant-reports). Never touch <WORKSPACE>/erp or the worktrees wt-portal, wt-meeting, wt-ai (parallel work).

Read first, every time:
- The binding brief with the owner decisions, standing rules and testing procedure: ${S}/plan/decisions.md (it overrides anything below if they conflict)
- The design: ${S}/eq-design.md (sections named in your slice)
- The independent critique, which wins over the design: ${S}/eq-critique.md (items named in your slice)
- The repository's AGENTS.md and the code you change. Match the surrounding style and comment density.
- git -C ${W} log --oneline ${BASE}..HEAD to see what earlier slices committed, and the reports of earlier slices below.

If git status shows uncommitted changes when you start, an earlier agent working on the SAME task was interrupted by an API limit. Review those changes, keep what is correct, fix or finish the rest; never discard them blindly. If a test database name you were given already exists under work/ (or its cluster is still running), stop it with the helper's stop command and use the same name with an "r" suffix on the next free ports (+1000 on both).`

const BUILD_SCHEMA = {
  type: 'object',
  properties: {
    commit: { type: 'string', description: 'full sha of the slice commit on plant-reports' },
    summary: { type: 'string', description: 'what was built: models, fields, menus, routes, migrations' },
    files: { type: 'array', items: { type: 'string' } },
    native: { type: 'string', description: 'exact native summary line: tests, failures, errors, addons' },
    portable: { type: 'string', description: 'exact portable result line and node frontend result' },
    version_bumps: { type: 'array', items: { type: 'string' } },
    deviations: { type: 'array', items: { type: 'string' }, description: 'every deviation from design/critique/brief and why' },
    not_done: { type: 'array', items: { type: 'string' } },
  },
  required: ['commit', 'summary', 'native', 'portable', 'deviations', 'not_done'],
}

const REVIEW_SCHEMA = {
  type: 'object',
  properties: {
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          severity: { type: 'string', enum: ['critical', 'high', 'medium', 'low'] },
          file: { type: 'string' },
          line: { type: 'integer' },
          summary: { type: 'string' },
          failure_scenario: { type: 'string', description: 'concrete inputs/state -> wrong result, leak or crash' },
          fix: { type: 'string' },
        },
        required: ['severity', 'file', 'summary', 'failure_scenario'],
      },
    },
  },
  required: ['findings'],
}

const FIX_SCHEMA = {
  type: 'object',
  properties: {
    commit: { type: 'string', description: 'full sha after fixes (unchanged sha if nothing was fixed)' },
    fixed: { type: 'array', items: { type: 'string' } },
    rejected: { type: 'array', items: { type: 'string' }, description: 'findings judged wrong, with the reason' },
    native: { type: 'string' },
    portable: { type: 'string' },
  },
  required: ['commit', 'fixed', 'rejected', 'native', 'portable'],
}

const SLICES = [
  { key: 'S01-foundations', spec: `Foundations (design 1.3 ledger/product-category/equipment-category rows and 2.3 jakh.wbs row; critique 1, 3, 20, 29).
- Ledger jakh.project.control.entry: add cost_source (selection from design 1.3, readonly, indexed) set on NEW facts only; _record() gains cost_source=None, inferred from the source when not passed. No SQL backfill (critique 20): old rows stay empty and later views derive their source from source_model. equipment_id (maintenance.equipment) cannot live in jakh_operations (it does not depend on maintenance): add it from jakh_resources via inheritance, with a generic way for _record() to accept extra dimension values that dependent modules add; keep the ledger write guard intact.
- product.category: jakh_cost_type and jakh_tracking_class (consumable, quantity_tool, returnable, serialised, service); product_cost_type() reads the category first. _jakh_infer_cost_type for stock.move uses the category, but a WBS line flagged preliminaries wins (critique 29).
- jakh.project.actual.feed: cost_type, set from the equipment or product category when known.
- maintenance.equipment.category (jakh_resources): jakh_parent_id (category > type, two levels), jakh_tracking_class, jakh_cost_type, jakh_skill_ids (hr.skill), capability attribute definitions (e.g. capacity value + unit such as t, m reach, kVA) for critique 37, and finance-only default accounts (decide precedence vs the site resource's finance accounts and write it down, critique 26).
- jakh_resources manifest: explicit depends on stock_maintenance, hr_skills, hr_maintenance (critique 3).
- Seed (noupdate, with Arabic) the category tree of design 1.7: product categories with cost type and class in jakh_operations data, equipment categories and types in jakh_resources data.
- jakh.wbs: jakh_is_prelims, prelims_charge_type (fixed / time_related / removal), jakh_exclude_from_progress; a preliminaries filter on budget lines.
- Tests: cost type of issues follows the category; preliminaries WBS wins; cost_source set on new facts and empty on old ones; seeded categories exist in both languages; dependencies installed.` },
  { key: 'S02-reports-cleanup', spec: `R1 Reports clean-up (design 3.1, 3.2, 3.3 "Naming" and "Native analytic margins", 3.4 statuses KEEP/CHANGE-menu/MOVE/MERGE/REMOVE, 3.5 R1; critique 5, 18, 58, 61, 62; decisions 15 and 16).
- Group jakh_core.menu_reports into section sub-menus; add an "Analysis" sub-menu in each area (Commercial, Procurement, Stores, Plant & Equipment, Site/Quality/HSE, Projects & Budgets, Subcontracts) holding that area's analysis actions; the area landing pages show them as cards (no JS change needed per design 0.6, verify).
- Moves and removals of 3.4: forecasts, cash forecasts out of Reports (data entry) and cash-flow policies to Finance configuration; remove the duplicate menus (menu_variation_register, jakh_assurance.menu_quality_reports, jakh_assurance.menu_document_reports, jakh_core.menu_journals) but keep their actions where role centres or other code use them (critique 58: action_company_cashflow); merge as listed; fix the duplicate menu_schedule_progress XML id; keep menu_site_resources (critique 5).
- One name per report everywhere (the renames in 3.3 Naming), with Arabic; role-centre shortcut labels equal the menu names.
- Real pivot and graph views replacing count-only defaults (the list "Analysis views to write" in 3.3).
- Decision 15: hide native project margin / forecast margin / profitability screens for non-finance designations (take XML ids from the engine source before changing anything). Decision 16: procurement officers read native purchase analysis.
- Update DEFAULT_WORKSPACES and the always-shown list (critique 18) so every designation still reaches its reports; keep existing workspace tests green.
- Tests: no data-entry or configuration screen sits under jakh_core.menu_reports except the scheduled-reports screen (critique 61); every report menu has an Arabic name; role-centre labels equal menu names; each designation can still open what its workspace lists.` },
  { key: 'S03-catalogue-datasets', spec: `R2 Catalogue and datasets (design 3.3 catalogue/hub/persistent datasets/board, 3.4 full table, 3.5 R2; critique 30, 31, 56, 57, 59, 62, 63, 64, 65).
- jakh.report.catalogue in jakh_core with the fields of 3.3 (drop pins: critique 65). Each module ships data/report_catalogue.xml entries for its reports; enter ALL 87 catalogue entries of the plan (the 84 of design 3.4 with the corrected statuses, plus F05 VAT summary, Z08 ledger-to-accounts reconciliation, Z09 data-quality exceptions). LATER entries exist but are never shown to users (critique 62). The authoritative list with statuses is the HTML table in ${S}/plan/plant-reports-plan.html.
- Hub: jakh_core.action_area_reports becomes the hub client action (extend the area page component): search, section cards, purpose, audience, display types, "Open", "Where it lives". get_catalogue() returns entries whose groups the user holds, whose action the user may open (read the action with sudo and check its group_ids, then has_access on its res_model, as jakh_core/models/dashboard.py does) and whose menu the user's workspace shows (critique 63).
- jakh.project.cost.analysis SQL view in jakh_operations (one row per project x WBS x contract line x cost type x cost source x month; budget, commitment, receipt, actual, certified, billed), cost_source derived from source_model for old rows, an "unallocated / not by cost type" bucket so totals reconcile to the CVR revised budget (critique 30); amounts gated by group_financial; project/company record rules as the ledger.
- jakh.project.portfolio.summary stored model refreshed by the existing hourly threshold cron using jakh.construction.control.get_portfolio's calculation.
- Z08 reconciliation of project analytic lines in the GL against ledger actual cost (critique 31); Z09 data-quality list (critique 59: facts without cost type, diary plant not linked to a unit (if the link exists yet, else not evaluable), hire-ins without hire order later); F05 VAT summary by return box from l10n_ae tax tags as working figures only (no filing claim).
- board: per decisions.md (add to runtime-modules.json, soft integration, no dependency).
- Tests: catalogue filtering per designation and workspace; LATER hidden; cost-analysis totals equal ledger sums and the CVR revised budget for a seeded project including a budget revision without cost type; record rules hide other projects and amounts without group_financial; reconciliation flags a seeded mismatch.` },
  { key: 'S04-E1-register', spec: `E1 Equipment register and where-is (design 1.3 maintenance.equipment and jakh.site.resource rows, 1.8 Register menus, 1.10 E1; critique 5, 32, 33, 37).
- maintenance.equipment: jakh_project_id and jakh_status derived from the ACTIVE booking or transfer (single source of truth, critique 32), not from the editable location; lock manual edits of location_id on registered units (only server flows move them); in-transit state reserved for transfers (later slice) without using transit locations in the internal-only field; hired-in/scrapped/down-for-repair/idle statuses as in the design; ownership (related to the site resource) and expected return; capability attribute values per unit.
- jakh.site.resource: ownership (owned, leased, hired_in, borrowed, client_free_issue, subcontractor), owner_partner_id; hired-in and borrowed default to a zero internal rate.
- Where-is list (Plant & Equipment > Register) with project, status, ownership, filters and group-bys; keep menu_site_resources for Director/PM (critique 5); workspaces updated.
- Tests: an allocated booking puts the unit on that project; a scrapped unit shows scrapped; a PM sees where-is only for their projects; location_id cannot be typed on a registered unit.` },
  { key: 'S05-E2-rates', spec: `E2 Rate cards and booking commitments (design 1.4 jakh.equipment.rate, 1.3 jakh.resource.assignment row, 1.10 E2; critique 15, 17, 24, 26; decisions 2, 4).
- jakh.equipment.rate per design with Finance approval through the approval engine binding (or a finance-only approve action if the engine cannot bind it cleanly; say which), no overlapping approved rates per key, effective dates, rate lookup most specific first, frozen on allocation.
- Booking: rate snapshot fields, planned_quantity, commitment fact at allocation after a WBS budget check (extract the shared helper from PurchaseOrderLine._jakh_check_budget), negative commitment change on cancel or early close; hourly_rate written only by group_finance (PM reads); actual_cost override only by group_finance with a reason.
- Migration: existing allocated bookings get an opening commitment fact appended at upgrade (critique 24), never editing facts.
- Plant group sees quantities, never amounts (decision 2): money fields groups=group_financial.
- Tests: a PM cannot change a rate or actual_cost; allocation records a commitment and cancelling records the negative change; a later effective-dated rate leaves existing bookings unchanged; the migration appends exactly one opening fact per allocated booking and is idempotent.` },
  { key: 'S06-E3-charges', spec: `E3 Periodic internal hire charges and diary link (design 1.4 jakh.resource.charge, 1.3 diary equipment row, 1.6 owned-plant route, 1.10 E3; critique 25, 27, 34, 35, 36; decisions 6, 7).
- jakh.resource.charge: per assignment (or per location+product for returnables, used by a later slice) and period; basis hour/day/week/month; quantity from APPROVED site diary hours for hourly units (critique 34), calendar month for month rates, working days on the company calendar with UAE holidays for day/week rates, with the 26-day company option (decision 6); standby at the standby rate; minimum charge on the final period; uniqueness per assignment and period start.
- Diary equipment lines: resource_id, assignment_id, operator_employee_id, worked/idle/standby hours, idle_cause; idle causes confirmed by plant or the PM; hours frozen once charged; later changes posted as correction (credit) rows; charges dated in a locked accounting period post in the next open one.
- Monthly cron and a "Prepare internal hire charges" button for the plant team that runs through a server method under decision 3 (no new ACLs; audited); preparing creates a verified plant feed; Finance accepts through the existing feed path; the journal credits a recovery account that REDUCES expense and carries a plant cost-centre analytic account (critique 27).
- Hour meters update from each accepted charge or approved diary hours (critique 25). Typing actual_cost on hired-in or borrowed bookings is blocked.
- Tests: a 45-day booking at a monthly rate gives two charges; no-work idle is not charged on hourly units; client-caused standby is charged at the standby rate and linked to the claims register when the claim exists (else a to-do); facts carry equipment_id and cost_source internal_hire; meters advance; a charge in a locked period posts in the next open one.` },
  { key: 'S07-E5-transfers-returnables', spec: `E5 Transfers between sites and returnables (design 1.4 jakh.equipment.transfer and loss/damage, 1.6 returnable route, 1.10 E5; critique 10, 28, 33, 39, 40, 43; decisions 5, 8, 10, 11, 17).
- jakh.equipment.transfer and lines (units, or product + quantity for returnables) with dispatch and receipt timestamps; on dispatch close A's booking, prepare its final charge, release A's unused commitment; on receipt allocate B's booking (commitment). The budget check runs when the transfer is approved, not on arrival (critique 40). Standalone transfers are approved by the releasing PM, the receiving PM and the Plant & Equipment Manager on the transfer document (critique 10). Transport: haulier PO or supplier delivers only (drop own-vehicle transport, critique 39); default charging per decision 8; transit days not charged.
- Returnables: per project a "Returnable items on site" internal location created with the site store but OUTSIDE the store's issuable stock area (critique 33); loan pickings from the yard; material requests refuse returnable and serialised products; quantity x days charges from opening balance + dated moves; small-tool one-off assignment charge (decision 5, company settings); write-off of lost or damaged items to the project (decision 11, assessed repair cost approved by Plant Manager and Finance); monthly value write-down of returnable stock per category useful life (decision 10, finance setting).
- Sister-company borrowing out of v1 (decision 17), documented.
- Tests: A charged up to dispatch and B from receipt with A's facts unchanged; transport lands per decision 8; a material request refuses a returnable product; returnables on loan do not show as issuable stock; write-down posts a valued adjustment.` },
  { key: 'S08-E4-requests', spec: `E4 Equipment and tool requests with approval step conditions (design 1.4 jakh.equipment.request, 1.5, 1.6, 1.10 E4; critique 7, 8, 9, 11 (done already), 12, 13, 14, 15, 16, 19, 21, 44, 66; decisions 1, 3).
- Approval engine (jakh_core/models/approvals.py): ONLY optional step conditions (condition_code + document hook _jakh_approval_step_applies). A step whose approver set is empty escalates to the Construction Director and never auto-skips (critique 7); never approve at once when steps are skipped and always require at least one decision by someone other than the submitter (critique 8); at the final decision re-check that the decider holds the document's own approval groups (critique 9). No document-role approver kind (critique 66). Existing 19 bindings behave exactly as before (tests).
- jakh.equipment.request and lines per design minus document roles: need by category/type with capability attributes or product, dates, operator mode, WBS; availability computed under sudo limited to the company: units with free-from dates, store and yard stock, quantities on loan; other projects' names only for plant, stores and the Director, and the frozen snapshot field restricted the same way (critique 19); sourcing order and rejected_internal_reason for hire/lease/buy; routing evaluated at each step (critique 13); a low-value fast route (stores only) below a company limit; default rule loaded by the recommended-rules mechanism and a safe multi-party default before rules are loaded (critique 14). Capex: decision 1 (empty threshold means every plant purchase or lease goes to the Director step).
- Fulfil (decision 3, server methods with role checks, audited, no new ACLs): owned units -> bookings; other sites -> transfer documents (E5); yard/store tools -> loan pickings or material issues; hire/lease/buy/borrow fee -> requisitions split per WBS line and supplier (critique 44) with the PM step skipped by a step condition for requisitions from an approved request (critique 12); capital items and yard stock through the company route that leaves no project commitment (critique 21).
- Site and technical engineers (group_technical) create and submit on their projects; buttons on the project form and the site diary; menus and workspaces (site engineer workspace gains the request menu).
- Tests: engineers cannot see other projects' names; hire without a rejection reason cannot pass sourcing; an empty releasing step escalates; the submitter cannot approve; existing bindings unchanged; fulfil creates split requisitions with the PM step skipped; a capex purchase leaves no project commitment.` },
  { key: 'S09-E6-hire-ins', spec: `E6 Hire-ins (design 1.4 jakh.hire.order, 1.3 requisition hire fields, 1.6 hire-in and lease routes, 1.10 E6; critique 22, 23, 41, 45; decisions 12, 13).
- jakh.hire.order with on-hire, off-hire requested, collected; hired register entry with ownership hired_in and zero internal rate; requisition hire fields (rate basis, from/to, minimum, wet, fuel by).
- Month-end figures: ledger receipt exposure for unbilled days on hire, recording only the change since the last run, never reversed, no GL accrual in v1 (critique 23; fix the design's test accordingly).
- Extensions through a new requisition linked to the hire order (critique 22). Leases of 12 months or less as hire with a lease flag; longer leases route as owned plant with internal hire (decision 12, critique 41).
- Supplier bills checked against on-hire days; days billed after the off-hire reference flagged (critique 45).
- Off-hire reminders (to-dos) for the PM and the Plant & Equipment Manager. Update docs/PLANT.md to bring hire-ins into scope (decision 13).
- Tests: month-end exposure equals unbilled days x rate and only appends the change; a hired unit on a diary creates no internal charge; a bill with days past off-hire is flagged; an extension needs a new requisition.` },
  { key: 'S10-M1-prelims', spec: `M1 Preliminaries in the estimate and handover (design 2.1, 2.3 jakh.estimate/jakh.estimate.prelim/handover/jakh.wbs/material request rows, 2.8 M1; critique 48, 50, 51, 52, 54).
- jakh.estimate: duration_months and prelims_mode (itemised / pool; pool is the default for existing estimates and reproduces today's output exactly).
- jakh.estimate.prelim lines with NRM-style headings, charge type, months, unit cost, cost type, cost code, equipment category or product, recovery (boq_item / rates), sell total; included in the approved estimate snapshot and audit fields (critique 50).
- Handover with itemised preliminaries: a parent WBS "Preliminaries & site establishment" with children per heading carrying budget lines; the client's priced preliminaries BOQ items created as children of the preliminaries section so cost facts and contract lines share WBS lines (critique 48); no "Allocated site indirects" spread. Parent WBS lines block postings and roll up (critique 52). Old projects stay as they are (critique 51).
- Material requests: contract line optional and building/location optional on preliminaries WBS lines (critique 54).
- Tests: itemised handover creates the parent and child WBS and links client prelims items; pool mode output is identical to today; posting to a parent line is refused; snapshot carries the preliminaries.` },
  { key: 'S11-M2-measurement', spec: `M2 Contract measurement methods (design 2.3 contract line row, 2.8 M2; critique 49).
- jakh.project.contract.line: measurement_method (remeasured default, lump sum by milestones, time-related, % complete, reimbursable), prelims_charge_type, duration_months, start_date, reimbursable_markup_percent, milestone_ids; jakh.contract.line.milestone with evidence.
- Certificate proposals: lump sum = achieved milestones %, time-related = months elapsed / duration (or progress when the contract option says so), reimbursable = approved actual-cost facts on the line x (1 + markup); the QS can still edit under existing checks. Certificates cannot exceed contract quantity (services.py): the proposal caps at contract quantity and flags "needs a variation" for reimbursables past the line value and time-related lines past their duration (critique 49). Reimbursable owned plant uses a client billing rate (add an optional client rate on the rate card or contract line; internal cost rates are never billed).
- Contract mobilisation_cap_percent warning.
- Tests: each method's proposed quantity; cap at contract quantity with the variation flag; mobilisation cap warning.` },
  { key: 'S12-M3-mobilisation', spec: `M3 Mobilisation templates and plan (design 2.4, 2.5, 2.6, 2.8 M3, 2.3 onboarding row; critique 53, 55).
- jakh.mobilisation.template (+ tasks with check codes, + items); seeded "Villa / low-rise" and "Multi-storey" with Arabic, Dubai permit tasks marked "verify with the authority".
- jakh.mobilisation.plan per project with tasks and items, approval binding (PM then Director, Finance above a band), "Create requests" making one equipment request (origin mobilisation) whose PM need step is skipped by its step condition; services (permits, utility connections, fees) go straight to requisitions or tasks, not equipment requests (critique 55); permit tasks reference the future permit register (ROADMAP Phase 3) without building it.
- Tasks complete themselves from real records where possible (store created, guarantee recorded, advance invoiced).
- Onboarding: the "mobilise" step comes AFTER contract activation (critique 53); old projects show it as not applicable so their set-up progress stays 100%; journey stage after contract.
- Menu Projects & Budgets > Mobilisation; workspaces.
- Tests: plan approval then requests skip the PM step; the store-created task completes itself; old projects keep 100% set-up progress.` },
  { key: 'S13-E7-operators-plant-reports', spec: `E7 Operators, plant reports and role-centre KPIs (design 1.9, 1.10 E7, 3.4 Plant Q01-Q09 and C07; critique 17, 38, 42, 46; decisions 2, 14).
- Operator link on bookings (crew booking or employee); lifting categories BLOCK a booking whose operator lacks a valid hr_skills certificate (decision 14); lifting gear gets an optional inspection expiry and is blocked when expired (state the Phase 3 inspection register dependency).
- Fuel when included in the rate goes through the plant-repairs consumption location with no project WBS (critique 42).
- Client-caused standby links to the claims register (critique 46) if E3 did not finish it.
- Reports Q01 register (exists), Q02 requests, Q03 bookings plan pivot/calendar, Q04 on-hire/off-hire due, Q05 utilisation and idle, Q06 internal hire recovery vs ownership cost (financial only), Q07 plant cost by machine (financial only), Q08 transfers, Q09 tool and returnable custody, C07 recharge and transfer log; plant designation sees quantities only (decision 2). Catalogue entries switch from BUILD to live.
- Plant role centre KPIs: utilisation, units on hire, overdue off-hires, requests waiting for sourcing (money KPIs only for financial roles).
- Tests: lifting booking blocked without a valid certificate; plant user sees no amounts in Q05/Q06; Q05 utilisation from approved diary hours.` },
  { key: 'S14-M4-demob-closeout', spec: `M4 Reusables, demobilisation and closeout (design 2.3 closeout and material return rows, 2.4 "Start demobilisation", 2.8 M4; decision 9).
- Material return optional valuation assessed with recoverable percent, approved by Finance (salvage credit).
- "Start demobilisation" on the plan creates demobilisation lines from what is open on the project: bookings to transfer back, hire orders to off-hire, returnables to return, site store stock to move or write off.
- Final closure refused while stock remains in the project warehouse (including the returnable location), hire orders are open, bookings are allocated, transfers are open, or demobilisation tasks are unfinished.
- Tests: closure refused with returnables on site; demobilisation lists every open item; assessed return posts the credit only after Finance approval.` },
  { key: 'S15-R3-exports-history', spec: `R3 Exports and history (design 3.3 Exports, 3.4 C01 C05 C06 K10, 3.5 R3; critique 60).
- CVR and month-end cost history exported to XLSX and company-branded PDF (reuse construction_reporting.py's XLSX writer and the governed pdf_renderer).
- Snapshot detail by cost type in a NEW child table (critique 60), not by changing snapshot lines; trend starts from the cut-over month; approved snapshots stay locked.
- Month-end project pack wizard (project, period): one multi-sheet XLSX and one PDF (CVR, cost by type, commitments by supplier, variations, cash, preliminaries recovery when available, plant charges), attached to the approved snapshot.
- K10 WIP schedule (earned revenue, over/under billing) per month, locked with the snapshot; C06 earned value and S-curve from snapshots.
- Tests: exports open and contain the CVR totals; pack attaches to the approved snapshot; WIP over/under billing for a seeded project; approved snapshot lines unchanged.` },
  { key: 'S16-M5-M6-advance-mob-reports', spec: `M5 Advance thresholds and guarantee alerts, and M6 mobilisation and preliminaries reports (design 2.3 advance row, 2.7, 2.8 M5 M6, 3.4 M01-M04 K05).
- Contract recovery_start_percent (default 0) and recovery_complete_percent; recovery applied between them; defaults reproduce today's figures exactly.
- Link advance-kind bank guarantees to the advance document; outstanding balance shown as the reducible amount; alert 28 days before expiry while unrecovered.
- Reports M01 mobilisation status, M02 mobilisation assets by source and cost, M03 preliminaries recovery (fixed/time-related; internal cost vs certified value), M04 demobilisation returns, K05 advance recovery and guarantee balance; catalogue entries go live.
- Tests: thresholds; default equals today's results; guarantee alert; M03 reconciles to the ledger and certified revenue.` },
  { key: 'S17-R4-R5-dashboards-scheduling', spec: `R4 certified dashboards and R5 scheduling (design 3.3 dashboards and scheduled reports, 3.5 R4 R5; critique 56 (done), 65).
- Certified spreadsheet dashboards D1-D6 shipped as JSON in a "Construction" dashboard group, built only on the persistent models (cost analysis, portfolio summary, snapshots), showing an "as of" time; each granted only to designations whose record rules cover its data, otherwise labelled "your projects only"; verify how Arabic labels work in dashboard JSON first.
- Scheduled report types: project pack, plant utilisation, preliminaries recovery, portfolio; recipients by designation; delivery in-app only (email is Phase 4, not claimed).
- Report usage counts per catalogue entry (Z07) if cheap; otherwise leave it LATER.
- Tests: dashboards load for granted designations and are hidden from others; dashboard totals equal the dataset totals; schedules deliver to recipients by designation.` },
]

// An agent that dies on an API error (rate limit, overload) returns null: try again, up to three times.
async function retry(make, label) {
  for (let attempt = 1; attempt <= 3; attempt++) {
    const result = await make(attempt)
    if (result) return result
    log(`${label}: attempt ${attempt} returned nothing`)
  }
  return null
}

function prior(reports) {
  if (!reports.length) return 'No earlier slices yet.'
  return reports.map(r => `${r.key}: commit ${r.commit}\n  summary: ${r.summary}\n  deviations: ${(r.deviations || []).join(' | ') || 'none'}\n  not done: ${(r.not_done || []).join(' | ') || 'none'}\n  version bumps: ${(r.version_bumps || []).join(', ') || 'none'}`).join('\n')
}

const reports = []
let prev = BASE
for (let i = 0; i < SLICES.length; i++) {
  const sl = SLICES[i]
  const pg = 18000 + 2 * (i + 1)
  const http = 9200 + 10 * (i + 1)
  const fpg = 18100 + 2 * (i + 1)
  const fhttp = 9400 + 10 * (i + 1)

  phase('Build')
  const built = await retry(() => agent(`${COMMON}

Earlier slices:
${prior(reports)}

YOUR SLICE: ${sl.key}
${sl.spec}

Test with a NEW synthetic database named b${i + 1} on pg port ${pg} and http port ${http} (helper in decisions.md), then stop it. Commit the slice on plant-reports when native (0 failures, 0 errors, all 11 addons), portable, node and verify_publish_tree all pass. If something in the slice cannot be done safely, do the safe part, record the rest under not_done with the reason, and still leave the tree green and committed.`, { label: `build:${sl.key}`, phase: 'Build', schema: BUILD_SCHEMA }), `build ${sl.key}`)
  if (!built) { log(`${sl.key}: builder returned nothing; stopping the sequence`); break }
  log(`${sl.key} built at ${built.commit.slice(0, 9)}: ${built.native}`)

  phase('Review')
  const lenses = [
    { name: 'correctness-security', text: `Lens: correctness and security. Look for wrong behaviour, crashes, broken upgrades/migrations, data-file load order, Odoo 20 API misuse, access leaks (money fields without groups, other projects visible, portal exposure, sudo misuse, ACLs widened against decision 3), ledger integrity (facts edited, double counting, commitments never released), concurrency, and tests that do not actually test what they claim.` },
    { name: 'construction-spec', text: `Lens: construction, accounting and spec adherence. Check the slice against decisions.md, the named design sections and critique items: is every required piece present and correct for a UAE building contractor (cost flows, approvals, contract logic, calendar), do figures reconcile to the CVR, are names and menus consistent, is Arabic present for every user-visible string, are workspaces updated, and are owner-facing labels honest (no compliance claims).` },
  ]
  const reviews = await parallel(lenses.map(l => () => retry(() => agent(`${COMMON}

You are a REVIEWER, not a builder: do not edit any file. Review the slice ${sl.key} = git -C ${W} diff ${prev}..${built.commit} (read the full diff and the surrounding code). The slice spec was:
${sl.spec}

Builder's report: ${built.summary}
Builder's deviations: ${(built.deviations || []).join(' | ') || 'none'}

${l.text}

Report only defects you verified by reading the code, each with a concrete failure scenario and the file/line. Do not report style preferences. Severity: critical (data loss, money wrong, leak, upgrade fails), high (feature broken or rule violated), medium (incomplete or fragile), low (polish).`, { label: `review:${l.name}:${sl.key}`, phase: 'Review', schema: REVIEW_SCHEMA }), `review ${l.name} ${sl.key}`)))
  const findings = reviews.filter(Boolean).flatMap(r => r.findings || [])
  const actionable = findings.filter(f => f.severity !== 'low')
  log(`${sl.key}: ${findings.length} findings, ${actionable.length} critical/high/medium`)

  let final = built.commit
  let fix = null
  if (actionable.length) {
    phase('Fix')
    fix = await retry(() => agent(`${COMMON}

Earlier slices:
${prior(reports)}

You fix review findings on slice ${sl.key} (commit ${built.commit}; slice diff is ${prev}..${built.commit}). Slice spec:
${sl.spec}

Findings from two independent reviewers (verify each against the code first; fix the real ones, reject the wrong ones with a reason):
${JSON.stringify(actionable, null, 1)}

Low-severity notes you may also fix if trivial:
${JSON.stringify(findings.filter(f => f.severity === 'low'), null, 1)}

Add or adjust tests that would have caught each real defect. Re-test with a NEW synthetic database named f${i + 1} on pg port ${fpg} and http port ${fhttp}, then stop it; portable, node and verify_publish_tree must pass. Commit the fixes on plant-reports.`, { label: `fix:${sl.key}`, phase: 'Fix', schema: FIX_SCHEMA }), `fix ${sl.key}`)
    if (fix && fix.commit) final = fix.commit
    log(`${sl.key}: fixed ${fix ? fix.fixed.length : 0}, rejected ${fix ? fix.rejected.length : 0}; ${fix ? fix.native : 'no fix result'}`)
  }
  reports.push({ ...built, key: sl.key, commit: final, review_findings: findings, fix })
  prev = final
  // main was merged into plant-reports after S02 (args.merge): later slice diffs start there.
  if (A.merge && sl.key === 'S02-reports-cleanup') prev = A.merge
}

if (reports.length < SLICES.length) {
  return { stopped_after: reports.length, slices: reports.map(r => ({ key: r.key, commit: r.commit, summary: r.summary, native: r.native, deviations: r.deviations, not_done: r.not_done })) }
}

phase('Rehearse')
const rehearsal = await retry(() => agent(`${COMMON}

Every slice is committed. Now rehearse the UPGRADE path, the way a release would run it on the live demo's data:
1. Create a detached worktree <WORKSPACE>/wt-plantbase at ${MAIN}, the main branch the plant work will merge into (git -C <WORKSPACE>/erp worktree add --detach ../wt-plantbase ${MAIN}).
2. In wt-plantbase prepare and install a synthetic database (pg port 18200, http port 9600) with the 13 JAKH modules (JAKH_MODS as in decisions.md) plus l10n_ae, then seed it with the demo seed from wt-plantbase/scripts (see the reference script ${S}/rehearse_r15b.sh and ${S}/seed_r14.py for how seeding and upgrades were run before; adapt the paths).
3. Count every table (reference ${S}/counts.py) before the upgrade.
4. Upgrade the same database with -u of every JAKH module the branch changed, using the addons path of ${W}/addons (as rehearse_r15b.sh does with --addons-path). It must exit 0 with no ERROR lines and no new warnings.
5. Count again. Report every business table whose row count changed and why (only appended facts such as opening commitments, new seeded categories/templates, and new empty tables are acceptable). Confirm no ledger row was modified (compare a checksum of jakh_project_control_entry rows that existed before).
6. Stop the cluster and remove the wt-plantbase worktree (git worktree remove --force).
Do not commit anything unless the rehearsal exposes a defect: then fix it on plant-reports with a test, re-run the affected native tests on a new database (pg 18202, http 9610), and commit. Never read files under work/ directly; logs of odoo commands you run yourself may be redirected to files under ${S}/plant-rehearsal/.`, { label: 'rehearse:upgrade-from-main', phase: 'Rehearse', schema: {
  type: 'object',
  properties: {
    upgrade_exit: { type: 'string' },
    errors: { type: 'array', items: { type: 'string' } },
    changed_tables: { type: 'array', items: { type: 'string' } },
    ledger_rows_unchanged: { type: 'boolean' },
    fixes_commit: { type: 'string' },
    notes: { type: 'string' },
  },
  required: ['upgrade_exit', 'errors', 'changed_tables', 'ledger_rows_unchanged', 'notes'],
} }), 'rehearsal')

phase('Final')
const finalRun = await retry(() => agent(`${COMMON}

Final verification of branch plant-reports in ${W}: run the FULL native suite on a NEW synthetic database (name fin, pg port 18210, http port 9620), then stop it; run the portable suite, every node frontend test and verify_publish_tree. If anything fails, fix it with a test and commit, then re-run until green. Also check that docs/PLANT.md, docs/PRODUCT-REVIEW.md and ROADMAP.md describe what was delivered and what was deferred, and that every owner decision in decisions.md is reflected (fix and commit if not). Report exact counts.`, { label: 'final:full-suite', phase: 'Final', schema: {
  type: 'object',
  properties: {
    head: { type: 'string' },
    native: { type: 'string' },
    portable: { type: 'string' },
    frontend: { type: 'string' },
    publish_ok: { type: 'boolean' },
    fixes: { type: 'array', items: { type: 'string' } },
  },
  required: ['head', 'native', 'portable', 'frontend', 'publish_ok', 'fixes'],
} }), 'final')

return {
  slices: reports.map(r => ({ key: r.key, commit: r.commit, summary: r.summary, native: r.native, deviations: r.deviations, not_done: r.not_done, version_bumps: r.version_bumps, findings: (r.review_findings || []).length, fixed: r.fix ? r.fix.fixed : [], rejected: r.fix ? r.fix.rejected : [] })),
  rehearsal,
  final: finalRun,
}
