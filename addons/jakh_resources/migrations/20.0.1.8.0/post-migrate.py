"""Internal rate cards and booking commitments (31 October 2026, plan E2; critique 24).

From this version allocating a plant booking records a commitment on its WBS line, and cancelling it
records the negative change. Bookings allocated before had no commitment, so each still allocated gets
an opening one now: its rate terms are frozen as at its first day (no rate card is approved yet, so its
plant register entry's hourly rate) and one commitment fact, dated today and noted as an opening
commitment, is appended. Ledger facts are never edited, and bookings that already have a commitment
are skipped, so running this again adds nothing. Bookings with actuals prepared or cancelled are left
as they are.
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['jakh.resource.assignment']._jakh_open_commitments()
