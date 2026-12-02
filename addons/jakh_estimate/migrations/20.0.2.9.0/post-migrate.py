"""Tender clarifications keep plain text (demo walkthrough, 17 November 2026).

Question and answer are plain text fields, but text pasted or imported with HTML markup showed its tags
in the clarification list ("<p>Confirm the air/water-test standard…</p>"). New text is cleaned when it is
saved (jakh_estimate.models.tender.plain_text); this step cleans the existing rows the same way. Only rows
that contain markup change; every other value stays as typed.
"""
from odoo import SUPERUSER_ID, api

from odoo.addons.jakh_estimate.models.tender import CLARIFICATION_TEXT, plain_text


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    rows = env['jakh.tender.clarification'].with_context(active_test=False).search([])
    for row in rows:
        values = {name: plain_text(row[name]) for name in CLARIFICATION_TEXT}
        values = {name: value for name, value in values.items() if value != row[name]}
        if values:
            row.write(values)
