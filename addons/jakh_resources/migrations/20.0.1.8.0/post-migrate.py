"""Internal rate cards and booking commitments (31 October 2026, plan E2; critique 24).

From this version allocating a plant booking records a commitment on its WBS line, and cancelling it
records the negative change. Bookings allocated before had no commitment, so each still allocated gets
an opening one now: its rate terms are frozen as at its first day (no rate card is approved yet, so its
plant register entry's hourly rate) and one commitment fact, dated today and noted as an opening
commitment, is appended. Ledger facts are never edited, and bookings that already have a commitment
are skipped, so running this again adds nothing. Bookings with actuals prepared or cancelled are left
as they are.

From this version only Finance changes a booking's actual cost, and preparing actuals otherwise prices
the booking at its frozen rate. Before, project managers typed the actual cost and preparing actuals
posted it, so a booking still allocated with an amount typed keeps that amount as the one Finance set,
with a reason saying so, audited; running this again changes nothing.
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    Booking = env['jakh.resource.assignment']
    Booking._jakh_keep_entered_actual_costs()
    Booking._jakh_open_commitments()
