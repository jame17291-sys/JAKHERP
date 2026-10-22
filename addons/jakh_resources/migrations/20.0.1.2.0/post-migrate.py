"""Existing maintenance requests: the new reported-on date starts from when they were entered.

Runs once when an existing database upgrades to this version.
"""


def migrate(cr, version):
    cr.execute("UPDATE maintenance_request SET jakh_reported_on = (create_date AT TIME ZONE 'UTC')::date WHERE create_date IS NOT NULL")
