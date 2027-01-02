"""Steel estimating: sections, lengths and quantities become weight, hours and surface, and then the cost of one BOQ line.

A takeoff belongs to one BOQ line of a tender study. Its rows come from a file of the drawing office or are typed. The company's steel
prices turn them into the line's resources, which the study then calculates, versions and hands over as it does for every other line.
"""
from collections import defaultdict

from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError

from ..lib import sections

FINANCIAL = 'jakh_core.group_financial'


class SteelPrice(models.Model):
    _name = 'jakh.steel.price'
    _description = 'Steel price'
    _inherit = ['jakh.audit.mixin']
    _order = 'profile, grade, weight_from, id'
    _check_company_auto = True

    name = fields.Char(string='Description', required=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    profile = fields.Char(string='Sections', help='One section (IPE300), a family (IPE, UB, PL, SHS), or empty for every section. The closest match is used.')
    grade = fields.Char(string='Steel grade', help='Empty: every grade.')
    weight_from = fields.Float(string='From (kg/m)', digits=(16, 2))
    weight_to = fields.Float(string='To (kg/m)', digits=(16, 2), help='Zero: no upper limit.')
    steel_price = fields.Monetary(string='Steel, for one tonne')
    waste_percent = fields.Float(string='Waste (%)', default=3, digits=(16, 2))
    hours = fields.Float(string='Workshop hours for one tonne', digits=(16, 2))
    hour_cost = fields.Monetary(string='Cost of one workshop hour')
    paint_price = fields.Monetary(string='Paint or galvanising, for one m²')
    transport_price = fields.Monetary(string='Transport, for one tonne')
    erection_price = fields.Monetary(string='Erection, for one tonne')
    active = fields.Boolean(default=True)
    _numbers = models.Constraint('CHECK(weight_from >= 0 AND weight_to >= 0 AND steel_price >= 0 AND waste_percent >= 0 AND waste_percent <= 100 AND hours >= 0 '
                                 'AND hour_cost >= 0 AND paint_price >= 0 AND transport_price >= 0 AND erection_price >= 0)', 'Enter positive numbers.')
    _jakh_audit_fields = ('name', 'profile', 'grade', 'weight_from', 'weight_to', 'steel_price', 'waste_percent', 'hours', 'hour_cost', 'paint_price',
                          'transport_price', 'erection_price')

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._clean(vals) for vals in vals_list])

    def write(self, vals):
        return super().write(self._clean(vals))

    @api.model
    def _clean(self, vals):
        vals = dict(vals)
        if 'profile' in vals:
            vals['profile'] = sections.normalise(vals['profile']) or False
        if 'grade' in vals:
            vals['grade'] = (vals['grade'] or '').strip().upper() or False
        return vals

    def _match(self, profile, grade, metre):
        """The closest of these prices: the section before its family, the family before every section, then the named grade."""
        family = sections.parts(profile)[0]
        for family_name in ('HEA', 'HEB'):
            family = family_name if profile.startswith(family_name) else family
        best, found = -1, self.browse()
        for row in self:
            if row.profile not in (False, '', profile, family) or row.grade and row.grade != (grade or '').strip().upper():
                continue
            if metre < row.weight_from or row.weight_to and metre >= row.weight_to:
                continue
            score = (4 if row.profile == profile else 2 if row.profile else 0) + (1 if row.grade else 0)
            if score > best:
                best, found = score, row
        return found


class Takeoff(models.Model):
    _name = 'jakh.steel.takeoff'
    _description = 'Steel takeoff'
    _inherit = ['jakh.audit.mixin']
    _order = 'id desc'
    _check_company_auto = True

    estimate_id = fields.Many2one('jakh.estimate', string='Tender study', required=True, check_company=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='estimate_id.company_id', store=True)
    currency_id = fields.Many2one(related='estimate_id.currency_id', groups=FINANCIAL)
    estimate_state = fields.Selection(related='estimate_id.state', string='Status of the study')
    line_id = fields.Many2one('jakh.estimate.line', string='BOQ line', required=True, check_company=True, ondelete='cascade', index=True,
                              domain="[('estimate_id', '=', estimate_id), ('is_group', '=', False)]")
    source = fields.Binary(string='File (Excel, CSV or IFC)', attachment=True, copy=False)
    source_name = fields.Char(copy=False)
    row_ids = fields.One2many('jakh.steel.takeoff.row', 'takeoff_id', string='Steel', copy=True)
    allowance_percent = fields.Float(string='Connections and small parts (%)', digits=(16, 2), help='Added to the weight when the rows hold only the main members.')
    weight = fields.Float(compute='_compute_sums', store=True, digits=(16, 3), string='Weight (kg)')
    surface = fields.Float(compute='_compute_sums', store=True, digits=(16, 3), string='Surface (m²)')
    hours = fields.Float(compute='_compute_cost', digits=(16, 1), string='Workshop hours')
    cost = fields.Monetary(compute='_compute_cost', string='Direct cost', groups=FINANCIAL)
    tonne_cost = fields.Monetary(compute='_compute_cost', string='For one tonne', groups=FINANCIAL)
    unpriced = fields.Char(compute='_compute_cost', string='Sections without a price or weight')
    _once = models.Constraint('UNIQUE(line_id)', 'This BOQ line has a steel takeoff already.')
    _share = models.Constraint('CHECK(allowance_percent >= 0 AND allowance_percent <= 100)', 'Enter positive numbers.')
    _jakh_audit_fields = ('line_id', 'allowance_percent')

    @api.depends('line_id')
    def _compute_display_name(self):
        for row in self:
            row.display_name = ' · '.join(filter(None, (row.estimate_id.name, row.line_id.code)))

    @api.depends('row_ids.total_weight', 'row_ids.total_surface', 'allowance_percent')
    def _compute_sums(self):
        for row in self:
            extra = 1 + row.allowance_percent / 100
            row.weight = sum(row.row_ids.mapped('total_weight')) * extra
            row.surface = sum(row.row_ids.mapped('total_surface')) * extra

    @api.depends('row_ids.total_weight', 'row_ids.total_surface', 'row_ids.profile', 'row_ids.grade', 'allowance_percent')
    def _compute_cost(self):
        for row in self:
            resources, missing = row._resources()
            row.hours = sum(item['quantity'] for item in resources if item['key'] == 'hours')
            row.cost = sum(item['quantity'] * item['unit_cost'] for item in resources)
            row.tonne_cost = row.cost / row.weight * 1000 if row.weight else 0
            row.unpriced = ', '.join(missing) or False

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create(vals_list)
        rows.estimate_id._ensure_mutable()
        rows._check_line()
        return rows

    def write(self, vals):
        self.estimate_id._ensure_mutable()
        result = super().write(vals)
        if {'line_id', 'estimate_id'} & set(vals):
            self._check_line()
        return result

    def unlink(self):
        self.estimate_id._ensure_mutable()
        self.env['jakh.estimate.resource'].search([('steel_takeoff_id', 'in', self.ids)]).unlink()
        return super().unlink()

    def _check_line(self):
        for row in self:
            if row.line_id.estimate_id != row.estimate_id or row.line_id.is_group:
                raise UserError(_('Choose a BOQ line of this study that is not a heading.'))

    def action_read_file(self):
        """Fill the rows from the drawing office's file. Equal parts become one row."""
        self.ensure_one()
        self.estimate_id._ensure_mutable()
        if not self.source:
            raise UserError(_('Choose the file from the drawing office first.'))
        found, _shapes, notes = self.env['jakh.steel.list']._read_source(self.source.content, marks=False)
        Section = self.env['jakh.steel.section']
        book, groups = Section._book(self.company_id), defaultdict(lambda: [0, 0.0])
        for assembly in found.values():
            for part in assembly['parts']:
                line = groups[part['profile'], (part['grade'] or '').strip().upper(), part['length'], part['width']]
                line[0] += part['quantity'] * assembly['quantity']
                weight = Section._look_up(book, part['profile'], part['grade'])._weigh(part['profile'], part['length'], part['width'])[0]
                line[1] = 0 if weight else part['weight']
        self.write({'row_ids': [Command.clear()] + [
            Command.create({'profile': profile, 'grade': grade, 'length_mm': length, 'width_mm': width, 'quantity': count, 'own_weight': own})
            for (profile, grade, length, width), (count, own) in sorted(groups.items())]})
        if notes:
            return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
                'type': 'warning', 'sticky': True, 'message': self.env['jakh.steel.list']._tell(notes), 'next': {'type': 'ir.actions.act_window_close'}}}
        return True

    def _resources(self):
        """([what the whole takeoff needs], [sections without a price or weight])"""
        self.ensure_one()
        prices = self.env['jakh.steel.price'].sudo().search([('company_id', '=', self.company_id.id)])
        rate = lambda amount: self.company_id.currency_id._convert(amount, self.sudo().currency_id, self.company_id, fields.Date.context_today(self), round=False)  # noqa: E731
        extra, totals, missing = 1 + self.allowance_percent / 100, {}, set()

        def add(key, kind, name, unit, quantity, cost):
            if quantity and cost:
                line = totals.setdefault((key, name, cost), {'key': key, 'resource_type': kind, 'name': name, 'uom_id': unit, 'quantity': 0, 'unit_cost': rate(cost)})
                line['quantity'] += quantity

        kilo, hour, metre, tonne = (self.env.ref('uom.product_uom_' + name).id for name in ('kgm', 'hour', 'square_meter', 'ton'))
        for row in self.row_ids:
            per_metre = row.unit_weight / row.length_mm * 1000 if row.length_mm else 0
            price = prices._match(row.profile or '', row.grade, per_metre)
            name = ' '.join(filter(None, (row.profile, row.grade)))
            if not price or not row.unit_weight:
                missing.add(name)
                continue
            weight = row.total_weight * extra
            add('steel', 'material', name, kilo, weight * (1 + price.waste_percent / 100), price.steel_price / 1000)
            add('hours', 'labour', _('Workshop hours'), hour, weight / 1000 * price.hours, price.hour_cost)
            add('paint', 'subcontract', _('Paint or galvanising'), metre, row.total_surface * extra, price.paint_price)
            add('transport', 'equipment', _('Transport to the site'), tonne, weight / 1000, price.transport_price)
            add('erection', 'subcontract', _('Erection'), tonne, weight / 1000, price.erection_price)
        return list(totals.values()), sorted(missing)

    def action_price(self):
        """Put the cost of this steel into its BOQ line, for one unit of the line. Resources that were typed by hand stay."""
        self.ensure_one()
        self.estimate_id._ensure_mutable()
        resources, missing = self._resources()
        if missing:
            raise UserError(_('Enter a weight and a steel price for these sections first: %s', ', '.join(missing)))
        if not resources:
            raise UserError(_('Enter the sections and their lengths first.'))
        line, kilo = self.line_id, self.env.ref('uom.product_uom_kgm')
        if line.uom_id._has_common_reference(kilo):
            line.quantity = round(kilo._compute_quantity(self.weight, line.uom_id, round=False), 6)
        if not line.quantity:
            raise UserError(_('Enter the quantity of the BOQ line first.'))
        line.resource_ids.filtered(lambda row: row.steel_takeoff_id).unlink()
        self.env['jakh.estimate.resource'].create([{
            'line_id': line.id, 'steel_takeoff_id': self.id, 'resource_type': item['resource_type'], 'name': item['name'], 'uom_id': item['uom_id'],
            'quantity': round(item['quantity'] / line.quantity, 6), 'unit_cost': round(item['unit_cost'], 6)} for item in resources])
        return True


class TakeoffRow(models.Model):
    _name = 'jakh.steel.takeoff.row'
    _description = 'Steel in a takeoff'
    _order = 'id'

    takeoff_id = fields.Many2one('jakh.steel.takeoff', string='Steel takeoff', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='takeoff_id.company_id', store=True)
    profile = fields.Char(string='Section', required=True, help='For example IPE300, UB406*178*60, SHS100*6 or PL12.')
    grade = fields.Char(string='Steel grade')
    quantity = fields.Integer(string='Pieces', default=1, required=True)
    length_mm = fields.Float(string='Length (mm)', required=True, digits=(16, 1))
    width_mm = fields.Float(string='Width (mm)', digits=(16, 1), help='Only for a plate whose name gives just its thickness.')
    own_weight = fields.Float(string='Weight to use (kg)', digits=(16, 3), help='Weight of one piece. Enter it only when none is calculated.')
    unit_weight = fields.Float(compute='_compute_weight', store=True, digits=(16, 3), string='Weight of one (kg)')
    total_weight = fields.Float(compute='_compute_weight', store=True, digits=(16, 3), string='Weight (kg)')
    total_surface = fields.Float(compute='_compute_weight', store=True, digits=(16, 3), string='Surface (m²)')
    _numbers = models.Constraint('CHECK(quantity > 0 AND length_mm > 0 AND width_mm >= 0 AND own_weight >= 0)', 'Enter positive numbers.')

    @api.depends('profile', 'grade', 'length_mm', 'width_mm', 'own_weight', 'quantity')
    def _compute_weight(self):
        Section = self.env['jakh.steel.section']
        books = {company: Section._book(company) for company in self.company_id}
        for row in self:
            name = sections.normalise(row.profile)
            weight, surface = Section._look_up(books.get(row.company_id, {}), name, row.grade)._weigh(name, row.length_mm, row.width_mm)
            row.unit_weight = row.own_weight or weight
            row.total_weight, row.total_surface = row.unit_weight * row.quantity, surface * row.quantity

    def _clean(self, vals):
        vals = dict(vals)
        if 'profile' in vals:
            vals['profile'] = sections.normalise(vals['profile'])
        if 'grade' in vals:
            vals['grade'] = (vals['grade'] or '').strip().upper() or False
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create([self._clean(vals) for vals in vals_list])
        rows.takeoff_id.estimate_id._ensure_mutable()
        return rows

    def write(self, vals):
        self.takeoff_id.estimate_id._ensure_mutable()
        if 'takeoff_id' in vals:
            raise AccessError(_('Steel cannot move to another takeoff.'))
        return super().write(self._clean(vals))

    def unlink(self):
        self.takeoff_id.estimate_id._ensure_mutable()
        return super().unlink()


class SteelResource(models.Model):
    _inherit = 'jakh.estimate.resource'

    steel_takeoff_id = fields.Many2one('jakh.steel.takeoff', string='From steel takeoff', readonly=True, copy=False, ondelete='set null', index='btree_not_null')


class SteelEstimate(models.Model):
    _inherit = 'jakh.estimate'

    steel_takeoff_ids = fields.One2many('jakh.steel.takeoff', 'estimate_id', string='Steel takeoffs', copy=False)
    steel_takeoff_count = fields.Integer(compute='_compute_steel_takeoffs', string='Number of steel takeoffs')

    @api.depends('steel_takeoff_ids')
    def _compute_steel_takeoffs(self):
        for row in self:
            row.steel_takeoff_count = len(row.steel_takeoff_ids)

    def action_steel_takeoffs(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': _('Steel takeoffs'), 'res_model': 'jakh.steel.takeoff', 'views': [(False, 'list'), (False, 'form')],
                'domain': [('estimate_id', '=', self.id)], 'context': {'default_estimate_id': self.id}}
