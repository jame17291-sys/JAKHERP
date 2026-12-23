# JAKH Health Check

A read-only check of how a company is set up in JAKH: access, approvals, accounting, master data and
projects. It never changes a business record, uses no AI, and sends nothing outside JAKH.

HC-03 and HC-04 ship the access and approval checks below. Accounting, master data, projects,
comparison, accepted risks and the reporting screens are later tickets.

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
