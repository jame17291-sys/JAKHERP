# JAKH Health Check

A read-only check of how a company is set up in JAKH: access, approvals, accounting, master data and
projects. Running a check never changes a business record, uses AI or sends data outside JAKH.

HC-03 through HC-06 cover access, approvals, accounting, master data and projects.
## Review guide and summaries (HC-09 and HC-10)

Open Reports → System and governance → Health Check → Review guide. The read-only guide is
available even before the first run. With only the designated sales-demo company selected, it
also shows fictional findings for access, approvals, accounting, master data and projects.
System administrators without director or auditor rights see the first two areas only.
The examples are generated on screen. They never enter a run, comparison, decision or export.
Both the demonstration flag and the matching sales-demo manifest are required.

A finished run shows six totals computed locally from results the viewer may read. High or critical
checks are a subset of checks with findings. Counts include accepted risks and records can appear
under more than one check. Incomplete checks and inapplicable checks have separate counts.

Where AI Review is available, use it on a finished run to request an explanation. Only the six
totals and their labels enter the evidence pack. The screen description supplies fixed instructions,
a title and date context. No business rows, identities, risk reasons, monetary values, client text or
raw facts enter the pack. The standard review gates, disclosure, limits and verifier apply.
Provider-off mode uses only the local overview. The demo keeps Claude disabled.

## Review a run (HC-07 and HC-08)

Open Reports → System and governance → Health Check (Z10). A Construction Director or system
administrator can start a run for the current company. Refresh after the queue finishes. Select
a result for the retained findings. PDF and Excel use the reader's current access, with no
amounts, raw facts or internal matching keys. Each check counts all findings, including accepted risks.

Comparison uses the previous finished run for the same company and check. Stable keys identify
records, and facts keys distinguish changed findings. When a prior list is incomplete, an unseen
record has no reliable baseline. Cleared counts require two complete, comparable lists. A dash
means unknown. Failed and inapplicable checks never imply resolution.

Only a Construction Director with write access can accept a finding from the latest completed run
of the current company. Give a reason and an inclusive end date in Dubai. The latest decision
applies only to matching facts while unexpired. Risk status reflects current decisions, even on
older runs. Review the history under Reports → Audit & data quality → Accepted risks. The audit
event identifies the decision and actor. The business record stays unchanged.

| Code | Finding |
| --- | --- |
| A1 | The company has no active Construction Director. |
| A2 | The company exceeds the active system administrator limit (default 3). |
| A3 | An active internal user last signed in more than 90 days ago by default. |
| A4 | An active internal user has no sign-in history. |
| A5 | An active portal user also holds a JAKH role that grants internal access. |
| A6 | An auditor has an additional group whose ACL grants create, write or delete access. |
| A7 | A system administrator, Construction Director or Finance user can access multiple companies. Review the assignment. |
| B1 | An active company rule has no steps. |
| B2 | An active company rule allows submitters to approve. |
| B3 | A pending request has nobody eligible to decide its current step, including escalation and delegation. |
| B4 | A pending request's step deadline is earlier than today in Dubai. |
| B5 | The amount and project scope of a later rule is fully covered by an earlier rule for the same document type. |
| B6 | A current delegation has an ineligible stand-in, or the stand-in cannot read the document type or give a required final approval in the company. |
| C1 | No active sales journal. |
| C2 | No active purchase journal. |
| C3 | No active bank or cash journal. |
| C4 | An active sales, purchase, bank or cash journal lacks an active default account. |
| D1 | A customer or supplier has neither phone nor email on the main contact. |
| D2 | A customer or supplier lacks a country on the main contact. |
| D3 | A product variant offered for sale or purchase lacks an internal reference. |
| E1 | A project has no manager, or the manager is inactive, external or outside the company. |
| E2 | A project has reached its start date without any non-summary work packages. |
| E3 | A project has reached its start date with work packages but none released. |

HC-05 covers accounting setup. HC-06 covers master data and project setup. These findings prompt review.
They do not change records, certify accounts or block transactions. The checks use active records owned by
the company. Shared contacts and products are excluded. A positive customer or supplier rank identifies
a trading contact. Project templates and the configured internal timesheet project are excluded.
Projects with no start date or a future start date are outside E2 and E3. Dates use Dubai time.
The new checks keep up to 200 record references per rule in ID order and count all matching records.
They do not copy contact details or monetary values into the findings.

Administrators can change `jakh_health.a2.most` and `jakh_health.a3.days` in system parameters.
Auditor role conflicts are based on assigned ACLs. A write guard or record rule may still prevent a particular write.

## What is here

- `lib/registry.py` (no database): what a check is, what it may answer, and the keys that let runs be compared.
- `models/check.py`: where addons declare checks, and how one is run safely.
- `models/run.py`: asking for a run, the queue, recovery after a stopped worker, the monthly schedule.
- `models/result.py`: results, flagged records and accepted risks.

## Adding a check

Extend `jakh.health.check`, from any addon that depends on this one:

    class HealthCheck(models.AbstractModel):
        _inherit = 'jakh.health.check'

        def _jakh_health_checks(self):
            return super()._jakh_health_checks() + [
                registry.Check('A2', 'access', 'medium', _lt('Number of administrators'), '_check_administrators',
                               thresholds={'most': 3})]

        def _check_administrators(self, context):
            people = ...    # name context.company in every query: checks read with elevated rights
            return registry.found([registry.Item('res.users', person.id) for person in people])

An administrator changes a threshold with the system parameter `jakh_health.a2.most`.

## Rules the engine keeps

- **Nothing changes.** A check runs in a savepoint that PostgreSQL holds read-only and that is always rolled back.
- **One check never stops the others.** An error, or more than 20 seconds, gives "Could not check". The database
  statement is stopped at the limit. Python code cannot be stopped from outside, so a late answer is thrown
  away; a check with a long loop must limit itself.
- **"Could not check" is never "Passed"**, and a check removed during a run is "Could not check" too.
- **One company.** An answer holding another company's record is refused whole.
- **One active run per company**, kept by the database. Results are saved check by check, so a stopped worker's
  run carries on, three times at most.
- **At most 200 records per check** are kept, the worst first, with the true total.
- **Who reads.** Construction Directors and read-only auditors read everything; a system administrator reads the
  access and approval areas. Nobody writes. Amounts need financial access. A record's name is shown only to
  people who may open it, and the facts and keys are never readable outside the server.

Runs are kept for 24 months. Each request and each finish is in the business audit log.
