# R44 — every View-as position shows its data, plus the owner's R44 requests (18–19 November 2026), on the live R43

**Prepared and tested, NOT deployed. R43 is live.** The owner: "make sure each 'view as' position has data to
display in their dashboard, I see many designations with no data to be displayed, showing 0 or nothing, fix that
in the next release" — then "Keep all in R44" for the team, leave, delegation, delete, dashboard, history, clock,
set-up and Studio requests, and "make sure everything runs perfectly please".

- Release commit: **`b5da1e7b83744fbf5e28236f7f37159b27a80cf6`**, branch `work/r44-view-as-dashboards-2026-11-18` (from the R43 branch tip
  `cb6cf0d`, which carries the live R43). The first R44 commit `9c4813c` (dashboards only) is superseded: do not run it.
- Parent: only the exact live R43 — app `jakh-demo-r43-live`, image
  `sha256:28b6ac06c6211f031709060f2b7d04fef41c9873c9923134a591ca417b7bca9c` (5 image layers), receipt folder
  `public-r43-live-5f788cf5b093`, source `213a3960bb338705d7cac0815c340190ee105593`, release `jakh-demo-20261117-r43`.
  Anything else is refused before anything changes.
- New app `jakh-demo-r44-live`, release `jakh-demo-20261118-r44`, receipt folder `public-r44-live-<id>`, service unit
  `jakh-view-as-dashboards-<UTC time>`. R43 stays stopped as the rollback parent.
- Owner command: `deploy/release/run_public_view_as_dashboards.sh` from Google Cloud Shell (step 2).
- Versions: jakh_assurance 20.0.2.4.0, jakh_branding 20.0.1.22.0, jakh_core 20.0.2.33.0, jakh_designer 20.0.1.3.0,
  jakh_meeting 20.0.1.1.0, jakh_operations 20.0.6.27.0, jakh_portal 20.0.3.1.0, jakh_resources 20.0.1.22.0,
  jakh_workflow 20.0.2.12.0 (144 runtime files, 46 new). jakh_ai, jakh_estimate, jakh_mcp and jakh_migration unchanged.

## Owner decisions (18 November 2026, the owner's words)

| Question | Decision |
|---|---|
| What View as opens | "Named colleague (Recommended)": the designation's `staff.<designation>` colleague |
| Dashboard period | "12 months on demo (Recommended)": demonstration databases open on "12 months" |
| Scope | "Keep all in R44"; Studio part 1 and 2: "Add to R44" |
| A stand-in could decide step 2 after deciding step 1 (pre-existing loophole) | "Yes, close it (Recommended)" — closed |
| Activity clock may add the user's other companies to the switcher selection | "Keep it (Recommended)" — only companies the user already has |
| "State" label in history lines | "Leave it for R44 (Recommended)" — a later small item |
| Meeting recordings | "Only ERP admin (Recommended)" — legal hold still applies |
| Store transfer lines | "Yes, set to 0 (Recommended)" — only an administrator removes lines |
| Discuss chat | "No, same rule (Recommended)" — chat messages can't be edited or deleted by users either |
| Records without cancel or archive (fuel issues, draft depreciation entries, maintenance part lines) | "Yes, admin removes (Recommended)" — no new cancel step |
| Refusal messages | must say what to do instead, in English and Arabic |
| Approval steps that named a View-as account | "Named colleague": the colleague is named instead (the CFO's budget review) |
| Companies the Administrator opens the demo with | "Both companies ticked" — the demonstration data's company first |
| Expense history | "12 months, full lifecycle" (posted and paid), "Add to R44": the one demo phase allowed to create accounting |
| Demo settings | Analytic Accounting, Restrictive Audit Trail; lots and serials (delivery slips, invoices), Consignment, Replenish on Order; Purchase Order Approval always, minimum 5,000 USD; CRM "settings which make sense"; "always enable AI in demo settings" |
| Settings page | "localize it to JAKH ERP style"; the empty Maintenance settings filled "following best practices" |
| Budget examples | "always display demo data" on every budget screen |
| Margin Analysis, Expiration Dates, Landed Costs, Dropshipping | each installs a module the live image does not carry: "Small release after R45 (Recommended)" — R46, a runtime release (19 Nov) |
| Pictures; employee 360, vehicles and contracts; demo data completeness and a procurement dashboard (one new "Dashboard" menu, owner OK'd); search, custom filter and sidebar navigation | "Separate release right after R44 (Recommended)": R45; payslips, WPS and gratuity R47 (renumbered 19 Nov) |

## What R44 changes

Every change is in English and Arabic, works right to left and at 390 px, adds **no menu item** (except the menu a
Studio screen publishes in the demo phase, see Studio) and **no access rule**; figures are read with each person's own
access.

### 1. View-as dashboards (the original request)

Read-only survey of the live R43 (18 November): Commercial Manager, Quantity Surveyor and Subcontract Manager's dashboards
did not load ("not allowed to access Journal Entry"); Tendering Manager everything 0 (tenders belonged to the named
colleague); five positions opened in Sandstone Fit-Out LLC where the data is not; "this month" 0 on most dashboards (the
demo is dated at month ends); portal cards carried over from the previous account. R44:
- a contract's advance and retention balances are the contract's figures (jakh_operations): commercial dashboards and the
  contract's *Cash and closeout* tab load;
- **View as opens the designation's named colleague** (Tendering Manager → Yousef Hamdan, Project Manager → Omar Farouk …),
  only a plain account R43 made (internal, active, that designation, login `staff.<designation>`, no email, no password);
  on the account's own company, and back to the administrator's company selection on "Return to admin"; the portal
  home's cached cards are dropped;
- a **"12 months"** period on every dashboard; demonstration databases open on it (Month, Quarter and Year one click away);
- the CVR "Calculation basis" tab in Arabic; default task stages in both languages (R43's demo phase had made English-only
  personal stages, which R42's inherited acceptance refuses — found by R44's rehearsal);
- demo phase `scripts/demo_view_as_dashboards.py`: 28 colleagues recorded, View-as accounts' default company back to
  Sandstone Contracting LLC, "[SHOW-W01]" removed from P00057's order line description.

### 2. Settings pages no longer crash (found by the ERP-wide sweep)

Expenses → Configuration → Settings and Timesheets → Configuration showed "Something went wrong" to a settings
administrator who is not an expense or timesheet manager: the menu opens on an app the user's groups hide. The settings
page now opens the first app the user can see (jakh_branding).

### 3. Pages scroll (the owner's Documentation report, then every JAKH page)

Documentation articles were cut off and could not scroll; the same cause hid the end of Data Centre and the Designer.
Every JAKH page root now owns its scrolling (`jakh-scroll-root`, one shared rule). Proven by the ERP-wide sweep below.

### 4. My team (managers see their people)

My Work → Dashboard → Reports → **"My team" / "فريقي"** (the first tile, only for people who lead someone). Tiles (people,
time off waiting for me, expenses waiting for me, equipment issued), filters (Everyone, Direct reports, Waiting for me, On
leave today), search; direct reports and theirs (two levels). Each person's card shows what the viewer may read: time off
(days left, requests, Review), expenses, equipment and devices, vehicles, contract (HR only; never pay), attendance,
timesheets, training, skills and certifications, experience, recent history; each opens the native records. An
**Expenses smart button** on the employee form and public profile (counts only readable claims). Demo phase
`scripts/demo_r44_team.py`: 25 employees linked to their named colleague (no longer to View-as accounts), 37 time-off
approvers moved to the colleagues (each colleague gets exactly the Time Off Responsible group its View-as account had —
the phase refuses any other group), managers set, 77 fictional devices, 27 expense claims (no journal entry), 60
certificates, skills and resume lines. Attendance approvers left unset (they would add attendance menus).

### 5. UAE leave types (People & HR → Time Off)

13 UAE time types with EN/AR names and the rule each follows, from Federal Decree-Law 33 of 2021 and u.ae: Annual leave
(30 days a year; 2 a month for service of 6–12 months, Art. 29), Sick leave full / half / unpaid pay (90 days after
probation: 15 full, 30 half, rest unpaid, Art. 31), Maternity leave full / half / unpaid (45 full + 15 half, Art. 30),
Parental (5 working days within 6 months, Art. 32(1)(b)), Bereavement (5 days spouse / 3 days family, Art. 32(1)(a)),
Study (10 working days for exams after 2 years, Art. 32(2)), Hajj or Umrah (unpaid, at most 30 days once per employer,
u.ae), National service (UAE nationals, Art. 32(3)), Unpaid leave (by agreement, Art. 33); Compensatory Time Off kept.
Two accrual plans (30 days a year; first year of service 2 a month then 2.5). The sick-leave form shows the pay stages
for the service year. **My Allocations › New** now offers the allocation types. Demo phase `scripts/demo_r44_leave.py`
moves existing records onto the UAE types by reference (balances identical before and after, refused otherwise), hides
other countries' types from the pickers (nothing deleted; reversible) and adds four approved fictional examples.

### 6. Delegations (My Work → Delegations)

An explanation above the list and on a new form (what a delegation does, the 20 document kinds it covers — generated from
the approval bindings — what it doesn't: time off, expenses, purchase order confirmation, posting, payment certificates;
safeguards; a link to the Documentation article). Status per row (Active now / Upcoming / Ended); opens on active or
upcoming; "From"/"To" columns; warnings (never blocking) when the stand-in lacks the final-approval rights, cannot open
the documents or is not in the company. The stand-in gets a to-do when saved and the to-dos of steps already waiting;
they close when the delegation ends, is archived or deleted (an hourly job follows the dates); no email. **Closed loophole
(pre-existing, owner: "Yes, close it")**: a stand-in who decided step 1 could decide step 2 for another away approver;
stand-ins are now held to the same separation of duties (never the submitter, never an earlier decider of the route).
Demo phase `scripts/demo_r44_delegation.py`: one current delegation (CFO away, Construction Director standing in), kept
current by the demo calendar.

### 7. Admin-only delete

Only the ERP administrator (Settings; Platform Owner includes it; Construction Director does not) deletes. For everyone
else Delete is hidden (lists, forms, cards, calendars, activity dialog, chatter, attachments, portal chatter) and the server
refuses it with what to do instead (EN/AR): "Set the quantity to 0, or ask an administrator." (transfer lines), "Cancel it /
Archive it / Cancel or archive it, or ask an administrator.", "Ask an administrator to remove it." (fuel issues, draft
depreciation entries, maintenance part lines), "Record a correction instead" (lines of a confirmed document), post a new
note (messages, notes, chat), upload the corrected file (attachments), mark done or reschedule (activities). Still allowed:
Mark done, reschedule, editing activities, removing lines of a draft document (also quotations and RFQs when sent), an
uncharged timesheet line, a file not yet posted. The engine's own work (Mark done, unfollow, recomputes, crons, nightly
reset, release tooling, the demo phases as the platform owner) is never refused. All 162 JAKH delete overrides reviewed,
none changed.

### 8. Project dashboards and red problem numbers

Only the problem number is red (icon, tooltip and a spoken reason), never the whole row; clicking it opens the
explanation. Rules defined once (`jakh_operations/models/project_health.py`): forecast final cost above a positive revised
budget; margin below 0; CPI below 1; SPI below 1; certified progress more than **10 points** behind physical (a new
threshold: the product had none); posted cost above forecast (kept from R24); "Not enough data" is never red. The same
rules colour the CVR, Portfolio health and the project overview. **My Work › Projects** (same menu and action) shows one
card per project (client, PM, contract value, forecast cost and margin, progress bars, CPI, SPI, open exceptions, status
chip) and a summary strip; a **project page** with a rule-written headline, billing and cost tiles, progress billing per
BOQ line, costs by cost type, to-do, quick links, WIP by WBS. PM and director dashboards: Needs attention today, Contract
health, Contract outlook, Open bids and Bid pipeline (hidden when the reader may not read tenders). Footer: "Not enough
data" and the rules. Fixed: a 390 px overflow on every dashboard. No demo data needed.

### 9. Chatter history and "WBS"

Every JAKH document (62 kinds) has a chatter with status tracking; every submit, approve, reject, return and cancel leaves
an entry naming the person. "Wbs" reads "WBS" everywhere (also "Original WBS budget", "Source WBS reference", "Linked WBS
lines"). Amounts are deliberately not tracked (tracked values would show money to readers without financial rights). Demo
phase `scripts/demo_r44_history.py` rebuilds the demo's history from stored facts only: creation entries (creator and time),
status changes (business events, "<status>_by/_at" fields, approval submissions), "Status at demo setup: <status>" by the
platform owner where nothing records who set it (never guessed), and 13 short fictional notes on items waiting in My
Approvals. 22 records the platform owner may not post on are skipped, not written with more rights.

### 10. Activity clock

The top-bar clock lists **My activities** first (every activity counts, in every company I have; the badge is still my
late + today) and then **Others' activities you can see** (Late / Today / Future per screen, on records I may read; a red
dot for others' late ones, never in the badge). Clicking a count opens that screen's activities with an "Assigned to"
column. Screen names are the JAKH menu name or the native record name. Deadlines that are not activities (RFI, submittal,
review dates) stay in My Approvals, the RFI court and the dashboard reminders. Demo phase `scripts/demo_r44_clock.py` gives
the View-as accounts' open activities to the named colleagues (assignee only; no notification).

### 11. Project set-up redesign (Projects › Project set-up)

A summary ("5 of 6 steps done") and progress bar, six aligned step cards (number, title, status, one line, buttons), the
team table inside its card, "Re-apply team" asks first, not-applicable steps muted; same step logic, statuses, buttons and
access. A View-as demonstration account can no longer be put on a project team (EN/AR message; the picker no longer offers
them). Demo phase `scripts/demo_r44_setup.py` moves existing team lines from View-as accounts to the colleagues.

### 12. Studio part 1 (Settings › Studio)

A **landing page** (the existing Studio action) with the four tools, counts and how changes go live. **Form Designer**: EN/AR
labels, help and defaults; a File type; sections in Studio tabs, inside an original tab or after an original field; "Show in
lists" and "Add to search filters"; rename (EN/AR), hide or limit original fields to roles (refused where it could widen
access); preview with a real record (read-only); a leave warning; readable history. **Screen Builder**: EN/AR names,
statuses (status bar, badges, kanban columns), automatic numbers (TBT-0001), kanban and calendar views, search. Seven listed
bugs fixed (renames reach the field itself, restore never silently replaces a draft, Open records saves, RTL marks, cycles,
Arabic labels, required-always warns with the count). Not built: approvals for custom screens (they would change the
approval engine's document list). Demo phase `scripts/demo_r44_studio.py`: "Site access notes" on projects, and the
"Toolbox talks / محادثات السلامة" screen with 4 fictional talks — publishing it adds its menu under Quality, HSE &
Specifications after the release's menu comparison, as a customer's own screen would.

### 13. Studio part 2: Automation Builder and Report Builder

Rules with a trigger (created, saved with watched fields, status changes, approved or rejected, date due), conditions
(all/any on own and linked fields, typed values, relative days) and up to 5 actions (to-do, note, reviewed email template,
set a field, refuse the save or warn, a project task, submit into the JAKH approval route); stages Draft → Testing (the
owner's own saves only) → Live → Paused; a dry run on one record; a run log; **Automation history** on 12 forms. The
**Report Builder** shows the columns the record's own screens show plus linked columns, totals per currency, sorting, typed
filters and a preview; reports can be shared with designations and appear in the Reports hub under "Shared with you"
(each reader sees only what their rights allow). Upgrade step (jakh_designer 20.0.1.3.0): schedules of rules that are not
enabled are switched off (`ir_cron` only); rules saved before R44 are never rewritten. Demo phase
`scripts/demo_r44_automation.py`: the Live rule "Plan the handover before a project ends" and two shared reports.

| SuiteFlow | JAKH R44 |
|---|---|
| Workflow per record type, states and transitions | One rule per record type; the JAKH approval engine stays the state machine |
| Create / edit / after-submit triggers | Created, saved (watched fields), status changes |
| Approve / reject events | Approved or rejected (the document's own approval completes) |
| Scheduled | Date due with days before/after, about every 5 minutes |
| Conditions: visual builder, formula, saved search | Visual all/any on own and linked fields, typed values, relative days; no formulas or saved searches |
| Send email | Reviewed templates; blocked on the demonstration database |
| Set field value | Form Designer fields and reviewed native fields; never status, approval, amount or accounting |
| Return user error / show message | Refuse the save / warning |
| Create record | Task in the project |
| Initiate workflow / submit for approval | Submit into the JAKH approval route |
| Add/remove button, lock record, field display/required/label, go to record, custom script | Not offered (forms belong to Form Designer; no code) |
| Testing / Released / Not Initiating / Suspended | Testing / Live / Paused (plus Draft); dry run on one record |
| Workflow history and execution log | Automation history on the record; run log per rule |

### 14. Approval steps name the colleagues

One approval step still named a View-as account (Project budget review → Finance review → the CFO's View-as account), so
budget approvals waited for an account nobody opens. Demo phase `scripts/demo_r44_approvers.py` (runs first) names the
designation's colleague instead in every such step; the rule, its order, conditions and other approvers are unchanged.

### 15. Figures in a straight line, everywhere (owner: "numbers are floating instead of being in a straight line")

One shared rule for every list, pivot and portal table: each row's cells start on the same line, figures share one right
edge with their header (also in Arabic), totals and computed figures included (`list_alignment.js`, `interior.scss`,
`portal.scss`). Proven ERP-wide by the sweep's alignment check.

### 16. The demo opens with both companies

On a demonstration database an administrator's sign-in ticks every company of theirs, the demonstration data's company
first (Sandstone Contracting LLC), so lists and dashboards show the demo's records; other users and other databases keep
the native default.

### 17. Twelve months of expense history (the one accounting exception)

Demo phase `scripts/demo_r44_expenses.py`, in Sandstone Contracting LLC: 284 fictional claims from December 2025 to
November 2026 by 40 employees, approved by 7 approvers, through the engine's own steps by each person with their own
access: 254 paid, 16 draft, 6 submitted, 4 refused with a reason, 3 posted, 1 approved; AED 89,320 claimed (VAT 3,079),
72,013 reimbursed, 7,543 on the company card. Accounting created and linked only to these claims: 367 entries, 913 lines,
176 reconciliations, 257 analytic items on department analytic accounts (never a project's). Existing entries, project
control, the other protected tables and existing claims are unchanged byte for byte; the release accepts new accounting
from this phase only, and only when the phase reports that. Also sets the expense journal the engine already used
(without it an approver outside accounting got an access error on Approve), and four company expense categories with
UAE chart accounts (Fuel, Site tools and PPE, Visa and medical fees, Training and certification).

### 18. Demo settings the owner chose

Demo phase `scripts/demo_r44_settings.py`, applied the way the settings page applies them (no module installed):
Analytic Accounting; Restrictive Audit Trail (both companies); Lots & Serial Numbers, on delivery slips and invoices;
Consignment; Replenish on Order; Purchase Order Approval, minimum 5,000 USD (Sandstone Contracting LLC: 18,362.50 AED at
the fixed peg 3.6725); CRM Leads and Recurring Revenues with 8 fictional leads, 2 recurring plans and 3 maintenance and
facility-management opportunities (Multi Teams, Rule-Based Assignment and Membership left off, with reasons); AI review on
(checks only: the Claude provider needs the owner's key and SDK on the server).

### 19. Budget examples on every budget screen

Demo phase `scripts/demo_r44_budgets.py`, by the named colleagues through the documents' own actions: budget revisions
(submitted, rejected with a reason, draft), monthly cost forecasts and project cash forecasts, building and location
budgets (Palm Crest Villas by villa cluster, Marina Gate Residences by floor, the W01 windows over 20 floors), overhead
allocations on each basis the engine offers. Nothing is approved that would write a project-control fact or post
accounting.

### 20. Settings in JAKH's own style (owner: "it looks like Odoo, localize it to JAKH ERP style")

A heading with the app's JAKH icon and a short line on what it covers; the app list on the home screen's icons; each block a
card, each setting a tile with its switch, name and help; "Search settings"; an amber "Unsaved changes" save bar. Blocks
and apps with nothing visible are not drawn (Purchase "Invoicing", Inventory "Barcode", Invoicing "Bank & Cash" and "Fiscal
Periods", Timesheets "Timesheets Control" were empty). Maintenance gets "Plant and maintenance setup" (teams, equipment
categories, plant categories, stages). The European VIES VAT check shows only to an EU, Swiss or UK company or while on.
No setting's behaviour or access changed.

### 21. Fixes from the ERP-wide sweep

- Purchase analysis opened with an error (the engine's grouping missed the currency rate): it opens.
- A submitted document revision or approved material return opened with "Files on locked controlled records are
  immutable" (the PDF preview was being saved on a locked file): it opens; the lock is unchanged.
- A Project Manager without sales rights could not open a new project or project template (an engine onchange read a
  salespeople-only field): it opens, access unchanged; jakh_operations declares its existing `sale_project` dependency
  (already installed and loaded before it). The engine's field refusal now reads in Arabic.
- Sideways scrolling at 390 px on My Approvals, the construction dashboards and Saved Dashboards: gone (one shared rule).
- On a phone, View as pushed the language switch and the phone menu off the bar: the return button shows its icon only.
- About 60 buttons on 30 screens showed stray letters or "--" instead of an icon (former icon names the engine's icon font
  no longer draws): one shared map draws the closest icon, and a test keeps every icon name drawable.
- Arabic: the View-as banner names the designation in Arabic; "Cost Type" on budget revisions; the expense "Scan" button.
- Settings pages that crashed for a settings administrator who is not an app manager open on the first app they can see.

## Before and after, position by position (dashboards)

"Before" is the live R43 as surveyed on 18 November. "After" is R44 on the final rehearsal copy (a synthetic demo built the
way the live one was, see Evidence), after every R44 demo phase; the live run's own verification reads every live
dashboard the same way and refuses one without figures. "Figures" counts headline figures that are not 0; each was also
read in Arabic.

| Position | Before — live R43, 18 Nov (month to date) | After R44 — final rehearsal copy (12 months), English and Arabic |
|---|---|---|
| Accountant | figures; invoiced revenue and collections 0 this month | Vikram Shah (Sandstone Contracting LLC): 6 figures, 2 gauges, 13 chart points, 2 reminders due |
| Accounts Payable Clerk | figures (supplier costs, payables, ageing) | Ravi Kumar (Sandstone Contracting LLC): 3 figures, 1 gauge, 1 chart point, 1 reminder due |
| Accounts Receivable Clerk | invoiced revenue and collections 0 this month; receivables shown | Aisha Rahman (Sandstone Contracting LLC): 3 figures, 1 gauge, 4 chart points, 1 reminder due |
| Chief Financial Officer (CFO) | figures; invoiced revenue and "certified to clients" 0 this month | Sara Haddad (Sandstone Contracting LLC): 9 figures, 3 gauges, 13 chart points, 6 reminders due |
| Commercial Manager | **error** "not allowed to access Journal Entry": no dashboard | David Morgan (Sandstone Contracting LLC): 6 figures, 2 gauges, 24 chart points, 6 reminders due |
| Construction Director | certified revenue and contracts won 0 this month; other figures shown | Khalid Al Mansoori (Sandstone Contracting LLC): 7 figures, 3 gauges, 24 chart points, 6 reminders due |
| Document Controller | figures | Maryam Siddiqui (Sandstone Contracting LLC): 3 figures, 1 gauge, 16 chart points, 1 reminder due |
| Estimator | "Open opportunities" 0; estimates approved 0 this month | Anil Varghese (Sandstone Contracting LLC): 4 figures, 1 gauge, 3 chart points, 3 reminders due |
| Fleet Coordinator | **opens in Sandstone Fit-Out LLC**: every plant figure 0 (company 2: figures) | Rashid Al Nuaimi (Sandstone Contracting LLC): 6 figures, 2 gauges, 23 chart points, 5 reminders due |
| HR Manager | new joiners 0, time off 0 this month; headcount shown | Layla Hassan (Sandstone Contracting LLC): 5 figures, 2 gauges, 8 chart points, 4 reminders due |
| Inventory Manager | figures | Hassan Ali (Sandstone Contracting LLC): 5 figures, 1 gauge, 24 chart points, 5 reminders due |
| Maintenance Technician | **opens in Sandstone Fit-Out LLC**: every plant figure 0 | Suresh Menon (Sandstone Contracting LLC): 4 figures, 2 gauges, 23 chart points, 4 reminders due |
| Planning Engineer | earned and planned value 0 this month; gauges shown | Lina Kassem (Sandstone Contracting LLC): 3 figures, 3 gauges, 36 chart points, 3 reminders due |
| Plant & Equipment Manager | **opens in Sandstone Fit-Out LLC**: every plant figure 0, gauges "Not enough data" | Samir Khoury (Sandstone Contracting LLC): 6 figures, 3 gauges, 23 chart points, 5 reminders due |
| Procurement Officer | figures | Fatima Zahra (Sandstone Contracting LLC): 4 figures, 2 gauges, 12 chart points, 3 reminders due |
| Project Accountant | certified and billed revenue 0 this month | Huda Nasser (Sandstone Contracting LLC): 4 figures, no gauge, 24 chart points, 4 reminders due |
| Project Manager | **opens in Sandstone Fit-Out LLC**: costs, commitments, certified revenue 0, 2 projects | Omar Farouk (Sandstone Contracting LLC): 5 figures, 3 gauges, 36 chart points, 5 reminders due |
| Purchasing Manager | figures | Mohammed Saleh (Sandstone Contracting LLC): 4 figures, 2 gauges, 12 chart points, 3 reminders due |
| Quality & HSE Officer | figures | Grace Thomas (Sandstone Contracting LLC): 4 figures, 2 gauges, 4 chart points, 4 reminders due |
| Quantity Surveyor | **error** "not allowed to access Journal Entry": no dashboard | Priya Nair (Sandstone Contracting LLC): 6 figures, 2 gauges, 24 chart points, 6 reminders due |
| Read-only Auditor | figures; "View as switches" 0 | Peter Collins (Sandstone Contracting LLC): 3 figures, no gauge, 1 chart point, 1 reminder due |
| Site Engineer | figures; hours lost 0 this month | Ahmed Raza (Sandstone Contracting LLC): 4 figures, 1 gauge, 16 chart points, 4 reminders due |
| Storekeeper | figures | Joseph Mathew (Sandstone Contracting LLC): 4 figures, 1 gauge, 24 chart points, 5 reminders due |
| Subcontract Manager | **error** "not allowed to access Journal Entry": no dashboard | Tariq Aziz (Sandstone Contracting LLC): 6 figures, 2 gauges, 24 chart points, 6 reminders due |
| Technical Engineer | figures; hours lost 0 this month | Nadia Karim (Sandstone Contracting LLC): 4 figures, 1 gauge, 16 chart points, 4 reminders due |
| Tendering Manager | **everything 0**: pipeline, new tenders, contracts won, win rate "Not enough data", empty chart; "Open opportunities" 0 | Yousef Hamdan (Sandstone Contracting LLC): 4 figures, 2 gauges, 3 chart points, 4 reminders due |
| Timekeeper | two figures (attended and timesheet hours this month) | Imran Qureshi (Sandstone Contracting LLC): 2 figures, 2 gauges, 8 chart points, 2 reminders due |
| Workshop Supervisor | **opens in Sandstone Fit-Out LLC**: every plant figure 0 | Karthik Raman (Sandstone Contracting LLC): 4 figures, 2 gauges, 23 chart points, 4 reminders due |
| Owner (client) portal | portal home missed its own "Construction projects" card (cards cached from the previous account); 1 project | own cards; 1 project |
| Consultant portal | court: 2 RFIs, 1 submittal, 1 NCR, 1 inspection (cards could show from another account) | own cards; 2 consultant memberships, court as before |
| Subcontractor portal | 1 subcontract (cards could show from another account) | own cards; 1 subcontract |
| Supplier portal | RFQ P00058, order P00057 ("[SHOW-W01]" on its line) | own cards; 2 orders; no "[SHOW-" on order lines |

## Left out, and open points

- **HR Manager "New joiners" stays 0** for the last twelve months: the demo's last fictional hire is October 2025.
- **Read-only Auditor "View as switches" reads 0** in Sandstone Contracting LLC: a switch is recorded in the
  administrator's default company.
- **The demo's history ages**: from late 2027 the twelve-month window holds little and R44's verification (which later
  releases replay) would refuse a dashboard without figures. Refresh the demo history before then.
- **Chatter text in the Arabic UI** shows in the writer's language, as native chatter does; "(State)" stays in tracking lines
  (owner: later). Sandstone Fit-Out LLC records are not backfilled (the demo phase works in the sales-demo company only).
- **UAE leave**: annual leave is counted in calendar days (the law says "days"; switchable before first use); the
  first-year plan gives 24 days (the law is silent on a top-up); the Implementing Regulation (Cabinet Resolution 1 of 2022)
  could not be fetched (mohre.gov.ae certificate, uaelegislation.gov.ae 403) — no figure depends on it. Some engine words on
  the time-off forms still have no Arabic ("Days", "Hours", "Summary" …).
- **Project dashboards**: the 10-point certification-lag threshold is new; the PM cannot read tenders, so Open bids and Bid
  pipeline do not show for the PM (access not widened).
- **Project set-up**: project followers subscribed with View-as accounts by the original "Apply team" are not changed.
- **My team**: attendance approvers not set (would add attendance menus).
- **Studio**: no approvals for custom screens; Automation history is not on custom-screen forms; rules create only one kind
  of record (a project task); email only through reviewed sales and purchase templates; published views keep their old
  escaped RTL literals until republished.
- **Delete**: media-library delete in the HTML editor is not hidden (the server still refuses it).
- **Expenses**: 20 employees have no claims (no approver, or a manager without a sign-in; the engine would approve their
  claims automatically, so none was invented); approvers without the "Expenses Team Approver" group can approve but not
  refuse (access unchanged), so refusals come from the CFO and HR Manager; for people without a sign-in their approver
  enters the claims; the company has no cash journal, so reimbursements go through the bank.
- **Settings**: thin tabs remain where the engine has few settings (Fleet 1, Calendar 2, Project 2, Expenses 3).
- **Arabic**: some of the engine's own access refusals still have no Arabic ("Sorry, you are not allowed to access this
  document", the multi-company ones); the engine reads only its own catalogue for them (R45).
- **Arabic, found by the final sweep (R45)**: an approved estimate's version name is stored in the approver's language
  ("Approved EST/… · 02" in English on Arabic pages; the estimate app is not in R44); the engine's project form shows its
  "Project name" label (below 768 px wide only) without Arabic, because the engine's own catalogue has none.
- **Time Types (People & HR › Time Off › Configuration), found while taking the sales-deck screenshots**: the engine lists
  its own generic types ("Legal leave employee", "Guaranted monthly wage illness", "Generic Time Off", work types) twice
  (a generic and a UAE copy) next to R44's UAE leave types, with English names and menu words ("Time Types", "My Time",
  "Company Holidays") on Arabic pages, and its Arabic file shows the badge "CTO" as "Chief Technology Officer". This is
  already on the live R43 (R44 adds the UAE types). Owner decision: open Time Types on the UAE time-off types only and hide
  the generic duplicates in the demo (R45, demo data), and the engine's Arabic words (R46, which rebuilds the base image).
- **Demo project tasks**: on the rehearsal copy the Sandstone Contracting LLC demo projects have no tasks, so opening one from
  the project register shows "No tasks found" (the project page from the dashboard is full). Check on live; R45 demo data.

## Final ERP-wide sweep (19 November 2026)

Owner standard, section 4: every menu page (each view type, a new record, the first saved record and its notebook tabs),
the sidebar and the portal pages, as the Administrator, four View-as positions and the four portal personas, in English
and Arabic, at 1280×800 and 390×844, on the final rehearsal copy (v9) serving the R44 addons at `942d780` (the release commit `b5da1e7` adds only the
Delegations empty-list rule, rechecked below). Each page must
scroll to its last element, nothing may scroll sideways on a phone, figures must share one edge with their heading and
start on the row's first line, no "Odoo", no undrawn icon, no console error, and the page must be in the language checked.
A "skip" is a page whose role may not create that record (the engine refuses "New"), not an unchecked page.

| Who | Languages · sizes | Pages | Pass | Skip | Fail | Error | Console errors |
|---|---|---|---|---|---|---|---|
| Administrator | English · desktop | 1398 | 1374 | 20 | 4 | 0 | 0 |
| Administrator | Arabic · desktop | 1406 | 1386 | 20 | 0 | 0 | 0 |
| Administrator | English and Arabic · phone | 2054 | 2009 | 39 | 2 | 4 | 0 |
| Project Manager | English and Arabic · desktop and phone | 1802 | 1701 | 100 | 1 | 0 | 0 |
| Chief Financial Officer | English and Arabic · desktop and phone | 2363 | 2188 | 170 | 2 | 3 | 0 |
| Storekeeper | English and Arabic · desktop and phone | 718 | 660 | 55 | 0 | 3 | 0 |
| HR Manager | English and Arabic · desktop and phone | 1098 | 1059 | 35 | 0 | 4 | 0 |
| Portal: client | English and Arabic · desktop and phone | 28 | 28 | 0 | 0 | 0 | 0 |
| Portal: consultant | English and Arabic · desktop and phone | 28 | 28 | 0 | 0 | 0 | 0 |
| Portal: subcontractor | English and Arabic · desktop and phone | 28 | 28 | 0 | 0 | 0 | 0 |
| Portal: supplier | English and Arabic · desktop and phone | 28 | 28 | 0 | 0 | 0 | 0 |
| **All** | | **10951** | **10489** | **439** | **9** | **14** | **0** |

Every remaining FAIL and ERROR was rechecked on the final code (`b5da1e7`) with the corrected sweep, in English
and Arabic, desktop and phone: 300 pages (the failing and error pages of every lane: Administrator, CFO, storekeeper, HR Manager, Project Manager), all pass; the first Arabic page after a server restart waits for the right-to-left stylesheet to build, so the sidebar check was repeated once for the Administrator and the HR Manager: pass in English and Arabic. The fails were columns of digit codes (account and state codes, revisions,
matching numbers) that the earlier sweep measured as amounts; the errors were pages caught while the laptop slept (two-minute
call limit). The laptop's sleep also stopped the first administrator lane; the sweep now reconnects.

### Findings, keyed to the owner-standard questions

| # | Page | Role · language · size | Q | Evidence | Fix |
|---|---|---|---|---|---|
| 1 | My Work › project performance table (red numbers) | Project Manager, CFO · EN/AR · desktop/phone | 4, 15 | cells centred and figures left-aligned: amounts started 21 px below the project name and did not share an edge | fixed `942d780`: first-line cells, figures and headings on the right in both languages, red numbers on the same edge |
| 2 | Projects › WBS & Budgets › Cost control tab, and every JAKH table with figure cells | Project Manager, CFO · AR · desktop | 4, 10, 15 | Arabic turned "end" figure cells to the left edge (17–51 px apart) while the engine's lists keep figures on the right | fixed `942d780`: one shared rule in the back office and one in the portal; cells with buttons keep the end |
| 2b | My Work › Delegations, before the first delegation | every position · EN/AR · desktop | 1, 4 | the list's "Going away?" message and picture were drawn over "How delegation works" (seen in the deck screenshots; the sweep does not look for overlaps) | fixed `b5da1e7`: on this list the message follows the guide; no other JAKH screen puts a panel inside a list or card area |
| 3 | Subcontractor portal tables | portal subcontractor · EN/AR · phone | 4, 15 | row cells started 21 px apart | fixed `913dd4f`: one-line rule on the portal wrapper |
| 4 | People & HR › Employees ("Not Invited") | HR Manager · EN/AR | 4, 13 | engine icon "person_off" missing from its own font (stray letters) | fixed `913dd4f`: shared icon map |
| 5 | Estimate versions | CFO · AR | 10 | version name "Approved EST/… · 02" stored in English | **R45** (estimate app, not in R44) |
| 6 | Project form, below 768 px wide | any · AR | 10 | the engine's "Project name" label has no Arabic in its own catalogue | **R45** (a reviewed view inheritance) |
| 6b | People & HR › Time Off › Configuration › Time Types | HR Manager · AR (and EN) | 9, 10, 16 | the engine's generic types ("Legal leave employee", "Guaranted monthly wage illness", "Generic Time Off", work types) show twice (generic and UAE copies) next to R44's UAE leave types; menu names "Time Types", "My Time", "Company Holidays" and those types' names have no Arabic; the engine's Arabic file renders the badge "CTO" as "Chief Technology Officer" | **owner decision, R45/R46**: open Time Types on the UAE time-off types only and hide the engine's generic duplicates in the demo (a demo-data change, R45); the engine's own Arabic words need the engine catalogue (R46 rebuilds the base image) — already on the live R43, not made by R44 |
| 6c | Project register › Projects › a Sandstone Contracting LLC project | any · EN/AR | 2, 12 | the demo projects of Sandstone Contracting LLC have no tasks, so opening one from the project register shows "No tasks found" (rehearsal copy; live to be checked) | **R45 demo data** (tasks for the demo projects) |
| 7 | WIP schedule (grouped by month) | CFO · EN/AR | — | sweep read group totals under the wrong headings (310 px) | not a product issue: totals and figures share the right edge (probe); sweep fix `942d780` |
| 8 | My Work charts (PM, CFO, storekeeper, HR) | — | — | sweep measured the screen-reader copy of a chart | not a product issue; sweep fix |
| 9 | Submittals "Revision", Journal Items "Matching", Chart of Accounts "Code" | PM, CFO · EN | — | digit codes read as amounts | not a product issue (identifiers start-aligned under their headings); sweep fix `73e579e`; recheck pass |
| 10 | Team Discussions › Channels | any | — | a click on a channel opens its chat window, which stays over later pages | engine behaviour by design (the sweep's own click) |
| 11 | Client portal, first page | portal client · EN | — | sign-in page shown on the lane's first page twice | not reproduced with a new account; rerun 28/28 |
| 12 | Portal pages "in Arabic" | all four portal personas · AR | 10 | the sweep's Arabic portal pages were the English ones (a portal persona cannot change its language) | sweep fix `37a7f3b` (language address, page-language check); 4 × 28 pass in EN and AR |
| 13 | Administrator lane; pages caught while the laptop slept | admin and every lane | — | the first lane stopped after two hours (browser connection dropped); later, pages open while the laptop slept timed out | sweep fix `74ac65d` (reconnect, two-minute call limit); lanes rerun; those pages rechecked on `b5da1e7`: pass |

The two "Something went wrong" fixes from the earlier sweeps (the Settings page and purchase analysis) hold: no error dialog appeared on any swept page.

## How R44 works

1. **Chain on R43** (`import update_public_walkthrough_fixes as R43`) with every inherited gate (exact parent, rehearsal
   on a cold private copy, original business values, Studio fields/views, users and every internal user's menus preserved,
   every demo phase replayed and required to change nothing, inherited acceptance, cloud-verified rollback checkpoint, the
   same steps on the live data, startup facts, governed PDFs EN/AR, speed guard, new nightly golden with its restore
   rehearsed, daily backup verified).
2. **Two image layers** on R43's five: R44 must come out with **7 layers**.
3. **Inherited pins rewritten**: R39's, R40's, R42's and R43's version tables name R44's versions; runtime checks read one
   overlay further down; R39's guard refuses any stale version literal before anything happens.
4. **No new exception to the strict business comparison.** Upgrade steps: jakh_core 20.0.2.33.0 fills default task-stage
   names (`project_task_type`, not protected); jakh_designer 20.0.1.3.0 switches off schedules of disabled automation rules
   (`ir_cron`). New columns on protected tables are not compared (rule stage and failure, delivery details, the report
   sharing table); no existing value is rewritten. Data files: only the Documentation articles and the UAE leave types. No
   access rule, no menu.
5. **Acceptance**: R44's own read-only check (dashboards, 12 months, View as, commercial readers, CVR in Arabic) and then
   **one read-only check per feature** (`deploy/release/r44_checks/<feature>.py`: approvers, team, leave, delegation, setup,
   projects, studio, automation, clock, history, budgets, settings, expenses, delete), each rolled back; the release refuses
   if any feature's result is missing.
6. **Demo phases** after R40's phase and every replay; R43's phase replayed (must find itself and change nothing); R44's
   View-as phase; then each feature's phase in this order: approvers, team, leave, delegation, setup, studio, automation,
   clock, history, budgets, settings, expenses — each as the platform owner, never superuser, offline, no mail,
   accounting and project-control rows unchanged (the expense phase alone creates accounting for its own claims and must
   report existing accounting and project control unchanged), followed by its read-only verification with a replay that
   changes nothing. **After the last phase every R44 phase is
   verified again, read-only**, so a later phase cannot undo an earlier one (any failure stops the release on the copy).
7. **Tools**: R44 carries three changed inherited seed tools (`seed_connected_demo.py`, `seed_construction_demo.py`,
   `seed_sales_demo_field.py`: creation logs and status tracking kept, set-up teams from colleagues); the live data is never
   reseeded; every other inherited file is byte-identical to R43.
8. **Nightly reset** unchanged: R44's golden copy carries everything above.

Guards kept: exact R43 pins; R42, R41, R40, R39 stopped; both demo companies named **Sandstone Fit-Out LLC** (1) and
**Sandstone Contracting LLC** (2); reset lock, existing release, active job; **refused between 21:00 and 22:40 UTC**; 3 GiB
recovery headroom; a systemd unit that survives a Cloud Shell disconnect. The command sends **292 files**, each
SHA-256 checked on the VM.

## Owner steps (Google Cloud Shell only, one at a time)

Every block runs in **Google Cloud Shell** (prompt `jame17291@cloudshell`), not on the VM and not on the Mac. Type `exit`
first if still logged in to the VM. **Not between 21:00 and 22:40 UTC** (01:00–02:40 Dubai). Best right after the nightly
reset (from 22:45 UTC) or in the UTC morning. Close every demo.jakh.net tab during step 2. Paste the last lines back.

### Step 1 — read-only check (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo docker inspect -f "{{.Name}} {{.State.Status}} {{.Image}}" jakh-demo-r43-live jakh-demo-r42-live jakh-demo-r41-live jakh-demo-r40-live jakh-demo-r39-live jakh-pdf-r19
    sudo docker image inspect -f "R43 image layers: {{len .RootFS.Layers}}" sha256:28b6ac06c6211f031709060f2b7d04fef41c9873c9923134a591ca417b7bca9c
    DB=jakh-access-presets-r1-a4-working-db
    PGU=$(sudo docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" $DB | sed -n "s/^POSTGRES_USER=//p")
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT id, name FROM res_company ORDER BY id"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT latest_version FROM ir_module_module WHERE name = '"'"'jakh_core'"'"'"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT count(*) FROM res_users WHERE login LIKE '"'"'staff.%'"'"' AND active"
    echo "Active JAKH jobs:"; systemctl list-units --type=service --state=active --no-legend --plain "jakh-*"
    df -h / | tail -1; date -u
  '
```

Good:
- `/jakh-demo-r43-live running sha256:28b6ac06…`, `/jakh-demo-r42-live exited …`, `/jakh-demo-r41-live exited …`,
  `/jakh-demo-r40-live exited …`, `/jakh-demo-r39-live exited …` (or "No such object" for one already retired),
  `/jakh-pdf-r19 running …`;
- `R43 image layers: 5`;
- `1|Sandstone Fit-Out LLC` and `2|Sandstone Contracting LLC`;
- `20.0.2.32.0`;
- `28` (the named colleagues R43 made);
- no active JAKH job; at least **4G** available on `/`; the time is not between 21:00 and 22:40 UTC.

If anything differs, do not run step 2: paste it and ask first.

### Step 2 — R44 (about 45–60 minutes)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=b5da1e7b83744fbf5e28236f7f37159b27a80cf6
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/r44-view-as-dashboards-2026-11-18
  git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_FIX_REF" FETCH_HEAD
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_view_as_dashboards.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `sha256sum` `OK` lines for the 292 files, `View-as dashboards update service: jakh-view-as-dashboards-<UTC time>`,
then progress lines, in this order:

1. `form/navigation release journal …/public-r44-live-<id>`
2. `R44 parent: exact live R43 (5 image layers); jakh-demo-r39-live stopped, …; demo company names {…}`
3. `build verified reviewed form/sidebar overlay without downloading or changing services` (nothing live changes up to here)
4. `briefly pause demo for a matched private rehearsal copy, then restart the accepted parent`
5. `upgrade isolated original-role copy and compile bilingual CRM/order/contract/project forms`
6. `existing menu actions preserved for … internal users`, R40's demo lines, `demo walkthrough fixes (R43) replayed: …`,
   `View-as dashboards: named colleagues, …`, then `R44 approvers: demo data, then its read-only verification` and the same
   line for team, leave, delegation, setup, studio, automation, clock, history, budgets, settings and expenses, then
   `R44: every demo phase verified again after the last one (read-only)`
7. `rehearsal passed; take a fresh cloud-verified final rollback checkpoint`, the same steps on the live data, and
   `create matching updated nightly golden and rehearse its restore on the disposable copy`.

If Cloud Shell stops updating, the job continues; check read-only with `systemctl list-units --all "jakh-view-as-dashboards-*"`
and `sudo journalctl -u "jakh-view-as-dashboards-*" -n 20` over `gcloud compute ssh`. Do not start it again.

A **good result** ends with exit 0 and a JSON block with `"passed": true`, `"release": "jakh-demo-20261118-r44"`,
`"nightly_restore_verified": true`, `"daily_backup_restore_verified": true`, `"timers_active": true`; inside `live_forms`:
- `"acceptance"` → `"view_as_dashboards"` (`"default_period": "twelve_months"`, `"commercial_readers"`, `"dashboards_loaded"`,
  `"cvr_tab_arabic": true`) and `"r44_features"` with a result for each of the fourteen features;
- `"walkthrough_demo_replay"` with `"already_present": true`; `"task_label_check"` with `"labels_filled": 0`;
- `"view_as_demo_verification"` with `"dashboards_without_figures": 0` and `"new_rows_created": 0`;
- `"r44_feature_demo"` with `approvers`, `team`, `leave`, `delegation`, `setup`, `studio`, `automation`, `clock`,
  `history`, `budgets`, `settings`, `expenses`, each `"applied"` (`"mail_queued": false`,
  `"accounting_and_project_facts_unchanged": true`; for `expenses` `false`, with `"existing_accounting_unchanged": true`
  and `"project_control_unchanged": true`) and `"verified"` (`"new_rows_created": 0`, `"read_only_transaction": true`);
- `"r44_final_verification"` with the View-as phase and the twelve feature phases, each still verified.

If it stops it prints `VIEW-AS DASHBOARDS UPDATE STOPPED: <reason>`. A stop up to line 3 changed nothing live; a stop
during the rehearsal (lines 4–6) only paused the demo briefly and restarted R43. A later stop puts R43 back automatically.
Paste the last lines; do not run it again before they are read.

### Step 3 — read-only checks (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo docker inspect -f "{{.Name}} {{.State.Status}} {{.Image}}" jakh-demo-r44-live jakh-demo-r43-live jakh-demo-r42-live jakh-pdf-r19
    sudo docker image inspect -f "R44 image layers: {{len .RootFS.Layers}}" "$(sudo docker inspect -f "{{.Image}}" jakh-demo-r44-live)"
    systemctl is-active jakh-demo-reset.timer jakh-backup.timer jakh-backup-verify.timer
    DB=jakh-access-presets-r1-a4-working-db
    PGU=$(sudo docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" $DB | sed -n "s/^POSTGRES_USER=//p")
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT count(*) FROM json_object_keys((SELECT value FROM ir_config_parameter WHERE key = '"'"'jakh_branding.view_as_colleagues'"'"')::json)"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT count(*) FROM ir_config_parameter WHERE key LIKE '"'"'jakh.sales_demo.r44_%'"'"'"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT count(*) FROM res_users WHERE jakh_view_as_demo AND NOT share AND company_id <> 2"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT name, latest_version FROM ir_module_module WHERE name IN ('"'"'jakh_core'"'"','"'"'jakh_designer'"'"','"'"'jakh_resources'"'"') ORDER BY name"
    df -h / | tail -1; date -u
  '
```

Good: `jakh-demo-r44-live running` with a new image, `jakh-demo-r43-live exited` (rollback parent),
`jakh-demo-r42-live exited`, `jakh-pdf-r19 running`; `R44 image layers: 7`; three `active`; `28` colleagues recorded;
`12` feature demo phases recorded; `0` View-as accounts outside Sandstone Contracting LLC; `jakh_core|20.0.2.33.0`,
`jakh_designer|20.0.1.3.0`, `jakh_resources|20.0.1.22.0`.

Then in the browser at demo.jakh.net (Claude can do this part, in a new tab, switching the persona's language and never
the Administrator's): View as every designation in English and Arabic (dashboard on "12 months" with figures, "Return to
admin"), My team as Construction Director and HR Manager, Time Off types, My Work → Delegations, the project cards and red
numbers, a document's history, the activity clock, Project set-up, Studio's landing page, Form Designer, Toolbox talks,
Automation Builder (the handover rule's run log) and a shared report; a delete refused for a designation with its advice;
the Administrator's sign-in with both companies; Expenses (twelve months, paid and posted) as the HR Manager and the CFO;
budget revisions and forecasts; the Settings page and its Maintenance tab; figures in a straight line; no "Odoo" anywhere.

Nothing else is needed afterwards: the nightly reset keeps everything from R44's golden copy on.

## Evidence (laptop; no Docker here)

See `verification.json`. In short:
- Native: 1,155 JAKH tests, 0 failed, 0 errors on b5da1e7 (all thirteen jakh_* modules upgraded on the synthetic cluster wt-r44-dash/work/t3, full 160-module runtime; also 1,155/0 on 0fa2762); the only logged errors are expected: the engine retrying a read-only request read-write (res_users_settings) and the deliberate site-diary uniqueness test.
- Portable: 1,216 tests OK, 4 skipped (3 need the built website, 1 is Linux-only), and frontend 35 of 35 suites, on the
  release commit with this hand-over.
- Practice release on a copy seeded like live (v9): seed, survey, upgrade (business values unchanged, no log error, 58 users' menus preserved), the inherited acceptance R31–R43, R44's acceptance, the twelve feature demo phases (each verified read-only with a replay), then every phase verified again: all pass.
- All 28 View-as positions show figures in English and Arabic (table above).
- Final ERP-wide sweep: 10951 pages, 0 failures and 0 errors left after the rechecks (section above).

## Only the hosted run can prove

- the two-layer build FROM the five-layer R43 image and the 7-layer result;
- the upgrade and every inherited preservation check on the real demo data, and the replays of every demo phase;
- R44's acceptance (all fourteen features) and every demo phase on the real data, and **every position's dashboard with figures
  in English and Arabic** on the real history (the laptop's demo is a fresh seed, so its numbers differ);
- governed PDFs through the real PDF service, the speed guard (the project pages and PM/director dashboards do more work),
  the golden restore, the daily backup, the cut-over, the first nightly reset after R44, and the browser recheck at
  demo.jakh.net.
