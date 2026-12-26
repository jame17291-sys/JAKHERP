# JAKH ERP roadmap

**Repository navigation — 21 November 2026:** use `main` in the private
[`jame17291-sys/JAKHERP`](https://github.com/jame17291-sys/JAKHERP) repository;
read [START-HERE](START-HERE.md) for the current continuation instructions.
Deleted feature-branch names below describe the original development history,
not branches a new machine must check out. Dated release claims remain historical.

Agreed with the owner on 21 October 2026, after comparing JAKH with NetSuite's
construction-management capabilities. Order: finish the current release, then
Phase 0 → 1 → 2 and 3 → 4 → 5. Phase 1 starts with the Financial Controller
role centre and "View as".

**30 October 2026:** the owner found the product hard to use and incomplete after r14.
`docs/PRODUCT-REVIEW.md` checks each point against the code and proposes phases A to G
(navigation and search first). The owner asked for all of A to G in that order. All seven are
on main, tested and browser-checked on synthetic data; release r15 is prepared (not deployed yet,
owner steps in `deploy/CURRENT-RELEASE.md`);
"Delivered" in `docs/PRODUCT-REVIEW.md` maps each step to the code and lists its limits.

## People and HR

- Phase 1 covers payroll, wage files, provisions, settlements, payslips and project labour comparisons (HR-01–08).
- Phase 2 covers document renewals, midday attendance flags, labour allocation and worker self-service including mobile sign-in (HR-10 and HR-12–14b). HR-11 site clock-in remains on hold pending privacy review.
- Phase 3 covers Emiratisation, medical insurance, accommodation and transport, recruitment, onboarding and employee reviews (HR-20–23).

See the [English and Arabic rollout checklist](docs/HR-ROLLOUT.md) for roles and verification. The [demo release record](deploy/CURRENT-RELEASE.md) tracks deployments. External payroll, banking and statutory acceptance remain separate.

## Health Check

A read-only check of how a company is set up: access, approvals, accounting, master data and projects.
Addon `jakh_health` (`addons/jakh_health/README.md`):

- **Built (HC-01, HC-02):** the four tables with their access rules, the check registry, the queue, the
  20-second limit, read-only execution, recovery after a stopped worker, the monthly schedule.
- **Built (HC-03, HC-04):** seven company access checks and six approval checks.
- **Built (HC-05, HC-06):** four accounting setup checks, three master data checks and three project checks.
- **Built (HC-07, HC-08):** comparison, time-limited risk acceptance, bilingual review, PDF, Excel and Reports entry Z10.
- **Built (HC-09, HC-10):** demo-only examples in the review guide and a local summary for each
  finished run. Optional AI Review receives visible totals only. Claude stays off on the demo.
- See `deploy/CURRENT-RELEASE.md` for the demo revision. Customer acceptance is tracked separately.

## AI review on every screen (asked 31 October 2026; historical `ai-review` work)

The owner asked for an AI button on every screen that summarises the page and highlights the
risks to pay attention to. Addon `jakh_ai`, documented in `docs/AI-REVIEW.md`:

- **Built (slices S0 to S3):** the switch, gate and key handling (platform key file first;
  Settings key written only by `set_key`, no access rows), the button and side panel on every view
  type and the JAKH client actions, about 60 fixed checks in code for certificates, claims, change
  events, variations, requisitions, orders, WBS, projects and the CVR, approvals, quality and
  documents, site diaries and the programme, the queued Claude call from a cron (never in a web
  worker), the reviewer prompt, rubrics and worked examples, and the server-side verifier.
- **Off by default; checks only until set up.** The AI part needs a new base-image release
  (the `anthropic` SDK cannot come in an overlay), the platform key file mount, the owner's
  decisions on provider, disclosure (legal review), limits and cost, and a live evaluation run.
- **Checks-only mode on the demo (prepared 15 November 2026, not deployed):** installed on the
  live demo with the switch off. Guarded release R38 (`jakh_ai 20.0.1.4.1`, after R35–R37) stops
  checks-only mode from showing the draft Anthropic notice and calling fixed checks
  "AI-generated"; then the owner switches it on in Settings. Leads see it; administrators do not.
  [Handover](handover/ai-review-checks-only-2026-11-15/README.md).
- **Not built:** Vertex, the review over MCP (S5), feedback analytics beyond the usage pivot (S4).

## Released 21 October 2026

`jakh-maintenance-20261021-r1` is live (details in `deploy/CURRENT-RELEASE.md`):
login at every width and in Arabic, invite-only accounts with email
invitations, website enquiries at jakh.net/enquiries with ERP notifications,
4bb0fe6 review fixes. Known limitation: PDF reports need a separate sandboxed
PDF service (follow-up).

## Access review and plant designations — on main since 26 October 2026, live in r14 (30 October 2026)

Owner asked for best-practice plant designations and a review of every designation's access.
Not in r13 (`2180c94`, live on demo.jakh.net since 26 October); it ships with the next ERP release
(jakh_resources 20.0.1.3.0, whose migration gives the existing Plant & Equipment Manager the plant
register and corrects the HR Manager and Plant & Equipment Manager descriptions).

- **New designations:** Workshop Supervisor (Maintenance equipment
  manager), Maintenance Technician (new `jakh_resources.group_maintenance_technician`: sees every
  request, works only its own or assigned ones; needs an employee record to raise one), Fleet
  Coordinator (Fleet officer: vehicles, contracts, odometers; services read-only). All company-wide
  with employee self-service.
- **Upstream links now stated in the descriptions:** Odoo's auto-installed `fleet_maintenance` makes
  every Fleet officer, and `hr_maintenance` every HR officer (so the HR Manager), a Maintenance
  Equipment Manager. They are not removed: upstream re-adds them on every update.
- **Plant & Equipment Manager** gains `jakh_core.group_plant`: keeps the plant register (plant
  only, no cost accounts, no delete) and reads every plant booking. Booking stays with project
  managers.
- **Review fixes:** every workspace now lists only menus its designation can open (new native
  test). Planner sees P6 schedule progress (it always had the rights) and reads labour/plant
  bookings. Commercial Manager and Subcontract Manager read subcontract agreements, supplier
  certificates, advances/releases, amendments, service entries, corrections and final accounts;
  approval, billing and payment stay with finance; an agreement's retention and advance balances are
  computed for anyone who may read it (totals only, never ledger lines). AP/AR clerks' workspaces are Accounting only
  (they deliberately hold no JAKH cost data); Inventory Manager's no longer lists Purchase.
- **Financial Controller retired; the CFO remains** (owner decision, 26 October). jakh_core
  20.0.2.2.0's migration moves anyone holding it to the CFO designation with exactly their groups
  (applied version 0, so the next Manage Employee Access review applies the CFO's rights),
  archives its View as demonstration user, audits each move and deletes the designation. Its
  finance_ops role centre is removed. Demo seeds act as the CFO for finance; their fictional
  Financial Controller is gone. 29 designations in all, 28 selectable.
- **Company lock dates** (Accounting → Configuration → Lock dates, `jakh.lock.dates`): any
  Accounting Administrator (the CFO; the Construction Director's role includes it) sets the sales,
  purchase, tax, global and hard lock dates of their own companies without Settings or
  company-record rights. Only those fields are written, upstream's checks still run (a hard lock
  date never moves back and needs an explicit confirmation), a reason is required and each change
  is audited before/after.
- After release: update the website's `DESIGNATION_PRESET_COUNT` (27 → 29), add the three plant
  titles to the roles page and remove "Financial Controller" from its leadership titles.

## Plant and equipment gaps (agreed 26 October 2026; slices 1 to 4 live in r14, 30 October 2026)

Owner asked to plan and start these before the next release, after comparing JAKH with SAP's
asset management. Plan and default decisions: `docs/PLANT.md`.

1. **The maintenance register behind plant bookings.** Live in r14 (30 Oct): a plant
   register entry names its equipment (one per machine); a machine with an open breakdown, or
   archived or scrapped, cannot be allocated; a breakdown on a booked machine flags its bookings;
   the equipment shows its bookings.
2. **Hour meters and servicing by usage.** Live in r14 (30 Oct): readings that only run
   forward (corrections with a reason), hours added by completed bookings, a service interval
   per machine that opens one preventive request when due and records the service when closed,
   a daily check and a "Services due by hours" reminder.
3. **Spare parts on repairs.** Live in r14 (30 Oct): parts listed on a maintenance request,
   issued and taken back by stores in one step at perpetual stock value, parts cost per request and
   per machine for equipment managers and finance, and a "Repair parts waiting for stores" reminder.
4. **Fixed assets and depreciation.** Live in r14 (30 Oct): a fixed asset register for
   finance (Community has no asset module), straight-line monthly schedules prepared as draft entries
   that finance posts, disposal with gain or loss that retires the machine, net book value on the
   machine. Later: an internal hire rate per hour.
5. **Plant, mobilisation and reports** (planned 31 October 2026, all default decisions accepted;
   historical `plant-reports` work, now retained on `main`). Requests for plant and tools by category, internal hire rates and charges,
   transfers, hire-ins and off-hire, mobilisation and preliminaries, one report catalogue. Built so far:
   S01 foundations (cost source and machine on new ledger facts, category cost types and tracking,
   equipment categories and types with capabilities, preliminaries WBS lines); S02 reports clean-up
   (Reports grouped and holding reports only, an Analysis card per area, one name per report, native
   margins for finance only); S03 report catalogue and datasets (all 87 reports catalogued, a Reports
   hub filtered by rights and workspace, a cost analysis reconciling to the CVR, portfolio summary,
   ledger-to-accounts reconciliation, data-quality exceptions, VAT summary; My Dashboard arrives with
   the next base image); S04 equipment register and where-is (project and status from the active
   booking, ownership on the plant register, project managers see their own projects' machines); S05
   internal rate cards that Finance approves, frozen on each booking, and booking commitments after the
   budget check (opening commitments for bookings allocated before); S06 monthly internal hire charges
   from approved site diaries and the booked period, which Finance accepts (recovery on the plant cost
   centre, locked periods posting in the next open one, corrections appended, a unit returned early
   charged only to its return, the day count frozen with the rate), and site diaries that name their
   machines, with idle causes the plant team or the project manager confirms; S07 transfers between sites
   (consent on the transfer by both project managers and the plant team, the releasing booking charged up
   to dispatch and the receiving one from arrival, the budget check at approval counting the other
   transfers on their way, the machines held from approval, cancel in transit to the yard, transport by
   decision 8) and returnable items on site (held outside the store, refused by material requests, charged
   by quantity and days, tools once, serial numbers moved by number; loss and damage charged to the project
   that held them; a monthly write-down Finance posts, one month at a time, from the figures it was
   prepared on); S08 equipment and tool requests (engineers ask by category and capability, the plant team
   and stores source internal first and fulfil without new rights, approval step conditions with empty
   steps escalating to a Director and neither submitter nor requester deciding, requisitions split by WBS
   line and supplier that procurement prices before submitting and whose approved need cannot change,
   capital purchases charged to no project that buy only the approved lines and need a Director above
   what a Director approved, lines fulfilled or cancelled one by one and opened again when their
   documents are cancelled); S09 hire-ins and off-hire (requisition hire terms that price the supplier's
   rate per day, week or month, hire-ins from confirmed orders put on and off hire by the plant team,
   hired machines at a zero internal rate on diaries and the where-is, extensions on new requisitions,
   month-end days on hire as received cost exposure frozen to the day count of the order, bills that keep
   the order's rate and are checked against the days on hire, off-hire requested when the hire stops,
   hire-ins closed once billed (or by Finance with a reason) and their orders kept after that, off-hire
   reminders, leases over 12 calendar months refused on projects and on their extensions); S10
   preliminaries in the estimate and at handover (itemised preliminaries by NRM heading, fixed,
   time-related or removal, priced as BOQ items or spread into rates, in study versions; a preliminaries
   WBS section holding the client's priced items, no site indirects spread over measured lines; summary
   WBS lines that take no cost and roll up; site material requests on preliminaries without a BOQ item or
   building; pool estimates unchanged; review fixes: costs on preliminaries lines in the cost types they budget, priced
   preliminaries items kept on material requests, BOQ groups kept in itemised handovers, exact rates compared at the
   contract's six decimals); S11 contract measurement methods (remeasured, lump sum by milestones with evidence,
   time-related by months or progress, % complete, reimbursable at cost plus markup with owned plant at client
   rates; certificates propose each item's quantity, stop at the contract quantity and flag items that need a
   variation; a mobilisation cap that warns before completion; review fixes: charges keep the card they were priced
   with, overhead never billed on reimbursable items, milestone evidence locked and milestones certified only when
   billed, no markups or mobilisation figures in text everyone reads); S12 mobilisation templates and plans (two seeded
   templates with Dubai permit tasks to verify with the authority, plans approved by the project manager, Finance above a
   band and a Director, one step that raises the equipment request without a second project manager review and draft
   requisitions for what is bought, tasks that complete themselves from the store, guarantees, advance and team, a
   sixth set-up step after activation that projects from before it show as not applicable; review fixes: a plan's request
   sent back to draft is reviewed again, every item costed before submission, what a plan raised cancelled and never
   deleted, the team task found from a tender set-up, the no-plan flag set only by a Director's button, Quality / HSE
   tasks reachable); S13 operators and plant reports (bookings name their operator; lifting equipment booked only with
   an operator holding valid licences and within its recorded inspection date; fuel inside the rate issued to the
   plant-repairs location; utilisation from approved site diaries, recovery against ownership cost, cost by machine,
   tool and returnable custody and the recharge and transfer log; plant role-centre KPIs, money for financial roles
   only; review fixes: certificate renewals continue a licence, dry-hired and company lifting machines never worked
   by the supplier's operator, lifting types without licences listed, operators changed on the transfer form and the
   request line's dialog, fuel issues read on readable projects only, leased plant without a net recovery, due dates
   from the loans still on site, the recharge log's charge status); S14 salvage credit, demobilisation and closeout
   (material returns of reusables charged in full credited at an assessed value Finance approves, where the company's
   policy says so; "Start demobilisation" listing the site's bookings, hire-ins, returnable items and store stock, each
   following its records, a return transfer to the yard in one step and the removal items raised; final closure
   refused while anything is left on the site or a demobilisation task is still to do; review fixes: nobody who set,
   submitted, approved or decided a step of the value approves its credit, read-only users decide nothing and Finance
   gets a to-do; a site store is one project's own, never the yard's, left only once empty, and nothing is scrapped
   from it (what was wasted is charged on a material request); labour crews named only to readers of labour bookings;
   each machine once on the return transfer, in the plan's company); S15 exports and month-end history (the CVR and each
   month as XLSX and company-branded PDF; month-end cost by cost type in its own table, totalling the CVR, from the first
   month after those approved without it; Monthly cost movement merged into Month-end cost history; a WIP schedule of
   revenue earned against billing and an earned-value S-curve, locked with each month; a month-end project pack attached
   to the approved month; review fixes: the pack reports the month as approved and only its roles and auditors read
   it, omissions stay negative, plant charges totalled as accepted, the WIP schedule on the CVR's forecast and never
   added month to month, and projects keep their "Take month-end cost snapshot" action); S16 advance thresholds, guarantee
   alerts and the mobilisation and preliminaries reports (contract-specific advance recovery thresholds that change nothing when
   unset; advance payment guarantees that name their advance, show what they may be reduced to and alert their owner 28
   days before expiry while the advance is not recovered; advance recovery and guarantee balance, preliminaries recovery
   adding up to the CVR, mobilisation status, mobilisation assets by source and cost, and demobilisation returns, off-hire
   and write-offs). Details: `docs/PLANT.md`.

## Phase 0 — Foundations

- ~~Working outgoing email~~ **Done 21 Oct (r2):** Brevo API from
  `notifications@jakh.net` for the ERP and the website fallback.
- ~~Backups and monitoring~~ **Done 21 Oct:** daily off-VM backups to Cloud
  Storage with a monthly restore test and failure emails; uptime check with
  email alerts. Details in `deploy/CURRENT-RELEASE.md`.

## Phase 1 — User experience (next release)

- Role centres for every designation (NetSuite pattern): reminders, KPIs with
  period comparison and trend, gauges, report tiles, grouped navigation, cash
  projection. About nine role families cover the 26 designation presets.
  First: Financial Controller (contracting KPIs: certified/billed revenue,
  posted cost, receivables/payables, retention, cash; reminders for
  certificates, unbilled work, subcontractor certificates, bill matching,
  unposted journals, overdue invoices, retention releases, cost alerts).
- "View as" (top right, administrators, demonstration databases only): switch
  into a demo user for a designation to see its real menus and dashboard;
  "Return to admin" banner; every switch audited.
- **Released 22 Oct (r3), every designation:** Financial Controller role centre (also
  CFO; the Financial Controller designation was retired in r14, 30 Oct, and the CFO keeps it): seven KPIs with month-to-date comparison and six-month trend, nine
  reminders, six report shortcuts. "View as" with real switching into
  reviewed demonstration users, off unless Settings → Demonstration database
  is ticked. Next role families: Director, Project Manager, Commercial/QS,
  Procurement, Site, Quality/HSE, Document control, Clerks.
- Menus simplified per role with contracting names.

## Released in r5 (22 October 2026, 21:41 UTC; details in `deploy/CURRENT-RELEASE.md`)

- Sandboxed PDF service for the governed reports (`deploy/pdf/README.md`).
- Role workspaces: each designation sees only its own menus.
- Implementation workbook (Excel export, fill, preview, import) and BOQ imports
  that recognise English and Arabic headings.
- Project set-up checklist: Project, BOQ, Budget, Team, Review & activate.
- Phone site entry: site receipts with a delivery-note photo, snags with before and
  after photos tied to a BOQ item, diary photos. Online only.
- Drawing register: current and superseded revisions tagged to BOQ items.
- Client portal (certificates, variations, site photos) and subcontractor portal
  (monthly payment applications).
- Walkthrough by designation: the Claude Docs document "JAKH ERP walkthrough by
  designation" (owner's account).

## Released in r6 (22 October 2026, 23:38 UTC; details in `deploy/CURRENT-RELEASE.md`)

- Faster dashboards: switching month/quarter/year reloads only the role centre
  (`jakh.dashboard.get_role_centre`), and the project portfolio page is
  calculated for all its projects together. On the demo data (CFO, 7 projects)
  the portfolio went from 238 ms / 295 queries to 102 ms / 91 queries; each
  further project adds about 8 ms / 5 queries instead of 31 ms / 39. Every
  figure was compared before and after on the demo data and is unchanged.
- Several ERP processes (3 HTTP workers, cron worker, evented websocket port)
  instead of one, so a long job no longer slows every page.
- Gateway hardening: secure SameSite cookies, HSTS, Odoo's database manager
  hidden.

## AI connection, Excel everywhere and Studio (agreed 23 October 2026)

Owner decisions:

- **MCP:** anyone on any AI platform that connects through MCP may use it, as
  long as the customer's JAKH subscription is active and valid. Remote MCP
  inside the ERP (`jakh_mcp`, `/jakh/mcp`) with the user's own designation
  rights; OAuth sign-in for platforms that need it (claude.ai, ChatGPT and
  similar), API keys for clients that send headers. Fixed tools only, never the
  raw `/json/2` method API; every call recorded in Business Audit.
- **What AI may do:** drafts only. People still approve, post, pay and change
  access; AI never deletes or changes security.
- **Export:** everyone can export what they can see; every export is recorded.
- **Python:** recommended and adopted: allowed in customer systems for a
  Developer role, off until the platform owner switches it on per system, so
  JAKH implementers can script without a code release. Runs with the owner's
  rights, a time limit and a rolled-back test run; accounting, approval and
  security actions are blocked.

Steps, in order:

1. Excel export for every user (Settings switch, on by default), refused on the
   server when off, and every list, CSV, pivot, Designer report and
   implementation-workbook export recorded in Business Audit; Designer reports
   gain XLSX. **Prepared 23 Oct (local, not live).**
2. MCP read-only, including the subscription check. **Live on demo.jakh.net since 24 Oct
   (ERP r8):** addon `jakh_mcp`, `docs/MCP.md`. The owner
   decided on 24 October that the demo admits leads while their demo access is valid. JAKH
   CRM's subscription report: `a687eeb`, not live.
3. Excel template and import (preview first, drafts only) for every data-entry
   screen, with a coverage test that fails when a data-entry model has none. **First slice
   live on demo.jakh.net since 25 Oct (ERP r9):** the engine, the coverage
   registry and test, tender studies, contracts with their BOQ, WBS, cost codes, locations,
   disciplines and purchase requests with lines (`docs/EXCEL.md`). Next slices follow its
   `PLANNED` list.
4. MCP implementation tools on the step 3 engine (workbook, Excel import,
   Designer drafts). **First slice live on demo.jakh.net since 26 Oct (ERP r11):** a connection
   the person allows to prepare drafts (scope `jakh.drafts`, a consent tick-box, a Settings switch)
   gets `list_import_screens`, `preview_import` and `import_drafts` over the Excel engine
   (`docs/MCP.md`). **Designer drafts live with r11 (26 Oct):** for Settings
   administrators, Form Designer layout drafts (published only by a person) and private report definitions
   with a preview (`docs/MCP.md`, "Designer drafts").
5. Studio zero code: dropdown/link/amount fields, any data-entry form, custom
   screens with list, form and menu, conditional show/require, richer
   automations. **Slices 1 and 2 live on demo.jakh.net since 26 Oct (ERP r12, `34ef76e`):**
   dropdown, link and amount fields in the Form Designer
   (`addons/jakh_designer/README.md`), and showing a field only when a condition holds and
   requiring it always or conditionally, from another added field or the form's status; AI
   Designer drafts can use both. **Slice 3 live on demo.jakh.net since 26 Oct (ERP r13, `23c9cc3`):** Screen Builder makes custom screens (a new record type with its own list, form and
   menu, role access, company scope, archive instead of delete); their fields come from Form
   Designer. **Slice 4 live in r14 (30 Oct):** Report Builder and Automation Builder (and AI report
   drafts) cover custom screens; screens gain native to-dos, and a rule on a screen needs an owner
   who holds one of its editing roles. Screen Builder also offers the new Plant and equipment
   coordination role. Next: richer automations.
6. Formulas (spreadsheet style, own parser, compiled to stored computed fields).
7. Python for the Developer role, as above.

## Phase 2 — Site and schedule

- Mobile daily site log: manpower, equipment, weather, progress, photos linked
  to WBS/location; tolerant of weak connections.
- Schedule view: WBS Gantt with baseline vs actual. (P6/MS Project import with progress
  feeding earned value is done for r15: phase G of the product review.)

## Phase 3 — Subcontractors and compliance

- Vendor/subcontractor prequalification: trade licence, insurance, bank
  details, expiry alerts and a payment block on expired documents.
- Permit and authority register with an expiry calendar.
- HSE incidents and inspections with corrective actions and trends.

## Phase 4 — Transparency and analytics

- Client portal: view/approve certificates and variations, download documents.
- Trend analytics by period and project; scheduled report emails.

## Phase 5 — Intelligence

- Cost-anomaly alerts, generated project status summaries, supplier-invoice
  reading (OCR).

## Not claimed (needs a specialist partner and real acceptance)

Payroll/WPS, bank transfers, GCC tax e-invoicing.


3 November continuation: S16 review fixes and S17 source are implemented; dashboards and in-app distribution are described in `docs/PLANT.md`. Z07 usage counts remain deferred; new sales demonstrations include the six validated plant workflow examples. No newer ERP source has been promoted by this work.
