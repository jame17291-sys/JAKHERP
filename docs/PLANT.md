# Plant and equipment: closing the gaps

Plan agreed with the owner on 26 October 2026, after comparing JAKH with SAP's enterprise asset
management. Four gaps, built as four slices in this order. Each slice ships with Arabic, native
tests on a new synthetic database and an upgrade path; none changes who may post, approve or pay.

Today (ERP r13 plus the access review on main): an equipment register and maintenance requests
(native Maintenance), vehicles (native Fleet), and a separate plant register (`jakh.site.resource`)
used to book machines to a project and WBS item, with a 100% capacity check and actual hours and
cost posted only after a manager or finance user accepts them.

## Principles

- **One record per machine.** The Maintenance equipment record is the machine. Its plant register
  entry (for project bookings), meter readings, repair parts and fixed asset all point to it.
- **Costs land on the machine first.** Repairs and depreciation are costs of the machine. Projects
  pay for plant through bookings; an internal hire rate (slice 4b) can later carry those costs to
  the projects that used the machine.
- **Same controls as the rest of JAKH.** Drafts by the people who know; posting by finance roles;
  lock dates respected; every change that matters audited; no new rights outside the reviewed
  designations.

## Slice 1 — The maintenance register behind plant bookings (built 26 October, on main)

- A plant register entry can name its equipment; one entry per machine. The name and reference
  are taken from the equipment when it is chosen. Once a machine has been booked, its entry keeps
  that equipment (an entry without one can still be linked, which is how existing data is joined).
- A booking cannot be allocated while its machine has an open breakdown request, or after the
  machine is archived or scrapped. The project manager sees why without needing Maintenance rights.
- Reporting a breakdown on a booked machine puts a to-do on each of its current and future
  allocated bookings for the person who allocated it.
- The equipment form shows its plant register entry and a count of its project bookings, for the
  roles that may see bookings. The plant workspace reminds the Plant & Equipment Manager of booked
  machines with an open breakdown.

## Slice 2 — Hour meters and servicing by usage (built 26 October, on main)

- **Readings** (`jakh.equipment.meter.reading`; Plant & Equipment → Meter readings, and the
  equipment's "Hour meter and servicing" tab): date, cumulative hours, source and who recorded it.
  Equipment managers (Plant & Equipment Manager, Workshop Supervisor, and Fleet officers through
  upstream) record them; technicians record them on machines they look after (the machine's
  technician, or assigned to one of its requests). Everyone may read them.
- Readings run forward: never below an earlier one, never above a later one, never in the future,
  never edited or deleted. A replaced or wrong meter gets a **correction** with its reason, from an
  equipment manager only.
- A completed booking adds its actual hours to the meter once, when its actual cost is prepared,
  unless the meter was read during or after the booking (that reading already counts the hours).
- **Servicing by hours:** each machine has a service interval (default from its category), the
  last service hours (entered once when starting, then set by JAKH) and optional notice hours.
  When the meter reaches the next service less the notice, JAKH opens one preventive request
  ("250-hour service", with the hours it is due at); never a second while one is open. Closing it
  records the service at the hours then on the meter. A daily scheduled run catches machines left
  due, for example after a cancelled request; changing an interval checks at once.
- Plant workspace: a "Services due by hours" reminder. A gauge for services done on time comes
  later, once there is history to measure.
- Fleet keeps its own odometer; vehicles that are also equipment can use either.

## Slice 3 — Spare parts on repairs (built 26 October, on main)

- A maintenance request has a **Spare parts** tab: the stocked part, quantity needed and unit, with
  the quantities issued, returned and still to issue. Equipment managers and the request's
  technicians list parts; everyone may read them.
- **Stores issue** (any stock user: Storekeeper, Inventory Manager, Procurement): "Issue parts" makes
  one internal transfer, reserved and validated at once, from the request's store (default: the
  company's main warehouse stock) to the company's plant repairs consumption location, valued by the
  normal perpetual stock valuation. Stores find waiting requests under Inventory → Operations →
  Repair parts to issue, and may read maintenance requests for that.
- **Unused parts:** stores enter "Return now" on a line and press "Return unused parts"; the return
  is valued at the issue's cost. Returned parts do not wait to be issued again.
- **Set-up** (finance with the Inventory Manager): one consumption location per company ticked
  "Plant repairs consumption", with an expense account; perpetual valuation on the parts' category;
  the stock journal; the warehouse's internal transfer operation active. Until then the issue
  stops with a message saying so.
- **Controls:** technicians never move stock or buy; a shortage stops the issue and goes through a
  purchase requisition; stock moves keep their part; issued lines and their request are never
  deleted, and the quantity needed cannot fall below what is issued and not returned.
- **Cost** is the value of the issues less the returns: per line, per request ("Parts cost") and per
  machine ("Repair parts" button), for equipment managers and finance only; storekeepers and
  technicians do not see it. Plant workspace: "Repair parts waiting for stores". A parts-cost figure
  per period comes later, with the gauge from slice 2.

## Slice 4 — Fixed assets and depreciation (built 26 October, on main)

Community Odoo has no asset module, so JAKH adds a fixed asset register (Accounting → Accounting →
Fixed assets).

- **Who:** finance (Accountant, Project Accountant, CFO; the Construction Director's role includes
  it) records and runs assets. Equipment managers read them to see book values; auditors read them;
  nobody else.
- An asset names its machine (one asset per machine), optionally the posted supplier bill line it
  was bought on (filling cost, date and asset account), acquisition date and cost, salvage value,
  useful life in months, and its asset, accumulated depreciation and depreciation expense accounts
  and general journal. JAKH checks the account types and company.
- **Confirm** builds the straight-line schedule: monthly to the salvage value, at each month end
  starting the month after acquisition, the rounding difference in the last month. A confirmed
  asset keeps its cost, dates, life and accounts; it can return to draft only while no entry exists.
- **Entries:** "Prepare due entries", and a daily run, prepare each month that has ended as a draft
  journal entry (depreciation expense to accumulated depreciation), once. Finance posts them in
  Accounting, where lock dates and posting controls apply. An entry changed after it was prepared
  will not post; deleted, it is prepared again. Only posted months count as depreciation.
- **Disposal** (sale or scrap): once every month up to the disposal date is posted, finance prepares
  one draft entry that removes the cost and the accumulated depreciation, records any proceeds and
  puts the difference to a gain (income) or loss (expense) account. Posting it closes the asset
  (book value 0), removes the later months and marks the machine scrapped, so slice 1 stops it
  being booked to projects. Months are whole: no part-month depreciation in the disposal month.
- **On the machine:** a "Net book value" button for equipment managers and finance.
- Later (4b): an internal hire rate per hour from depreciation plus repair parts, used as a
  booking's actual cost. Declining balance only if the owner asks.

## Plant, mobilisation and reports plan (31 October 2026; branch `plant-reports`)

A second plan builds on slices 1 to 4: requests for plant and tools by category, internal hire rates
and periodic charges, transfers between sites, hire-ins, mobilisation and preliminaries, and one
report catalogue. The owner accepted every default decision on 31 October 2026. Slices land in order.

### S01 — Foundations (built 31 October)

- **Where a cost comes from.** Every new project-control fact records its cost source beside its
  cost type: internal plant hire, hired in, leased, borrowed, issued from stock, purchased, transport,
  labour, subcontract, loss or damage, overhead allocation or other. It is inferred from the source
  document when the workflow does not give it. Facts recorded before stay empty: the ledger is never
  rewritten, and later reports derive their source from the source document.
- **A reversal nets against what it reverses.** A material return, a cancelled requisition's release,
  a service-entry reversal, a cancelled order amendment and a cost correction take the cost type,
  cost source and machine of the fact they reverse, even when the category, the WBS line's
  preliminaries flag or the rules changed in between. Reversing a fact from before 31 October 2026
  leaves them empty as on the original, so reports derive both the same way (a requisition's release
  is recorded against the requisition, `jakh.purchase.request`, its commitment against the priced line).
- **Cost source is what is bought, cost type where it is reported.** On a preliminaries WBS line every
  cost is preliminaries, but a requisition or order line keeps the source its product says: plant hire
  (an equipment category, a service) is hired in, a service without a category cost type is a
  subcontract, other services and goods are purchased. Until requisition lines say how something is
  acquired (a later slice), a hire on a preliminaries line is recognised by its product category.
  Service entries and their reversals take their order line's cost type and source, as its
  commitment and bills do (they were always subcontract before).
- **The machine on plant facts.** Facts can name the machine (`equipment_id`), added by this addon,
  which jakh_operations does not depend on. Accepted plant charges from a booking name its machine;
  other workflows pass it explicitly. jakh_operations offers any dependent addon the same way to add
  a dimension to facts, without opening the ledger's write guard.
- **Product categories** say where their products' cost is reported (cost type) and how stores follow
  them: consumable (charged when issued), tool counted by quantity, returnable (lent and charged by
  quantity and days), tracked by serial number, or service. A category without them takes its parent's.
  Stock issued to a WBS line takes its category's cost type, except on a **preliminaries WBS line**,
  which always wins: what is charged there is preliminaries. Requisition and purchase-order lines
  default the same way and follow the WBS line whichever is picked first, also when a WBS line is
  flagged later, until a person chooses another cost type or the requisition is approved or the order
  confirmed.
- **Equipment categories and types** (two levels, such as Lifting and material handling › Mobile
  cranes): site tracking (heavy plant, light plant, registered tool, temporary facility, vehicle,
  instrument), cost type (equipment; preliminaries for temporary facilities and site safety), operator
  licences (employee skills), and capabilities with units (lifting capacity in t, reach in m, output in
  kVA) recorded on each machine, so a request can ask for "a crane of at least 50 t". A capability
  recorded on machines keeps its category and unit, and a machine or type cannot move to a category
  without it. A type takes what it leaves empty from its category. A plant booking's charge takes its cost type from the machine's
  type, so a site cabin's hire is preliminaries.
- **Default accounts, finance only.** A category or type may carry a default cost account and a
  recovery account (both expense accounts, so recovered plant cost reduces plant cost instead of
  counting as revenue). **Which wins:** the plant register entry's own cost account and clearing
  account; where the entry leaves one empty, the machine's type, then its category. The cost journal
  always comes from the plant register entry. Finance may change only these accounts on a category;
  equipment managers change the rest and never see the accounts.
- **Seeded** (Arabic and English, kept on upgrade): 16 equipment categories with 71 types and their
  main capabilities, and 13 product categories under "Site supplies and tools", from the plan's category
  tree. Owners may rename or extend them.
- **Preliminaries WBS lines:** a WBS line can be flagged preliminaries, with its charge (fixed,
  time-related or removal) and whether it is left out of physical progress. "Budget by cost type" has a
  Preliminaries filter (preliminaries budget lines, and every line of a preliminaries WBS line).
- jakh_resources now declares Stock Maintenance, Employee Skills and HR Maintenance, which it uses;
  they were installed already, by auto-install.

### S02 — Reports clean-up (built 31 October)

- **Reports holds reports only, grouped.** Its sections are Project cost & forecast (CVR, Cost by cost
  type, BOQ & building cost report, Cost ledger detail, Cost snapshots, Monthly cost movement), Commercial
  & cash (Unbilled certificates, Project cash flow) and Audit & data quality (Project-control audit),
  then Scheduled reports and Saved Dashboards. Scheduled reports is the only set-up screen left there.
- **Data entry and set-up moved out.** Cost forecasts, Project cash forecasts and Budget by cost type
  sit under Projects & Budgets › WBS & Budgets. Financial statements (trial balance, ledger, aging and
  posted company cash movements in one report) sits in Finance & Accounting › Reporting, and Cash-flow
  accounting policies in Finance & Accounting › Finance set-up, which every Finance user sees
  (accountants and project accountants prepare and approve the policies; the native Configuration
  menu needs accounting-manager rights). Project exceptions moved
  to My Work, shown in every workspace their groups allow. Saved-dashboard set-up moved to Settings &
  Administration as Dashboard configuration.
- **Duplicates removed.** The Variation register (now Commercial › Variations with its pivot and
  graph), Quality / HSE Reporting, Document Lifecycle Reporting (now Review turnaround, below), Posted
  Ledger (native Journal Entries) and the Company cash flow menu (a type of Financial statements; role
  centres keep their shortcut to it). Favourites saved on the Variation register or Posted Journal
  Entries move to Variations and Journal Entries on upgrade. Schedule progress has one menu, under Projects & Budgets ›
  Schedule. Site resources stays: it is how Directors and Project Managers reach the register.
- **An Analysis card in every area**, holding that area's pivots and graphs: Cost forecast analysis and
  Labour & plant cost analysis (Projects & Budgets), Payment certificate register (Commercial),
  Requisition analysis (Procurement), Material request analysis (Stores & Inventory), Allocation analysis
  (Plant & Equipment; hours only), Quality & HSE analysis, Review turnaround and Site diary analysis
  (Site, Quality & HSE), Service entry analysis (Subcontracts). The area pages show each Analysis
  sub-menu as a card; no screen code changed.
- **Real pivot and graph views** for variations, forecasts, cash forecasts, schedule progress, actual
  feeds, service entries, change events, claims, payment certificates, quality and HSE cases, document
  revisions, plant and labour bookings, approval history, requisitions, material requests and site
  diaries, replacing the count-only defaults. Money measures need financial-data rights, so plant and
  stores people see quantities. Figures that must not be added together stay apart: owner and
  subcontract variations, our claims and the employer's, cash in and cash out, and each status in its
  own column, so the approved column is what the CVR and Project cash flow read.
- **Every analysis reconciles to the CVR.** A forecast is a revision, and a schedule update holds
  cumulative-to-date values, so neither is ever added up: the Cost forecasts and Schedule progress
  screens count documents by project, month and status. Cost forecast analysis reads only the latest
  approved forecast of each WBS line, the one the CVR uses (approval keeps it flagged "Used by the cost
  report"; the upgrade flags existing ones), so its total equals the CVR's forecast final cost of the
  lines that have a forecast; the CVR takes the revised budget for the others. Planned and earned
  value stay in the CVR until the earned value S-curve (R3). Cost ledger detail offers pivot and
  list.
- **One name per report**, on the menu, the role-centre shortcut, the PDF and the XLSX: Financial
  statements, BOQ & building cost report, Project cash flow, Schedule progress, Unbilled certificates,
  Cost ledger detail, Document revisions, Review turnaround. Role-centre shortcuts to JAKH screens read
  exactly like their menus, in English and Arabic.
- **Native project margins for finance only** (decision 15): Project › Reporting › Margins and
  Forecast Margins, the Margins and Forecast Margins tabs, and the Real Costs and Estimated Costs
  buttons on the project form, need Finance rights as well as their native Project rights (of the
  reviewed designations, only the Director holds both), so Project Managers and everyone else see the
  CVR's margin alone. They stay hidden even if an update of the upstream module links its own group
  again. The native project profitability panel does
  not exist in this engine's Community edition, so there was nothing more to hide.
- **Purchase analysis for procurement officers** (decision 16): Purchasing › Reporting › Purchase,
  read-only, as before for purchase managers. An officer limited to assigned projects sees there only
  the orders of those projects and orders with no requisition, as on the purchase orders.
- **Workspaces** list each area's Analysis for the designations working there, and every designation
  that reached a report in Reports still reaches it in its new place, or the screen that replaced it
  (tests check both): Site, Quality & HSE › Analysis for everyone who listed Reports, Variations for
  Project Accountants and Tendering Managers, Site diary analysis for Planners. Budget by cost type
  brings WBS & Budgets into the Commercial and Tendering Managers' workspaces. Workspaces an
  administrator customised with Reports gain the new places on upgrade.

### S03 — Report catalogue and datasets (built 31 October)

- **One catalogue of every report.** `jakh.report.catalogue` (jakh_core) lists the 87 reports of the
  plan: the 84 of the design with the critique's corrected statuses, plus the VAT summary (F05), the
  ledger-to-accounts reconciliation (Z08) and data-quality exceptions (Z09). Each module ships its own
  entries in `data/report_catalogue.xml`, native Odoo reports included (Invoice Analysis, Purchase
  Analysis, Moves Analysis, Pipeline Analysis, maintenance, fleet, timesheet and time-off reports). An
  entry has a code, its one name (the same as its menu), subject, purpose, who uses it, where it lives,
  how it shows, what files it gives, how current it is, the team that owns its figures and, for the new
  datasets, its formulas and signs. 55 entries are available; the 32 not built yet (the plan's later
  reports and the plant, mobilisation and other slices still to come) are listed for the plan and never
  shown to users. Directors and administrators review the whole list in Settings & Administration ›
  Report catalogue; it is read-only there, because each update reloads it from the modules.
- **The Reports hub.** Reports now opens a page with a search box and the catalogue by subject: for
  each report its purpose, who uses it, where it lives, how it shows and an Open button that opens it
  where it lives (never a copy). A person sees only entries that are available, meant for one of their
  groups, whose action they may open (its groups, then read access to its model, as the dashboard
  checks) and whose menu their workspace shows (critique 63). Reports itself shows wherever the hub has
  an entry for the person, even when their workspace lists nothing under Reports (Plant & Equipment
  Managers, estimators, procurement, stores): the hub then lists the reports of their own areas, and
  the Reports sections stay hidden. Quantity Surveyors' workspace lists the cost reports the catalogue
  names them for (CVR, cost by cost type, Cost ledger detail, BOQ & building cost report, Month-end cost
  history, Building & location budgets), and a test holds every "Who uses it" naming quantity surveyors
  or the plant team to the hub of that designation. An entry opens a screen to read, never a dialog that
  enters data: Labour charged to projects (L02) is a list of the timesheet labour charged, in Projects &
  Budgets › Analysis, beside the Charge timesheet labour dialog. Pages in the Reports menu that
  the catalogue does not list (Monthly cost movement, until R3 merges it) appear under "More in
  Reports", so the hub never hides a way in. Pins are dropped (critique 65): My Dashboard does that job.
- **Budget vs committed vs actual by cost type** (C02) replaces the ledger pivot "Cost by cost type" in
  Reports › Project cost & forecast. It reads `jakh.project.cost.analysis`, a read-only SQL view with
  one row per project, WBS line, BOQ item, cost type, cost source and month: revised budget (budget
  lines, the part of each WBS budget they do not break down, and approved budget revisions), committed,
  received, actual cost, certified and billed revenue. What has no cost type (unbroken budget,
  revisions without a cost type, costs recorded without one, revenue) sits under "Not by cost type", so
  the totals equal the CVR's revised budget and the ledger's facts (critique 30; tested). Facts recorded
  before 31 October 2026 show the cost source their source document gives; the ledger is not rewritten
  (critique 20). A requisition cancelled before then released its commitment under the requisition and
  without a cost type; the view takes the cost type and source of the commitment the release's key names,
  so the two net to nothing (tested). Amounts need financial-data rights; rows follow the ledger's
  company and project rules. Favourites saved on the old screen move to Cost ledger detail on upgrade
  with the old screen's limit to commitments and actual cost added to their filter (Cost ledger detail
  also lists receipts); planners, who opened the old screen, now find Cost ledger detail in Reports.
- **Portfolio health** (E01): `jakh.project.portfolio.summary` holds one row per active project with
  revised budget, committed, actual, forecast at completion, contract value, certified, billed, forecast
  margin, fade against the original margin, margin %, CPI, SPI, physical progress and open exceptions,
  from the dashboard portfolio's own calculation. The hourly threshold run refreshes it; Directors and
  Finance can refresh it at once with the list's Refresh now button.
- **Ledger-to-accounts reconciliation** (Z08, critique 31), in Reports › Audit & data quality: per
  project and month, cost posted to the project's analytic account against actual cost in project
  control. A difference is cost one has and the other has not, such as bills of direct purchase orders
  before S01. Labour charged from timesheets is shown apart (the timesheet is its analytic cost). Landed
  costs charged to a project now post to its analytic account, as its bills do; those posted before 31
  October 2026 have none and show as a standing negative difference.
- **Data-quality exceptions** (Z09, critique 59): costs without a cost type (apart from the requisition
  releases above, which the cost analysis classifies) and released WBS budgets not broken down by cost
  type, each with a link to its record. Diary plant not linked to a booked machine is checked from S06
  (E3 links diary lines to machines); plant hire ordered onto a project outside hire-ins, and hire-ins billed
  beyond their days on hire, from S09 (E6); each slice adds its check through `_jakh_quality_queries`.
- **VAT summary by return box** (F05, critique 59), in Reports › Commercial & cash: posted amounts and VAT
  by box of the UAE VAT201 return, read from the tax tags on journal items and signed as the engine's
  tax report does (a box formula starting with "-" turns sales credits positive; tested with a seeded
  return, credit note, draft and another country's tags). Working figures for the accountant to check;
  the return itself is prepared and filed outside JAKH. No filing claim is made.
- **Month-end cost history** is the one name of the cost snapshots screen (C05); merging Monthly cost
  movement into it and the cost-type history are R3 (critique 60).
- **My Dashboard (`board`).** The next base image carries the `board` module (added to
  `deploy/runtime-modules.json`); releases are source overlays and cannot add upstream modules, so My
  Dashboard arrives with that image. No JAKH module depends on it: the menu placement (first in Reports ›
  Saved Dashboards), the always-shown menu list and its catalogue entry (Z03) look it up by XML ID and stay
  silent while it is missing. Once installed, every designation sees My Dashboard (critique 18). Its
  folder, Saved Dashboards, then shows everywhere too, but the Saved Dashboards report (Z02) lives on the
  folder's own Dashboards page, so the hub lists it only where the workspace includes it.
- Public dashboard links were already limited to dashboard administrators on main (critique 56).

### S04 — Equipment register and where-is (built 31 October)

- **One source of truth for where a machine is** (critique 32). Its project and status come from the
  bookings that hold it, by the allocation capacity check's own rule: allocated or with actuals
  prepared, from start to end. The stock location typed on the equipment plays no part, and once a
  machine is in the plant register nobody types it any more and its form no longer shows it (it would
  contradict the project beside it): only server flows move it (transfers, a later slice). The lock
  reads the plant register itself, and the stored "in the plant register" and ownership flags cannot
  be written. Machines outside the plant register keep the native field.
- **Statuses**, the first that applies: scrapped (archived, or a scrap date); down for repair (an open
  breakdown; it stays on its project); overdue return (nothing holds it now and the booking that ended
  last is still allocated, neither closed with its actuals nor cancelled, so it has not been confirmed
  back: it keeps that project and its booked-until date, and "Due back within 7 days" lists it); idle
  on a project (booked for at least 7 days, and the hour meter, read in the last 7 days, has not moved
  since the reading before them); on a project; hired in, not booked; available. In transit (after
  down for repair) comes from transfers between sites (S07): dispatched and not yet received, read from
  the transfer document rather than from a transit stock location (the equipment's location accepts
  internal locations only). Idle reads the hour
  meter until site diaries name their units (E3); a machine never read stays on a project. A machine
  shared by projects at part capacity has one row per project with its share; the largest share is
  its main row, which gives the status and project on its own form.
- **Plant & Equipment › Register** holds Equipment register and where-is (list, kanban by status, pivot
  by category and status; filters and groupings by status, project, category, type and ownership; due
  back within 7 days), the Plant register (plant team) and Site resources (Directors and project
  managers, critique 5). The equipment form shows its where-is status, project, booked-until date,
  ownership and whether it is in the plant register; the equipment list shows the status.
- **Who sees what.** The plant team, Directors and auditors see every machine; project managers and
  planners the rows of projects they may read, so the manager of a 40% share finds the shared crane
  too, and sees only their own project. A project is never named to someone who may not read it,
  also not on the machine's own form, which every employee may open: each booking row has a twin
  without its project and booking, which the plant team and auditors read instead when the project is
  open to its members only. The machine stays in their register with its status and booked-until
  date. Equipment managers (the workshop, and the HR and fleet officers native Odoo makes equipment
  managers) do not read bookings, as their designations say: they see the status on the machine's
  form and list only. Read-only for everyone. Storekeepers do not see it; tools and returnables on
  site come with transfers.
- **Ownership on the plant register:** company-owned, leased, hired in, borrowed, client free issue
  or the subcontractor's, with the owner for any unit the company does not own. Hired-in and borrowed
  units start at a zero internal rate, because the supplier's bill is their cost. The rate is finance
  data (decision 2), so it is never cleared behind anyone's back: the plant team cannot change a unit
  that still has a rate to hired in or borrowed (the change is refused), and Finance clears the rate
  in the same change, which the form proposes to them and the chatter tracks (from S05 only Finance
  sets rates; project managers read them). Moving between hired in and borrowed, or re-sending the same ownership, keeps a rate
  set on purpose. Labour crews use the same field (own or the subcontractor's).
- **Capabilities per unit** (S01, the equipment's Capabilities tab) show on each where-is row, such as
  "Lifting capacity 60 t", so the plant team sees which unit can do a job (critique 37).
- **Workspaces:** the Plant & Equipment Manager, Project Managers and Planners see Equipment register
  and where-is, and auditors through their full menu; Project Managers now also see Site resources.
  Catalogue entry Q01 is available, for the plant team, Directors, auditors, project managers and
  planners.

### S05 — Internal rate cards and booking commitments (built 31 October)

- **Internal rate cards** (Plant & Equipment › Set-up › Internal rate cards). Finance keeps the rate
  projects are charged for company plant: a basis (per hour, day, week or month), a rate, a standby
  rate, a minimum quantity, whether fuel is included, the dates it is in force, and an information-only
  breakdown of what it recovers (ownership, depreciation, repairs, insurance, fuel). A card is for one
  machine (its plant register entry), an equipment type or category, or a product category (returnables
  and tools, priced when they are lent to projects in a later slice).
- **Finance approves** (decision 4). Cards are submitted and approved through the approval engine's
  binding (sequence 47), so a company can route them through its approval rules; the recommended rule
  is one Finance step. Without a rule, Finance's own approval applies. Whoever submitted a card never
  approves it. Only one approved card per machine, type or category is in force on a day: approving an
  open-ended card ends the earlier open-ended one the day before, and any other overlap is refused.
  Approved cards do not change; Finance retires them and adds a new card from the day the new rate
  applies (duplicating a card gives a new draft). Approvals of cards for the same machine, type or
  category are serialised: each locks and touches that key's row, so two Finance users approving
  overlapping cards at the same moment cannot both succeed. Project managers, planners, commercial
  staff and auditors read cards; the plant team does not see them (decision 2).
- **Which rate a booking takes.** On allocation, the most specific approved card in force on the
  booking's first day (in the company's time zone): the machine's own, then its type's, then
  its category's. Type and category cards apply to company-owned and leased plant only (decision 12);
  a hired-in, borrowed, client's or subcontractor's unit takes only a card Finance makes for that unit,
  so its supplier's bill is not counted twice. Without a card, the plant register entry's hourly rate
  applies, per hour, as before; labour crews keep their hourly rate. The basis, rate, standby rate,
  minimum quantity and card are frozen on the booking, so a card changed or retired later never
  touches an allocated booking.
- **Day count** (decision 6). Hourly rates count working hours and day rates working days on the
  company's working calendar, without its public holidays (the UAE official MoHRE holidays the company
  loads as global leaves); a week is the calendar's working days in a week. A month rate covers the
  calendar month: each day of a month the booking touches counts whole, as a share of that month, so a
  booking over every day of a month is one month whatever the hours of its first and last day (units
  on a month rate are charged every day they are on site, decision 7); a company setting (Purchase
  settings › Internal plant hire) counts a month as 26 working days instead. The planned quantity is
  the booked period in the basis' unit times the share of the unit booked.
- **Commitment at allocation.** A plant booking records a commitment of planned quantity × rate (at
  least the minimum quantity) on its WBS line in the project-control ledger, with its cost type (from
  the machine's category), cost source (internal hire for owned and leased plant, hired in or
  borrowed for those units) and machine; the actual cost from the booking's feed takes the same cost
  source, so committed and incurred net by source in the cost analysis. The company's budget check
  runs first, shared with direct purchase-order lines (block, warn or off):
  blocked, the booking stays a draft; warned, the booking's history says so without amounts, because
  the plant team reads bookings. Cancelling records the negative change; completing for less than the
  commitment releases the rest; a server method ends a booking early (`_jakh_close_at`, for transfers,
  off-hire and breakdowns in later slices) and releases the time it no longer holds, audited with its
  reason; ending below the card's minimum keeps the minimum, in quantity as in amount. Releases net
  against the booking's first commitment, in its cost type, source and machine. Facts are appended,
  never edited. The budget check's choices read "Block over-budget commitments" and "Warn in the
  document history", since they cover orders and bookings.
- **Actual cost.** When actuals are prepared, the frozen rate prices the booking: the actual hours for
  an hourly rate, the booked period for day, week and month rates, at least the minimum quantity.
  Project managers no longer type it: on the booking's form it is read-only. Finance (Directors
  included) changes it, with a reason, while the booking is allocated, from the "Change actual cost"
  dialog (Finance reads bookings but does not edit them); the amount and its reason always go
  together, and a negative amount is refused. The reason stays on the booking, the change is tracked
  and audited, and the feed carries Finance's amount.
- **Who sees what** (decision 2). Rates, amounts and the committed cost of a booking are for people
  with financial data (project managers, Finance, Directors, auditors); the plant team sees the rate
  basis, planned and minimum quantities and hours. Only Finance sets the plant register entry's hourly
  rate; project managers read it.
- **Bookings allocated before the upgrade** (critique 24) get one opening commitment each: their terms
  are frozen as at their first day (no card is approved yet, so their hourly rate) and one fact, dated
  the upgrade day and noted as an opening commitment (the note names no date), is appended. Bookings
  that already hold a commitment are skipped, so running it again adds nothing; completed and cancelled
  bookings are left alone. Cancelling an old booking then releases what it holds. An actual cost a
  project manager had typed on a booking still allocated is kept as Finance's amount, with a reason
  saying it was typed before the upgrade, audited once, so preparing its actuals posts that amount as
  before rather than the frozen rate.
- **Workspaces:** Project managers and project accountants see Internal rate cards; Directors, the CFO,
  accountants and auditors through their full menu. The plant team does not.

### S06 — Monthly internal hire charges and site diaries that name their machines (built 31 October)

- **Charges by period** (`jakh.resource.charge`; Plant & Equipment › Hire charges › Internal hire charges). A
  plant booking is charged month by month, one charge per booking and calendar month it touches (the
  first and last clipped to the booking), instead of once at its end (critique 25). What a month charges
  follows the rate frozen at allocation (decision 6): a month rate the share of the calendar month (or 26
  working days by company setting); day and week rates the working days on the company calendar without
  its public holidays (the UAE official MoHRE holidays the company loads); the share of the unit booked
  applies. Units on day, week or month rates are charged every day they are on site, whatever the diary
  says (decision 7, critique 35). An hourly rate charges the hours **approved** site diaries record for
  the booking (critique 34), plus standby at the standby rate. The minimum quantity of the rate is charged
  on the final period. Each month of an hourly booking takes its own evidence: approved diaries where they
  name the machine that month; otherwise (a month before diaries named machines, or one the site did not
  record) the actual hours the project manager enters at completion, which are the booking's hours less the
  diary hours charged, charged on the last such month (completion asks for them while such a month
  exists). That month keeps the actual hours as its evidence afterwards. One charge per booking and period
  start; a hired-in or borrowed unit at a zero rate is not charged (its supplier's bill is its cost). The
  calendar, the month convention and the time zone are frozen on the booking with its rate (shown under
  "Rate frozen at allocation"), so a company changing its working week or month convention re-prices
  nothing already allocated; public holidays loaded later on that calendar still count.
- **When.** A monthly run on the first of the month, and the plant team's "Prepare internal hire charges"
  on the list, charge every month that has ended except a booking's final one, which completing the
  booking charges. The plant team has no new rights (decision 3): the server checks the caller's role
  (plant team, project managers for their projects, Finance, Directors), refuses managed users whose
  business records are read-only, writes as superuser and records the real user on the charge ("Prepared
  by") and in the audit trail. A booking that cannot be charged now (its WBS line or project closed) is
  listed with the reason and the others go on. Completed bookings are looked at again for three months
  after they end; later changes are Finance's to post as verified feeds.
- **Posting.** Each charge prepares one verified plant feed (external id `charge:<id>`), which Finance
  accepts through the existing feed path: Dr the project's cost account with the project's analytic
  account / Cr a **recovery account**: the plant register entry's clearing account when it is an expense
  account, otherwise its machine type's or category's recovery account (for internal hire charges this
  refines the S01 account precedence). The recovery account is an expense account, so recovered plant cost
  reduces plant cost instead of counting as revenue, and its credit carries the **plant cost centre**
  (Purchase settings › Internal plant hire, Finance only), which acceptance requires when plant cost is
  recovered on an expense account; plant cost is never credited to income (critique 27). An entry with no
  recovery account anywhere keeps crediting its clearing account (for example a balance-sheet accrual), and
  Data quality (Z09) lists each allocated booking of it as "Internal hire without a recovery account" until
  Finance sets one. The facts name the machine, take the machine's cost
  type and the booking's cost source (internal hire for owned and leased plant). A charge dated in a
  locked accounting period posts on the first day of the next open one, also when the period was locked
  after the charge was prepared (the move is audited).
- **Completing a booking** charges what is left (the final month, with the minimum) and takes its charges,
  less the cost corrections Finance accepted against their feeds, as its actual cost; the commitment above
  it is released, keeping the quantity its charges charged. Finance's later corrections and rejections move
  the completed booking's cost and commitment at once. A booking whose actual cost Finance set with a reason
  is charged that amount once, for the whole booking, and is not charged by month; when Finance set it
  after rejecting the first month's charge, that charge carries Finance's amount. The charge says only
  "Actual cost set by Finance": Finance's reason stays on the booking, which the plant team does not read.
  A booking with charges is completed, not cancelled; Finance corrects its cost through its feeds, not by
  typing it. Typing the actual cost of a hired-in or borrowed booking is refused (critique 25). Labour
  crews are costed through timesheets and keep one feed at completion.
- **Returned early.** Allocated bookings cannot change their timing, and a charged one cannot be cancelled:
  the project manager records when the unit came back ("Returned early" on the booking, with the reason).
  The booking ends then through the audited early close, so its final charge stops there, months charged
  after it are credited and the rest of its commitment is released.
- **Later changes are corrections, never edits.** Hours approved late, idle causes decided again and
  holidays loaded later change what a month should be charged: the next run appends a further charge, or
  a credit against the period's accepted feed (each at most what is left of it), with what changed, in the
  cost type and source of the charge it corrects. A period waiting for Finance is not corrected until
  Finance decides. A charge or correction Finance rejects stays rejected until what its month should be
  charged changes again; Finance or a Director may also prepare it again from the charge ("Prepare again").
- **Site diaries name their machines** (critique 34). A diary's equipment line may name a machine of the
  plant register (one line per unit), its operator, the hours worked, the hours idle and why: no work,
  breakdown, weather, waiting for materials, access or instructions, or caused by the client. JAKH finds the
  booking that holds the machine on that project that day. No work and breakdowns stay with the plant
  department (decision 7); weather, waiting and the client are standby, charged at the standby rate to
  machines charged by the hour once confirmed. A line keeps finding its booking: when the diary is
  approved, and when a booking of that machine, project and days is allocated, cancelled or ends early,
  the lines not charged yet are matched again (so a booking cancelled and replaced passes its lines on). A
  machine works and stands idle at most 24 hours a day over every site diary of that day. Free-text lines
  stay for plant outside the register; on an approved diary from 31 October 2026 they, and machines no
  allocated or completed booking holds that day, are data-quality exceptions (Z09); earlier diaries could
  not name machines and are not listed.
- **Who decides what the project pays.** The site engineer records the cause; the plant team or the
  project manager confirms it once the diary is submitted, or decides another with its reason (Plant &
  Equipment › Hire charges › Plant hours from site diaries: causes to confirm, standby, machines, months). Whoever
  prepared the diary does not confirm it (a Director may), nor does a managed user whose business records
  are read-only. The plant team does not read site diaries: it reads the machines' lines there and
  confirms through server methods, audited. Charged hours are frozen; a cause decided again after charging
  is corrected in the next charge.
- **Client-caused standby** (critique 46) is linked to its claim in the claims register when the project
  manager decides the cause (the line and the charge show claims only to those who read claims; site
  engineers do not); confirmed without a claim, the project manager gets a to-do on the diary to record one.
- **Hour meters** (critique 25): an approved diary adds each machine's worked hours to its meter, unless the
  meter was read on or after that day or the booking's completion already counted them; a completed
  booking adds its actual hours less those its approved diaries added, unless the meter was read on the
  machine during or after the booking. Where-is now calls a machine idle on a project from approved
  diaries of the last 7 days that name it with no hours worked while none of those days' diaries still
  waits for approval, and otherwise from its hour meter.
- **Who sees what** (decision 2). The plant team, project managers (their projects), Finance, Directors and
  auditors read charges; amounts, rates and feeds are for people with financial data. Planners also read
  the plant hours. **Workspaces:** the Plant & Equipment Manager and project managers see both screens,
  project accountants the charges, planners the plant hours; Directors, the CFO, accountants and auditors
  through their full menu.

### S07 — Transfers between sites and returnable items on site (built 31 October)

- **Transfers between sites** (`jakh.equipment.transfer`; Plant & Equipment › Requests › Transfers between
  sites). One document moves machines of the plant register, and returnable items or tools, from one project
  to another, from the plant yard to a project, or back to the yard. The plant team, project managers and
  Directors prepare it; nobody gains rights on bookings or stock (decision 3): dispatch and arrival check the
  caller's role, then end, book and move as superuser, and the real user is recorded on the transfer, on the
  receiving booking ("Allocated by") and in the audit trail.
- **Consent on the transfer** (critique 10, 66; the approval engine is not changed). The releasing project's
  manager releases, the receiving project's manager accepts and the plant team (the Plant & Equipment
  Manager) approves; only the consents the transfer needs are asked (no releasing project from the yard, no
  receiving one back to it). A Director stands in for a project manager, or for the plant team, so a step is
  never left empty (critique 7); whoever submitted the transfer consents to none of it, and the plant team's
  consent and the projects' consents are given by different people. Any of them may send it back to draft,
  which clears the consents.
- **Budget at approval, not arrival** (critique 40). When the last consent is given, the receiving bookings
  are checked as they will be booked from the planned arrival: the machine's breakdown or scrap, its capacity
  across all projects (the booking the transfer ends does not count), and the company's budget check on the
  receiving WBS line, counting what the other approved transfers onto that line will commit when they arrive.
  Blocked, the transfer stays waiting for consent; the plant team, and anyone who cannot read the receiving
  WBS line (a releasing project's manager limited to their own projects), is told which line lacks budget,
  never the amounts (decision 2). The cost each machine's booking was checked for is kept on the transfer
  line (people with financial data see it): arrival checks only what costs more than that, from an arrival
  earlier than planned or a rate that rose since.
- **A transfer holds its machines** (review of 1 November). A machine moves on one open transfer at a time:
  from submission until it is received or the transfer is cancelled, no other transfer lists it. From approval
  (from dispatch once in transit) until its booking on the receiving project ends, the transfer holds the
  machine in the capacity check, so no project books it meanwhile. Dispatch refuses a machine the releasing
  project does not hold then, and a machine "from the yard" that a project holds.
- **Cancel in transit.** An arrival that cannot book (a breakdown opened on the way, a booking that would end
  before the arrival, budget refused for an early arrival) does not strand the transfer: the plant team or a
  Director cancels it in transit, and its machines and items go to the plant yard, booked to no project. A
  new transfer then moves them on.
- **Cost follows location from the transfer on; past charges never move.** At dispatch the releasing
  project's booking ends (the audited early close), its final month is charged and the booking completed by
  its charges (a machine charged by the hour whose months no approved site diary covers needs its hours on
  the transfer line), and the commitment it no longer needs is released; its earlier charges and facts stay
  exactly as they were. "Hours worked before leaving" are the hours no approved diary records and can be
  entered on the approved transfer up to dispatch (nothing else changes after consent): the booking's actual
  hours are those plus the diary hours, so the final charge and the hour meter take exactly the hours entered
  (the meter is updated at dispatch). At arrival the receiving project's booking is allocated from that moment, at the rate
  card in force then, with its commitment. The days in transit are charged to neither project (decision 8),
  and the where-is shows the machine in transit, on no project, until it arrives. A registered machine's
  stock location follows it to the receiving project's store, or the yard.
- **Transport** (decision 8; critique 39). A haulier on a purchase order, or the supplier delivers (its price
  includes the move). Inbound transport is charged to the receiving project, the return to the yard to the
  releasing project; a project manager may charge a move between projects to the releasing project instead.
  The haulier's order line is raised through purchasing on a WBS line of the paying project, for a product of
  a haulage and transport category (seeded: "Haulage and plant transport"), and linked on the transfer (people
  with financial data see it) by a project manager, a Director or Finance, at any time before the transfer is
  cancelled; its commitment, receipt and bill are reported with the cost source transport. A transfer moved by
  a haulier and dispatched with no order line linked is a Z09 data-quality exception ("Transfer by a haulier
  with no haulage order line") until Finance links one; the transfer list has a "Haulage not linked" filter.
  Moves in the company's own vehicles are not in this version: vehicles are not bookable plant yet.
- **Borrowing from a sister company is out of this version** (decision 17). Another legal entity lends under
  intercompany invoices, with 5% UAE VAT unless both are in one VAT group; a transfer stays within one legal
  entity and refuses a project of another.
- **Returnable items on site** (critique 33). With its store, a project gets a "Returnable items on site"
  location beside the store's stock location, never inside it (projects whose store existed before get it on
  first use). Items lent there stay company stock, which material requests neither count nor issue. Material
  requests and site material requests refuse returnable and serialised products (they are lent, not issued),
  and never issue from a returnable location; tools counted by quantity may still be issued. Plant &
  Equipment › Register › Returnable items on site lists what each project holds: the plant team, storekeepers,
  inventory managers, Directors, Finance and auditors see every project's, project managers and planners only
  those of the projects they may read (as on the where-is). Transfers move items as dated stock moves through
  a transit location: out of the releasing project's location (or the yard, a company setting) at dispatch,
  into the receiving one's at arrival. Items tracked by serial or lot number name it on the transfer line (a
  serial number is one item) and on a write-off, and that very number moves or leaves stock.
- **Charged by quantity and days** (decision 5). Returnable and serialised items held on a project are
  charged month by month: the quantity held at the end of each day, from the opening balance and the dated
  stock moves of the location (no daily snapshot), counted as decision 6 counts the rate's basis (working days
  on the company calendar without public holidays for day and week rates; the calendar month, or 26 working
  days, for month rates), at the approved internal rate card of the item's product category (or its parent's)
  in force on the month's first day. They are charged to the project's "WBS line for returnable items" (on the
  project form; a transfer of items to a project needs it). Tools counted by quantity are charged once when
  they arrive on a project: a share of their unit cost per item, at most a cap (both Finance settings). The
  monthly run and "Prepare internal hire charges" charge the months that have ended; each charge prepares a
  verified plant feed on Finance's journal and accounts for returnable items (Dr the project's cost / Cr a
  recovery account on the plant cost centre), which Finance accepts. A month is charged once; Finance corrects
  an accepted charge through a cost correction of its feed. A transfer dated back into a month already charged
  for the item at that project is refused, so charged months stay right. Each run reads an item's moves once
  and passes over months already charged or that start empty and see no move. The plant team sees
  quantities, never amounts.
- **Lost or damaged items** (decision 11; Plant & Equipment › Register › Lost or damaged items). Items lost on
  site, or damaged beyond fair wear, are charged to the project that held them. The plant team, a project
  manager or a Director records it; the plant team (or a Director) confirms what happened, seeing quantities
  only; Finance approves the cost. A lost item leaves stock for Finance's loss location (with an expense
  valuation account), so its stock value is the project's cost; a damaged item stays, and the project pays its
  assessed repair cost (entered by people with financial data), credited to the recovery account on the plant
  cost centre. Both reach the ledger as actual cost with the cost source "Loss or damage". Whoever submitted a
  write-off neither confirms nor approves it, and the confirmation and the approval are given by different
  people.
- **Returnable stock loses value** (decision 10; critique 28). Finance sets a useful life in months on product
  categories (Finance-only). A monthly run prepares the write-down of the month that ended (Plant & Equipment ›
  Hire charges › Write-down of returnable items; Finance may prepare it too): straight line, each item losing
  its unit cost divided by the months it has left. Stock is pooled at one unit cost, so the months left are
  weighted by value: stock added since the last write-down brings a whole useful life for the value it
  added, and an item written down to nothing and restocked starts a new life. Months are written down in
  order: not while an earlier month waits for Finance, nor before a month posted. Finance posts it: the items
  are locked, and a write-down whose costs or quantities changed since it was prepared is refused ("Prepare
  again" prepares the same month from today's figures); the items' unit cost falls (the native valuation
  record that change makes is linked to it) and the same amount moves from the stock valuation account to
  Finance's write-down account, on the plant cost centre. Items at first-in-first-out cost are listed and not
  written down until their category uses average or standard cost.
- **Workspaces and catalogue.** The Plant & Equipment Manager and project managers see Transfers between
  sites, Returnable items on site and Lost or damaged items; project accountants the write-offs and the
  write-down; storekeepers and inventory managers Returnable items on site; Directors, the CFO, accountants
  and auditors through their full menu. Catalogue entry Q08 (Transfers between sites) is available.
  Transfers and write-offs can be duplicated into a new draft.

### S08 — Equipment and tool requests (built 1 November)

- **Ask for the need, not a machine** (`jakh.equipment.request`; Plant & Equipment › Requests › Equipment and
  tool requests, a button on the project form and "Request equipment" on the site diary). Site and technical
  engineers raise requests on their own projects (the requisition's assignment rule), as do project managers
  and Directors. A line asks for an equipment category or type with the capabilities a unit must have (at
  least 50 t, critique 37), or for a returnable item or tool lent to projects, with the quantity, dates,
  operator (none, ours, the supplier's), fuel and the WBS line it is charged to. Consumables are refused: a
  site material request issues them.
- **Availability, internal first.** Each line shows what the company has, computed as superuser within the
  request's company: the machines of the category and its types with every capability asked for, where each
  is now, until when it is booked and whether it is free for the dates (or from when), breakdowns included;
  for items, the plant yard's stock, what is on loan at each project and what site stores hold. Other
  projects' names are shown only to the plant team, stores and Directors; project managers see "Another
  project", and the requester sees how many internal candidates there are (critique 19).
- **Sourcing.** While the request waits for approval, the plant team sources machines and stores source tools
  and items (Directors either): a company unit that is free, plant yard stock, a transfer from another
  project, borrowing, hire, lease or purchase. Hire, lease and purchase need the reason internal options were
  rejected; units, releasing projects, stock, serial numbers, products and suppliers are checked when the
  sourcing step is approved, and what was available then is frozen on the line as a snapshot only the plant
  team, stores and Directors read. Expected prices are for people with financial data (decision 2).
- **Approval with step conditions** (approval engine, sequence 42; critique 7, 8, 9, 13, 14 and 66). The engine
  gains one thing: a step may run only when its document meets a condition, checked when the route reaches
  the step, and a skipped step is written to the approval history. Three rules keep every route safe: a step
  nobody else may decide (everyone it names submitted or raised the document, decided an earlier step or left)
  waits for a Construction Director, never skipped; where every Director decided an earlier step (a company
  with one Director), the only one left decides it too, and where nobody at all may decide it (the only
  Director raised the request), reaching the step is refused with the reason rather than left waiting for
  nobody; a route never approves at once, so the rule's last step runs while nobody but the submitter has
  approved, or when the person who approved last may not approve the document itself; and the final decision
  is refused to anyone without the document's own approval rights. Separation of duties keeps both the
  submitter and the people a document names as raising it from every step (a document hook, nobody by
  default): the requester of an equipment request decides no step of it, nor of the requisitions raised for
  it, whoever submitted them. Documents without conditions route exactly as before. The recommended rule for requests: the project manager reviews
  the need (skipped for a request for tools and items only worth less than the company's low-value limit, so
  stores alone approve it), then plant sourcing when it asks for machines, stores sourcing when it asks for
  tools or items, then the Construction Director when it buys or leases plant or equipment (decision 1: all of
  them while the company's capital threshold is empty; otherwise all of them when the request's purchases and
  leases together are above it or any is of unknown value, so splitting a purchase into lines does not avoid
  the Director). Rules for requests take no amount band: a request's value is known only once it is sourced,
  after it is submitted. A company with no rule for requests gets the recommended one with its first request;
  where rules exist and none applies, only a Director who did not raise or submit it approves a request, and
  a request no such Director exists for is refused at submission. Releasing-site consent is given on the
  transfer, not on the request (critique 10).
- **Requisitions approve the price once** (critique 12). A requisition raised for a request the project's
  manager or a Construction Director approved carries "Need approved on its request". The recommended
  requisition rules skip the project manager for it and have Finance approve its price; requisitions raised
  directly route as before. What such a requisition asks for was approved on the request, so its project,
  WBS line, products and quantities cannot change and no line is added or removed, by anyone; procurement
  chooses the supplier and prices it. It is priced before it is submitted, so the rule chosen for it follows
  its value (amount bands), and it is cancelled rather than deleted. A low-value request that stores alone
  approved had no such review: its requisitions are ordinary ones, which the project manager reviews.
  Companies that loaded the recommended rules before keep theirs until a manager adds the conditions
  (Approval rules › steps › Only when).
- **Fulfil** (decision 3; critique 15, 16, 21 and 44). The plant team fulfils machines and stores tools and
  items, a Director either; they gain no rights on what is created. The server checks the role, writes as
  superuser and records the person on each document ("Booked from the request by", "Raised from the request
  by") and in the audit trail:
  - a company unit: a booking from the line's first day to its last, allocated at once with its commitment
    after the budget check (amounts named only to people with financial data);
  - the plant yard or another project: a transfer per releasing site and WBS line. Where the project's manager
    or a Director approved the request, its approvers consented for the receiving project and the plant team
    ("Consented on its request"), so the transfer asks only the releasing project's manager (or a Director);
    one from the yard is approved when raised, after the capacity and budget checks. A low-value request that
    stores alone approved consents only to loans from the yard: its transfers from other projects ask every
    consent. The consent holds for the transfer as raised: sent back to draft, it asks every consent again.
    A transfer raised for a request is cancelled, not deleted;
  - hire, a lease of up to 12 months or a borrowing fee: draft requisitions, one per WBS line and proposed
    supplier, which procurement prices and submits for approval;
  - a purchase, or a lease over 12 months (decision 12): a company purchase order to the proposed supplier, at
    the expected price given on the request, received into the plant yard itself (whatever the receipt type's
    own destination) and charged to no project. Its lines take no WBS line (they are refused one), so the
    project keeps no commitment (critique 21); the company's "WBS line on every purchase" rule does not apply
    to it. It buys the request's lines only: no other product, quantity or line, and none removed (procurement
    may change prices). Confirming it, the request's company purchases together are compared with the capital
    threshold: below it, anyone who confirms purchases may; above it (or always, while there is none), a
    Construction Director confirms it unless a Director approved the request and no line costs more than the
    expected price approved on it. A capital item reaches projects later through internal hire, yard stock
    when it is lent.
  Fulfil runs for the whole request or line by line ("Fulfil this line"), and a refusal names its line. Lines of
  an approved request that cannot be fulfilled (a unit no longer free, a need that went away) are cancelled by
  the requester, the person who submitted it, the project's manager or a Director, one by one or all those not
  fulfilled at once; the request is done once every line is fulfilled or cancelled (cancelled when none was
  fulfilled). "Fulfilled" means the documents are raised: cancelling a booking, transfer, requisition or
  company purchase Fulfil raised opens its lines again, and the request waits under "To fulfil" to fulfil them
  again or cancel them. Context defaults cannot set any value Fulfil sets (states, consents, request links).
  Only the budget refusal of a booking is reworded for people without financial data; any other refusal
  reaches them as it is. A purchased unit is booked to the requesting project once it is in the plant
  register, on a new request or booking. Tools and items lent from the yard or another project are charged
  to the project's WBS line for returnable items (a new item line takes it); a requisition cancelled before
  it was approved releases no commitment, as it recorded none.
- **Workspaces and catalogue.** Site and technical engineers, project managers, planners, the Plant &
  Equipment Manager, storekeepers and inventory managers see Equipment and tool requests; Directors, Finance
  and auditors through their full menu. Catalogue entry Q02 (Equipment and tool requests) is available, its
  audience naming stores.
- **Settings** (Purchase settings › Internal plant hire): the capital threshold for plant (decision 1) and the
  low-value limit of tool requests.

### S09 — Hire-ins and off-hire (built 1 November)

Hired-in plant and off-hire are in scope (owner decision 13, 31 October 2026).

- **Requisitions say how they acquire.** A requisition line is a purchase (the default), a hire, a lease of up to
  12 months or a borrowing fee. Hire, lease and borrowing are paid for by time, so the line gives its hire terms:
  the units, the first and last day, the supplier's rate basis (hour, day, week or month), the minimum the
  supplier charges per unit, with or without the supplier's operator (wet hire) and who fuels it. Its quantity is
  the units times the hire period in the rate basis, at least the minimum, counted as internal rates count
  (decision 6: working hours and days on the company calendar without its public holidays; a month the calendar
  month, or 26 working days where the company counts so). The price procurement gives is the supplier's rate per
  unit of that basis, so the commitment approved is the rate times the period, and the order and the supplier's
  bills count the same days. Quantities are counted to the two decimals order and bill lines keep (13 working
  days at a weekly rate on the six-day week: 2.17 weeks), so the order is confirmed with exactly the approved
  quantity. Procurement sets the rate basis and minimum with the price (Restricted pricing).
  Fulfil of an equipment request fills the terms the request approved (a rate per day that procurement may
  change); what the request approved (units, dates, operator, fuel) stays as approved.
- **Leases** (decision 12, critique 41). A lease of up to 12 months is hired like any hire, with the lease flag,
  and reported as leased. A lease of more than 12 months is refused on a project requisition: an equipment
  request buys it through the company route, charged to no project, and it reaches projects by internal hire with
  the lease cost on the plant cost centre. Months are calendar months: a lease from 1 March to 29 February is 12
  months. No right-of-use accounting is claimed.
- **Hire-ins** (`jakh.hire.order`, numbered HIR-; Plant & Equipment › Requests › Hire-ins). Confirming the order
  of such a line makes a hire-in: the supplier, units, hire dates, rate basis, the supplier's rate (people with
  financial data only), minimum, wet or dry and fuel. When the unit arrives the plant team (or the project's
  manager, or a Director) puts it on hire. With a machine type (from its equipment request, or chosen then) each
  unit becomes a machine of the maintenance register with a plant register entry owned by the supplier (hired in,
  or borrowed), at a zero internal rate, booked to the hire's project and WBS line until the hire's last day: site
  diaries name it, the where-is locates it, and internal hire never charges it on top of the supplier's bill.
  Items hired without a machine type are followed on the hire-in only. The off-hire is requested with the
  supplier's off-hire reference and the moment the hire stops, now or earlier, never later: the bookings end then
  and are completed (the unit shows "Hired in, not booked" until collected). A moment typed on the form counts
  only once the off-hire is requested. Collected (at or after the off-hire), its machines leave the plant and
  maintenance registers. Closed (the project manager, Finance or a Director) once its posted bills cover its days
  on hire, or by Finance with the reason they do not (a supplier who waived days, say), what its terms committed
  beyond what they cost (the bills, or the days on hire when more) is released against their commitment, and final
  closure of the project counts its order lines complete. A closed hire-in's orders are not cancelled any more,
  through the order or its requisition, since that would release them twice.
- **Extensions** (critique 22). A hire runs longer only on a new requisition, raised from the hire-in ("Extend
  until", then "Raise extension requisition") for the days after its last day: one line of the same product and
  units, on the same WBS line and supplier, starting the day after the last day; procurement prices it and it is
  approved like any requisition. Confirming its order moves the hire's last day, and units on hire are booked for
  the extra days. The original requisition, order and commitment never change. A lease cannot be extended past 12
  months: the extension's last day, entered on its requisition, is checked when it is submitted, approved and
  ordered. An extension cancelled before its days start (through its order or its requisition) frees them: a
  booking that runs into them ends where the hire now ends.
- **Month-end figures** (critique 23). On the first of each month a scheduled run records each hire-in's days on
  hire up to the end of the month that ended, at its terms' rates (an extension's days at the extension's rate,
  days after the last term at the last rate, the minimum once off hire), as received cost exposure in the
  project-control ledger: a receipt fact with the hire's cost type, its cost source (hired in, leased or borrowed),
  the supplier and the machine. Only the change since the last run is appended, and it is never reversed when the
  supplier bills: bills are actual cost, shown beside it, so received less billed is the hire's unbilled days.
  There is no accrual journal in this version: the profit and loss waits for the bill. Finance or a Director may
  record the days on hire to today between runs; the monthly run never goes back on a later day already recorded.
  The day count (calendar, time zone, calendar or 26-day month) is frozen when the order is confirmed, as a
  booking's is when it is allocated, so a later change of company settings does not restate past months. The
  order line's received quantity follows the days on hire.
- **Bills checked against the days on hire** (critique 45). Hire lines are not subcontract work: they are checked
  on their hire-in instead of by service entries. Their bills keep the commercial terms a subcontract bill keeps:
  the order's supplier, company and currency, its product, unit, rate and taxes, a positive quantity, and credits
  linked to the posted bill they correct, never crediting more. Every posted supplier bill on a hire-in's order
  lines is compared with its days on hire: after the off-hire, a term may be billed up to its days on hire to the
  off-hire (at least its minimum); before it, up to the greater of its days on hire so far and the days ordered,
  so bills in advance within the hire ordered pass. Billed beyond, the hire-in is flagged (Bills to check), the
  project's manager gets a to-do, a draft bill shows the warning before it is posted, and Data quality (Z09) lists
  it. Z09 also lists plant hire ordered onto a project's WBS line from 1 November 2026 outside the hire-in
  control: what the ledger reports as hired in, an equipment service that is not haulage (a transport category),
  judged by its product's own cost type on a preliminaries line.
- **Off-hire reminders.** A daily run gives the project's manager and the Plant & Equipment Manager (the plant
  team) a to-do when a hire-in on hire ends within the company's reminder days (three by default, Purchase settings
  › Internal plant hire › Hire-ins) or has passed its last day, and when a unit off hire is not collected that many
  days after its off-hire.
- **Rights** (decision 3). Nobody gains rights on bookings, the plant register, maintenance equipment,
  requisitions or the ledger: the server checks the caller's role, writes as superuser and records the real user
  on the hire-in and in the audit trail. The plant team sees quantities and dates, never rates or amounts
  (decision 2); procurement and project accountants read hire-ins and their bills.
- **Workspaces and catalogue.** The Plant & Equipment Manager, project managers, planners, procurement officers,
  purchase managers and project accountants see Hire-ins; Directors, the CFO, accountants and auditors through
  their full menu. Catalogue entry Q04 (Hire-ins: the on-hire register, off-hire due and overdue, and supplier bills
  checked against the days on hire) is available.

### S10 — Preliminaries in the estimate and at handover (built 1 November, plan M1)

- **Itemised preliminaries in the estimate.** A tender study gives its construction period (Duration, months) and
  how it prices preliminaries: an indirect cost pool (the default, and every existing study) or itemised
  preliminaries. Itemised lines (`jakh.estimate.prelim`, the estimate's Preliminaries tab) follow the NRM2 work
  section 1 headings, with the employer's requirements first and mobilisation and demobilisation last. Each line is
  a fixed charge, a time-related charge (per month or per week, for its own months or else the study's duration) or
  a removal charge, with a quantity, unit cost, cost type (preliminaries, or labour for staff, equipment for plant
  and so on), cost code, and the product or equipment category it needs. Each is recovered either as a priced BOQ
  item of the client's BOQ, which then costs what its lines cost (no resources, no share of a parent), or through
  the rates: the lines spread into rates make the indirect cost pool, which is priced into the measured lines'
  rates in proportion to their direct cost as before. A line shows what it costs and what it sells for (its share of
  its BOQ item, or of the part of the rates that recovers preliminaries). Unit costs and amounts are financial data.
- **Pool estimates are unchanged.** An indirect cost pool estimate sends nothing new to the costing service, so its
  calculation (every digit of its exact selling rates included), its saved versions and its handover (flat WBS lines,
  the "Allocated site indirects" budget line on every one) are exactly as before; a test holds the figures the
  calculation gave before itemised preliminaries existed. New studies choose itemised preliminaries on the form.
- **Versions and audit** (critique 50). The preliminaries lines, the mode and the duration are in every saved study
  version and in the approved snapshot handover reads; version comparisons list preliminaries added, removed and
  changed, and a version's added, removed and changed counts include them; the lines are audited like BOQ lines and
  lock with the approved study; a revision copies them with their link to the priced item. A priced item that lines
  recover through cannot be deleted (alone or by a save of the study) until they are recovered another way.
- **Handover** (critique 48). With itemised preliminaries the project's WBS gets a section "Preliminaries & site
  establishment" (code PRELIMS, in every installed language): a summary line with one line per heading for the
  lines spread into rates (PRELIMS.03 Site establishment and so on), each with a budget line per preliminaries line
  (quantity × months at the unit cost, of its cost type), and the client's priced preliminaries items, whose WBS
  lines sit in the section with their own budget lines. Their contract lines therefore share WBS lines with the cost
  facts charged to them, which preliminaries recovery and reimbursable billing (M2, M6) need. No site indirects are
  spread over the measured lines: their budget is their direct cost. All of these lines are flagged preliminaries,
  and the heading lines are left out of physical progress (no schedule measures them; the dashboard and portfolio
  weigh the measured lines and the priced items). The client's BOQ groups (bills or sections) are kept (design
  2.3): each becomes a summary line over the lines handed over under it, and each contract line keeps its group's
  name as its BOQ section. A group whose items are all priced preliminaries items, which sit in the preliminaries
  section, makes none. The approved study keeps exact selling rates (a priced item of 264,750 over 18 months sells
  at 16,179.1666... a month with 10% overhead); contract lines hold six decimals, so handover and contract
  activation compare the study's quantities, rates and award costs at the precision each contract-line field holds
  (before, a rate that did not divide refused the handover, for a pool's spread indirects too).
- **Summary lines** (critique 52). The preliminaries section is a summary line (a draft line without budget may be
  marked one): it holds no budget of its own, it is never released (release its lines; releasing several at once
  skips it) and nothing is charged to it: the ledger refuses a fact on it, except a reversal of a fact recorded
  before it was one. Its figures (revised budget, committed, received, actual, forecast and the breakdown by cost
  type) are the totals of the lines under it at any depth. The cost report (CVR) lists the lines that carry cost,
  each with its parent line to group by, and no row for a summary line that holds nothing; the set-up
  checklist and the project journey count the lines that carry cost as released. Lines that have sub-lines from an
  Excel or schedule (P6) import are not summary lines: they keep their own budget and cost, as before.
- **Old projects stay as they are** (critique 51). Released WBS lines keep their parent and budget, so handed-over
  projects keep "Allocated site indirects" on every line and no section; the reports take both: a pool project's
  preliminaries are its budget lines of that cost type, an itemised one's are its preliminaries section.
- **Cost types on preliminaries lines** (critique 29). A preliminaries WBS line wins over the product category, and
  what is issued, requisitioned or ordered onto it takes a cost type that line budgets, so its budget and its costs
  meet by cost type: the product's own cost type when the line budgets it (hoarding as material beside the cabins
  of site establishment), else the line's only budgeted type (a crane hire on a mechanical plant line budgeted as
  equipment), else preliminaries (a line without a breakdown, or one that budgets several other types). Plant
  bookings and timesheets keep their own types (equipment or the machine category's, labour), which the
  estimator's cost types for plant and staff meet. A cost type a person chose on a requisition or order line stays;
  one a preliminaries line gave stays too if the line then moves to another WBS line, so correct it there.
- **Site material on preliminaries** (critique 54). A material request, or a request for several materials, on a
  preliminaries WBS line needs no building or zone (hoarding, cabins, temporary services serve the whole site), and
  no BOQ item unless the line carries one: on the line of a client's priced preliminaries item the request names
  that item (filled in when the line carries only that one), so its cost reaches the item (critique 48).
  Everywhere else both stay required.
- **AI review.** A summary line is never released, charged or forecast itself: the review treats it as steady and
  does not report it as a draft line with cost or without a forecast; the lines under it are reviewed themselves.
- **Not yet:** a pool handover stays flat (no groups kept), as before; contract measurement methods, mobilisation
  plans and preliminaries recovery reports are M2, M3 and M6. Postings are refused on summary lines only: lines
  with sub-lines from an Excel or schedule import keep their own budget and cost, as before (critique 52 read
  narrowly, for the integrator or owner to confirm).

### S11 — Contract measurement methods (built 1 November, plan M2)

- **How each contract item is measured** (design 2.3). A contract item (`jakh.project.contract.line`) is measured one
  of five ways: remeasured (the default, and every item that existed before: the QS measures it), lump sum by
  milestones, time-related, % complete or reimbursable. An item also carries its preliminaries charge (fixed,
  time-related or removal, taken from its preliminaries WBS line), whether it is a mobilisation item (set for items on
  a mobilisation WBS line), a start date and a duration in months for time-related items, and a markup for
  reimbursable ones (financial data). The QS sets them with the contract's other terms through "Measurement" on each
  BOQ line, before Finance approves the contract; from then on they are fixed like the rest of the BOQ. Finance
  approval checks them: a lump sum's milestones total 100%, a time-related item has its start date and duration
  (unless the contract follows progress), a reimbursable item has a rate, and only lump sums have milestones. A
  client's priced time-related preliminaries item takes its duration from the study at handover; the QS chooses how
  it is measured.
- **What certificates propose.** Preparing a certificate proposes the cumulative quantity of every item that is not
  remeasured, with how it was proposed (in words, without amounts, markups or how far cost runs past the value:
  those are financial data, in the proposed value), and "Propose quantities" proposes them again while the
  certificate is a draft (after a milestone is confirmed, or the date changed); remeasured items keep what the QS
  entered. A lump sum proposes the share of its milestones achieved by the certificate date; a time-related item the
  months from its start date to the end of the certificate date over its duration (calendar months, the month under
  way by its days), or, where the contract says its time-related items follow progress, the accepted physical
  progress of the lines a schedule measures (the dashboard's measure, without preliminaries lines and without the
  lines whose items of the contract are all paid by time or by cost, such as the item's own, which no schedule
  measures); % complete the accepted schedule progress of its WBS line; a reimbursable item its actual cost to the
  certificate date plus its markup, over its rate, rounded down to the six decimals a quantity holds so the client is
  never billed above cost plus markup. Its actual cost is the posted actual cost facts naming it, and those on its WBS
  line naming no item when it is the only item of an active contract there (a client's priced preliminaries item has
  its own WBS line, critique 48; a contract still in Finance configuration changes nothing); head-office overhead
  allocated to the project is never billed. The QS can still change every quantity, within the existing checks.
- **Never past the contract quantity** (critique 49). A certificate cannot pass the contract quantity
  (`services.certificate_amounts`), so a proposal stops there and the item is flagged "Needs a variation": a
  reimbursable item whose cost and markup pass its value, a time-related item past its duration (an extension of
  time extends it only through a variation), until approved owner variations adding to the item (certified through
  their own certificate lines) cover what it passes. The certificate lists such items and says so in its history at
  submission and approval. A proposal never goes below what was certified before: a reduction goes through a
  variation or a credit, as before.
- **Plant on reimbursable items is billed at client rates** (critique 49). Internal rate cards gain an optional
  client rate and client standby rate (Finance, financial data, approved with the card). Plant the company owns or
  leases reaches a reimbursable item at internal cost rates, which are never billed: it is billed at the client rate
  of the card its charge was priced with, which each charge keeps (the booking's card, frozen at allocation; for
  returnable items, their category's card in force on the charge's first day), so retiring that card or approving
  another later re-prices nothing already charged. A charge is billed by its own quantity, so a credit lowers the
  bill, and without markup; Finance's own correction of a charge's feed is billed in proportion to the cost it
  corrects. A charge whose card has no client rate (or prices another basis), a cost Finance set for a whole
  booking, one-off tool charges and plant feeds from before monthly charges are left out, and the proposal says
  how many.
- **Milestones** (`jakh.contract.line.milestone`). Set in Finance configuration by the QS, Finance or a Director (name
  and share of the item); the project manager, the QS or a Director confirms one achieved with its date (not in the
  future) and evidence (its own attachments, not files of another record, and a note), whose files are then locked
  like a submitted site receipt's; a confirmation can be reopened by the project manager or a Director until a
  certificate certifies it, but not while a submitted certificate dated on or after its day waits for approval (return
  the certificate for correction first). A certificate's approval certifies the milestones its quantity bills: those
  certified before count first, then each one achieved by its date, in order, while the billed share covers it. It
  records that certificate and its date, and the milestone no longer changes; one confirmed after the certificate was
  prepared, or left out by the QS, stays achieved for a later certificate. A milestone deleted in Finance
  configuration takes its evidence with it. Every confirmation, reopening and certification is audited and noted on
  the contract. Rights: read with the contract (financial roles, engineers on their projects, auditors); project
  managers confirm; read-only users change nothing. No menu: the milestones are reached from the contract's BOQ
  ("Measurement", then "Confirm achieved milestones").
- **Mobilisation cap.** A contract may cap mobilisation (Finance policy, a share of the revised contract value; zero
  is no cap). While its final account is not approved, a certificate whose mobilisation items are certified above
  the cap shows the warning with its figures (financial data) and notes it in its history at submission and
  approval without them, since everyone who reads the certificate (site engineers too) reads its history. It does
  not block the certificate.
- **Existing contracts** keep "Remeasured" on every item, so their certificates propose nothing new; the contract's
  time-related items follow months elapsed by default. No data migration.
- **Not yet:** the contract BOQ Excel sheet does not carry the measurement columns; a client rate is one per rate card,
  not per contract; time-related items following progress use the physical progress of the project's measured
  lines, not a progress measure of their own; a quantity holds six decimals, so a reimbursable item's certified
  amount can sit just below its cost plus markup; the preliminaries recovery reports (M6) come later, and
  mobilisation plans arrive in S12 below.

### S12 — Mobilisation templates and plans (built 1 November, plan M3)

- **Templates** (`jakh.mobilisation.template`, Projects & Budgets › Mobilisation › Mobilisation templates). A
  template lists, for a kind of project, the tasks before and while a site is set up (pre-mobilisation, site
  establishment, readiness, demobilisation), each with the team that does it, whether it needs evidence and how it
  completes, and the items the site needs (an equipment category or type, an item lent to projects, or a product
  bought for the site, with quantity, preliminaries heading, fixed, time-related or removal charge, months and
  preferred source). Two are seeded for every company, in English and Arabic: "Villa / low-rise" and
  "Multi-storey" (which adds a tower crane, a hoist and light towers). Tasks naming a Dubai permit or authority
  (Dubai Municipality, DEWA, Dubai Civil Defence) come from secondary sources and are marked "verify with the
  authority"; the form says so. Directors keep templates; project managers, planners, Finance, commercial staff
  and the plant team read them.
- **Plans** (`jakh.mobilisation.plan`, Mobilisation › Mobilisation plans; the project form's Mobilisation
  button; the set-up checklist). One plan per project at a time (rejected and cancelled ones aside), numbered
  MOB-. The project manager, a planner or a Director prepares it: mobilisation date, months on site
  (demobilisation date from them), client contract, template ("Load the template" copies its tasks and items in
  every installed language). Each item is charged to the project's preliminaries WBS line of its heading where
  the project has a preliminaries section (design 2.6; plan M1), else to the plan's WBS line, may name the
  client's BOQ item that recovers it, and carries an estimated internal cost (per unit and month for
  time-related items; financial data, which the plant team never sees, decision 2). Every item needs its
  estimated unit cost before the plan is submitted, since that cost decides whether Finance reviews the plan. An
  item's months stop at the plan's, in its dates, its estimated cost and its requisition alike. A machine also
  says who operates it (no operator, our operator, the supplier's) and who fuels it; its request line takes both,
  so a crane hired from the plan is not priced dry (the seeded tower crane and hoist: our operator, no fuel).
- **Approval** (design 2.5; binding sequence 44). The plan's own approval is a Construction Director's. The
  recommended rules, loaded with a company's first plan when it has none (critique 14): up to 250,000 of
  estimated internal cost, the project manager reviews (a new step condition skips this when the project
  manager prepared the plan, so they are not asked to review their own work), then a Director approves; above
  it, Finance reviews between them. The rules are named "Mobilisation plans" and "Mobilisation plans with
  Finance review": the engine posts the rule's name in the plan's history, which the plant team reads, so the
  names carry no amount. Where rules exist and none applies, a Director who did not submit the plan approves it.
  Approval, return and rejection are audited.
- **Create requests** (critique 55). On an approved plan the project's manager or a Director raises, with their
  own rights, in one step: one equipment and tool request for the machines and items lent to projects, raised
  from the plan (origin "From a mobilisation plan", a server-only link) and submitted at once; its project
  manager review is skipped by its step condition, now "Not raised from an approved mobilisation plan, nor a
  low-value request for tools and items only", and what Fulfil raises for it counts as an approved need
  (critique 12). That holds only while it asks for what the plan approved: it goes from the plan straight to
  approval, where its lines cannot change, and once it is sent back to draft (its lines may then change) it
  loses the exemption (a server-only flag, cleared with a note and an audit event), so the project manager
  reviews it when it is submitted again and Fulfil treats it as any other request. Sourcing by the plant team
  and stores, the Director's capital step and the releasing project's consent on transfers still run. What is bought for the site (consumables, services such as fees and
  connections) becomes draft requisitions, one per WBS line, which procurement prices and submits under the
  usual rules (a time-related item is requisitioned for its quantity times its months); services never go
  through an equipment request, and permits are tasks. Removal items wait for demobilisation (M4, S14 below). Each item
  shows its progress (to request, requested, fulfilled, cancelled, at demobilisation) and the source chosen. The
  plan is then mobilising, and the project's manager or a Director marks it mobilised once its tasks are done
  or not applicable and its requested items fulfilled or cancelled. What a plan raised (its request and
  requisitions, and their lines) is cancelled on its own document, never deleted, so each item shows what
  became of it and the plan is never left waiting for an item that lost its request.
- **Tasks that complete themselves.** Site store created (the project's store), performance bond and advance
  payment guarantee recorded (an issued guarantee of that kind on the project's contract, active or later),
  advance invoiced (the advance on the contract invoiced) and project team assigned (applied on the set-up
  checklist, whether it was started for the project or from the won tender handed over to it) are done once the
  record exists; they cannot be marked by hand, only marked not applicable. Other
  tasks (insurance, permits, utilities, HSE plan, hoarding, induction) are marked done by the project manager, a
  planner, a Director or the team the task names (Finance for insurance, Quality / HSE for the HSE plan,
  induction and fire safety), with a file attached where the
  task needs evidence, the file being the task's own; permit and connection tasks also need the reference. Their
  evidence is then locked like a submitted site receipt's. The project manager or a Director marks a task not
  applicable with the reason in its note, or reopens a marked task. Every marking is audited and noted on the
  plan. A marked task is reopened before it is removed or the template is loaded again; an open task removed
  takes its evidence with it. Permits are not a register: the reference stays on the task until the permit and expiry register of
  roadmap phase 3 exists.
- **Set-up checklist and journey** (critique 53). The checklist gains a sixth step, "6. Mobilise", after
  "5. Review & activate", since an advance is invoiced only on an active contract: done once the plan is approved
  and its pre-mobilisation tasks are done or not applicable. The project journey shows Mobilisation after
  Contract. Projects that exist at the upgrade (jakh_workflow 20.0.2.6.0 marks them, a new column only) and
  projects a Director marks "No plan needed" show it as not applicable and count five steps, so their set-up
  progress stays at 100%; a plan raised for one of them later counts again. Only the upgrade and that button
  (audited) set the flag: nobody writes it on a project directly.
- **Rights.** Plans and items: Directors, project managers and planners prepare them (only a Director deletes a draft
  plan); Finance, commercial staff, the plant team, Quality / HSE and auditors read them, on projects they may
  read. Tasks: Finance, commercial staff, the plant team and Quality / HSE give the evidence of the tasks their
  team does. Read-only users change nothing. Projects & Budgets › Mobilisation is in the project manager,
  planner, commercial manager, project accountant, plant manager and Quality & HSE officer workspaces; Directors
  see it as every menu.
- **Not yet:** advance recovery thresholds and guarantee alerts (M5); (demobilisation from the plan, closeout
  guards and salvage-credit returns came with S14 below); mobilisation reports M01 to M04 (M6; catalogue entries stay "later"); a
  plan built from the estimate's itemised preliminaries lines (the template is the source today); the permit
  and expiry register (roadmap phase 3).

### S13 — Operators, plant reports and the plant role centre (built 1 November, plan E7)

- **Operators on bookings.** A booking says who works its machine: no operator, our operator or the supplier's
  (wet hire). Our operator is an employee (an agency's operator is recorded as an employee of type contractor,
  with their certificates); the booking may also name the labour crew booking that costs the operator's time, since
  an operator is labour and never inside the machine's rate. Equipment requests carry the operator the plant team
  names when it sources a machine (and may still name or change until the line is fulfilled, in the line's own
  dialog: "Source or name the operator" on the request's lines, since the plant team and stores read the request
  and write its lines), transfers between sites carry the releasing booking's operator unless a line names another
  (changeable on the transfer's form while it waits for consent, is approved or is in transit; arrival checks it
  again), and dry hire-ins carry the operator named on the hire-in or its request; wet hire is the supplier's
  operator.
- **Lifting equipment needs a certified operator (owner decision 14, critique 38).** A type or category marked
  "Lifting equipment" (seeded for Lifting and material handling and for Lifting gear; the upgrade marks both) is
  booked only when our operator holds each operator licence its type and category name (hr_skills skills,
  usually of a certification type), valid from the booking's first day to its last, or when the supplier's operator
  works a unit the company does not own or lease under wet hire. A certificate renewed in hr_skills is a new row:
  rows of one licence that meet or overlap count as one span, so an operator whose renewal starts the day after the
  old certificate ends is valid across it; a day without a certificate is not. A lifting machine that needs licences
  is never booked without an operator, and a lifting machine the company owns or leases, or hires dry (its hire-in
  leaves the operator out), is never booked with "the supplier's operator", whether or not its licences are set up.
  Every path that allocates checks it:
  allocating by hand, Fulfil of a request (the sourcing step checks it first, for each unit or for the type hired),
  a transfer (at the last consent and again on arrival) and a hire-in put on hire. Another operator named on an
  allocated booking is checked from that day and audited. For other plant a missing or lapsed licence is a
  warning in the booking's history. The licences are the company's to set up (Employees: skills of a
  certification type; then the category form): until a lifting machine type names one, its bookings cannot be
  checked for certificates, so each booking says so in its history and the plant role centre lists those types
  ("Lifting equipment types naming no operator licence"); the seeded lifting categories name none, so decision 14
  blocks nothing until the plant team sets them. Lifting machines are heavy or light plant and vehicles; lifting
  gear (a registered tool) has no operator, so its category names none and is not listed.
- **Inspections (critique 38).** Lifting equipment records the day its third-party inspection is valid until (on
  the machine's Capabilities tab); a booking running past it is refused. The date is optional: the inspection
  and permit register of roadmap Phase 3 will hold the certificates and make them required. The plant role centre
  lists inspections lapsing within 30 days.
- **Fuel inside the rate (critique 42).** When a booking's rate card includes fuel, stores issue the machine's
  fuel (Inventory › Operations › Fuel issued to plant, numbered FUEL-) from a store to the plant-repairs
  consumption location of slice 3: one valued stock move, no project or WBS line, no ledger fact. The issue names
  the project the machine was booked to, for information. Fuel a project pays for (a rate card without fuel) stays
  on the site material request, so the issue is refused then; hired-in and borrowed machines are fuelled under
  their hire terms and refused too. Only products of the seeded Fuel and lubricants category (or its children) are
  issued, from the yard or a company store, never from a project's site store or returnable items on site, and the
  issue's stock move keeps its link (Q06 counts those moves as fuel). Stores, the plant team, Finance, Directors and
  auditors read the issues, on projects they may read, since an issue names the project the machine was booked to,
  which the where-is withholds from others; the machine's "Fuel issued" tab follows the same rights. People with
  financial data read the cost.
- **Client-caused standby and claims (critique 46)** was finished in S06: a diary line's client-caused standby is
  linked to its claim, or the project manager gets a to-do. Plant utilisation shows those hours apart.
- **Reports (Plant & Equipment › Analysis; design 3.4).**
  - Q03 Labour & plant allocation (the bookings plan) shows the operator in its list and calendar.
  - Q05 Plant utilisation and idle (`jakh.plant.utilisation`): each machine line of an approved site diary, with
    worked hours and idle hours by cause (no work, breakdown, standby, client). Utilisation is worked hours over the
    hours the diaries record, summed before dividing, so a category weighs each machine by its hours; days no
    approved diary covers are not counted. Hours only: the plant team, Directors, project managers and planners
    (their projects), Finance and auditors read it, and its menu shows to each of them.
  - Q06 Plant recovery vs ownership cost (`jakh.plant.recovery`): per machine and month, the internal hire Finance
    accepted (in the month it posted, corrections included) against the posted depreciation of its fixed asset,
    the repair parts issued to its maintenance requests (less returns) and its fuel inside the rate. It reads those
    documents, not the plant cost centre's analytic lines, so entries from before the cost centre count too.
    Months are the company's local months. Over (under) recovery is shown for owned plant only: a leased unit's
    lease payments (decision 12) and a hired-in unit's hire are billed on purchase orders that name no machine, so
    they are not in its ownership cost, and its net is left empty ("Ownership cost complete" is off) rather than
    shown as all recovered; the "Owned plant" filter keeps the comparable rows. Finance, Directors and auditors
    only; never the plant team or project managers (decision 2, critique 17).
  - Q07 Plant cost by machine: the project-control ledger's commitments, receipts and actual costs that name a
    machine (facts from 31 October 2026), by machine and project, for people with financial data on the projects
    they may read.
  - Q09 Tool and returnable custody (`jakh.plant.custody`): per project and item lent to it, what is on site, what
    came and went on transfers, what was lost or damaged (write-offs Finance approved), and the day it is due back:
    item lines of transfers now carry "Due back by" (from the request line's last day when a request raised them).
    Returns are not matched to receipts, so the loans still on site are taken to be the latest receipts that make
    up the quantity there now; the earliest of their "Due back by" days is when the items are due, and receipts
    without one (every transfer before this slice) set none. Items still on site after it are overdue. The plant
    team, stores, Directors, Finance and auditors see every project; project managers and planners their own.
  - C07 Internal recharge and transfer log (`jakh.plant.recharge.log`): per project, every internal hire charge
    Finance did not reject (machines and items) with its status, what moved in and out on transfers (on the
    company's local days), and the haulage it paid for. Charges Finance accepted are, per project, the ledger's
    internal hire cost (as the CVR counts it); those waiting for Finance are not yet, and the filters tell them
    apart. Amounts are for people with financial data; the plant team sees quantities and dates.
  - The catalogue's C07, Q05, Q06, Q07 and Q09 are built (status standard) under their menu names; Q01, Q02, Q03,
    Q04 and Q08 were built earlier. Migration jakh_resources 20.0.1.14.0 renews their stored Arabic.
- **Plant role centre.** Utilisation from approved site diaries over the last 30 days (a gauge), machines on hire
  (units of hire-ins with a machine type; items such as props hired are counted on their hire-in), hire-ins past
  their last day and requests waiting for the plant team's sourcing; reminders for those, for lifting inspections
  lapsing within 30 days and for lifting machine types naming no operator licence; shortcuts to the plant reports
  under their menu names. Internal hire charged (charges Finance accepted, by the day they posted, as the ledger
  counts them) and hired-in plant received show only to people with financial data (decision 2).
- **Workspaces.** Plant & Equipment › Analysis was already in the plant manager, project manager and planner
  workspaces; planners also see custody; project accountants see utilisation, recovery, cost by machine and the
  log; storekeepers and inventory managers see custody; Fuel issued to plant is under Inventory, in the stores
  workspaces. Each report's menu shows to the roles its access rows let read it.
- **Not yet:** a booking or request that names an agency operator who is not an employee; one operator booked on
  two machines at once is not refused; utilisation against the working calendar rather than recorded diary hours;
  a plant spreadsheet dashboard (R4, D3); the inspection register itself (Phase 3); lease and hire payments per
  machine in Q06 (their orders name no machine); a hand-registered hired-in unit with no hire-in is taken as wet
  hire when its booking names the supplier's operator.

### S14 — Salvage credit, demobilisation and closeout (built 1 November, plan M4)

- **Salvage credit on material returns (owner decision 9; design 2.3).** A reusable bought for one project
  (hoarding panels, formwork) is issued to it and charged in full. Where Finance sets the company's policy (Purchase
  settings › Material returns › "Salvage credit on material returns", Finance only, off by default), a material
  return may credit the project "At assessed value" instead of "At issue cost": it says the share of the issue cost
  the items are still worth ("Value recovered (%)", above 0 and at most 100) and, in its assessment, their condition
  and how that was judged. The project manager approves the return as before; then Finance approves the salvage
  credit (Finance & Accounting › Accounting › Salvage credits, or the return's own button), never anyone who set its
  value or assessment (creating the return or editing its draft: "Value set by"), submitted it, approved it or decided
  a step of its approval route (critique 4); managed read-only users neither approve nor reject it. When the return is
  approved, each member of Finance who may approve its credit gets a to-do, closed once one of them decides. Until
  Finance approves, the store cannot take the items back and nothing is credited. After it, the native return move is valued at that share of its issue's value, so its stock journal, the
  store's stock value (average and FIFO cost; a standard-cost product's own valuation stays at its standard price, as
  for any receipt in this engine) and the project's credit in the ledger all carry the assessed value; the rest of
  the issue cost stays with the project. The credit nets against its issue's cost type and source. Finance may
  reject the value instead: the return is rejected ("Not credited"), and a new one is raised at issue cost or assessed again. Each
  step is audited; the return's history names the share, never the amount, since stores read it. People with
  financial data see the issue cost of the quantity and the credit; Finance now reads material returns and the site
  demand behind them.
- **What is still on a site** (`project._jakh_open_on_site`, jakh_operations, jakh_resources and jakh_workflow): the
  site store's stock (its internal locations, less the items lent to any project and the plant yard), the items lent
  to the project (its returnable items on site), bookings still allocated or in
  draft, hire-ins not closed or cancelled (the bookings of their hired units go with them: the off-hire ends them),
  transfers from or to the project not received or cancelled, and the demobilisation tasks of an approved
  mobilisation plan still to do. Read as superuser, in words with quantities and statuses, never amounts.
- **A site store is one project's own.** A project's "Site store" is never another project's (stores two older
  projects already share stay until one leaves), never the warehouse of the plant yard (nor is the yard chosen inside
  a site store), and is changed or cleared only once it holds nothing, so stock is never left in a store no project
  answers for. Nothing is scrapped from a site store or a project's returnable items: stock bought for a project is
  charged to it only when issued, so what was used up or wasted is issued to its WBS line on a material request (the
  project carries its cost), and lent items lost or damaged are written off as such.
- **Final closure (design 2.3 closeout row).** A final account is approved and closed only when that list is empty:
  the refusal names what is left ("Clear the site before final closure: Returnable items on site: 30 Units of
  scaffold tube; Transfer TRF-0004: In transit; ..."), the first eight and how many more. Allocated bookings were
  refused before with a general message; they are named now.
- **Start demobilisation (design 2.4).** On a mobilising or mobilised plan, the project's manager or a Director
  starts demobilisation: the plan lists the site's bookings, hire-ins, returnable items and store stock as
  demobilisation lines (Plan › Demobilisation tab; `jakh.demobilisation.line`, written by the server only), and
  raises its removal items: machines and items lent to projects on one equipment and tool request needed from that
  day for their months (a month when none), whose need the plan's approvers approved; products bought on draft
  requisitions needed that day; a removal item naming no product (transport back to the yard) is noted in the
  plan's history for procurement or the return transfer's haulage order. Each line follows its records: a booking is
  done once completed or cancelled (a machine's transfer dispatch completes it), under way while a transfer from the
  project lists its machine; a hire-in is under way once its off-hire is requested and done once closed; items and
  stock are done when none is left there, items under way while a transfer takes them. "Prepare the return
  transfer" (the plant team, the project's manager or a Director, with their own rights) raises one draft transfer
  back to the yard for the machines still booked and the items no transfer holds yet (by serial or lot number where
  tracked), with the haulage charged to this project (decision 8); it may be pointed at another project before it is
  sent for consent. It lists each machine once (a machine booked to the project twice is one line) and is the plan's
  company's, whichever company the caller works in. Hired units go back to their supplier at the off-hire, not to the
  yard; labour crews' bookings are completed by the project manager; store stock is moved to the yard or another store,
  or returned to its supplier, by stores with native stock operations, and what was used up or wasted is charged to
  the project: "Charge to the project" on its line opens a material request for the quantity left, from its store
  (project managers, Directors and procurement raise it; it is approved and issued as any material request). "Check
  the site again" lists what turned up since. Listing and preparing the transfer lock the plan, so two people at once
  never list a thing twice. The plan is demobilised once the site is cleared
  (the closure list above, its demobilisation tasks included) and its removal items are not still waiting.
- **Plan states.** Demobilising and Demobilised follow Mobilised; both count as approved for the set-up checklist and
  for requests raised from the plan.
- **Rights.** No ACL widened for plant or stores. Demobilisation lines are read by the plan's readers (Directors,
  project managers, planners, Finance and auditors all of them; the plant team all but labour crews' bookings, as it
  reads plant bookings only; commercial staff and Quality / HSE, who read neither bookings nor hire-ins, the lines of
  items and store stock only) and written by the server only. The salvage credits menu is Finance's (project accountants through Finance & Accounting) and
  auditors'.
- **Not yet:** a store-stock line does not raise the stock move for stores (they use native operations); demobilising
  a project with no mobilisation plan has no demobilisation list, though final closure still checks its site; removal
  machines and items raised at demobilisation start from the day it starts, not from the plan's demobilisation date;
  salvage credit is per return, with no list of reusables expected back.

### S15 — Exports and month-end history (built 1 November, plan R3)

- **CVR exports (C01).** The CVR form gains "Export XLSX" and "Print PDF". Both recalculate the CVR rows
  (`_calculation_rows`) under the reader's own rights: one sheet "CVR" with every WBS line (forecast source, original
  and revised budget, commitments, received exposure, actual cost, forecast final cost and to complete, revised,
  certified and billed revenue, forecast margin, planned and earned value, CPI and SPI) and a project total row; the
  PDF (company layout, governed renderer) shows the columns that fit A4 landscape. Its title is the report's one name,
  "Project cost & forecast (CVR)". Arabic workbooks and pages run right to left. The XLSX writer of
  `construction_reporting.py` now writes any number of sheets (`_sections_workbook`); the single-sheet exports use it.
- **Month-end cost history (C05) by cost type, in a table of its own (critique 60).** Each snapshot drafted or
  refreshed from now on records its cost by cost type in `jakh.cost.snapshot.type` (revised budget, committed,
  received, actual, certified and billed, with the change since the month before), on the CVR's basis: each WBS
  budget split by its budget lines, the rest "Not by cost type", and the ledger facts to the month end by the cost
  type each carries (a requisition released before 31 October takes its commitment's, as in C02). The rows total the
  snapshot's WBS lines and the CVR at that date (tested). The WBS lines keep their grain and nothing is backfilled:
  snapshots approved before have no cost-type rows, and the first month drafted after them is marked "Trend starts
  here", with no movement by cost type of its own. Cost-type rows are written only with their snapshot and are
  locked by its approval, even for the server. The snapshot's totals are now stored, so the history lists, pivots
  and charts them by month; the history list totals only the month's movements, never balances to date across months.
  Monthly cost movement merged into Month-end cost history: its menu is gone, and a snapshot's "Movement by WBS line"
  and "Movement by cost type" buttons open the project's months. A snapshot exports its movement by WBS line, cost by
  type, WIP schedule and earned value as one XLSX (kept apart from the snapshot's own attachments, for the person
  exporting) and one PDF. Projects keep their "Take month-end cost snapshot" action (Directors, Finance and project
  managers) for a month the monthly run missed, such as a project whose WBS came after the run.
- **WIP schedule (K10; Reports › Commercial & cash).** Each snapshot records the project's contract value (original
  plus approved owner variations, as the CVR shows it), its percent complete cost to cost (actual cost ÷ the CVR's
  forecast final cost, at most 100%; recorded as the snapshot's "Forecast final cost", while its WBS lines keep their
  own forecast at completion), the revenue earned (contract value × percent complete), billing to date (posted billed
  revenue), over-billing and under-billing, the estimated margin (the CVR's forecast margin) and earned margin, and
  the revenue earned this month (not counted in the month a trend starts). Where the forecast passes the contract
  value, the estimated margin is the whole expected loss and the earned margin to date only its share so far; the
  schedule says so. Locked with the month's approval. The list opens on approved months grouped by month end, so its
  group totals add up projects at one month end; its only grand total, like the pivot's one measure, is the revenue
  earned in the month. "Export WIP schedule" and "Print WIP schedule" give the selected months (one company) as one
  XLSX and one PDF, totalled in full for one month end and, over several months, for the revenue earned in each month
  only (a project's balances to date are never added month to month). It is a management schedule from the
  project-control ledger, not a statutory revenue measurement. Finance, Directors and auditors reach the menu.
- **Earned value and S-curve (C06; Reports › Project cost & forecast).** Each snapshot also records planned and earned
  value (the latest accepted schedule progress of each WBS line at the month end), CPI and SPI. `jakh.earned.value`
  turns them, with actual cost, into three series a month, cumulative, so one line chart of a project draws its
  S-curve. Project managers, planners, Finance, Directors and auditors reach it; amounts are financial data.
- **Month-end project pack.** From an approved snapshot ("Prepare month-end pack") or from Month-end cost history ›
  "Month-end pack" (choose a project and a month), Directors, Finance and project managers prepare one XLSX workbook
  and one PDF of the month, both attached to that approved snapshot (which links the latest; earlier packs are kept
  with it, restricted the same way): the CVR at the month end, the month's movement by WBS line, cost by type, WIP schedule, earned
  value, commitments, receipts and actual cost by supplier, variations dated to the month end (omissions negative,
  as stored), the approved project cash flow for six months (the pack's month and the five after it), preliminaries
  recovery where the project has preliminaries WBS lines (certified and billed revenue against cost on those lines;
  preliminaries priced into measured rates are recovered elsewhere and are not counted), and the month's internal
  hire charges (jakh_resources: plant bookings, returnable items and tools, with Finance's decision; the total is
  what Finance accepted, the part in actual cost, and charges waiting or rejected are listed only). A draft month is
  refused. The pack reports the month as approved: each snapshot records, with its other figures, the CVR rows and
  the ledger by supplier at the month end, locked by its approval, and the CVR, supplier and preliminaries sheets
  come from them. A fact dated in the month and recorded after the approval therefore changes no sheet of that
  month's pack (it shows in the next month's movement). Variations, the cash flow ahead and the plant charges are
  shown as they stand when the pack is prepared, and say so. A month approved before snapshots recorded their CVR is
  recalculated when its pack is prepared, with a note. Each section is read with the preparer's own rights; one
  their role cannot open is named and left out. The files hang on two restricted fields of the snapshot, so only
  Directors, Finance, project managers and auditors (who may open every section) list or download them: the
  snapshot's other readers (planners, estimators, procurement and commercial staff) neither see nor download them.
  Managed read-only users prepare nothing. Preparing it is audited and noted on the snapshot.
- **Rights.** Cost-type rows and the earned-value report are read by people with financial data and auditors, on
  projects they may read; nobody writes them. The plant team reads none of it (decision 2). The four PDFs print
  through the governed renderer only.
- **Catalogue.** C01 and C05 export XLSX and PDF; C06 and K10 are built and listed.
- **Not yet:** the CVR is still one project at a time, without cost type and source columns or a comparison with the
  previous month and the estimate; scheduled delivery of packs (R5); the preliminaries section is not the full M03
  preliminaries recovery report (M6, built in S16 below); the WIP schedule has no separate column for a loss provision.

### S16 — Advance thresholds, guarantee alerts and the mobilisation and preliminaries reports (built 1 November, plans M5 and M6)

- **Advance recovery thresholds (M5).** The client contract's finance policy gains "Recovery starts at (%)" and
  "Recovered in full by (%)", shares of the original contract value (the BOQ at award). Recovery runs at the recovery
  rate on the part of the certified gross above the start point, and the certificate that takes the certified gross to
  the end point recovers what is left of the advance, as far as its period gross allows after retention and other
  deductions (the rest at the next certificate), contract-specific. Both empty, the default, every certificate recovers at the
  rate exactly as before (tested on the same certificates against the old formula); existing contracts take no
  thresholds. They are finance policy: set in draft, frozen once Finance approves the contract, which refuses a start
  point without a rate or an end point, or an end point without the advance account and ceiling. The calculation stays
  in the pure `services.certificate_amounts`; certificate approval and the AI review's dry run pass the contract's
  thresholds (`_jakh_recovery_terms`). An advance not received still authorises no recovery.
- **Advance payment guarantees name their advance.** An issued advance payment guarantee has "Advance payment": Finance
  or a Director links it, also once the guarantee is live (audited). The advance shows what approved certificates
  recovered from it (a contract's recovery is shared over its advances, oldest first) and what is not yet recovered,
  and lists its guarantees; the guarantee shows its advance not yet recovered (what it may be reduced to) and by how
  much it can be reduced. A guarantee that names no advance counts its contract's advances together, and data quality
  (Z09) lists it so Finance links it. 28 days before a live advance guarantee expires while its advance is not fully
  recovered, the daily guarantee run gives its responsible person a to-do and notes it on the guarantee (percentages
  only), once per expiry date: an extension by the bank resets it. The guarantee form warns too, and the CFO's and the
  commercial role centres count such guarantees.
- **Advance recovery and guarantee balance (K05; Commercial › Analysis).** One row per advance (approved or invoiced, or
  waiting for approval) with whether the client paid it, what was recovered and what is outstanding, its live guarantees'
  cover and first expiry, what the cover may be reduced by and a status (recovered, covered, expiring within 28 days,
  cover below the outstanding advance, no live guarantee); plus one row per live advance guarantee that names no
  advance, so totals by contract hold both. List, graph and pivot; Finance, Directors, commercial staff and auditors;
  amounts are financial data. The CFO's and the commercial role centres link it under its menu name.
- **Preliminaries recovery (M03; Reports › Project cost & forecast).** What preliminaries cost against what the client
  was certified and billed for them, by project, WBS line, preliminaries heading, charge (fixed, time-related, removal)
  and month, over the cost analysis dataset (C02), so it adds up to the CVR and the project-control ledger (tested on
  the ledger's facts, the certificate's revenue and the CVR). A preliminaries WBS line holding the client's priced
  preliminaries item (critique 48) is certified against its cost ("Certified less cost"); a heading line whose
  preliminaries are priced into the rates shows its cost only; and on projects whose estimate kept an indirect cost
  pool, older ones among them (critique 51), the "Allocated site indirects" budget lines and preliminaries-typed costs
  of every WBS line are listed as spread over the BOQ, cost only. Pivot, list and graph; "Export XLSX" writes the rows
  selected (or all those the reader sees) by project and WBS line to a one-off workbook. People with financial data
  and auditors read it; quantity surveyors reach it without the Reports area.
- **Mobilisation status (M01), Mobilisation assets by source and cost (M02) and Demobilisation returns, off-hire and
  write-offs (M04)**, in Projects & Budgets › Mobilisation:
  - M01: the mobilisation plans (not rejected or cancelled) as a board by status, with progress, tasks to do and items
    not fulfilled; and as a list.
  - M02 (`jakh.mobilisation.asset`): each plan item with its kind, heading, charge, source (as the plant team or stores
    sourced its request; bought for the site; or not sourced yet, with the plan's preferred source beside it), progress
    and estimated internal cost (the plan's estimate; financial data only, so the plant team sees quantities). What the
    raised documents committed is in the cost reports by cost source.
  - M04 (`jakh.demobilisation.return`): what left each project on transfers (machines, and items by serial or lot
    number, to another project or the yard), the hire-ins taken off hire and the items written off as lost or damaged
    (waiting for approval or charged), on the company's local days, marked when it happened once the project's
    demobilisation had started. Quantities only: stores read it beside project managers, the plant team, planners,
    Finance, Directors and auditors; storekeepers and inventory managers reach it in their workspace.
- **Catalogue.** K05, M01, M02, M03 and M04 are built and listed, with their measures and conventions; their names,
  purposes and audiences are unchanged, so no Arabic migration was needed.
- **Not yet:** mobilisation and preliminaries dashboard tiles (R4); M02 does not show what the documents raised from an
  item committed or cost (the cost reports do, by cost source); M04 does not include supplier returns or new issues charged to the project; internal site-store transfers out and completed material returns are now included; a
  guarantee is not reduced automatically (the bank amends it, and Finance records the amendment as today); the
  month-end pack's preliminaries section stays the simple one from the CVR rows.

## Decisions taken by default (the owner may change them)

1. A machine with an open breakdown cannot be allocated (refuse, not warn).
2. A service due by hours opens its preventive request automatically.
3. Repair parts cost stays with the machine, not the project using it at the time.
4. Depreciation is straight line, starting the month after acquisition, with no componentisation.

## Not in scope

IoT or telematics feeds, predictive failure models, insurance and third-party inspection
certificates (Phase 3's permit and expiry register). Hired-in plant and off-hire are now in scope
(owner decision 13, 31 October 2026) and built in S09 above; right-of-use accounting for leases is not
(no IFRS 16 claim). Borrowing plant or
tools from a sister company is out of version 1 (owner decision 17): it is another legal entity, which
needs intercompany invoices with 5% UAE VAT unless both companies are in one VAT group.


### S16 review fixes — 3 November 2026

Recovery is allocated oldest first only among invoiced, settled advances, matching the certificate recovery ceiling.
Unpaid/draft/reversed advances contribute no outstanding received advance. Cancelled advance links remain visible as
unlinked guarantees; alerts conservatively use the remaining contract advances until Finance corrects the link.
K05 opens without hiding unlinked or fully recovered guarantees. Z09's guarantee exceptions follow guarantee-reader
roles. Creation checks context defaults, audits new links and does not copy links; workflow transitions use an
in-process capability rather than a caller-forgeable Boolean. Overlapping linked guarantees show their combined
reduction figure, explicitly labelled as combined. The threshold formula remains the agreed contract-specific rule;
it is not represented as implementing a standard form of contract.

Preliminaries XLSX respects the active search domain when no rows are selected. M04 includes completed material
returns and internal stock sent outside the project's site store, without double-counting governed plant transfers.
It still excludes supplier returns and stock issues consumed on the project.

### S17 — Construction dashboards and in-app distribution (3 November 2026)

Six native spreadsheet templates are in the Construction group, with live pivots and an evaluation timestamp:
D1 executive portfolio (hourly summary; source refresh shown separately), D2 project cost control, D3 plant hours,
D4 stock quantities/reservations shared by procurement and stores, D5 certified/billed/actual commercial figures,
and D6 quality/HSE case counts. D4 does not pretend to be a procurement-spend dashboard; D5 does not represent
actual bank cash. Their detailed purchasing and cash-flow reports remain in the catalogue.

Every template is restricted to the selected legal entity and its currency, and normal model/project rules still
apply. No business values are embedded in JSON. Plant and stores receive quantity dashboards without new financial
rights. Project control has a project filter. Labels use the native spreadsheet `_t` mechanism and Arabic catalogue.
Customised workspaces keep their choices; the new dashboards join applicable default workspaces.

Schedules add previous-month approved project packs, current-month plant utilisation, preliminaries recovery and
portfolio snapshots. The owner keeps their own output; each active recipient selected by access preset receives a
separate calculation under their own current company/project/model/field permissions in My Work → My scheduled
reports. Delivery is in-app only; no email is sent. Existing CVR/cash schedules retain their export path. New types
are readable in-app snapshots; they do not claim new scheduled PDF/XLSX generation. Project packs require an approved
previous month-end snapshot. A denied recipient receives no financial snapshot. Repeat delivery of the same run to
the same person is idempotent. Source refresh timestamps remain visible in portfolio rows; its scheduled output is
not a historical reconstruction at the scheduled date.

Report usage counts (Z07) remain LATER, as permitted by the brief. New sales demonstrations also include six plant examples: an excavator, a rate card submitted by the Director and approved by Finance, a draft equipment request, a draft yard-to-site transfer, a draft mobilisation plan and a hire-in created through its normally approved and confirmed purchase order. They were validated together on the fictional rehearsal company and rolled back. Existing demo manifests do not rerun these examples.
The demo seed now blocks outbound connections throughout its transaction and suppresses upstream automatic company
enrichment. Existing demo manifests remain idempotent; no retained practice data is reseeded.

This is source development, not deployment. r15 remains pinned to its recorded release commit, and the live service
was not changed. Prepare and rehearse a separately identified release before promoting any of this newer source.
