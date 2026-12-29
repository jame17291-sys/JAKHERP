"""What poor quality costs: goods written off, less what was recovered. The workshop adds its scrap and its repairs."""
from odoo import _, api, fields, models
from odoo.tools import SQL


class QualityCost(models.Model):
    _name = 'jakh.quality.cost'
    _description = 'Cost of poor quality'
    _auto = False
    _order = 'date desc, id'
    _depends = {
        'jakh.quality.rejection': ['company_id', 'project_id', 'product_id', 'partner_id', 'approved_at', 'loss_amount'],
        'jakh.quality.recovery': ['company_id', 'project_id', 'product_id', 'done_at', 'value', 'state', 'rejection_id'],
    }

    company_id = fields.Many2one('res.company', readonly=True)
    project_id = fields.Many2one('project.project', readonly=True)
    product_id = fields.Many2one('product.product', string='Product', readonly=True)
    partner_id = fields.Many2one('res.partner', string='Supplier', readonly=True)
    date = fields.Date(readonly=True)
    kind = fields.Selection([('rejected', 'Rejected goods written off'), ('recovered', 'Value recovered')], string='Cost', readonly=True)
    source_id = fields.Many2oneReference(model_field='source_model', readonly=True)
    source_model = fields.Char(readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    amount = fields.Monetary(readonly=True, help='A loss is positive. Value that came back into the store is negative.')

    @api.model
    def _sources(self):
        """Queries with the same columns: id, company, project, product, supplier, date, kind, source model, source id, amount."""
        return [
            SQL("""SELECT id::bigint * 8, company_id, project_id, product_id, partner_id, approved_at::date, 'rejected', 'jakh.quality.rejection', id,
                          loss_amount FROM jakh_quality_rejection WHERE loss_amount != 0"""),
            SQL("""SELECT back.id::bigint * 8 + 1, back.company_id, back.project_id, back.product_id, goods.partner_id, back.done_at::date, 'recovered',
                          'jakh.quality.recovery', back.id, -back.value
                     FROM jakh_quality_recovery back LEFT JOIN jakh_quality_rejection goods ON goods.id = back.rejection_id
                    WHERE back.state = 'done' AND back.value != 0"""),
        ]

    @property
    def _table_sql(self):
        return SQL("""(SELECT * FROM (%s) AS cost (id, company_id, project_id, product_id, partner_id, date, kind, source_model, source_id, amount))""",
                   SQL(' UNION ALL ').join(self._sources()))

    def action_open_source(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': _('Cost of poor quality'), 'res_model': self.source_model, 'res_id': self.source_id,
                'view_mode': 'form', 'views': [(False, 'form')]}
