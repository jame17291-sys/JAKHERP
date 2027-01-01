"""The steel sections the company uses: their weight, and the stock material each one is cut from."""
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from ..lib import sections


class Section(models.Model):
    _name = 'jakh.steel.section'
    _description = 'Steel section'
    _inherit = ['jakh.audit.mixin']
    _order = 'name, grade, id'
    _check_company_auto = True

    name = fields.Char(string='Section', required=True, help='As the drawings write it, for example IPE300, UB406*178*60 or PL10*200.')
    grade = fields.Char(string='Steel grade', help='Empty: every grade.')
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    product_id = fields.Many2one('product.product', string='Stock material', check_company=True, ondelete='restrict',
                                 help='The bar or sheet in the store that this section is cut from.')
    stock_length_mm = fields.Float(string='Bar or sheet length (mm)', default=12000, digits=(16, 1))
    stock_width_mm = fields.Float(string='Sheet width (mm)', digits=(16, 1))
    own_weight = fields.Float(string='Weight to use (kg/m)', digits=(16, 3), help='Enter it only when the calculated weight is missing or differs from your supplier\'s table.')
    own_surface = fields.Float(string='Surface to use (m²/m)', digits=(16, 4))
    metre_weight = fields.Float(compute='_compute_metre', string='Weight (kg/m)', digits=(16, 3))
    metre_surface = fields.Float(compute='_compute_metre', string='Surface (m²/m)', digits=(16, 4))
    kind = fields.Selection([('bar', 'Bar or profile'), ('sheet', 'Plate')], compute='_compute_metre', string='Kind')
    _once = models.UniqueIndex("(company_id, name, COALESCE(grade, ''))", 'This section and grade are in the list already.')
    _numbers = models.Constraint('CHECK(stock_length_mm >= 0 AND stock_width_mm >= 0 AND own_weight >= 0 AND own_surface >= 0)', 'Enter positive numbers.')
    _jakh_audit_fields = ('name', 'grade', 'product_id', 'own_weight', 'own_surface')

    @api.depends('name', 'own_weight', 'own_surface')
    def _compute_metre(self):
        for row in self:
            row.metre_weight = row.own_weight or sections.metre_weight(row.name)
            row.metre_surface = row.own_surface or sections.metre_surface(row.name)
            row.kind = sections.kind(row.name)

    @api.depends('name', 'grade')
    def _compute_display_name(self):
        for row in self:
            row.display_name = ' · '.join(filter(None, (row.name, row.grade)))

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._clean(vals) for vals in vals_list])

    def write(self, vals):
        return super().write(self._clean(vals))

    @api.model
    def _clean(self, vals):
        vals = dict(vals)
        if 'name' in vals:
            vals['name'] = sections.normalise(vals['name'])
            if not vals['name']:
                raise ValidationError(_('Enter the section, for example IPE300.'))
        if 'grade' in vals:
            vals['grade'] = (vals['grade'] or '').strip().upper() or False
        return vals

    @api.model
    def _find(self, company, name, grade=''):
        """The row for this section and grade, or for the section in every grade."""
        rows = self.sudo().search([('company_id', '=', company.id), ('name', '=', sections.normalise(name)),
                                   ('grade', 'in', (False, (grade or '').strip().upper()))])
        return rows.sorted(lambda row: not row.grade)[:1]

    @api.model
    def _book(self, company):
        """{(section, grade or ''): row} of a company, for work on many parts at once."""
        return {(row.name, row.grade or ''): row for row in self.sudo().search([('company_id', '=', company.id)])}

    @api.model
    def _look_up(self, book, name, grade):
        return book.get((name, (grade or '').strip().upper())) or book.get((name, '')) or self.browse()

    def _weigh(self, name, length_mm, width_mm=0.0):
        """(kg, m² of surface) of one piece, with the company's own figures where it entered them."""
        thick, wide = sections.plate_sizes(name)
        if thick and not wide:
            return sections.piece_weight(name, length_mm, width_mm), round(2 * length_mm * width_mm / 1e6, 4)
        if thick:
            return sections.piece_weight(name, length_mm), round(2 * length_mm * wide / 1e6, 4)
        metre = self.own_weight or sections.metre_weight(name)
        surface = self.own_surface or sections.metre_surface(name)
        return round(metre * length_mm / 1000, 3), round(surface * length_mm / 1000, 4)
