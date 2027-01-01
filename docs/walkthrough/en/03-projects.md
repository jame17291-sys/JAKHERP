# Projects, budgets and schedules

[All chapters](README.md)

<a id="projects"></a>
## Projects, WBS and budget control

**What it is for.** A project is the execution and access boundary. WBS lines identify work packages and carry released cost budgets; typed budget lines distinguish material, labour, equipment, subcontract, preliminaries and overhead. Cost codes classify work without replacing project or contract scope.

### Steps

1. Complete project setup with its manager, contract, team, analytic cost centre, dates and company.
2. Check the WBS hierarchy, codes, leaf work packages and typed budget breakdown. A summary line groups work; it is not a second independent spending allowance.
3. Set the BOQ/building/location budget where the project controls consumption or measurement at that level.
4. Release eligible WBS lines after review. Procurement, material issues, bookings and actual costs must point to the appropriate released work package.
5. For a budget change, create a controlled revision with the proposed budget, cost type, date and reason; submit it through the applicable route.
6. Use the CVR and remaining-budget checks to review commitments and actual cost. Keep forecast revisions separate from approved budget changes.

### Screens

<img src="../../../addons/jakh_core/static/documentation/projects-en.webp" alt="The project register." width="900">

*The project register.*<br>Menu: **Projects > Project register > Projects**. Shown for: Project Manager.

<img src="../../../addons/jakh_core/static/documentation/portfolio-health-en.webp" alt="Budget, cost and forecast of every project." width="900">

*Budget, cost and forecast of every project.*<br>Menu: **Reports > Project cost & forecast > Portfolio health**. Shown for: Chief Financial Officer (CFO).

<img src="../../../addons/jakh_core/static/documentation/site-diaries-en.webp" alt="Site diaries by day and project." width="900">

*Site diaries by day and project.*<br>Menu: **Site, quality & HSE > Site diaries**. Shown for: Site Engineer.

<img src="../../../addons/jakh_core/static/documentation/site-diary-en.webp" alt="One day: people, plant, weather and events." width="900">

*One day: people, plant, weather and events.*<br>Menu: **Site, quality & HSE > Site diaries**. Shown for: Site Engineer.

### Check this

- A blocked transaction can mean the WBS is draft, the project is closed, the BOQ/location is inconsistent, or the amount exceeds the configured budget policy.
- Change a released budget through its revision action; editing the original award or an immutable ledger fact breaks provenance and is rejected.
- A new work package needs valid progress treatment: excluded preliminaries are different from measured production work.

### Words used

- Original budget: the released baseline.
- Revised budget: original budget plus approved budget changes.
- Commitment: an approved obligation, not necessarily an invoice or cash payment.
- Actual cost: accepted/posted source cost, not a manually edited report total.
- Forecast at completion: current expected final cost; it does not replace the budget.

<a id="project-overview"></a>
## Project overview, forecast explanations and billing journey

**What it is for.** A project overview connects the existing CVR calculation, forecast sources, decision queues and billing stages. It reads the selected company and your permitted project records; it does not create transactions when opened.

### Steps

1. Open a project and choose Project overview, or use Project overview beside a project in the construction dashboards. Select the correct company first. Financial Data access and a permitted report role are required.
2. Read the as-of date and currency. Cards reuse the controlled CVR: approved contract value, forecast final cost, forecast margin, posted actual cost, certification and posted gross billing. No WBS calculation basis is shown as unavailable, not zero.
3. Review Your next decisions. Source links open forecasts, pending variations, claim notice dates and applications under your own rights. A missing permission is not evidence of a zero balance.
4. Follow the billing stages from verified milestones to application drafts, approval, draft invoices and open posted client invoices. Milestones are one progress method; review measured quantities and other methods in the contract.
5. Choose Prepare application for an active contract. JAKH reopens an accessible draft if one exists; otherwise it opens the native application form with that contract selected. Saving, measuring, approving and invoicing still use the original controls.
6. Use Understand your figures to explain the difference from revised-budget margin, certification versus gross billing, or changes from the latest approved detailed month-end snapshot. These answers are deterministic calculations, not generated forecasts.
7. Review each WBS forecast basis. Revised budget fallback is labelled explicitly; approved forecasts older than 30 days are marked for review. An old forecast is not automatically invalidated or replaced.
8. Open WIP and month-end evidence to inspect the approved reporting basis. The latest approved WIP period may differ from the current-day CVR. The existing AI review button reviews the saved project only after the normal consent and provider-readiness checks.
9. Projects → Project register → Projects shows one card per delivery project: client, project manager, revised contract value, forecast final cost and margin, physical, certified and billed progress bars, CPI, SPI, open exceptions and actions, and a status chip. The strip above totals contract value, committed cost, billing, retention and projects at risk for the current search, each opening its records. Templates, internal and DEMO ONLY projects are hidden by the default Delivery projects filter; remove it or choose Templates, internal and demonstration-only to see them. The list view stays available.
10. Select a card to open the project page: a status headline written by fixed rules from the project's own figures (never by AI), contract tiles, earned value and billing with progress bars, progress billing per BOQ line, costs by cost type (they add up to the CVR's actual cost), your to-do on the project, quick links and the WIP table by WBS. Red numbers there open their explanation as on the dashboard.

### Screens

<img src="../../../addons/jakh_core/static/documentation/project-overview-en.webp" alt="One project with its budget, commitments and next steps." width="900">

*One project with its budget, commitments and next steps.*<br>Menu: **Projects > Project register > Projects**. Shown for: Project Manager.

### Check this

- Certified value less gross billing is not cash due. Retention, advances, tax, credits and reconciled payments must be reviewed separately.
- Invoice residuals or a Paid status alone are not a calculation of cash receipts; credits and other settlements may affect them.
- The overview neither approves claims nor treats pending variations as approved revenue. Open the underlying change record before making a commercial decision.
- Unknown history, missing WIP detail and inaccessible sources remain explicit. Check the company, record dates and access before concluding that the project is healthy.

### Words used

- Budget fallback: revised WBS budget used where there is no approved forecast; it is not a new forecast approval.
- Margin comparison: revenue less forecast cost compared against the stated baseline, with its date shown.
- Billing journey: linked queues and native forms, not an automatic posting pipeline.
- Source date: the cutoff or approved period used for a figure; generation time alone does not make its evidence current.
- Project status chip: Over budget when the forecast exceeds the revised budget; At risk when any other red rule holds; On track when a budget and earned value exist and no rule holds; Not enough data otherwise.

<a id="schedule"></a>
## Schedules, progress and earned value

**What it is for.** P6 and MS Project remain scheduling masters. JAKH imports their activity and WBS structure and prepares reviewable progress facts. An imported file, an applied activity update and an accepted progress update are distinct stages.

### Steps

1. Select the project and upload a supported P6 XER/XML or MS Project XML file. Confirm the data date and whether to create missing WBS or draft progress.
2. Check the file to review detected format, matching codes and errors. Match full WBS identities rather than assuming a similar last code segment is the same work.
3. Apply a checked import. Inspect activity dates, duration, completion, float, criticality and predecessor information.
4. Review prepared progress against the released WBS budget and verified source evidence, then submit and accept it with the appropriate reviewer.
5. Review planned value, earned value, actual cost and forecast finish at the selected as-of date. Use the newest accepted source at that date.

### Screens

<img src="../../../addons/jakh_core/static/documentation/schedule-en.webp" alt="Activities from the programme, with planned and actual dates." width="900">

*Activities from the programme, with planned and actual dates.*<br>Menu: **Projects > Schedule > Schedule activities**. Shown for: Planning Engineer.

<img src="../../../addons/jakh_core/static/documentation/schedule-imports-en.webp" alt="Programme files that were imported." width="900">

*Programme files that were imported.*<br>Menu: **Projects > Schedule > Schedule imports (P6 / MS Project)**. Shown for: Planning Engineer.

### Check this

- An activity at zero percent is a recorded schedule fact; absent accepted progress is missing evidence. Do not treat the two as equivalent.
- A schedule update does not post labour, plant or supplier cost. Accept actual-cost feeds through their separate workflow.
- CPI/SPI are unavailable or not meaningful when their required denominators or progress coverage are missing. Check the underlying sources before presenting a performance ratio.

### Words used

- PV: budgeted value of work planned by the data date.
- EV: budgeted value of work actually earned by that date.
- AC: actual source cost to the same date.
- CPI = EV ÷ AC; SPI = EV ÷ PV when the denominators are valid.
- Finish variance compares current/forecast finish with the planned finish, not with an unrecorded promise.

<a id="forecast"></a>
## Cost forecasts, thresholds and exceptions

**What it is for.** Forecasts revise the expected final cost using actual cost and a reviewed cost-to-complete basis. Threshold policies detect exceptions in source-based metrics and assign review/escalation; they do not automatically repair the underlying transaction.

### Steps

1. Choose the project/WBS and as-of basis. Review actual cost and the remaining scope before preparing a forecast.
2. Document cost-to-complete assumptions and any source references; submit and approve through the required independent route.
3. Compare the approved forecast with revised budget, commitments and actual cost in the CVR.
4. Configure an authorized threshold policy with its metric, comparator, limit, project scope, owner and escalation period.
5. Evaluate the policy and investigate the alert’s source metric/date. Record the review and resolve or acknowledge through the available actions.

### Screens

<img src="../../../addons/jakh_core/static/documentation/portfolio-en.webp" alt="The dashboard of all projects." width="900">

*The dashboard of all projects.*<br>Menu: **Reports > Construction dashboards > Executive portfolio**. Shown for: Construction Director.

### Check this

- A forecast does not authorize a budget increase.
- An alert can remain valid until the source changes; deleting the alert is not a cost correction.
- Missing earned-value denominators/progress can make a ratio unavailable. Investigate missing data before setting a zero threshold to conceal it.

### Words used

- Forecast final cost includes the report’s eligible actual and remaining-cost basis.
- Budget variance and forecast variance answer different questions.
- Threshold comparison must use a compatible metric/unit.
- Escalation assigns overdue review, not automatic transaction approval.

<a id="mobilisation"></a>
## Project setup, mobilisation and demobilisation

**What it is for.** Mobilisation translates project setup into required people, facilities, plant, procurement and evidence. Its plan and templates organise work; approved orders, bookings and transfers remain the actual execution sources. Demobilisation closes physical and financial exposure.

### Steps

1. Finish the onboarding checklist for contract finance, project team, access and budget release.
2. Create a mobilisation plan for the project/contract, target date, duration and appropriate preliminaries WBS. Apply a reviewed template where suitable.
3. Review each item’s heading, quantity, source, timing, budget and evidence tasks, including HSE, induction and fire-safety readiness.
4. Submit and approve the plan through the required financial/project route. Create the linked procurement, requests and transfers through their actions.
5. Record completion of tasks with evidence and use the readiness checks before moving the site into operation.
6. Start demobilisation at the actual closeout stage; refresh the outstanding return/off-hire list, return assets, resolve losses/damage and confirm closure conditions.

### Screens

<img src="../../../addons/jakh_core/static/documentation/mobilisation-en.webp" alt="Plans that bring people, plant and permits to a new site." width="900">

*Plans that bring people, plant and permits to a new site.*<br>Menu: **Projects > Mobilisation > Mobilisation plans**. Shown for: Project Manager.

### Check this

- An item ticked complete is not a stock receipt, accepted hire or statutory safety sign-off.
- Keep fixed, time-related and removal preliminaries distinct and assign each to its intended WBS heading.
- A demobilisation report is derived from source transfers, returns, hire and write-offs; do not add arbitrary rows to its report.

### Words used

- Template is reusable planning content, not approval.
- Plan approval authorizes its governed next steps.
- Readiness tasks require their own evidence.
- Demobilised is a controlled end state after returns and obligations are resolved.

<a id="wip-adjustments"></a>
## Finance WIP policies and adjustment drafts

**What it is for.** Finance can prepare a balanced adjustment draft from an approved detailed month-end snapshot after explicitly configuring its accounting policy and dedicated accounts. Preparation does not post. Finance remains responsible for the applicable recognition method and approval.

### Steps

1. Open Finance & accounting → Finance set-up → WIP adjustment policies with a Finance or Construction Director role. AP/AR clerk capabilities cannot configure or post these adjustments.
2. Create a configuration draft in the selected company. Document the approved method, assumptions and permitted use of the WIP snapshot. Choose a company-currency general journal.
3. Choose three distinct active accounts: an under-billing asset, an over-billing liability and an income adjustment counterpart. The asset and liability accounts must be dedicated, without unattributed posted history. Reconcile legacy balances separately before activation.
4. Approve the Finance policy. One policy may be active in a company. Approved mappings and the documented basis are frozen.
5. Prepare, review and approve the project month-end snapshot through its existing workflow. WIP detail must be available. Open the approved snapshot and choose Prepare WIP adjustment draft.
6. JAKH compares the approved under/over-billing targets against posted project balances attributed to this policy through the snapshot period. It prepares only the difference and a balancing counterpart. An earlier draft for the project must be resolved first.
7. Review the draft, period, accounts, source snapshot and amounts. Repeated preparation opens the existing journal. The journal stays Draft with automatic posting disabled; an already matched target needs no adjustment.
8. Post using the native journal action after Finance review. Posting rechecks the source, delta, policy, period and project. Native reversals preserve project/policy attribution for subsequent balance calculations. Retire a policy only after drafts are resolved and every project WIP balance is cleared.

### Screens

<img src="../../../addons/jakh_core/static/documentation/wip-schedule-en.webp" alt="Work in progress: earned, billed and the difference." width="900">

*Work in progress: earned, billed and the difference.*<br>Menu: **Reports > Commercial & cash > WIP schedule**. Shown for: Chief Financial Officer (CFO).

### Check this

- A later posted adjustment blocks preparation for an earlier period. Follow the reviewed close sequence.
- Changing a draft amount, period, journal or source attribution cannot bypass the posting recheck. Regenerate or reconcile the basis rather than forcing a posting.
- A locked snapshot period cannot be silently moved to another date. Resolve the accounting close with Finance.
- Postings to active policy asset/liability accounts require controlled WIP attribution. Do not reuse these accounts for unrelated manual entries.
- This workflow is not a declaration that cost-to-cost revenue recognition is suitable for every contract or jurisdiction. Finance must approve the method before enabling the policy.

### Words used

- Target balance: under/over-billing amount frozen in the approved snapshot.
- Adjustment delta: target less the actual attributed posted balance, not another full cumulative target.
- Reversal: a native reversing journal whose copied lines retain the original project and policy.
- Dedicated account: a policy-controlled asset or liability account with no unattributed posted history at activation.
