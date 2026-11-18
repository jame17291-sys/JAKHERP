# R45 — Employee 360, vehicle history, deductions from salary and employment contracts (18 November 2026)

**Prepared on branch `work/r45-employee-360-2026-11-18` (from R44's branch, `05cb28f`). Not deployed, not merged.**
The R45 release command comes after the owner pastes back R44's live receipt; this hand-over is what it ships for
these features. Payslips are R46 (owner: "Split: payslips in R46 (Recommended)").

## What the owner asked (18 November 2026)

- "a contact card, in the employee, should have all relevant data to that employee … for example, contract, which is
  1 of many many other things" — and the Directory full record for "HR and admins only".
- "where is the car history, services done, fines, accidents cost, deduction on the payslip etc".
- "if I am in 1 of the companies, which will not have car history, then why is the car button showing? or why is the
  employee even displayed if they belong to the other company?"
- "only 1 employee contract, which is terrible, i should show different type of contracts, also, there no view
  contract option, which should be there, and the details provided is very poor inside the contract, follow best
  practices".

## What users see

**People & HR → Employees → Directory**
- Lists only the people of the companies ticked in the company switcher (it listed every company's people before).
- HR users, and administrators who also hold HR rights, open the **full employee record** from a card or row;
  everyone else keeps the public profile. (An administrator without HR rights keeps the public profile: the engine's
  employee form reads contract data they may not read, so it would fail for them.)
- A public profile of a person whose company is not ticked (reached through a manager or coach link) shows **no
  smart buttons** and says which company to select, with a **Select their company** button when the viewer has that
  company. Cars History no longer fails; its count follows the ticked companies.

**The employee record (HR)**
- A first tab, **Overview**: every part about the person the viewer may read, each card opening its records — waiting
  for approval, identity and permits (visa, work permit, Emirates ID, passport expiry; red when expired or due within
  60 days), contract (pattern, office/site, dates, versions), pay (HR managers only), time off, attendance,
  timesheets, expenses, vehicles, vehicle history (fleet users), fines and tolls, accidents and claims, deductions
  from salary, equipment and devices, training, skills and certifications, experience, activities, and the recent
  history. Parts needing attention come first.
- New smart buttons: **Contract** (opens the current contract), Waiting for approval, Equipment and devices,
  Training, Fines and tolls, Accidents, Deductions. The engine's contract **History** list now opens each contract.
- New fields: Emirates ID expiry; labour ministry person ID (14 digits, for the Wage Protection System file in R46).

**Contracts (People & HR → Configuration → Contract Templates, and every employee's contract)**
- Terms a UAE contract states (Federal Decree-Law 33/2021, Cabinet Resolution 1/2022 Art. 10): work pattern
  (full-time, part-time, temporary, flexible, remote, job sharing), office or site, place of work and site project,
  working schedule with hours a week/day and rest days (checked against 8 h/day, 48 h/week and one rest day a week),
  start/end and renewal, probation (≤ 6 months), notice (30–90 days), annual leave days and the R44 UAE annual leave
  plan, end-of-service basis (gratuity, the alternative savings scheme, nationals' pension), visa sponsor with the
  visa and work permit numbers and expiry.
- Pay: basic wage plus housing, transport and other allowances and the total monthly wage (HR managers only, like the
  engine's wage). A template passes all its terms and pay to the contract it is applied to.
- **Print in English / Print in Arabic** (HR managers): the employment contract as a governed JAKH PDF with numbered
  clauses; it states that the contract registered with the Ministry of Human Resources and Emiratisation prevails.

**Vehicles (fleet form)**
- Smart buttons **Fines and tolls**, **Accidents**, **Fuel**; a **Cost of ownership** tab: purchase value (owned),
  leases and insurance to date, services and repairs, fuel, fines and tolls, accidents net of insurance, less what
  drivers were recharged; total cost and running cost per km.
- Fines and tolls: traffic and parking fines (Dubai Police, RTA, Abu Dhabi Police, ITC, Sharjah Police, other
  emirates), Salik and Darb tolls; the driver at the time comes from the driver history; black points; who pays.
- Accidents: police report, fault, repair and other costs, insurer and claim, excess, recovery, net company cost,
  driver's share; the repair in the service log.
- Fuel: litres, price, odometer, station, card; km per litre since the previous fill.

**Deductions from salary** (one document for payroll in R46)
- A fine or accident the driver is responsible for → **Recharge to the driver**; HR records **salary advances** and
  **employee loans** (no interest) on the same document. The employee must be told (and, for money paid for them,
  give written consent) before it is submitted; an **HR manager** approves (never the person who submitted it); it
  is listed in My Approvals. Approved = deduction due, in monthly instalments. Nothing posts to accounting.
- Each records its legal basis (Art. 25): money paid for the employee (written consent) or damage by their fault (at
  most five days' wage a month); payroll (R46) applies the caps, including the 50% overall cap.

## Access (least privilege; no access widened, no menu added)

New records only: fleet users record fines, tolls, accidents, fuel and fleet recharges; fleet managers too; HR users
read fines and accidents and manage deductions; HR managers approve; a driver reads their own fines and the
deductions submitted to them. Every new record stays in its company. Overview parts are read with the viewer's own
access (no sudo); sudo is used only for a company name in a message, a plan or site name on the printed contract, the
driver at the time of a fine, recharge statuses and recovered amounts on a vehicle.

## Demo data (`scripts/demo_r45_employee.py`, KEY `jakh.sales_demo.r45_employee.v1`, Sandstone Contracting LLC)

Fictional: permits and expiry dates (some due, one expired, renewal activities for the HR manager); the salary
structure for everyone; three working schedules (office week, six-day site week, part-time week); two work
locations; nine contract templates covering the six work patterns; every person's contract terms, with a salary
review version for people hired over a year ago; Abdul Basit (Heavy Vehicle Driver) with a speeding fine recharged
and approved, a bus-lane fine waiting for HR, an at-fault accident (excess recharged in four instalments); Ranjit
Singh's parking fine and a third-party accident with a claim submitted; Salik/Darb statements; six months of fuel; an
earlier driver assignment; salary advances and a loan; fleet categories and tags. Done by the named colleagues (fleet
coordinator, plant manager, HR manager). Offline, no mail, accounting unchanged, stored time off and attendance
unchanged (refused otherwise); a replay changes nothing.

## For the R45 release controller (not written yet)

- `VERSION_CHANGES = {'jakh_resources': '20.0.1.23.0'}` (`deploy/release/r45_employee_candidate.py`).
- Rewrite R44's inherited pins of jakh_resources 20.0.1.22.0 (`r44_checks/team.py`, `r44_checks/leave.py`).
- Run `deploy/release/r45_checks/employee_360.py` (read-only acceptance) and the demo phase, then its verification.
- No migration; no protected table gains a column (new columns are on hr_employee, hr_version, fleet_vehicle).

## Open questions for the owner

1. HR officers do not see the vehicles' driver history on the Overview (the engine gives it to fleet users only).
   Giving HR read access to the driver history would widen access: yes or no?
2. Fines, accidents, fuel and deductions have no menu of their own (reached from vehicles, employees and My
   Approvals). A Fleet → Fines and tolls menu for the fleet coordinator would add a menu: yes or no?
3. Settings-only administrators keep the public profile in the Directory (see above). Give them HR read rights?

## Evidence

(filled in below after the runs)

- Native (new synthetic cluster, all 13 JAKH addons): 1,155 tests; the 3 failures were the ERP-wide sweeps asking
  to register the new documents (chatter history, Excel decision), fixed afterwards in jakh_core 20.0.2.34.0 — the
  full run was NOT repeated after that fix. The 16 R45 tests passed; the last two code changes (self-approval refusal,
  Contract button position) were not re-run natively.
- Portable 1,173 (4 failures, all fixed and re-run: Arabic catalogue, R44 version pin, R45 candidate pins, scroll
  root); the full portable suite was not re-run after the fixes. Frontend 34/34.
- Seeded demo built like live (sales seed, R43 and all R44 phases): R45 acceptance passed before and after the demo
  phase; the phase applied and verified (60 contracts, 9 templates, 6 work patterns, schedules applied 39 / kept 21,
  accounting unchanged, no mail, replay unchanged).
- Headless Chrome EN/AR, 1366 and 390 px: Directory hides the other company's driver; his public profile there shows
  no buttons and the notice; the card opens the full record; Overview 16 parts in Arabic; no sideways scroll; no
  "Odoo"; no console errors; both printed contracts downloaded (152 KB EN, 171 KB AR). Screenshots in work/d2/shots.
