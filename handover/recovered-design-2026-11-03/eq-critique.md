<!-- Historical Claude design recovered from its recorded file reads on 3 November 2026. Owner decisions and current repository instructions take precedence over historical commands and paths. -->
The design is broadly right, but it has three blocking problems; the full list is below:

- **Skipped steps:** the approval-engine extension would let a skipped or empty step bypass the releasing site's consent, or let a requester approve their own request.
- **Missing rights:** the plant and stores teams lack the rights the design gives them.
- **Stranded commitments:** company-owned purchases made through project requisitions would leave permanent commitments on the project.

I read the code only. Nothing was edited or run. Evidence paths are under <WORKSPACE>/erp/addons/ unless shown in full.

## A. Corrections to the "facts checked" in section 0

1. **0.1 is correct, with one small fix.** `_record` starts at jakh_operations/models/project_control.py:90. The `stock.move` → `material` rule is at line 230, not 229.
2. **0.2 is correct, and the fix needs more than a filter change.** `_record` only fills the BOQ line, location and discipline through `purchase_line_id.jakh_request_line_id` (project_control.py:119-124).
   - Direct PO receipts and bills therefore also need their dimensions taken from the PO line (`jakh_wbs_id` and its own BOQ, location and discipline).
   - The bill path skips stocked real-time goods and any line not on an expense account (project_control.py:813-821). The direct-PO fix must keep both rules.
3. **0.3 is only partly right.**
   - `stock_maintenance` adds `location_id` as a plain editable field (engine-source .../stock_maintenance/models/maintenance.py:9). It has no stock-move behaviour, and any equipment manager can retype it.
   - `jakh_resources/__manifest__.py` does not depend on `stock_maintenance`, `hr_skills` or `hr_maintenance`. All three are installed only because of auto-install. The design uses fields from each, so they must become explicit dependencies.
4. **0.5 is incomplete. The engine has three further rules the design breaks.**
   - The last step must be a group, or named people, holding the document's own approval rights (approvals.py:54-73).
   - "Submitter cannot approve" also excludes anyone who decided an earlier step (approvals.py:224-226).
   - A document with no matching rule keeps its own approval (approval_bindings.py docstring).
5. **0.7 is wrong about the plant menus.** `menu_plant_register` is for the plant group only. `menu_site_resources` is for the Director and Project Managers (resource_workflow_views.xml:10-11). They open the same action for different people, so they are not duplicates. Removing `menu_site_resources` in E1 takes away the only way Directors and PMs reach the register and labour crews.
6. **0.10 is missing a key fact.** Neither the plant group nor the storekeeper group includes the financial-data group (jakh_core/security/access_roles.xml:18-28). The Plant & Equipment Manager designation is equipment manager + fleet manager + plant group only (jakh_resources/data/access_presets.xml:17-23). That designation cannot read the ledger, rates or any amount.

## B. Approval engine: blocking issues

7. **Never skip a step because its approver list is empty.** Under the submitter rule, the releasing PM drops out whenever they also decided step 1 or submitted the request. That is common when one PM runs both sites, so "releasing_pm" would be empty and consent silently skipped. An empty step should escalate to a fallback group, such as the Director, and never auto-skip.
8. **Remove "if every step is skipped, approve at once".** The document's own approval would then run as the submitter, which defeats the submitter rule. Require at least one decision by someone other than the submitter.
9. **The final-step check stops holding once steps are conditional.** When the conditional Director step is skipped, the last decider is the releasing PM or the plant or stores user. The document's own approval then runs under that user. Either keep an unconditional last step, or re-check the document's own approval groups at run time.
10. **The releasing PM cannot see or open the request.** Requests are limited to the requesting project's readers (ir.access.csv:85-87), and the inbox hides anything the approver cannot read (approvals.py:450-452).
    - Option one: give the source projects' managers a read rule on the request, without amounts.
    - Option two (simpler): take consent on the transfer document, which both projects can read. Drop step 3 from the request.
11. **The inbox leaks amounts to people without financial rights.** `_row` returns the amount computed with full rights, and approvals.js:52-56 displays it.
    - This already happens today: a site engineer's own requisition shows its priced amount under "My submissions".
    - Binding the equipment request would also show estimated costs to plant and stores approvers.
    - Fix: hide the amount unless the user has financial rights, before adding the binding.
12. **"Money is approved once" is false.** The recommended requisition rule starts with a Project Manager step (approvals.py:113-115), so the PM approves the need on the request and again on the generated requisition. Rules can only filter by project and amount, not by origin. Either add a condition that skips the PM step for requisitions from an approved request, or drop the claim.
13. **Amount bands are chosen before the price is known.** The approval amount is fixed when the request is submitted, but the source (hire, lease or buy) is only chosen at the sourcing step. Base routing on step conditions evaluated at each step, and add a fast route for low-value tools (stores step only).
14. **New companies need a safe default.** Until a manager loads the recommended rules, the request falls back to its own approval. That default must itself be multi-party or limited to managers, not a single click by the PM.

## C. Rights, designations and workspaces (contradicts "no new rights outside the reviewed designations")

15. **The plant group has none of the rights the design gives it.**
    - It cannot write bookings: create, write, approve and cancel all require Director or PM (resource_workflow.py:63, 73, 110, 160).
    - It cannot create ledger facts (ir.access.csv:136-144 has no plant row), and `_record` checks create rights.
    - It cannot create actual-cost feeds (ir.access.csv:181-185) or requisitions (ir.access.csv:80-87).
    - So "plant allocates", the "Prepare internal hire charges" button and plant-run Fulfil would all fail.
    - Either run these steps server-side with the real user audited, or present an explicit privilege-matrix change. access_roles.xml says changes need owner approval.
16. **Storekeepers can only read and update material requests** (ir.access.csv:49-53, 400). "Fulfil into material issues" by stores needs the same decision as item 15.
17. **Plant cost reports and KPIs are not visible to the plant designation.** These are Q06 recovery, Q07 cost by machine, the role-centre KPIs "cost this month" and "internal hire recovery", rate-card drafts, and the request's estimated costs. Either give the Plant & Equipment Manager financial-data rights (owner decision), or show quantities only (hours, days, units) to plant.
18. **Workspace defaults (jakh_core/models/workspace.py:39-79) are not handled.** Most designations list exact menus, so new menus will not appear for them.
    - The site engineer workspace has no plant menu, so engineers would not see Equipment & tool requests.
    - Storekeepers would not see sourcing work, and nobody would see the per-area Analysis menus.
    - Moving threshold alerts to My Work hides them unless they are added to the always-shown menus.
    - "My Dashboard" under Reports is hidden for designations without Reports (plant manager, site engineer, storekeeper, estimator), which contradicts "Z03 Everyone".
    - Each slice must update `DEFAULT_WORKSPACES` and the always-shown list, with a test.
19. **Other-project names leak through the availability snapshot.** It is stored as HTML on the request, so anyone who can read the request sees other projects' names. Restrict that field to plant, stores and the Director.

## D. Ledger and cost model

20. **Do not backfill `cost_source` with SQL.** The ledger refuses every write (project_control.py:66-73), and the backfill guesses wrong: old hire PO lines default to subcontract (cost_control.py:22-27). Store `cost_source` only on new facts and derive it for old rows inside the cost-analysis view, keyed on source type.
21. **Purchases that become company property must not commit a project.** A requisition requires a project and a WBS line (procurement.py:58-61) and records a commitment when approved.
    - This covers capital purchases (bill to an asset account, so no actual cost ever) and returnables or yard stock (loaned, never issued).
    - Their commitment would stay on the project forever, and the cost-at-completion formula `max(budget, committed, actual)` (cost_control.py:207) would inflate.
    - "Capital purchase: no commitment on the project" is therefore false. These need a company-level purchase route, or a commitment release when the goods become yard stock.
22. **Hire extensions cannot work as described.** No requisition amendment exists. Requisition-linked PO quantities must match the approved requisition (procurement.py:299-310), and only direct PO lines keep their commitments in step (cost_control.py:122-126). Use a new requisition for each extension, or build a requisition revision.
23. **The hire-in "accrual" needs one consistent meaning.** Receipt facts are cumulative exposure and are never reversed when goods are billed (the CVR shows them separately; project_control.py:663-702).
    - The E6 test "accrual is reversed once the bill arrives" contradicts this.
    - It also posts no GL accrual, so the profit and loss stays understated.
    - Choose one: a ledger exposure only (no reversal), or a real finance accrual journal with reversal.
24. **Existing allocated bookings need a migration rule.** They have no commitment, so cancelling one after E2 would post a negative commitment against nothing. Either post an opening commitment at upgrade or exempt older bookings.
25. **The single-feed booking flow must change.** Today `action_prepare_actual` makes one feed per booking and closes it (resource_workflow.py:133-157). Hour meters are only updated at that point (jakh_resources/models/meters.py:187-203).
    - With monthly charges, a 12-month booking would never update the meter, and hour-based servicing would stop.
    - Update meters from each charge or from approved diary hours.
    - Block typing `actual_cost` on hired-in or borrowed bookings, or they will double-count with the supplier bill.
26. **Two sources of accounts.** The design adds expense and recovery accounts on equipment categories, while site resources already hold a finance-only journal and accounts (resource_workflow.py:21-25). State which wins.
27. **The recovery account must reduce expense, not count as revenue.** Otherwise company profit and loss is grossed up. Add an analytic account for the plant cost centre (or per machine) on depreciation, repair parts and recovery entries. Without it, Q06 "recovery vs ownership cost" has no source, because the ledger requires a project and WBS line on every fact.
28. **Returnable stock never loses value.** Low-value reusables held as stock and charged by quantity × days stay at full cost in inventory while recovery accumulates. Add a periodic write-down, or a pooled asset with depreciation, and get finance sign-off.
29. **Decide which cost type wins.** Section 1.3 takes it from the product category. Section 2.6 says "category or the preliminaries line". A preliminaries item issued to a direct-works WBS line, or the reverse, needs one rule. Recommendation: a WBS line flagged as preliminaries wins.
30. **The cost-analysis view must reconcile to the CVR.** Budget revisions may have no cost type, and budget lines may not add up to `budget_amount` (cost_control.py:213-223, the "Not by cost type" row). Include an unallocated bucket, and add a test that view totals equal the CVR's revised budget, not only the ledger facts.
31. **Missing: a reconciliation of the project analytic accounts in the GL against the ledger.** This is the control that would have caught the direct-PO defect. Add it to the catalogue under audit and data quality.

## E. Plant and tools operations

32. **Pick one source of truth for "where is it".** Charges follow bookings, but "where is" follows the editable `location_id`, and the two can disagree. Derive project and status from the active booking or transfer, lock manual edits of `location_id` on registered units, and drive the in-transit state from the transfer record (transit locations fail the field's internal-only filter).
33. **Keep returnable locations out of the store's stock area.** Material-request availability counts everything inside the source location (material_workflow.py:90), so loaned returnables would show as issuable stock.
34. **Only approved diaries should drive hourly charges.** The diary has draft, submitted and approved states (site_controls.py:191). The site engineer who writes it also chooses the idle cause that decides whether the project pays. Require plant or PM confirmation of idle causes, freeze hours once charged, and post late changes as correction rows. Charge corrections should be credit rows, as feeds already are, and charges dated in a locked accounting period must post in the next open one (PLANT.md principle).
35. **"No-work idle is not charged" only works for hourly units.** Units on a day, week or month rate charge every day on site. Say so, and limit the E3 test to hourly units.
36. **Set day-counting rules for UAE.** Many UAE hire rates count 26 working days a month, not calendar days. Use the company's working calendar with MoHRE holidays for day and month bases (owner memory: UAE calendar only).
37. **Request by capability, not just category.** "Can do the job" needs structured attributes (tonnage, reach, kVA). Free-text specification will not find substitute units.
38. **Lifting equipment and operators need certificates, enforced.**
    - `hr_skills` certifications carry `valid_to` (engine hr_skills/models/hr_employee_skill.py:24-30). For lifting categories, an expired operator certificate should block, not warn (owner decision).
    - Equipment third-party inspection expiry is out of scope in PLANT.md and planned for Phase 3. Make it a stated dependency, or block lifting gear without a valid inspection.
39. **Own vehicles are deferred but needed earlier.** E5 relies on "own vehicle booking" for transport, and 1.7 seeds vehicles (labour buses, tankers, low-beds). Fleet-to-project is deferred to E8, and Fleet vehicles are not bookable plant. Pull a minimal vehicle-as-equipment link forward, or drop own-vehicle transport from E5.
40. **A transfer can arrive but fail to book.** The receiving booking runs the budget check on arrival; in block mode, a unit physically on site B cannot be allocated. Run the check when the request or transfer is approved.
41. **Leases over 12 months should not be project requisitions, even in version 1.** The full term would be committed to the first project and would not follow the unit. Route them like owned plant (internal hire), with lease cost on the plant cost centre.
42. **Fuel has no route when it is inside the rate.** Material requests always need a project, WBS line and BOQ line. Reuse the plant-repairs consumption location from slice 3 for fuel.
43. **Borrowing from a sister company is another legal entity.** Availability is limited to one company, and this needs intercompany invoices with 5% UAE VAT unless in a VAT group. Say it is out of version 1, or design it.
44. **Fulfil must split requisitions.** A requisition has one WBS line and one supplier (procurement.py:61-64), so Fulfil must create one per WBS line and supplier.
45. **Missing: check hire bills against on-hire days.** Supplier bills should be matched to the hire order's on-hire period, with days after the off-hire reference flagged.
46. **Missing: link client-caused standby to the claims register,** so it can be recovered from the client.
47. **The labour-burden alternative cannot type its cost.** The existing allocation run always posts the cost type "overhead" (cost_allocation.py). The burden option needs a selectable cost type, or must be dropped.

## F. Mobilisation and preliminaries

48. **Preliminaries cost and client BOQ lines will not link.** A cost fact's BOQ line must sit on the same WBS line (construction_dimensions.py:24-25), and each contract line has one WBS line. Costs on per-heading child WBS lines cannot carry the client's preliminaries BOQ line, so M03 recovery and reimbursable billing would break. Handover must create the client's preliminaries BOQ items as the children of the preliminaries section, or M03 must map headings to items.
49. **Certificates cannot exceed contract quantity** (services.py:58-62).
    - Reimbursable lines whose cost plus markup passes the line value cannot be certified without a variation.
    - Time-related lines stop at 100% after the original duration, so an extension of time needs a variation to extend them.
    - Reimbursable owned plant should use client-agreed rates, not internal cost rates; the rate card has no billing rate.
50. **Preliminaries lines must enter the approved estimate's snapshot.** Handover reads `approved_version_id.snapshot_json` (jakh_workflow/handover.py:75, 101), so the new lines must be in it and in the audit fields.
51. **Old projects cannot be restructured.** Released WBS lines lock `parent_id` and budget (foundation.py:107-108), and existing projects carry "Allocated site indirects" on every line. State they stay as they are, or define a budget-revision transfer. Reports must handle both models.
52. **WBS parent lines need rules.** Postings to parent lines must be blocked, and roll-up must be defined. The CVR and cost control list WBS lines flat (project_control.py:676).
53. **The "mobilise" step is in the wrong place.** Advance documents require an active contract (closeout_workflow.py:155-159), so "advance invoiced" cannot finish before "activate". Put the step after activate. Also mark old projects as not applicable, or their set-up progress drops below 100%.
54. **Material requests still require a building or location** (material_workflow.py:59). Making the BOQ line optional is not enough for site-wide preliminaries.
55. **Do not push services through equipment requests.** Permits, utility connections and fees should go straight to requisitions or tasks. Permit tasks should link to the Phase 3 permit and expiry register (ROADMAP.md:204-209), not build a parallel list.

## G. Reports and dashboards

56. **Disable public dashboard share links.** Any internal user can create a public link with a copy of the data (engine spreadsheet_dashboard/controllers/share.py:13, `auth='public'`; ir.access.csv line 8 grants share creation to every internal user). JAKH does not restrict it.
57. **The status totals table is wrong.** My count is KEEP 4, CHANGE 8, MOVE 1, MERGE 5, LINK 30, BUILD 26, LATER 10 (total 84). The design says 5, 7, 1, 6, 32, 23, 10.
58. **"One is removed" understates R1.** R1 also removes `menu_quality_reports`, `menu_document_reports` and `menu_variation_register`, merges five more and moves `menu_budget_lines`. `action_company_cashflow` is used by role centres (role_centre.py, role_centre_delivery.py).
59. **The catalogue misses statutory and control reports.**
    - A UAE VAT return: `l10n_ae` is installed, but tax report folders are empty in Community.
    - The GL-to-ledger reconciliation from item 31.
    - A data-quality list: diary equipment not linked to a unit, facts without a cost type, hire-ins with no hire order.
60. **Extending snapshot lines with cost type changes their grain.** Previous-period comparisons and locked approved snapshots break (cost_snapshot.py:141-171). Add a child table instead, and start the trend from the cut-over month.
61. **R1's own test contradicts Z01.** The test says no configuration screen may sit under Reports, but Z01 keeps Scheduled reports (a configuration screen) there.
62. **Hide LATER entries from users,** or the hub lists reports that do not exist.
63. **The catalogue should respect workspaces,** or explicitly decide not to. Otherwise the hub shows what the workspace deliberately hid.
64. **Installing `board` touches the framework snapshot.** It is missing from the laptop snapshot (108 addons), so native tests cannot install it. Per CLAUDE.md, that goes through `erp/scripts/build_framework_fork.py`.

## H. Over-built or out of sequence

65. **Too many personal-dashboard mechanisms for an owner who already finds reports complicated.**
    - The design has role centres, role-centre pins, `board`, six spreadsheet dashboards, a hub, a month-end pack and scheduled packs.
    - Pins and `board` do the same job. Keep `board`, which needs no custom code, and drop pins, which also need a sixth role-centre section (dashboard.py:22).
    - Ship D1-D6 only after the cost-analysis dataset proves itself.
66. **The engine extension is a core change for one use.** Document roles, conditions and pre-step checks would affect all 19 bound document types, mainly to serve the releasing-site consent. Take consent on the transfer document (item 10) and keep the engine change to step conditions.
67. **The plan overlaps the roadmap.** Diary-to-plant linking overlaps Phase 2 (mobile site log). Trend analytics and dashboards overlap Phase 4, and the permit register overlaps Phase 3. Show this to the owner as reordering the roadmap. r15 is still not deployed (deploy/CURRENT-RELEASE.md), and everything here builds on top of it.

## I. Owner decisions to add to section 5

68. Whether the Plant & Equipment Manager sees cost (item 17).
69. Who pays for damage beyond fair wear on return. PLANT.md decision 3 keeps repairs with the machine.
70. The UAE day-count convention for day and month rates (item 36).
71. Whether lifting operators with lapsed certificates are blocked (item 38).
72. How returnable stock loses value (item 28).
