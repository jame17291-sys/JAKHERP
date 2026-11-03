<!-- Historical Claude design recovered from its recorded file reads on 3 November 2026. Owner decisions and current repository instructions take precedence over historical commands and paths. -->
# JAKH ERP design: plant and tools on site, mobilisation, and reports

This is a gap analysis and buildable design based on reading the code only. Nothing was edited or run, and no database was touched. Paths are relative to `<WORKSPACE>/erp/addons` unless shown in full.

Before any functional slice below, read `operations/pending-review/README.md` and reconcile commit `4bb0fe6`, as the workspace CLAUDE.md requires.

## 0. Facts checked in code for this design (beyond the map)

1. **Ledger already takes an explicit cost type.** `jakh.project.control.entry._record(..., cost_type=None)` (jakh_operations/models/project_control.py:90-142) infers the cost type only when none is passed. New sources can pass it directly. Only the `stock.move` rule (line 229, always `material`) needs to change.
2. **Direct purchase-order lines get no receipt or bill cost.** Receipt facts (`StockMove._action_done`, about line 838) and supplier-bill `actual_cost` facts (`AccountMove._post`, about line 810) both filter on `purchase_line_id.jakh_request_line_id`. Direct WBS lines only get commitments (`cost_control.py` `_jakh_sync_direct_commitment`). Hire-in and mobilisation purchases depend on this, so it is fixed first and proven with a native test.
3. **Equipment already has a stock location.** `stock_maintenance` is installed (deploy/runtime-modules.json, 145 modules). It gives `maintenance.equipment.location_id` (an internal `stock.location`), which can drive "where is this machine" with no new location field.
4. **What else is installed:**
   - `mrp` is not installed, so Odoo kit bills of materials are unavailable. Mobilisation kits must be JAKH template lines.
   - `hr_skills` is installed, so operator licences can be checked against employee skills.
   - `board` is not installed.
5. **Approval engine limits** (jakh_core/models/approvals.py):
   - A step's approver is a group, named people or the project's manager.
   - One rule applies per document.
   - There are no step conditions, no "another project's manager" approver, and no check that runs before a step is approved.
   - Bindings are in jakh_operations/models/approval_bindings.py (purchase request sequence 10 … material request 40, material return 41).
6. **Area pages already group sub-menus.** The area landing page (`jakh_core/static/src/home.js:87-118`) shows each child menu of an area as a card listing its links. Grouping Reports into sub-menus, and adding an "Analysis" sub-menu to each area, needs no JavaScript change.
7. **Menu duplicates found:**
   - `jakh_operations.menu_plant_register` and `jakh_operations.menu_site_resources` both open `action_site_resources`.
   - `jakh_operations.menu_schedule_progress` is defined twice.
   - The Reports area holds 20 JAKH report menus, plus `jakh_core.menu_journals` and Saved Dashboards.
8. **WBS hierarchy is unused.** `jakh.wbs.parent_id` exists (jakh_core/models/foundation.py:70), but handover never sets it.
9. **Missing fields on two models:**
   - Contract lines (commercial.py:104-112) have no measurement method.
   - Site diary equipment lines (site_controls.py:320-325) are free text: name, count, hours, idle hours.
10. **Project Managers hold `group_financial`.** Anything a PM must not set, such as internal rates, has to be gated by `group_finance`.

---

## 1. Plant, equipment and tools on site

### 1.1 Where standard practice differs from the owner's wording

- **Request what is needed, not a specific machine.** The engineer asks for a category and type, specification, quantity, dates and operator need. The plant or stores team then picks the actual unit, which lets idle units on other projects be used instead.
- **One request document for every route.** The route is chosen after a fixed internal-first check, in this order:
  1. site store
  2. main yard store
  3. idle owned units on other projects (transfer)
  4. borrow
  5. hire
  6. lease
  7. buy

  The request records why each internal option was rejected before anything is hired, leased or bought.
- **"Approved by multiple parties" becomes staged approval, not a long serial chain.**
  - Need (the PM), then sourcing (plant or stores), then consent from the releasing site (transfers only), then the Director (capital purchases or leases only).
  - Money approval for external routes stays on the purchase requisition, which already has amount bands. The same spending is never approved twice.
- **"Cost shifts from this site to that site" becomes "cost follows location from the transfer date on".** Site A keeps the charges for its days; site B is charged from arrival; past charges never move. Transport is a direct cost, by default to the receiving project.
- **The operator is labour.** Their time is costed through timesheets or a crew booking linked to the machine, never inside the machine rate. Under wet hire, the operator is on the supplier's invoice.
- **Owned plant is charged at a governed internal rate.** Finance approves it, it has effective dates, and it is set per category with optional per-unit overrides. The PM no longer types the rate. Repairs and depreciation stay with the machine (PLANT.md decision 3) and reach projects through the rate.
- **Small tools are not each costed individually.**
  - Consumables are charged when issued.
  - Low-value quantity tools get a one-off assignment charge or a labour burden.
  - Returnable bulk items (scaffold, props, fence panels) and unique tools are charged by quantity × days.
- **Leases over 12 months are right-of-use assets in finance.** Version 1 handles a lease as a hire with a lease flag and lists it for finance. No IFRS 16 compliance is claimed.
- **Idle time is split by cause.** Idle time caused by lack of work is not charged to the project; the plant cost centre absorbs it. Standby caused by the client or the job is charged at a separate standby rate.

### 1.2 What exists today and stays

- **Machine records:** the plant register (`jakh.site.resource`, one entry per machine) and its link to `maintenance.equipment`.
- **Bookings** (`jakh.resource.assignment`), with:
  - the release check on the WBS line
  - the 100% capacity check across all projects
  - the breakdown and scrap block
- **Actual cost path:** actual feeds go to finance for acceptance, then a journal (Dr expense with project analytic / Cr clearing), then an `actual_cost` fact.
- **Existing plant slices:** hour meters with servicing, spare parts, fixed assets and depreciation, and native Fleet.
- **Purchasing:** project requisitions (pricing, budget check, commitments, release to a PO, receipt into the site store), purchase agreements and landed costs.
- **Stores:** site stores, material requests, issues and returns.
- **Approval engine, project-control ledger and cost types.**
- **Labour costing** from timesheets.

### 1.3 Changes to existing models

| Model / file | Change |
|---|---|
| `jakh.project.control.entry` (jakh_operations/models/project_control.py) | Add `cost_source` (readonly, indexed). Values: `internal_hire`, `hire_in`, `lease`, `borrowed`, `stock_issue`, `purchase`, `transport`, `labour`, `subcontract`, `loss`, `overhead`, `other`.<br>Add `equipment_id` (`maintenance.equipment`, readonly, indexed, optional).<br>`_record()` gains `cost_source=None` and `equipment=None`, inferred from the source when not passed.<br>The upgrade migration backfills `cost_source` on existing rows: plant feed → `internal_hire`, labour feed → `labour`, `stock.move` → `stock_issue`, requisition or PO line → `purchase` (or `hire_in` when the line's cost type is equipment and it is a service), subcontract → `subcontract`, allocation → `overhead`. It sets only the new columns; amounts and dates are untouched.<br>Change `_jakh_infer_cost_type` for `stock.move` to use the product category's `jakh_cost_type` (falling back to `material`). For actual feeds, use the feed's new `cost_type` when set. |
| `jakh_core/models/budget_lines.py` | Add a `COST_SOURCES` constant next to `COST_TYPES`. |
| `product.category` (jakh_operations/models/cost_control.py) | Add `jakh_cost_type`, and `jakh_tracking_class`: `consumable`, `quantity_tool`, `returnable`, `serialised`, `service`. `product_cost_type()` reads the category first and the product type second. |
| `maintenance.equipment.category` (jakh_resources/models/plant.py) | Add `jakh_parent_id` (two levels: category › type), `jakh_tracking_class` (`heavy_plant`, `light_plant`, `unique_tool`, `temporary_facility`, `vehicle`, `instrument`) and `jakh_cost_type` (equipment, or preliminaries for temporary facilities).<br>Add `jakh_skill_ids` (`hr.skill`, the operator licence required) and finance-only default accounts `jakh_expense_account_id` and `jakh_recovery_account_id`. |
| `maintenance.equipment` | Add `jakh_project_id`, stored and computed: `location_id` → its warehouse → the project whose `jakh_warehouse_id` it is.<br>Add `jakh_status`, computed: available in yard, on project, in transit, down for repair, idle (no diary hours for 7 days while booked), hired-in, scrapped.<br>Add `jakh_ownership` (related) and `jakh_expected_return`.<br>Custody to a person uses the native hr_maintenance employee assignment. |
| `jakh.site.resource` (jakh_operations/models/resource_workflow.py) | Add `ownership`: owned, leased, hired_in, borrowed, client_free_issue, subcontractor. Add `owner_partner_id` (for units the company does not own) and `hire_order_id`.<br>Keep `hourly_rate` as a "unit rate override", written only by `group_finance`; `group_financial` keeps read.<br>Hired-in and borrowed entries default to a zero internal rate, so their cost is not counted twice.<br>Plant engineers may create plant register entries only for hired-in or borrowed units.<br>Remove the duplicate menu `menu_site_resources`, or re-point it to labour crews only (`kind = labour`). |
| `jakh.resource.assignment` | Add `request_line_id`, `transfer_in_id` and `transfer_out_id`.<br>Add `rate_id` plus a snapshot frozen at allocation: `rate_basis` (hour/day/week/month), `unit_rate`, `standby_rate`, `minimum_quantity`. Add `planned_quantity` (computed from period, capacity and basis).<br>Add `operator_mode` (none, own, supplier) with `operator_assignment_id` (a labour-crew booking) or `operator_employee_id`. Add `charge_ids`.<br>`action_approve` records a `commitment` fact (planned quantity × rate; cost type from the category; `cost_source=internal_hire`; `equipment_id`) after a WBS budget check. Extract that check from `PurchaseOrderLine._jakh_check_budget` into a shared helper.<br>Cancelling, or closing early, records a negative commitment change (same pattern as `_jakh_sync_direct_commitment`).<br>`actual_cost` becomes the sum of accepted charges. Only `group_finance` can override it, with a reason.<br>`action_prepare_actual` prepares the final period's charge.<br>A new server method `_jakh_close_at(dt, reason)` may shorten an allocated booking; only transfer, off-hire and breakdown flows call it, and it is audited.<br>`require_role` also allows `group_plant` to allocate bookings created from an approved request. |
| `jakh.project.actual.feed` (execution_controls.py) | Add `cost_type`, set from the equipment or product category. External id `charge:<id>`. |
| `jakh.purchase.request.line` (jakh_operations/models/procurement.py) | Add `jakh_acquisition`: buy, hire, lease, borrow fee, service.<br>Add hire fields: `hire_rate_basis`, `hire_from`, `hire_to`, `minimum_hire_quantity`, `operator_included` (wet hire), `fuel_by`.<br>Add `equipment_request_line_id` and `capex` (boolean, computed against the company's `jakh_capex_threshold`).<br>The default cost type comes from the product category (for example plant hire → equipment, not subcontract). |
| `jakh.site.diary.equipment` (site_controls.py) | Add `resource_id`, `assignment_id`, `operator_employee_id`, `worked_hours`, `idle_hours`, `standby_hours` and `idle_cause` (no work, weather, breakdown, waiting, client-caused). Keep the free-text `name` for unregistered items, with a warning. |
| `stock.location` and stores (stores.py) | Add `jakh_returnable_on_site` and `jakh_project_id`. `action_jakh_create_store` also creates the project's "Returnable items on site" internal location; it stays company stock, with no expense.<br>`jakh.material.request` refuses products whose category class is `returnable` or `serialised`; those are loaned, not issued. |
| Approval engine (jakh_core/models/approvals.py) | `jakh.approval.step`:<br>- New approver kind `document`, with `role_code`.<br>- New optional `condition_code`.<br>- `require_all` also applies to document roles.<br>Mixin hooks, with no effect unless a document defines them:<br>- `_jakh_approval_role_users(code)` returns who approves a document-role step.<br>- `_jakh_approval_step_applies(code)` decides whether a conditional step runs (default yes).<br>- `_jakh_approval_check_step(step)` runs before a step is approved (default no-op).<br>The engine skips a step that does not apply, or a document role that resolves to nobody, and writes the skip to the approval history. If every step is skipped, it approves at once. |

### 1.4 New models (jakh_resources, which depends on jakh_operations, maintenance, fleet and purchase_requisition)

**`jakh.equipment.rate` (internal rate card)**
- **Fields:**
  - `company_id`
  - Exactly one of `category_id` (equipment category) or `product_category_id` (returnable or quantity tools); `resource_id` is an optional per-unit override.
  - Rate terms: `basis` (hour/day/week/month), `unit_rate`, `standby_rate`, `minimum_quantity`, `includes_fuel`
  - Effective dates: `date_from`, `date_to`
  - Information-only cost breakdown: ownership, depreciation, repairs, insurance, fuel
  - `state` (draft, approved, retired) and `approved_by`
- **Constraint:** no two approved rates overlap for the same key.
- **Approval:** an engine binding (sequence 47), approved by Finance.
- **Rights:** `group_finance` full; `group_plant` creates drafts; `group_financial` reads; everyone else has no access.
- **Menu:** Plant & Equipment › Set-up › Internal rate cards.
- **Rate lookup:** the most specific approved rate on the allocation date (unit, then type, then category). It is frozen on the booking.

**`jakh.equipment.request` and `.line` (equipment and tool request)**
- **Header fields:**
  - `name` (sequence `EQR/`), `company_id`, `project_id`, default `wbs_id`, `requested_by`, `required_date`
  - `delivery_location_id` (`jakh.project.location`)
  - `origin` (site, mobilisation, demobilisation) and `mobilisation_plan_id`
  - `reason`, `urgency`
  - `state`: draft → to_approve → approved → fulfilling → done; also returned, rejected, cancelled
  - `estimated_internal_cost` and `estimated_external_cost` (computed, `group_financial`)
- **Line fields:**
  - What is needed: `equipment_category_id` (category or type) or `product_id` (tool or stock item); `kind`, computed from the class; `specification`, `quantity`, `uom`
  - When and how: `date_from`, `date_to`, `rate_basis`, `operator_mode` (none, own, supplier), `fuel_by` (company, supplier, not applicable)
  - Cost dimensions: `wbs_id`, `contract_line_id` (optional on a preliminaries WBS line), `location_id`, `discipline_id`
  - Source: `source` (site store, yard store, own fleet, transfer, borrow, hire, lease, purchase), `source_resource_ids`, `source_project_id`, `source_location_id`
  - `rejected_internal_reason`, required when the source is hire, lease or purchase
  - `availability_snapshot` (HTML, frozen when the sourcing step is approved)
  - `estimated_rate`, `estimated_cost`
  - Fulfilment links: `assignment_ids`, `transfer_line_ids`, `loan_picking_id`, `purchase_request_line_id`, `hire_order_id`; plus `line_state`
- **Availability (`_jakh_availability()`, run as superuser, limited to the company):**
  - For a category: candidate units in the category and its types, with current project or location, end of current booking, free-from date, open breakdown and idle flag.
  - For a product: stock on hand in the yard and in every site store, and quantities on loan at each project.
  - Who sees it: `group_plant`, `group_storekeeper` and the approvers of a pending step see it live. The requester sees only "n internal candidates". Names of other projects are shown only to the plant and stores teams and the Director.
- **Rights:**
  - Site and Technical Engineers (`group_technical`) create and submit on their assigned projects (same record rule as `jakh.purchase.request`), as do PMs and the Director.
  - Plant and stores staff write the source fields while the request waits for approval.
  - Finance and auditors read.
- **Menus:** Plant & Equipment › Requests › Equipment & tool requests. Also a button on the project form and on the site diary.

**`jakh.resource.charge` (internal hire charge for one period)**
- **Fields:**
  - What is charged: either `assignment_id` (one unit) or `project_id` + `wbs_id` + `product_id` + `location_id` (returnable stock); plus `equipment_id`
  - Period: `period_start`, `period_end`, `basis`
  - `quantity`: diary worked hours for hourly units, calendar days for day, week or month units, or quantity × days for returnables
  - `standby_quantity`, `unit_rate`, `standby_rate`, `amount`, `cost_type`
  - `state` (draft, prepared, accepted, cancelled) and `feed_id`
- **Uniqueness:** one charge per assignment (or per location and product) and `period_start`.
- **Returnables:** quantity × days is computed from the opening balance plus dated, completed `stock.move` rows on the project's returnable location. No daily snapshot table is needed.
- **Process:**
  1. A month-end scheduled run, or the "Prepare internal hire charges" button (`group_plant`), creates the charges.
  2. Preparing a charge creates a verified plant feed.
  3. Finance accepts the feed, using the existing journal and fact path.
- **Minimum charge:** applied on the final period.

**`jakh.equipment.transfer` and `.line` (transfer between sites, or to and from the yard)**
- **Fields:**
  - `name` (`TRF/`), `from_project_id` / `to_project_id` (empty means the yard), `from_location_id` / `to_location_id`, `request_id`
  - Dates: `planned_date`, then `dispatched_at` and `received_at` (both time-stamped)
  - Transport: `transport_mode` (own vehicle booking, haulier PO, supplier delivers); `transport_purchase_line_id` or `transport_assignment_id`; `transport_charge_to` (default: the receiving project inbound, the releasing project when returning to the yard)
  - Condition out and in, with attachments
  - `state`: draft → to_approve → approved → in_transit → received; also cancelled
- **Lines:** `equipment_id`, or `product_id` + quantity for returnables; `assignment_out_id`, `assignment_in_id`, `picking_id`.
- **On dispatch:**
  - Close A's booking at `dispatched_at`, prepare its final charge, and release A's unused commitment.
  - For returnables, a picking from A's returnable location.
  - The unit's location becomes a transit location.
- **On receipt:**
  - Allocate B's booking from `received_at`, which records B's commitment.
  - The location becomes B's site store location.
  - Returnables arrive in B's returnable location.
- **Approval:**
  - None when the transfer comes from an approved request, because consent was already given.
  - A standalone transfer goes through an engine binding (sequence 43): releasing PM (document role), receiving PM (document role), Plant & Equipment Manager.
- **In-transit days** are not charged to either project by default (owner decision).

**`jakh.hire.order` (hired-in unit, with on-hire and off-hire)**
- **Fields:**
  - `name` (`HIRE/`), `project_id`, `wbs_id`, `request_line_id`, `purchase_line_id`, `partner_id`
  - `resource_id`: a plant register entry created with ownership `hired_in` and a zero rate, so the unit can be booked, entered on diaries and located
  - Terms: `wet`, `fuel_by`, `rate_basis`, `unit_rate` (from the PO line), `minimum_quantity`
  - Hire dates: `on_hire_at`, `off_hire_requested_at`, `off_hire_reference`, `collected_at`
  - `state`: draft → on_hire → off_hire_requested → off_hired → closed; also cancelled
  - `accrued_amount`, `billed_amount`
- **Month-end accrual:** a `receipt` fact (received cost exposure, cost type `equipment`, `cost_source=hire_in`) for days on hire not yet billed. Each run records only the change since the last one.
- **Bills:** `actual_cost` through bill lines linked to the requisition (existing path).
- **Extending a hire:** a requisition amendment or PO quantity change, which adjusts the commitment.
- **Reminders:** a scheduled run gives the PM and the Plant & Equipment Manager a to-do when `hire_to` is passing or the off-hire was requested but the unit is not collected after N days.
- **Menu:** Plant & Equipment › Hire-ins.
- **Scope change:** PLANT.md currently lists hired-in off-hire as out of scope, so the plan document needs updating with the owner.

**Loss and damage of returnables**
- A "Write off lost or damaged" action on the custody list scraps the quantity from the project's returnable location to the project consumption location.
- This posts a valued stock journal and an `actual_cost` fact (category cost type, `cost_source=loss`).

**Seed data (noupdate, with Arabic):**
- Equipment categories and types, and product categories, as listed in 1.7.
- Equipment categories go in `jakh_resources/data/equipment_categories.xml`; product categories with their cost type and class go in `jakh_operations/data/product_categories.xml`.
- Finance sets the accounts on categories.

### 1.5 Approval chain for an equipment or tool request

The request is bound to the engine (sequence 42, jakh_resources/models/approval_bindings.py). The amount is the estimated cost. The recommended rule is seeded through `_jakh_recommended_rules`.

| Step | Approver | Condition | Before approving, the system checks |
|---|---|---|---|
| 1. Need, dates and budget | `project_manager` | Skipped when the request came from an approved mobilisation plan | WBS line released; dates within contract |
| 2. Sourcing | Document role `sourcing_team`: `group_plant` users for plant and temporary-facility lines; `group_storekeeper` users for tool and stock lines | Always | Every line has a source; hire, lease and buy lines have a reason for rejecting internal options; transfer lines name the units and the releasing project; the availability snapshot is frozen |
| 3. Releasing site consent | Document role `releasing_pm` (managers of the source projects), each must approve | Only with transfer lines | — |
| 4. Capital purchase or lease | `group_manager` (Construction Director) | Only for a purchase above the company capex threshold, or a lease | — |

After the final step, the request is approved and plant or stores run **Fulfil**:
- **Owned plant:** bookings are created and allocated by the plant team.
- **Transfers:** transfer documents are created.
- **Yard or store tools:** loan pickings to the project's returnable location, or material issues for consumables.
- **Hire, lease, purchase or borrow fee:** purchase requisitions are created and pre-filled. They then follow the existing requisition rule: Procurement prices, then PM, then Finance by amount band. Money is approved once, there.

The engine already blocks the submitter from approving their own request. If a PM raises their own request, step 1 needs a fallback to the Director; verify how the engine resolves this today.

### 1.6 How cost reaches the project-control ledger

| Route | Fulfilment document | Commitment | Exposure | Actual cost | Cost type | `cost_source` |
|---|---|---|---|---|---|---|
| Own fleet, or transferred in | Booking (allocated) | Planned quantity × frozen rate, at allocation; change recorded on cancel or early close | — | Monthly charge → feed → finance accepts → Dr project expense (analytic) / Cr category recovery account | From the equipment category (equipment; temporary facility → preliminaries) | `internal_hire` |
| Returnable items (scaffold, props, fence panels, quantity tools on loan) | Loan picking from the yard to the project's returnable location (stays company stock) | Optional: estimated quantity × days × rate | — | Monthly quantity × days charge → feed | From the product category | `internal_hire` |
| Consumables (blades, plywood used once, signage film) | Material request issue (existing) | Requisition commitment if purchased | Receipt | Issue fact at stock value | From the product category (no longer always material) | `stock_issue` |
| Hire-in (dry or wet) | Requisition → PO → hire order | Requisition approval: rate × planned period + transport | Month-end accrual of days on hire | Supplier bill lines | Equipment | `hire_in` |
| Purchase below the capex threshold | Requisition → PO → receipt into site store | Yes | Receipt | Issue, or expense bill | Category | `purchase` |
| Capital purchase | Requisition (Director step) → PO → bill to an asset account → `jakh.fixed.asset` + equipment | None on the project | — | None directly; charged later by internal hire | — | — |
| Lease of 12 months or less, or low value | As hire-in, with a lease flag | As hire | As hire | As hire | Equipment | `lease` |
| Lease over 12 months | Version 1: as hire, plus finance listing. Later: right-of-use asset, then internal hire | — | — | — | — | `lease` |
| Borrowed (client, joint-venture partner, sister company, subcontractor) | Plant register entry with ownership borrowed; zero or agreed rate; PO if a fee is paid | Fee, if any | — | Fee bill | Equipment | `borrowed` |
| Transport for a transfer or mobilisation | Haulier PO, or a booking of the company's own vehicle | Yes | — | Bill, or internal hire | Equipment (preliminaries when the move is site establishment) | `transport` |
| Operator (dry hire or owned plant) | Timesheet on the WBS line → labour charge (existing), linked on the booking | — | — | Labour feed | Labour | `labour` |
| Repairs, depreciation, fuel inside the rate | Stay on the machine | — | — | Not posted to the project; recovered through the rate | — | — |

On transfer, history never moves. The transfer record links A's closed booking with its released commitment, B's new booking with its new commitment, and the transport line. The internal recharge and transfer log (report C07) reads these links.

### 1.7 Category tree to seed

Each level-1 category has types under it. Rates sit at category level, with type or unit overrides.

| Level-1 category | Class | Cost type |
|---|---|---|
| Earthmoving and excavation (excavators, backhoes, loaders, skid steers, dozers, graders, dumpers, breakers) | Heavy plant | Equipment |
| Compaction and paving (rollers, plate compactors, rammers, pavers) | Heavy or light plant | Equipment |
| Lifting and material handling (mobile, crawler and tower cranes; boom trucks; telehandlers; forklifts; hoists) | Heavy plant | Equipment |
| Lifting gear (slings, shackles, chain hoists; inspection needed) | Unique tool | Equipment |
| Powered access (scissor lifts, booms, mast lifts) | Light plant | Equipment |
| Scaffolding and non-powered access (system and tube scaffold, towers, ladders) | Returnable (ladders: unique tool) | Equipment |
| Formwork, props and shoring (system panels, props, table forms) | Returnable | Equipment |
| Formwork plywood and timber | Consumable | Material |
| Concrete and masonry equipment (mixers, pumps, vibrators, power floats, saws, core drills, rebar cutters and benders) | Light plant or unique tool | Equipment |
| Power, air and lighting (generators, distribution boards, cables, compressors, light towers, fuel tanks) | Light plant | Equipment |
| Pumps and dewatering | Light plant | Equipment |
| Climate control for work (spot coolers, fans, dehumidifiers) | Light plant | Equipment |
| Trench safety and road plates | Returnable | Equipment |
| Power and hand tools (drills, grinders, saws, nailers, welding sets, torque tools) | Unique or quantity tool | Equipment |
| Survey and test instruments (total stations, GNSS, levels, lasers, cable locators, meters) | Instrument (calibration) | Equipment |
| Temporary facilities (offices and cabins, containers, welfare and toilet units, guard huts, water tanks) | Temporary facility | Preliminaries |
| Hoarding, fencing, gates and barriers (panels and barriers) | Returnable | Preliminaries |
| Plywood hoarding and signboards | Consumable | Preliminaries |
| Temporary utilities (power, water, telecom connections) | Service | Preliminaries |
| Site vehicles and transport (pickups, labour buses, water tankers, fuel bowsers, low-beds) | Vehicle | Equipment |
| Safety and emergency (fall arrest, gas detectors, extinguishers, first aid) | Unique tool or consumable | Preliminaries |
| PPE | Consumable | Preliminaries |
| Cleaning and waste (skips, sweepers) | Service or light plant | Preliminaries |
| General consumables (discs, bits, fixings, tape, sealant) | Consumable | Material |
| Fuel and lubricants | Consumable | Material, or the plant cost centre when included in the rate |

### 1.8 Menus in the Plant & Equipment area (`jakh_operations.menu_area_plant`)

- **Requests:** Equipment & tool requests (new); Transfers between sites (new); Hire-ins (new).
- **Register:**
  - Equipment register and where-is: a new action on `maintenance.equipment` with location, project, status and ownership.
  - Plant register (`menu_plant_register`).
  - Tools and returnables on site: a new `stock.quant` action on returnable locations.
- **Bookings:** Bookings plan (`menu_resource_assignments`, plus a pivot view); Internal hire charges (new).
- **Maintenance; Fleet & Vehicles:** existing.
- **Set-up:** Internal rate cards (finance).
- **Analysis:** reports Q01–Q09 and C07 in the catalogue (section 3.4).

### 1.9 Reports affected

- **CVR:** gains cost-type and cost-source columns, so equipment cost is split into owned, hired, transport and so on.
- **New:** "Budget vs committed vs actual by cost type" (C02).
- **Plant reports Q01–Q10 and C07.**
- **Plant role centre** (jakh_resources/models/role_centre.py): adds KPIs for utilisation, units on hire with their cost this month, overdue off-hires, requests waiting for sourcing, and internal hire recovery. Shortcut labels change to match the catalogue names.

### 1.10 Build slices for plant and tools

Every slice ships with native tests on a new synthetic database, Arabic text, an upgrade path, and access tests per designation. None adds rights outside the reviewed designations.

- **E1 – Register.**
  - Seed the categories and types and add the category fields.
  - Add equipment project, status and ownership (computed from `location_id`), and the where-is list. Remove the duplicate `menu_site_resources`.
  - Tests:
    - moving equipment into a project store sets `jakh_project_id`
    - a scrapped unit shows as scrapped
    - a PM sees where-is only for their own projects
- **E2 – Rate cards and commitments.**
  - Add `jakh.equipment.rate` with its finance approval, the rate frozen on allocation, and commitment on allocation with the budget check.
  - `hourly_rate` and `actual_cost` become finance-only to write.
  - Tests:
    - a PM cannot change a rate or `actual_cost`
    - allocation records a commitment; cancelling records the negative change
    - an effective-dated rate change leaves existing bookings unchanged
- **E3 – Periodic charges and diary link.**
  - Add `jakh.resource.charge`, the monthly preparation run, day/week/month bases, standby, and diary hours as the hourly quantity.
  - Tests:
    - a 45-day booking at a monthly rate produces two charges
    - no-work idle is not charged
    - client-caused standby is charged at the standby rate
    - the facts carry `equipment_id`
- **E4 – Requests.**
  - Engine extensions (document role, step condition, check before a step), the request model, the availability panel, and fulfilment into bookings, loan pickings and requisitions.
  - Site engineers can raise requests.
  - Tests:
    - an engineer cannot see other projects' names
    - a hire line without a reason for rejecting internal options cannot pass the sourcing step
    - the transfer step appears only when there are transfer lines
- **E5 – Transfers and returnables.**
  - Transfer document, returnable locations, quantity × day charges, write-off for loss or damage.
  - Tests:
    - A is charged up to dispatch and B from receipt; A's facts are unchanged
    - transport lands on B
    - a material request refuses a returnable product
- **E6 – Hire-ins.**
  - Hire order, requisition hire fields, accrual receipt facts, off-hire reminders, hired register entry at zero rate.
  - Tests:
    - accrual is reversed once the bill arrives
    - a hired unit booked on a diary creates no internal charge
- **E7 – Operators and reports.**
  - Operator link and skill check (a warning, not a block); Q01–Q09; role-centre KPIs; plant spreadsheet dashboard.
- **E8 – Later.**
  - Rate suggested from depreciation plus repair parts per productive hour (PLANT.md slice 4b), with an over- and under-recovery report.
  - Leases as right-of-use assets (finance and auditor sign-off).
  - Fleet vehicles booked to projects through equipment.
  - Avoidable-rental report.

---

## 2. Mobilisation and preliminaries

### 2.1 Where standard practice differs from the owner's wording

- **"The cost goes to the client as is" is true only for reimbursable or cost-plus lines.**
  - On lump-sum or remeasured contracts, the client pays the priced preliminaries and mobilisation items by their own method (milestone, monthly, % complete), whatever the internal cost.
  - The system therefore shows, for each preliminaries item, the value certified against the internal cost (over or under recovery). For reimbursable lines, the certificate proposes cost (plus markup) from tagged cost facts.
- **Mobilisation is planned from a template for each project type.** The template has a checklist of permits, bonds, insurance, store, utilities and the advance, plus a list of site-establishment items.
  - Each item is sourced through the same equipment request as section 1, so the store, other projects, hire and buy are checked once, by one mechanism.
  - Odoo kit bills of materials are not used: `mrp` is not installed, and kits are not tracked assets.
- **Preliminaries get their own WBS section** (a parent with one child per heading). Their budget is no longer spread over every BOQ line, which today makes per-line variance and the per-line budget check misleading.
- **Each preliminaries line is fixed, time-related or removal.** The time-related monthly running cost then supports extension-of-time claims.
- **Reusable establishment assets are never fully expensed to the first project.**
  - Owned assets are charged monthly by internal hire.
  - Low-value reusables are loaned as returnables (quantity × days).
  - Optionally, an item is charged in full with a salvage credit when it comes back to the yard.
- **The advance payment is not mobilisation revenue.** It is a liability, recovered by deductions and secured by a guarantee; this already exists. Recovery thresholds and guarantee alerts are added.

### 2.2 What exists today and stays

- Estimate indirect pool, kept as a fallback for old estimates.
- Cost codes typed as preliminaries; budget lines with a cost type.
- Contracts and cumulative certificates.
- Advance and retention documents, recovery, and bank guarantees.
- Requisitions, the site store, material issues and returns, plant bookings, fixed assets, closeout guards.
- Project set-up checklist (`jakh_workflow/onboarding.py`) and the journey bar.

### 2.3 Changes to existing models

| Where | Change |
|---|---|
| `jakh.estimate` (jakh_estimate) | Add `duration_months` and `prelims_mode`: `itemised` (new) or `pool` (existing behaviour, the default for old estimates).<br>With itemised preliminaries, `indirect_amount` is computed as the sum of preliminaries lines recovered through rates. |
| New `jakh.estimate.prelim` (jakh_estimate) | Fields: `estimate_id`, `heading`, `name`, `charge_type` (fixed, time-related, removal), `quantity`, `uom` (item/month/week), `months` (default: duration), `unit_cost`, `cost_total`, `cost_type` (preliminaries; equipment for mechanical plant; labour for staff), `cost_code_id`, `equipment_category_id` / `product_id` (feeds the kit), `boq_line_uuid`, `sell_total`.<br>`heading` options follow NRM 9.1/9.2: employer's requirements, management and staff, site establishment, temporary services, security, safety and environment, control and protection, mechanical plant, temporary works, site records, completion, cleaning, fees and charges, site services, insurances and bonds, mobilisation, demobilisation.<br>`recovery`: `boq_item` (priced as a client preliminaries item) or `rates` (spread into rates). |
| Handover (`jakh_estimate/models/estimate.py` action_handover, `jakh_workflow/handover.py`) | Keep BOQ groups as parent WBS lines (set `parent_id`) and keep the section name on contract lines.<br>With itemised preliminaries:<br>- Create a parent WBS line "Preliminaries & site establishment" (`jakh_is_prelims`), with one child per heading carrying budget lines from the preliminaries lines.<br>- A `boq_item` preliminaries line ties to its client contract line.<br>- Do not create "Allocated site indirects" lines on every WBS line.<br>Pool mode stays unchanged. |
| `jakh.wbs` (jakh_core) | Add `jakh_is_prelims`, `prelims_charge_type`, and `jakh_exclude_from_progress` (used later by the WIP report). |
| `jakh.material.request` | `contract_line_id` becomes optional when `wbs_id.jakh_is_prelims`. |
| `jakh.project.contract.line` (jakh_operations/models/commercial.py) | Add `measurement_method`: remeasured (default), lump sum by milestones, time-related, % complete, reimbursable.<br>Add `prelims_charge_type`, `duration_months`, `start_date`, `reimbursable_markup_percent` and `milestone_ids`.<br>New `jakh.contract.line.milestone`: name, percent, achieved_on, evidence attachments, certified_on.<br>How the certificate proposes the cumulative quantity:<br>- Lump sum: sum of achieved milestone %.<br>- Time-related: months elapsed ÷ duration, or physical % when the contract option `time_related_basis = progress`.<br>- Reimbursable: approved actual-cost facts on that line × (1 + markup).<br>The QS can still edit, under the existing checks.<br>Contract `mobilisation_cap_percent`: a warning when certified mobilisation exceeds the cap before completion. |
| Advance (`closeout_workflow.py`, `services.py` certificate_amounts) | Add contract fields `recovery_start_percent` (default 0, which keeps today's behaviour) and `recovery_complete_percent`; recovery is applied between them.<br>Link `jakh.bank.guarantee` (kind advance) to the advance document. Show the outstanding balance as the guarantee's reducible amount. Alert 28 days before expiry when the advance is not yet fully recovered. |
| Onboarding (`jakh_workflow/onboarding.py`) | `STEPS` gains `mobilise` between `team` and `activate`. It is done when the mobilisation plan is approved and its pre-mobilisation tasks are done.<br>The journey bar (`journey.py`) gains a `mobilisation` stage after `contract`. |
| Closeout (`closeout_workflow.py`, final closure checks around lines 485-520) | Final closure is refused while any of these remain:<br>- stock in the project warehouse, including the returnable location<br>- open hire orders<br>- allocated bookings<br>- open transfers<br>- unfinished demobilisation tasks |
| `jakh.material.return` | Optional `valuation`: `issue_cost` (default) or `assessed`, with `recoverable_percent`, approved by Finance. This gives the salvage credit for reusables bought for a project and charged in full. |

### 2.4 New models (jakh_workflow; add `jakh_resources` to its depends, which creates no cycle)

**`jakh.mobilisation.template`**
- **Header:** name, company, project type tag, active.
- **Tasks** (`jakh.mobilisation.template.task`):
  - `stage`: pre-mobilisation, site establishment, readiness, demobilisation
  - `name`, `responsible_group_id`, `evidence_required`
  - `check_code`: site store created, performance bond, advance guarantee, insurance, advance invoiced, site-preparation permit, temporary-structure permit, utilities, team applied, HSE plan, none. Where possible these complete themselves from real records.
- **Items** (`jakh.mobilisation.template.item`): equipment category or product, quantity, preliminaries heading, charge type, months, preferred source.
- **Seeded templates:** "Villa / low-rise" and "Multi-storey". The Dubai permit tasks are marked "verify with the authority" because they come from secondary sources.

**`jakh.mobilisation.plan`** (one active plan per project)
- **Fields:**
  - `project_id`, `contract_id`, `template_id`
  - `mobilisation_date`, `demobilisation_date`, `duration_months`
  - `state`: draft → to_approve → approved → mobilising → mobilised → demobilising → closed
  - `task_ids` (`jakh.mobilisation.task`: status, done_by, done_on, attachments)
  - `item_ids` (`jakh.mobilisation.item`): category or product, quantity, preliminaries WBS, contract line, `request_line_id`, chosen source, status, estimated internal cost, client value from the contract line
  - `progress`
- **Approval:** engine binding (sequence 44): PM, then Construction Director, plus Finance above an amount band.
- **Actions:**
  - **"Create requests"** makes one `jakh.equipment.request` (origin mobilisation). Its PM need step is skipped by its condition; sourcing and the other steps still run.
  - **"Start demobilisation"** creates demobilisation lines from what is open on the project: bookings to transfer back, hire orders to off-hire, returnables to return, and site store stock to move or write off.
- **Menu:** Projects & Budgets › Mobilisation (plans, plus an analysis sub-menu). The set-up checklist button opens the same plan.

### 2.5 Approval chain for mobilisation

1. The plan is approved: PM → Director (→ Finance by value).
2. The generated equipment requests run with only sourcing, releasing-site consent and capex Director steps.
3. Their requisitions follow the normal amount-band rule.
4. Contract billing (milestones, certificates) uses the existing certificate approval.

### 2.6 How mobilisation cost reaches the ledger

- **Costs:** every mobilisation cost posts to the preliminaries child WBS line for its heading. Cost type follows the category or the preliminaries line (preliminaries, equipment, labour). `cost_source` comes from the route, as in the section 1.6 table.
- **Owned cabins, generators and fence panels:** internal hire, monthly.
- **Consumables:** issued at cost.
- **Purchased reusables:** two options.
  - Above the capex threshold: capitalised, then charged by internal hire.
  - Below it: treated as returnable stock, charged quantity × days. Alternatively, by policy, charged in full and credited at assessed value when returned.
- **Revenue:** `certified_revenue` and `billed_revenue` on the preliminaries contract lines (existing), according to each line's measurement method.
- **Reimbursable lines only:** the certificate proposes cost (plus markup).
- **Advance:** stays on the advance (liability) account and is excluded from preliminaries recovery.

### 2.7 Reports affected

- **New:** M01–M04, K05, and preliminaries recovery (M03).
- **CVR:** preliminaries appear as their own WBS section.
- **Budget vs committed vs actual by cost type (C02):** gains a preliminaries filter.
- **WIP (K10):** can exclude WBS lines flagged `jakh_exclude_from_progress` from cost-to-cost progress.

### 2.8 Build slices for mobilisation

- **M1 – Preliminaries WBS and estimate.**
  - Preliminaries build-up, `duration_months`, groups kept as parent WBS, preliminaries WBS section, and the material-request contract line made optional there.
  - Tests:
    - with itemised mode, handover creates the parent and child preliminaries WBS lines and no spread lines
    - pool mode gives identical output to today
- **M2 – Contract measurement methods.**
  - Milestones, time-related proposals, reimbursable proposals, mobilisation cap warning.
  - Tests:
    - each method's proposed quantity
    - the cap warning
- **M3 – Templates, plan and onboarding.**
  - Template, plan, approval, request generation (needs E4), onboarding step and journey stage.
  - Tests:
    - plan approval skips the PM step on the generated request
    - the store-created task completes itself
- **M4 – Reusables, demobilisation and closeout.**
  - Salvage-credit returns, demobilisation generation, closeout guards.
  - Test: final closure is refused while returnables remain on site.
- **M5 – Advance thresholds and guarantee alerts.**
  - Tests: recovery starts and ends at the thresholds, and default settings reproduce today's results.
- **M6 – Mobilisation and preliminaries reports, and the dashboard tiles.**

---

## 3. Reports

### 3.1 Diagnosis

The owner's concern is justified.

- **The Reports area is a flat list** of about 22 entries from four addons. It mixes reports with data-entry screens (Cost forecasts, Project cash forecasts) and configuration (Cash-flow accounting policies).
- **It contains duplicates:**
  - Quality/HSE Reporting is the same action as Site, Quality & HSE › Quality & HSE Actions.
  - Document Lifecycle Reporting near-duplicates Reviews & Turnaround.
  - The variation register duplicates Commercial › Variations.
  - Posted Ledger duplicates native Journal Entries.
- **Two neighbouring entries have almost the same name:** "Project cash forecasts" and "Project cash forecast".
- **The core reports are transient wizards.** CVR, BOQ and building cost, financial statements and project cash flow cannot be bookmarked, pinned or trended.
- **Many analysis screens show count-only defaults.**
- **Role-centre shortcut names differ from the menu names.**
- **Native app reports are not linked from JAKH Reports.**
- **There are no reports at all for plant, tools, hire or mobilisation.**
- **Dashboards are either fixed in code** (role centres) **or generic Odoo ones** (spreadsheet dashboards, read-only in Community).

### 3.2 Recommended structure: one definition, two ways in (hybrid)

1. **Operational analyses live in their module.** These are queues, registers, and pivots or graphs over one document type. Each area gets an "Analysis" sub-menu, which the area page shows as its own card. Users find them where they work, as Odoo, Procore, Dynamics and Vista all do.
2. **Management, cross-module and period reports live in a central Reports hub.** These include the CVR, WIP, cash flow, month-end history, portfolio, and preliminaries recovery. Their data comes from several modules, so they have no natural single home.
3. **The hub is also a catalogue of every report**, including module and native ones, grouped by subject. Each entry has its purpose, audience, display types and exports.
   - Module reports appear as links to the same action, never as copies.
   - This answers "make sure every single report is listed" without moving operational screens away from the people who use them.
4. **Role centres stay the personal summary.** Their shortcuts point at catalogue entries using the same names, and users can pin catalogue entries.
5. **Dashboards come in three layers:**
   - the existing role centres, plus pinned reports
   - `board` "My Dashboard" for personal pins of any list, pivot or graph over a persistent model
   - certified spreadsheet dashboards shipped as JSON, read-only and restricted to designations whose record rules can see all of their data

Why not a single Reports tab: users would leave their work to find queues, and the module and hub copies would drift apart.

Why not only per module: cross-module reports would have no home, and nobody could see the full list.

### 3.3 Mechanisms to build

**Report catalogue: `jakh.report.catalogue` (jakh_core)**
- **Fields:**
  - `code` (unique), `name` (translated)
  - `section`: executive, project cost, commercial, cash and finance, procurement, stores, plant, mobilisation, subcontracts, site and quality, people, tender, system
  - `purpose` (translated, one line), `audience` (translated), `group_ids`
  - `level`: project, company, or both
  - `home_menu_id`, and `action_ref` (an action XML id resolved when the hub loads)
  - `display` (list, pivot, graph, form, calendar, kanban, PDF, XLSX, dashboard), `exports`
  - `frequency`: live, daily, weekly, monthly
  - `owner_group_id`
  - `kpi_notes` (HTML: formulas, sign conventions, which direction is good)
  - `status`: standard, later, deprecated
  - `native` (true for Odoo reports), `sequence`
- **Data:** each module ships its own `data/report_catalogue.xml`.
- **Filtering:** `get_catalogue()` returns only entries whose groups the user holds and whose action the user can open, so there are no dead links.

**Hub page**
- `jakh_core.action_area_reports` becomes a client action `jakh_report_hub`, extending `JakhArea`.
- It has a search box, section cards, and per entry: name, purpose, audience, display icons, "Open", "Where it lives" (breadcrumb to its module), and "Pin".
- `jakh_core.menu_reports` keeps sub-menus by section, for the command palette and the menu, holding only the reports the hub owns.

**Pins: `jakh.report.pin`**
- Fields: user, catalogue entry, optional saved filter (`ir.filters`), sequence.
- Shown as a sixth role-centre section, "Pinned reports", using the existing `set_role_centre_layout`. It shows a live count for list-type actions.

**Persistent datasets** (only these are pinned or used in dashboards)
- **`jakh.project.cost.analysis`** (SQL view, jakh_operations)
  - One row per project × WBS × contract line × cost type × cost source × month.
  - Columns: budget (effective budget lines plus approved revisions), commitment, receipt, actual, certified revenue, billed revenue.
  - Amounts are restricted to `group_financial`, with `ir.rule` on the project matching the ledger.
  - Feeds C02, M03, Q07 and the dashboards.
- **`jakh.project.portfolio.summary`** (stored model, jakh_operations)
  - Refreshed by the existing hourly `cron_project_thresholds` using the same calculation as `jakh.construction.control.get_portfolio`.
  - Columns: revised budget, committed, actual, EAC, contract value, certified, billed, margin, fade, CPI, SPI, open alerts.
- **`jakh.cost.snapshot.line`, extended:** cost type dimension, certified and billed revenue, EAC, margin, CPI and SPI. This gives the period history for trends, fade and gain, earned value and WIP.
- **Transient reports** (CVR, BOQ and building cost, financial statements, project cash flow) stay as point-in-time analyses, reached from the catalogue. Their persistent twins above are what get pinned and charted.

**Install `board`**
- Add it to `deploy/runtime-modules.json`, record it as r4 was recorded, rebuild the lean image, and install it with `-i board` on upgrade.
- Through JAKH's reparenting it appears as Reports › Saved Dashboards › My Dashboard. Check the Arabic menu name.
- `jakh_branding` hides the Apps menu, so this must ship as a release.

**Certified spreadsheet dashboards** (JSON in `jakh_operations/data/dashboards/`, in a "Construction" dashboard group)

| Dashboard | Who can open it |
|---|---|
| D1 Executive portfolio | Director, CFO |
| D2 Project control (global filter: project) | Director, PM, QS, Finance |
| D3 Plant & equipment | Plant & Equipment Manager, Director |
| D4 Procurement & stores | Procurement, Inventory Manager |
| D5 Commercial & cash | Commercial Manager, CFO |
| D6 QHSE | QHSE, Director |

- Each is built only on persistent models and shows an "as of" refresh time.
- Grant each one only to designations whose record rules cover all of its data. Otherwise label it "your projects only".
- How Arabic labels work inside dashboard JSON must be verified before authoring.

**Exports**
- XLSX and company-branded PDF for the CVR and for month-end cost history. Reuse the XLSX writer in `construction_reporting.py` and the sandboxed `pdf_renderer.py`.
- **Month-end project pack:** a wizard taking project and period. It produces one multi-sheet XLSX and one PDF covering CVR, cost by type, commitments by supplier, variations, cash, preliminaries recovery and plant charges. The pack is attached to the approved snapshot.
- **Scheduled reports:** new types for project pack, plant utilisation, preliminaries recovery and portfolio, with recipients by designation. Delivery stays in the app; email remains Phase 4 and is not claimed.

**Naming**
- One name per report, used everywhere: menu, catalogue, role-centre shortcut and PDF title.
  - "Financial statements" replaces "Ledger, trial balance & aging".
  - "BOQ & building cost report" replaces "BOQ & building cost control" and "Construction control report".
  - "Project cash flow" replaces "Project cash forecast" and "Cash flow forecast".
  - "Schedule progress" replaces "P6 schedule progress" and "Progress updates".
  - "Unbilled certificates" replaces "Approved unbilled certificates" and "Unbilled work".
- A unit test checks that role-centre shortcut labels equal the catalogue names.

**Native analytic margins**
- Native Project › Reporting › Margins and Forecast Margins, and the project profitability panel, can disagree with the CVR.
- Hide them for non-finance designations, or relabel them "Analytic margin (not CVR)". Take the XML ids from engine-source `project` / `sale_project` before changing anything.

**Analysis views to write** (replacing count-only defaults): variations, forecasts, cash forecasts, schedule progress, actual feeds, subcontract service entries, change events, claims, payment certificates, cases graph, revisions, bookings, approval requests.

### 3.4 Complete report catalogue

Status key:
- **KEEP** – existing, stays where it is
- **CHANGE** – existing, needs enhancing
- **MOVE** – existing, relocates
- **MERGE** – combined into another entry
- **REMOVE** – deleted
- **LINK** – existing in a module or native app; catalogue entry only
- **BUILD** – new, in the slices
- **LATER** – after these slices

Menu XML ids are `jakh_operations.*` unless another module is shown.

**Executive and portfolio (hub)**

| Code | Report | Audience | Where it lives | Display | Status |
|---|---|---|---|---|---|
| E01 | Portfolio health | Director, CFO, PM (own projects) | Hub + dashboard | List, pivot, dashboard | CHANGE: today only the dashboard panel (`jakh_core.action_dashboard`, `get_portfolio`); BUILD `jakh.project.portfolio.summary` |
| E02 | Project exceptions | PM, Director | My Work (`jakh_core.menu_construction`) + card | List | MOVE `menu_project_threshold_alerts` |
| E03 | Executive dashboard | Director, CFO | Saved Dashboards | Spreadsheet | BUILD |
| E04 | Backlog and revenue forecast | Director, CFO | Hub | Pivot, graph | LATER |

**Project cost and forecast (hub)**

| Code | Report | Audience | Where it lives | Display | Status |
|---|---|---|---|---|---|
| C01 | Project cost & forecast (CVR) | PM, QS, Director, Finance, Planner, Auditor | Hub | Form, pivot, graph, XLSX, PDF | CHANGE `menu_project_control_report`: cost type and source, previous-period and estimate comparison, XLSX/PDF, several projects |
| C02 | Budget vs committed vs actual by cost type | PM, QS, Finance | Hub | Pivot, graph, list | MERGE `menu_budget_lines` + `menu_cost_by_type` into `jakh.project.cost.analysis`; budget lines stay a data screen under WBS & Budgets |
| C03 | Cost ledger detail (by supplier, source, machine) | Finance, QS | Hub | Pivot, list | MERGE `menu_commitments_by_supplier` into the ledger action as saved favourites |
| C04 | BOQ & building cost report | PM, QS, Planner | Hub | Form, pivot, graph, XLSX, PDF | KEEP `menu_construction_reports` (rename) |
| C05 | Month-end cost history (movement, fade/gain) | PM, QS, Finance | Hub | List, pivot, graph, XLSX, PDF | MERGE `menu_cost_snapshots` + `menu_cost_movement`; CHANGE snapshot lines |
| C06 | Earned value and S-curve | PM, Planner | Hub | Graph | BUILD (from snapshots) |
| C07 | Internal recharge and transfer log | PM, Finance, Plant | Plant › Analysis (hub link) | List, pivot | BUILD |
| C08 | Labour and plant actual feeds | Finance, PM | Projects & Budgets | List, pivot | LINK `menu_actual_feeds` (+ pivot) |
| C09 | Building and location budgets | PM, QS | Projects & Budgets | List | LINK `menu_location_budgets` |
| C10 | Overhead allocation | Finance | Projects & Budgets | List, form | LINK `menu_cost_allocations` |
| C11 | Project-control audit | Auditor, Finance | Hub › Audit & data quality | List, pivot | KEEP `menu_control_entries` (re-section) |
| — | Cost forecasts (data entry) | PM, Finance | Projects & Budgets › WBS & Budgets | — | MOVE `menu_forecasts` out of Reports; not catalogued |

**Commercial**

| Code | Report | Audience | Where it lives | Display | Status |
|---|---|---|---|---|---|
| K01 | Variation register | QS, PM, Director | Commercial › Variations | List, pivot, graph | MERGE: REMOVE `menu_variation_register`; real pivot/graph on `menu_variations` |
| K02 | Unbilled certificates | Commercial, Finance | Hub | Form, XLSX, PDF | KEEP `menu_unbilled_reports` (rename) |
| K03 | Payment certificate register (certified, invoiced, received, retention) | Commercial, Finance | Commercial › Analysis | Pivot, list | BUILD views (data menu `menu_payment_certificates`) |
| K04 | Retention receivable and payable | Finance, Commercial | Hub | Pivot | BUILD |
| K05 | Advance recovery and guarantee balance | Finance, Commercial | Commercial › Analysis + card | List, graph | BUILD (on `menu_contract_cash_documents` and `menu_bank_guarantees` data) |
| K06 | Guarantees and bonds expiry | Finance, Commercial | Commercial | List, calendar | CHANGE `menu_bank_guarantees` |
| K07 | Claims and EOT register | QS, PM | Commercial | List, pivot | LINK `menu_claims` (+ pivot) |
| K08 | Change events | QS | Commercial | List, pivot | LINK `menu_change_events` |
| K09 | Final accounts and closeout status | Commercial, Finance | Commercial | List | LINK `menu_project_final_accounts` |
| K10 | WIP schedule (earned revenue, over/under billing) | CFO, Finance | Hub | List, XLSX, PDF (monthly, locked) | BUILD |

**Cash and finance**

| Code | Report | Audience | Where it lives | Display | Status |
|---|---|---|---|---|---|
| F01 | Financial statements (TB, GL, P&L, BS, AR/AP aging, company cash flow) | Finance, Auditor, Director | Finance & Accounting › Reporting (hub link) | Form, pivot, CSV, XLSX, PDF | MERGE `menu_financial_report` + `menu_company_cashflow`; MOVE |
| F02 | Project cash flow (S-curve) | PM, Finance | Hub | Form, graph, XLSX, PDF | CHANGE `menu_cashflow_report` (rename; actual vs forecast) |
| F03 | Invoice analysis, Cashflow analysis, Analytic report | Finance | Native Finance › Reporting | Pivot, graph | LINK |
| F04 | Rolling 13-week company cash forecast | CFO | Hub | Graph, list | LATER |
| — | Cash-flow accounting policies | Finance | Finance › Configuration | — | MOVE `menu_cashflow_policies`; not catalogued |
| — | Project cash forecasts (data entry) | PM, Finance | Projects & Budgets | — | MOVE `menu_cash_forecasts`; not catalogued |
| — | Posted Ledger | — | — | — | REMOVE `jakh_core.menu_journals` |
| — | Native project margins and profitability panel | — | — | — | HIDE for non-finance designations |

**Procurement**

| Code | Report | Audience | Where it lives | Display | Status |
|---|---|---|---|---|---|
| P01 | Requests and requisitions status, approval ageing | Procurement, PM, Plant | Procurement › Analysis | List, pivot | BUILD |
| P02 | Purchase analysis | Procurement | Native Purchase › Reporting | Pivot, graph | LINK (owner to decide on wider access) |
| P03 | Open commitments and overdue deliveries | Procurement, PM | Procurement › Analysis | List, pivot | BUILD |
| P04 | Landed costs | Finance, Procurement | Procurement | List | LINK `menu_landed_costs` |
| P05 | Purchase and hire rate agreements | Procurement | Native | List | LINK |
| P06 | Supplier performance | Procurement, Director | Hub | Pivot | LATER |

**Stores**

| Code | Report | Audience | Where it lives | Display | Status |
|---|---|---|---|---|---|
| S01 | Site store stock by project (including returnables on loan) | Storekeeper, PM | Stores › Analysis | Pivot, list | BUILD |
| S02 | Material issues to projects | PM, QS | Stores › Analysis | Pivot | BUILD views |
| S03 | Material budget against issues | PM, QS | Stores | List | KEEP `menu_material_use` |
| S04 | Native stock, moves and valuation | Stores, Finance | Inventory › Reporting | Pivot | LINK |
| S05 | Repair parts to issue | Stores | Inventory › Operations | List | LINK `jakh_resources.menu_requests_parts_to_issue` |
| S06 | Slow-moving stock and count variance | Stores, Finance | Stores › Analysis | Pivot | LATER |

**Plant, equipment and tools**

| Code | Report | Audience | Where it lives | Display | Status |
|---|---|---|---|---|---|
| Q01 | Equipment register and where-is | Plant, PM, Stores | Plant › Register | List, kanban, pivot | BUILD |
| Q02 | Equipment and tool requests | Plant, PM, Engineers | Plant › Requests | List, kanban, pivot | BUILD |
| Q03 | Bookings plan | Plant, PM | Plant › Bookings | Calendar, list, pivot | CHANGE `menu_resource_assignments` |
| Q04 | On-hire register, off-hire due and overdue | Plant, Procurement, PM | Plant › Hire-ins + card | List, calendar | BUILD |
| Q05 | Utilisation and idle by category, unit and project | Plant, Director | Plant › Analysis + hub | Pivot, graph | BUILD |
| Q06 | Internal hire charges and recovery vs ownership cost | Plant, Finance | Plant › Analysis + hub | Pivot | BUILD |
| Q07 | Plant cost by machine across projects | Plant, Finance | Plant › Analysis | Pivot | BUILD |
| Q08 | Transfers between sites | Plant, PM | Plant › Requests | List | BUILD |
| Q09 | Tool and returnable custody, overdue, lost and damaged | Stores, PM | Stores and Plant › Analysis | List, pivot | BUILD |
| Q10 | Avoidable rentals | Director, Plant | Hub | List | LATER |
| Q11 | Maintenance analysis | Plant | Native Maintenance › Reporting | Pivot, graph | LINK |
| Q12 | Meter readings and services due | Plant | Maintenance | List | LINK `jakh_resources.menu_meter_readings` |
| Q13 | Fixed assets and depreciation | Finance | Accounting | List | LINK `jakh_resources.menu_fixed_assets` |
| Q14 | Fleet costs and odometers | Fleet | Native Fleet › Reporting | Pivot, graph | LINK |

**Mobilisation and preliminaries**

| Code | Report | Audience | Where it lives | Display | Status |
|---|---|---|---|---|---|
| M01 | Mobilisation status | PM, Director | Projects › Mobilisation | Kanban, list | BUILD |
| M02 | Mobilisation assets by source and cost | PM, Plant | Projects › Mobilisation | Pivot | BUILD |
| M03 | Preliminaries recovery (fixed / time-related) | QS, PM, Director | Hub (project cost) | Pivot, list, XLSX | BUILD |
| M04 | Demobilisation returns, off-hire and write-offs | PM, Stores | Projects › Mobilisation | List | BUILD |

**Subcontracts**

| Code | Report | Audience | Where it lives | Display | Status |
|---|---|---|---|---|---|
| U01 | Subcontract service entries | Commercial | Subcontracts | List, pivot | LINK `menu_ses` (+ measures) |
| U02 | Subcontractor account statement | Commercial, Finance | Subcontracts › Analysis | Pivot, PDF | BUILD |
| U03 | Supplier certificates | Commercial, Finance | Subcontracts | List | LINK `menu_subcontract_payment_certificates` |
| U04 | Subcontractor compliance expiry | Commercial | Subcontracts | List | LATER (Phase 3) |

**Site, schedule, quality and HSE**

| Code | Report | Audience | Where it lives | Display | Status |
|---|---|---|---|---|---|
| H01 | Schedule progress | Planner, PM | Projects & Budgets | Pivot, graph | LINK `menu_schedule_progress` (fix the duplicate XML id) |
| H02 | Site diary analysis (manpower, plant hours and idle, delays) | PM, Planner, Plant | Site, Quality & HSE › Analysis | Pivot, graph | BUILD |
| H03 | Quality and HSE actions | QHSE | Site, Quality & HSE | List, pivot, graph, calendar | LINK `jakh_assurance.menu_cases`; REMOVE `jakh_assurance.menu_quality_reports` |
| H04 | Document review turnaround | Document control | Site, Quality & HSE | Pivot, graph | LINK `jakh_assurance.menu_revisions`; REMOVE `jakh_assurance.menu_document_reports` |
| H05 | Snags and defects | QA, PM | Site, Quality & HSE | List | LINK `menu_snags` |
| H06 | HSE statistics (man-hours, LTI, LTIFR/TRIR with a stated base) | QHSE, Director | Hub | Graph | LATER (Phase 3) |

**People and labour**

| Code | Report | Audience | Where it lives | Display | Status |
|---|---|---|---|---|---|
| L01 | Timesheets by project and WBS | PM, HR | Native Timesheets › Reporting | Pivot | LINK |
| L02 | Labour charged to projects | Finance, PM | Projects & Budgets | List | LINK `jakh_resources.menu_labour_charge` |
| L03 | Manpower histogram | PM, Planner | Hub | Graph | LATER |
| L04 | Time off and attendance | HR | Native | Pivot | LINK |

**Tender and estimating**

| Code | Report | Audience | Where it lives | Display | Status |
|---|---|---|---|---|---|
| T01 | Tender register | Tendering | Tender & Estimating | List, pivot | LINK `jakh_estimate.menu_tender_register` |
| T02 | Estimate analysis | Estimating | Tender & Estimating | Pivot, graph | LINK `jakh_estimate.menu_estimate_analysis` |
| T03 | CRM pipeline | Business development | Native CRM › Reporting | Pivot, graph | LINK |
| T04 | Hit rate | Business development, Director | Hub | Graph | LATER |

**System and governance**

| Code | Report | Audience | Where it lives | Display | Status |
|---|---|---|---|---|---|
| Z01 | Scheduled reports and deliveries | PM, Finance | Hub | List | CHANGE `menu_report_schedules` |
| Z02 | Saved dashboards | By designation | Hub | Spreadsheet | CHANGE `spreadsheet_dashboard.spreadsheet_dashboard_menu_root` |
| Z03 | My dashboard | Everyone | Hub | Board | BUILD (install `board`) |
| Z04 | Report Builder | Administrators | Studio | List, XLSX | LINK `jakh_designer.menu_report_builder` |
| Z05 | Approval ageing | Director, Administrator | Hub › Audit | Pivot | CHANGE `jakh_core.menu_approval_requests` (+ pivot) |
| Z06 | Business audit | Auditor | Administration | List | LINK `menu_audit` (verify its module) |
| Z07 | Report usage | Administrator | Hub | Pivot | LATER |

**Totals across the 84 catalogued entries:**

| Status | Count |
|---|---|
| KEEP | 5 |
| CHANGE | 7 |
| MOVE | 1 |
| MERGE (into 6 entries) | 6 |
| LINK | 32 |
| BUILD | 23 |
| LATER | 10 |

Four screens leave the catalogue: three data or configuration screens are moved, and one is removed. Native project margins are hidden for non-finance designations.

Each designation sees only its own entries. For example, a PM would see about 30. This is the answer to "many or few": the full list is long, but each person's view is short and grouped.

### 3.5 Build slices for reports

- **R1 – Clean-up, no new models.**
  - Hub sub-menus by section.
  - The moves and removals in 3.4.
  - Fix the duplicate `menu_schedule_progress`.
  - One name per report.
  - An "Analysis" sub-menu in each area.
  - Real pivot and graph views.
  - Tests:
    - a menu-tree test that no data-entry or configuration screen sits under `jakh_core.menu_reports`
    - Arabic names
    - role-centre labels equal the menu names
- **R2 – Catalogue and datasets.**
  - `jakh.report.catalogue`, the hub page, `jakh.project.cost.analysis`, `jakh.project.portfolio.summary`, the `board` install.
  - Tests:
    - catalogue filtering per designation
    - the cost-analysis view total equals the sum of ledger facts
    - record rules hide other projects
- **R3 – Exports and history.**
  - CVR and snapshot XLSX/PDF; snapshot lines extended; month-end pack; WIP (K10); earned value (C06).
- **R4 – Dashboards and pins.**
  - Certified spreadsheet dashboards D1–D6 and role-centre pins.
- **R5 – Scheduling and governance.**
  - New scheduled types with recipients by designation, and catalogue usage counts (Z07).

---

## 4. Build order across all three concerns

| # | Slice | Depends on | Visible result |
|---|---|---|---|
| 1 | **S0 Foundations:** native test and fix for direct-PO receipt and bill facts; ledger `cost_source` and `equipment_id` with backfill; product category tree and cost-type and class mapping; preliminaries and other filters on budget lines | — | Correct cost type for issues; direct POs reach actual cost |
| 2 | R1 Reports clean-up | — | Grouped, deduplicated Reports area |
| 3 | R2 Catalogue, cost-analysis dataset, `board` | 1 | Every report listed; "Add to my dashboard" works |
| 4 | E1 Equipment register and where-is | 1 | Where every machine is |
| 5 | E2 Rate cards and booking commitments | 4 | Governed rates; booked plant visible as committed cost |
| 6 | E3 Periodic internal hire charges and diary link | 5 | Monthly plant cost per project |
| 7 | E4 Engine extensions and equipment and tool requests | 4, 5 | Engineers request; multi-party approval with availability |
| 8 | M1 Preliminaries WBS and estimate build-up | 1 | Preliminaries visible in their own section |
| 9 | E5 Transfers and returnables | 6, 7 | Cost moves from transfer date; tools on loan, not expensed |
| 10 | E6 Hire-ins | 1, 7 | On-hire and off-hire control and accruals |
| 11 | M2 Contract measurement methods | 8 | Preliminaries billed by milestone or month |
| 12 | M3 Mobilisation templates, plan and onboarding step | 7, 8 | Mobilisation stage in project set-up |
| 13 | E7 Operators, plant reports, plant dashboard | 6, 9, 10 | Utilisation, recovery, custody reports |
| 14 | M4 Reusables, demobilisation and closeout guards | 9, 10, 12 | Clean demobilisation |
| 15 | R3 CVR and snapshot exports, month-end pack, WIP, earned value | 3 | Board-ready monthly packs |
| 16 | M5 Advance thresholds and guarantee alerts | — | FIDIC-style recovery |
| 17 | M6 Mobilisation and preliminaries reports | 11, 12 | Preliminaries recovery |
| 18 | R4 Certified dashboards and pins | 3, 13, 17 | Executive, project and plant dashboards |
| 19 | R5 Scheduling and usage | 15 | Scheduled packs; report usage |
| 20 | Later | — | Rate from ownership cost (PLANT.md 4b), leases as right-of-use assets, fleet to projects, avoidable rentals, HSE statistics, rolling cash forecast, supplier performance |

Every slice also updates `docs/PLANT.md`, renamed or extended with slices 5 onwards, and `ROADMAP.md`.

---

## 5. Decisions the owner needs to make (defaults proposed)

1. **Small-tool costing.** Default:
   - consumables charged at issue
   - quantity tools: one-off assignment charge, a percentage of value with a cap
   - returnables and unique tools: quantity × day rate

   Alternative: a percentage-of-labour burden.
2. **Capex threshold (AED)**, above which a purchase is capitalised and charged by internal hire.
3. **Transport cost.** Default: inbound to the receiving project; return to the yard on the releasing project. In-transit days not charged.
4. **Idle time.** Default: no-work idle absorbed by the plant cost centre; client- or job-caused standby charged at the standby rate.
5. **Reusables bought for one project.** Default: treated as returnable stock with a rate. Alternative: charged in full, with a salvage credit at assessed value on return.
6. **Leases over 12 months.** Version 1 handles them as hire with a lease flag. Right-of-use accounting needs finance and auditor sign-off; no IFRS 16 claim.
7. **Who approves rate cards.** Default: CFO or Finance only. PMs read rates and cannot change them.
8. **Native analytic margin screens.** Default: hidden for non-finance designations, so the CVR is the only margin.
9. **Bringing hired-in plant and off-hire into scope.** PLANT.md currently excludes them.
10. **Purchase analysis access.** Whether to widen native Purchase analysis beyond purchase managers to Procurement officers.
