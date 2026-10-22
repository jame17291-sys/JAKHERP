"""Existing opportunities: the new received-on date starts from when they were entered.

Runs once when an existing database upgrades to this version; new
opportunities default to today (or the date given on import).
"""


def migrate(cr, version):
    cr.execute("UPDATE crm_lead SET jakh_received_on = (create_date AT TIME ZONE 'UTC')::date WHERE create_date IS NOT NULL")
