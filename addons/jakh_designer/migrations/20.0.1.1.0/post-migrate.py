"""Custom screens published before this version gain native to-dos, so automations can schedule them.

Runs once when an existing database upgrades to this version; new screens have them from the start.
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    models = env['jakh.designer.screen'].search([('model_id', '!=', False)]).model_id
    models.filtered(lambda model: not model.is_mail_activity).write({'is_mail_activity': True})
