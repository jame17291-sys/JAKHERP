"""R44 Automation Builder: a rule that is not running keeps no active schedule.

Before R44 a rule paused by a failure kept its five-minute schedule active (review risk, 18 November 2026).
This step only switches off the schedules (ir_cron) of rules that are not enabled. Rule rows, their definitions
and their delivery history are never written here: rules saved before R44 are read compatibly when they run.
"""


def migrate(cr, version):
    cr.execute("""UPDATE ir_cron SET active = FALSE
                  WHERE active AND id IN (SELECT cron_id FROM jakh_designer_automation
                                          WHERE cron_id IS NOT NULL AND NOT coalesce(enabled, FALSE))""")
