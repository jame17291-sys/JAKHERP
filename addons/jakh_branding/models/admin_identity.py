from odoo import fields, models


class IrSequence(models.Model):
    _inherit = 'ir.sequence'

    padding = fields.Integer(
        help="JAKH ERP adds zeros to the left of the next number until it reaches the configured sequence size.")


class IrUiMenu(models.Model):
    _inherit = 'ir.ui.menu'

    group_ids = fields.Many2many(
        help="Menu visibility follows the selected groups. If no groups are selected, JAKH ERP uses read access to the linked model.")


class IrMailServer(models.Model):
    _inherit = 'ir.mail_server'

    from_filter = fields.Char(
        help="Comma-separated list of addresses or domains for which this server can be used, for example notification@example.com or example.com.")
