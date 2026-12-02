# R45 — Employee 360, vehicle history, deductions from salary and employment contracts (18 November 2026)

**Prepared on branch `work/r45-employee-360-2026-11-18` (from R44's branch, `05cb28f`). Not deployed, not merged.**
The R45 release command comes after the owner pastes back R44's live receipt; this hand-over is what it ships for
these features. Payslips are R47 (owner, 18 November: "Split: payslips in R46 (Recommended)"; renumbered R47 on
19 November, when R46 became a small runtime release).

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
- **Managers see the same Overview on their own people's profiles** (direct reports and their reports, as on My
  team), read with the manager's own access: time off and expenses they approve, equipment, vehicles, fines, accidents
  and deductions as their rights allow; never contract, pay or permits unless they are HR (owner standard question 8).
- New smart buttons: **Contract** (opens the current contract), Waiting for approval, Equipment and devices,
  Training, Fines and tolls, Accidents, Deductions. The engine's contract **History** list now opens each contract.
- New fields: Emirates ID expiry; labour ministry person ID (14 digits, for the Wage Protection System file in R47).
- The employee form's header in Arabic (deck review, 19 November): the engine left **Cars History**, the user status
  pill (**Not Invited**, Invited, Confirmed, its menu and deactivation dialog) and the version bar's "New Employee
  Record" / "No contract" in English; `jakh_resources/i18n/ar.po` now carries them (as R44 did for hr_holidays' view
  terms), and the Cars History window is named in JAKH's code. The version bar showed 01/10/2026 as "012026/10/": the
  engine labels versions with the CLDR Arabic date, whose right-to-left marks scramble it; in a right-to-left
  language the label is now the language's day-first date (English keeps the engine's label, which the bar sorts by).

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

**Deductions from salary** (one document for payroll in R47)
- A fine or accident the driver is responsible for → **Recharge to the driver**; HR records **salary advances** and
  **employee loans** (no interest) on the same document. The employee must be told (and, for money paid for them,
  give written consent) before it is submitted; an **HR manager** approves (never the person who submitted it); it
  is listed in My Approvals. Approved = deduction due, in monthly instalments. Nothing posts to accounting.
- Each records its legal basis (Art. 25): money paid for the employee (written consent) or damage by their fault (at
  most five days' wage a month); payroll (R47) applies the caps, including the 50% overall cap.

## The owner's standard, question by question (jakh-owner-standard)

1 explains itself: every new screen says what it does (Overview notice, contract terms note, deduction rules, cost of
ownership note, Directory notice). 2 real data: the demo phase fills every new screen (60 people, 10 vehicles, 9
templates). 3 problems red at the number: "Needs attention: N" and red/amber cards for expired permits, waiting
approvals and unrecharged fines. 4 layout: cards in a grid, one column at phone width. 5 reach: no sideways scroll at
390 px (browser check). 6 history: fines, accidents and deductions have a chatter, a creation entry and tracked
status (listed in the history sweep). 7 alerts: deductions are in My Approvals; renewal activities reach the activity
clock. 8 a manager sees their people: the Overview on their people's profiles. 9 UAE-correct: Decree-Law 33/2021 and
Cabinet Resolution 1/2022 (official texts), AED, Asia/Dubai, office week Monday–Friday (Saturday–Sunday weekend),
day-first dates. 10 Arabic: every new string, plural forms through jakh_core/plural.py, job positions and departments
of the demo company named in Arabic. 11 safety: no access widened, no menu, separation of duties (submitter and the
employee never approve), no "Odoo". 13 clicks: no console errors in the browser check. 14 consistency: a recharge's
status shows on its fine or accident; the cost of ownership subtracts recharges. 15 numbers: AED shown, day-first
dates. 18 honesty: the printed contract says the MOHRE-registered contract prevails; no WPS or payroll claim.
Not met fully: 9/14 — 21 of 60 demo people keep the company's default schedule (changing it would have changed their
stored time off or attendance), so some site and part-time staff still show a Monday–Friday 40-hour week; job titles
typed by hand stay as typed; work locations and schedules hold one name only (locations carry both languages).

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
- `VERSION_CHANGES` also has `jakh_core 20.0.2.34.0` (the document registries: chatter history and Excel decisions).
- Rewrite R44's inherited pins of jakh_resources 20.0.1.22.0 (`r44_checks/team.py`, `r44_checks/leave.py`) and of
  jakh_core 20.0.2.33.0. In this tree R44's history check already lists the three new documents
  (`r44_checks/history.py`); the R28 transport's pin of `jakh_core/excel_registry.py` reads its frozen R29 copy.
- Run `deploy/release/r45_checks/employee_360.py` (read-only acceptance) and the demo phase, then its verification.
- No migration; no protected table gains a column (new columns are on hr_employee, hr_version, fleet_vehicle).

## Open questions for the owner

1. HR officers do not see the vehicles' driver history on the Overview (the engine gives it to fleet users only).
   Giving HR read access to the driver history would widen access: yes or no?
2. Fines, accidents, fuel and deductions have no menu of their own (reached from vehicles, employees and My
   Approvals). A Fleet → Fines and tolls menu for the fleet coordinator would add a menu: yes or no?
3. Settings-only administrators keep the public profile in the Directory (see above). Give them HR read rights?

## Evidence (laptop; no Docker here)

- **Native**, all 13 JAKH addons on a new synthetic cluster: **1,156 tests, 0 failed, 0 errors** (19 November). After
  that run's start, the translated-position and contract-header edits were re-tested: R45's 18 tests, My team, the
  chatter-history and Excel-coverage sweeps, 32 tests, 0 failed.
- **Portable**: 1,173 tests; the one failure (R28 transport pin of `jakh_core/excel_registry.py`) fixed with its
  frozen R29 copy; the affected modules re-run (54 tests OK). **Frontend**: 34 of 34 suites.
- **Seeded demo built like live** (sales seed and expansion, showcase, readiness, company names, portal grants, "as
  live" View-as accounts, R43's phase and all eight R44 phases), restored from its snapshot and upgraded to this code:
  R45 acceptance **passed before and after** the demo phase (8 readers incl. managers, 22 overviews, Cars History
  checked for 5 fleet users, 10 vehicles costed, 0 unreadable records). The phase: 60 people with permits, pay
  structure, contract terms and a salary-review version; 9 templates covering the 6 work patterns; schedules applied
  39 / kept 21; 45 job positions and 8 departments named in Arabic; fines, tolls, accidents, deductions, advances and a
  loan at their stages; accounting and project control unchanged; no mail; the replay changed nothing. Its
  verification: the HR manager's overview of Abdul Basit (13 parts) and the plant manager's (11 parts, no contract,
  pay or permits) in English and Arabic; the contract printed in both languages; the Directory and Cars History case.
- **Headless Chrome**, English and Arabic, 1366 px and 390 px, temporary synthetic sign-in (removed): the Directory
  hides the other company's driver; his public profile there has no buttons and the notice; the card opens the full
  record (16 Overview parts); the manager's view through View as (11 parts); contract form with Print buttons; vehicle
  cost tab; both printed contracts downloaded (155 KB / 173 KB, producer "JAKH ERP", Arabic position and site); no
  console errors, no sideways scroll, no "Odoo". **Caveat:** that local server ran without the right-to-left stylesheet
  compiler on its PATH, so its Arabic pages used an unmirrored stylesheet (the deck review saw the sidebar on the
  left). Re-checked on 19 November with the compiler and the demo copy upgraded to the header fixes: the HR manager's
  Arabic employee record is mirrored (sidebar on the right), its header reads سجل المركبات / غير مدعو / 01/10/2026,
  no sideways scroll at 390 px, no console errors. Native: R45's tests with the new Arabic header test, My team and
  the two sweeps, 33 tests, 0 failed. The rest of the Arabic 390 px pages were not re-checked with the compiler.

## Only the hosted run can prove

The upgrade on the real demo data, the demo phase on its real people and vehicles, the printed contract through the
real PDF service, and the browser check at demo.jakh.net.
