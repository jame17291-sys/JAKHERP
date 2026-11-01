"""Projects from before mobilisation plans (1 November 2026, plan M3; critique 53).

The set-up checklist gains a sixth step, "Mobilise", after contract activation. Projects that exist at this
upgrade were set up without a mobilisation plan: they are marked as needing none, so the step shows as not
applicable and their set-up progress stays where it was. A plan raised for one of them later still counts.
Only the new column is written; no business record is created or rewritten.
"""


def migrate(cr, version):
    if not version:
        return
    cr.execute('UPDATE project_project SET jakh_mobilisation_na = TRUE WHERE jakh_mobilisation_na IS NOT TRUE')
