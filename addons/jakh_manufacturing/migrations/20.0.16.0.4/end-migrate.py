"""Ended stoppages were stored with a downtime of zero, because each one had blocked its own hours in the calendar.
Count them again, so that the effectiveness report shows them."""
from odoo import SUPERUSER_ID, api, fields


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    ended = env['jakh.fabrication.stoppage'].search([('ended_on', '!=', False), ('timer_id.duration', '=', 0)])
    for row in ended.filtered(lambda row: row.timer_id and row.leave_id):
        row.timer_id.date_end = fields.Datetime.add(row.started_on, seconds=1)
        row._close_downtime(row.ended_on)
