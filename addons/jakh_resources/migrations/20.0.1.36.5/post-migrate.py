"""Refresh the stored field shared with hr.employee.public on existing demos."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    if not env['ir.config_parameter'].get_bool('jakh_branding.demonstration_database'):
        return
    rows = env['hr.employee'].with_context(active_test=False).search([
        ('name', '=', 'Fictional demonstration presenter'), ('user_id', '!=', False)])
    if not rows:
        return
    users = rows.user_id
    before = [(u.id, u.login, u.partner_id.email) for u in users]
    env.add_to_compute(rows._fields['work_email'], rows)
    rows._recompute_recordset(['work_email'])
    rows.flush_recordset(['work_email'])
    if any(rows.mapped('work_email')) or before != [(u.id, u.login, u.partner_id.email) for u in users]:
        raise ValueError('Presenter directory redaction failed')
