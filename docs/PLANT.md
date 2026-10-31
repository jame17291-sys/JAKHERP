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

## Decisions taken by default (the owner may change them)

1. A machine with an open breakdown cannot be allocated (refuse, not warn).
2. A service due by hours opens its preventive request automatically.
3. Repair parts cost stays with the machine, not the project using it at the time.
4. Depreciation is straight line, starting the month after acquisition, with no componentisation.

## Not in scope

IoT or telematics feeds, predictive failure models, insurance and third-party inspection
certificates (Phase 3's permit and expiry register). Hired-in plant and off-hire are now in scope,
in the plant, mobilisation and reports plan above (owner decision, 31 October 2026).
