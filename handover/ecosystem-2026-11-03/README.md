# Native capability integration — 3 November 2026

Scope authorized after the native-source audit: connect useful existing foundations to JAKH's workflows, permissions, project costs and bilingual navigation. Production has not been deployed. See [implementation decisions](PLAN.md).

## What is connected

| Capability | User path and behavior |
|---|---|
| Project expenses | Expenses & reimbursements → native claim → Project WBS → receipt → separate approval → Finance posting. Submission/approval does not create project actual cost. Each posted expense GL line creates one immutable actual-cost fact and native credits offset its original dimensions. Employee-paid and company-paid claims are covered. |
| Internal training | HR → Training & induction → courses and Training & renewals. Employees use My training. Practical learning material, assignment, optional scored native assessment, supporting attendance evidence and separate reviewed completion feed a renewal date. Mobilisation tasks can link reviewed, current site inductions. |
| Stores traceability | Reviewed Storekeeper/Inventory Manager capabilities expose lots/serials, locations/routes, batches/packages and delivery signatures. Existing products and quants keep their tracking. Tracked site and repair returns must retain an issued lot and cannot exceed its remaining issued quantity. |
| Equipment repairs | Extend existing Maintenance → parts issue/return workflow, preserving equipment, native stock and accounting provenance. A second native Repair app is intentionally not installed. |
| Personal reports | Reports → Saved Dashboards → My Dashboard. In a native list/graph/pivot, use Actions menu → Dashboard → Add to my dashboard to save a permitted view. This supplements the six construction overviews. |
| Runtime inventory | Explicit `board`, `hr_expense`, `survey` dependencies and their closure. Existing declared Saudi accounting libraries are reconciled as available code; no company country/chart/tax configuration is changed. |

## Permissions and evidence

Designation additions are seeded once. Existing users retain their reviewed grants until an administrator previews and reapplies their designation through Manage Employee Access. This avoids silently expanding staff permissions during an upgrade. Training managers are HR/Quality roles; native expense approvers are HR/Project Managers and Finance, with normal native employee/team restrictions. Finance posting still requires a JAKH Finance/Director role. Read-only auditors cannot change claims or training evidence.

Courses, assignments, assessments and responses obey company rules; project-linked records obey existing project scope. Learners read their own assignment and cannot approve completion, edit reviewed evidence or use another learner's assessment link. Assessment tokens alone are insufficient: the authenticated learner must match. Assigned material/questions/scoring are retained; duplicate the course and assessment for a revision. No public course portal or statutory competence certificate is introduced.

Existing accounting, CVR, P6/Jisr master boundaries, payroll, customer isolation, offline-demo transport guards and approval chains remain. Consignment ownership is not automatically enabled; manufacturing, POS, marketing automation and calendar/service enrollment remain outside scope.

## Verification and continuation

Final verification and retained-preview evidence are recorded in [VERIFICATION.md](VERIFICATION.md). Native tests run only in the separate marked synthetic acceptance database, never over retained practice records. On another laptop, follow [relocation](../../deploy/RELOCATION.md); source is in GitHub, while the local demo database/filestore require a separate private transfer.

Future hosting must rebuild the base runtime with the expanded inventory before applying the JAKH overlay. An older base image cannot supply newly required native modules. Follow the current release procedure; do not point historical launchers at retained data or use a source rollback as a database rollback.
