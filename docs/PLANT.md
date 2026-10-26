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

## Decisions taken by default (the owner may change them)

1. A machine with an open breakdown cannot be allocated (refuse, not warn).
2. A service due by hours opens its preventive request automatically.
3. Repair parts cost stays with the machine, not the project using it at the time.
4. Depreciation is straight line, starting the month after acquisition, with no componentisation.

## Not in scope

IoT or telematics feeds, predictive failure models, hired-in plant off-hire (a later slice if
wanted), insurance and third-party inspection certificates (Phase 3's permit and expiry register).
