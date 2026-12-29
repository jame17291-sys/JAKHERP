"""Cutting plans for bars and sheets (29 December 2026).

The workshop lists the pieces and the bars or sheets that it has. The system divides them so that offcuts are used first and little is
wasted, and it prints the plan for the saw. The plan takes nothing out of stock: the production order still does that.
"""
from collections import defaultdict

from markupsafe import Markup

from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, refuse_read_only
from .access import require_fabrication
from .cutting_math import plan_bars, plan_sheets

PLANNERS = ['group_production', 'group_manager', 'group_technical']
_PLAN = object()  # In-process only: the calculated result.
MOST = 2000  # Pieces in one plan.
COLOURS = ('#cfe5e1', '#f6e3b8', '#d8def3', '#f3d6d6', '#dcebc8', '#e5d8ee', '#ffe0c7', '#d3e9f5')


def tenths(value):
    return round(value * 10)


class Cutting(models.Model):
    _name = 'jakh.fabrication.cutting'
    _description = 'Cutting plan'
    _inherit = ['mail.thread', 'jakh.audit.mixin']
    _check_company_auto = True
    _order = 'id desc'

    name = fields.Char(string='Number', readonly=True, copy=False, default='/')
    title = fields.Char(string='What is cut', required=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    release_id = fields.Many2one('jakh.fabrication.release', string='Fabrication release', check_company=True, ondelete='restrict', index='btree_not_null',
                                 domain="[('state', 'in', ('draft', 'review', 'work', 'change'))]")
    project_id = fields.Many2one(related='release_id.demand_id.project_id', store=True, string='Project')
    product_id = fields.Many2one('product.product', string='Material', required=True, check_company=True, ondelete='restrict')
    kind = fields.Selection([('bar', 'Bars and profiles'), ('sheet', 'Sheets and boards')], required=True, default='bar', string='What is divided')
    units = fields.Integer(string='Units to make', default=1, required=True, help='The list of pieces is for one unit.')
    kerf_mm = fields.Float(string='Saw blade (mm)', default=3, digits=(16, 1), help='Width that each cut takes away.')
    trim_mm = fields.Float(string='Trim at each edge (mm)', digits=(16, 1))
    keep_mm = fields.Float(string='Keep offcuts from (mm)', default=500, digits=(16, 1), help='A shorter rest is waste.')
    piece_ids = fields.One2many('jakh.fabrication.cutting.piece', 'plan_id', string='Pieces', copy=True)
    stock_ids = fields.One2many('jakh.fabrication.cutting.stock', 'plan_id', string='Bars or sheets to use', copy=True)
    bar_ids = fields.One2many('jakh.fabrication.cutting.bar', 'plan_id', string='Plan', readonly=True, copy=False)
    state = fields.Selection([('draft', 'Draft'), ('planned', 'Planned'), ('released', 'In the workshop'), ('done', 'Cut'), ('cancelled', 'Cancelled')],
                             default='draft', required=True, readonly=True, copy=False, tracking=True, string='Status')
    missing = fields.Text(readonly=True, copy=False, string='Pieces without a place')
    new_count = fields.Integer(compute='_compute_totals', store=True, string='New bars or sheets')
    old_count = fields.Integer(compute='_compute_totals', store=True, string='Offcuts used')
    stock_total = fields.Float(compute='_compute_totals', store=True, digits=(16, 3), string='Material used (mm or m²)')
    parts_total = fields.Float(compute='_compute_totals', store=True, digits=(16, 3), string='Pieces (mm or m²)')
    kept_total = fields.Float(compute='_compute_totals', store=True, digits=(16, 3), string='Offcuts to keep (mm or m²)')
    loss_total = fields.Float(compute='_compute_totals', store=True, digits=(16, 3), string='Cuts and waste (mm or m²)')
    yield_pct = fields.Float(compute='_compute_totals', store=True, aggregator='avg', string='Material used well (%)')
    released_by = fields.Many2one('res.users', readonly=True, copy=False, string='Released by')
    done_by = fields.Many2one('res.users', readonly=True, copy=False, string='Cut by')
    done_at = fields.Datetime(readonly=True, copy=False, string='Cut on')
    drawing = fields.Html(compute='_compute_drawing', sanitize=False, string='Picture of the plan')
    _numbers = models.Constraint('CHECK(units > 0 AND kerf_mm >= 0 AND trim_mm >= 0 AND keep_mm >= 0)', 'Enter positive numbers.')
    _inputs = {'title', 'release_id', 'product_id', 'kind', 'units', 'kerf_mm', 'trim_mm', 'keep_mm', 'piece_ids', 'stock_ids', 'company_id'}
    _jakh_audit_fields = ('title', 'state', 'units', 'kerf_mm', 'trim_mm', 'keep_mm')

    @api.depends('name', 'title')
    def _compute_display_name(self):
        for row in self:
            row.display_name = ' · '.join(filter(None, (row.name if row.name != '/' else '', row.title)))

    @api.depends('bar_ids.length_mm', 'bar_ids.width_mm', 'bar_ids.parts', 'bar_ids.kept', 'bar_ids.is_offcut')
    def _compute_totals(self):
        for row in self:
            bars = row.bar_ids
            old = bars.filtered('is_offcut')
            row.new_count, row.old_count = len(bars) - len(old), len(old)
            row.stock_total = sum(bar.length_mm * (bar.width_mm / 1e6 if row.kind == 'sheet' else 1) for bar in bars)
            row.parts_total, row.kept_total = sum(bars.mapped('parts')), sum(bars.mapped('kept'))
            row.loss_total = row.stock_total - row.parts_total - row.kept_total
            row.yield_pct = 100 * (row.parts_total + row.kept_total) / row.stock_total if row.stock_total else 0

    @api.onchange('release_id')
    def _onchange_release_id(self):
        if self.release_id:
            self.units = max(1, round(self.release_id.batch_quantity))
            self.title = self.title or self.release_id.display_name

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_fabrication(self.env, PLANNERS)
        if any(set(vals) - self._inputs - {'message_follower_ids'} for vals in vals_list) or any(
                'default_' + name in self.env.context for name in set(self._fields) - self._inputs):
            raise AccessError(_('The plan is calculated by the system.'))
        rows = super().create(vals_list)
        for row in rows:
            row._set(name=self.env['ir.sequence'].sudo().next_by_code('jakh.fabrication.cutting') or '/')
        return rows

    def write(self, vals):
        refuse_read_only(self.env)
        if set(vals) & self._inputs:
            require_fabrication(self.env, PLANNERS)
            lock_records(self, touch=True)
            self._check_open()
        if set(vals) - self._inputs - {'message_follower_ids', 'message_ids'}:
            raise AccessError(_('The plan is calculated by the system.'))
        result = super().write(vals)
        if set(vals) & self._inputs - {'title', 'release_id'}:
            self._reset()
        return result

    def unlink(self):
        if self.filtered(lambda row: row.state in ('released', 'done')):
            raise UserError(_('A plan that went to the workshop is kept.'))
        return super().unlink()

    def _set(self, **vals):
        super(Cutting, self.sudo()).write(vals)

    def _check_open(self):
        if self.filtered(lambda row: row.state not in ('draft', 'planned')):
            raise UserError(_('This plan is in the workshop. Copy it to make another one.'))

    def _reset(self):
        """What was calculated no longer fits the list."""
        planned = self.filtered(lambda row: row.state == 'planned')
        if planned:
            planned.sudo().bar_ids.with_context(_fabrication_plan=_PLAN).unlink()
            planned._set(state='draft', missing=False)

    def _step(self, states):
        self.ensure_one()
        refuse_read_only(self.env)
        require_fabrication(self.env, PLANNERS)
        self.check_access('write')
        lock_records(self, touch=True)
        if self.state not in states:
            raise UserError(_('This step does not fit the current stage. Refresh the page.'))

    # ------------------------------------------------------------ steps

    def action_load_offcuts(self):
        """Add the offcuts of this material that are free in stock. One lot is taken as one length, so check them."""
        self._step(('draft', 'planned'))
        if self.kind != 'bar':
            raise UserError(_('Enter the sizes of sheet offcuts yourself. The stock holds only their area.'))
        mm = self.env.ref('uom.product_uom_millimeter')
        products = self.product_id
        for bom in self.sudo().release_id.bom_id:
            if products in bom.bom_line_ids.product_id:
                products |= bom.byproduct_ids.product_id
        made = self.env['mrp.bom.byproduct'].sudo().search([
            ('bom_id.bom_line_ids.product_id', '=', self.product_id.id), ('company_id', 'in', (False, self.company_id.id))]).product_id
        products = (products | made).filtered(lambda product: product.uom_id == mm)
        used = self.stock_ids.lot_id
        elsewhere = self.sudo().search([('state', 'in', ('planned', 'released')), ('id', '!=', self.id)]).bar_ids.lot_id
        found = defaultdict(float)
        for quant in self.env['stock.quant'].sudo().search([
                ('product_id', 'in', products.ids), ('company_id', '=', self.company_id.id), ('location_id.usage', '=', 'internal'),
                ('location_id.jakh_quality_hold', '=', False), ('lot_id', 'not in', (used | elsewhere).ids), ('lot_id', '!=', False)]):
            found[quant.lot_id] += quant.quantity - quant.reserved_quantity
        values = [{'lot_id': lot.id, 'length_mm': length, 'available': 1, 'is_offcut': True} for lot, length in found.items() if length > 0]
        if not values:
            raise UserError(_('No free offcut of this material is in stock.'))
        self.write({'stock_ids': [Command.create(row) for row in values]})
        return True

    def action_calculate(self):
        self._step(('draft', 'planned'))
        if not self.piece_ids or not self.stock_ids:
            raise UserError(_('List the pieces, and the bars or sheets to cut them from.'))
        if sum(self.piece_ids.mapped('quantity')) * self.units > MOST:
            raise UserError(_('Divide this list. One plan holds up to %s pieces.', MOST))
        sheet = self.kind == 'sheet'
        if sheet and (self.piece_ids.filtered(lambda row: row.width_mm <= 0) or self.stock_ids.filtered(lambda row: row.width_mm <= 0)):
            raise UserError(_('Enter the width of every piece and every sheet.'))
        kerf, trim = tenths(self.kerf_mm), tenths(self.trim_mm)
        count = {row.id: None if not row.available and not row.is_offcut else max(1, row.available) for row in self.stock_ids}
        if sheet:
            bars, left = plan_sheets(
                [(row.id, tenths(row.length_mm), tenths(row.width_mm), row.quantity * self.units, row.may_turn) for row in self.piece_ids],
                [(row.id, tenths(row.length_mm), tenths(row.width_mm), count[row.id], row.is_offcut) for row in self.stock_ids], kerf, trim)
        else:
            bars, left = plan_bars(
                [(row.id, tenths(row.length_mm), row.quantity * self.units) for row in self.piece_ids],
                [(row.id, tenths(row.length_mm), count[row.id], row.is_offcut) for row in self.stock_ids], kerf, trim)
        pieces = {row.id: row for row in self.piece_ids}
        stock = {row.id: row for row in self.stock_ids}
        values = []
        for number, bar in enumerate(bars, 1):
            source = stock[bar[0]]
            if sheet:
                cuts = [dict(mark=pieces[key].name, x=x / 10, y=y / 10, length=long / 10, width=wide / 10) for key, x, y, long, wide in bar[3]]
                parts, kept = sum(cut['length'] * cut['width'] for cut in cuts) / 1e6, 0
            else:
                cuts, place = [], trim
                for key, length in bar[2]:
                    cuts.append(dict(mark=pieces[key].name, x=place / 10, y=0, length=length / 10, width=0))
                    place += length + kerf
                parts, rest = sum(cut['length'] for cut in cuts), (bar[1] - trim - place) / 10
                kept = rest if rest >= self.keep_mm and rest > 0 else 0
            values.append({'plan_id': self.id, 'number': number, 'lot_id': source.lot_id.id, 'is_offcut': source.is_offcut, 'length_mm': bar[1] / 10,
                           'width_mm': bar[2] / 10 if sheet else 0, 'cuts': cuts, 'parts': parts, 'kept': kept})
        Bar = self.env['jakh.fabrication.cutting.bar'].sudo().with_context(_fabrication_plan=_PLAN)
        self.sudo().bar_ids.with_context(_fabrication_plan=_PLAN).unlink()
        Bar.create(values)
        self._set(state='planned', missing='\n'.join('%s × %s' % (number, pieces[key].display_name) for key, number in left.items()) or False)
        return True

    def action_release(self):
        self._step(('planned',))
        if self.missing:
            raise UserError(_('Some pieces have no place yet. Add bars or sheets and calculate again.'))
        self._set(state='released', released_by=self.env.uid)
        self._message_log(body=_('The plan went to the workshop.'))
        return True

    def action_reopen(self):
        self._step(('released',))
        self._set(state='planned', released_by=False)
        return True

    def action_cut(self):
        """The workshop cut it as planned. An empty cutting record of the batch gets these figures."""
        self.ensure_one()
        refuse_read_only(self.env)
        if not self.env.user.has_group('mrp.group_mrp_user'):
            require_fabrication(self.env, PLANNERS)
        self.check_access('read')
        lock_records(self.sudo(), touch=True)
        if self.state != 'released':
            raise UserError(_('This step does not fit the current stage. Refresh the page.'))
        self._set(state='done', done_by=self.env.uid, done_at=fields.Datetime.now())
        batch = self.sudo().release_id
        if batch and batch.state == 'work' and not batch.cut_ref and batch.trade in ('aluminium', 'steel', 'joinery'):
            if self.kind == 'bar' and batch.trade != 'joinery' and not batch.stock_mm:
                batch._set_change({'cut_ref': self.name, 'stock_mm': self.stock_total, 'parts_mm': self.parts_total, 'remnant_mm': self.kept_total,
                                   'loss_mm': self.loss_total})
            elif self.kind == 'sheet' and batch.trade == 'joinery' and not batch.sheet_m2:
                batch._set_change({'cut_ref': self.name, 'sheet_m2': self.stock_total, 'usable_m2': self.parts_total})
        return True

    def action_cancel(self):
        self._step(('draft', 'planned', 'released'))
        self._set(state='cancelled')
        return True

    # ------------------------------------------------------------ picture

    def _patterns(self):
        """Equal bars together: [(numbers, first bar)]."""
        self.ensure_one()
        groups = {}
        for bar in self.bar_ids:
            groups.setdefault((bar.is_offcut, bar.lot_id, bar.length_mm, bar.width_mm, repr(bar.cuts)), []).append(bar)
        return [([bar.number for bar in bars], bars[0]) for bars in groups.values()]

    @api.depends('bar_ids.cuts')
    def _compute_drawing(self):
        for row in self:
            row.drawing = Markup().join(
                Markup('<div class="mb-3"><div class="small text-muted"><bdi>%s</bdi></div>%s</div>') % (bar._caption(len(numbers)), bar._picture())
                for numbers, bar in row._patterns()) if row.bar_ids else False


class CuttingPiece(models.Model):
    _name = 'jakh.fabrication.cutting.piece'
    _description = 'Piece to cut'
    _order = 'sequence, id'

    plan_id = fields.Many2one('jakh.fabrication.cutting', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='plan_id.company_id', store=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(string='Mark', required=True)
    length_mm = fields.Float(string='Length (mm)', required=True, digits=(16, 1))
    width_mm = fields.Float(string='Width (mm)', digits=(16, 1))
    quantity = fields.Integer(string='Pieces in one unit', default=1, required=True)
    may_turn = fields.Boolean(string='May be turned', help='Leave this off when the grain or the pattern has a direction.')
    _sizes = models.Constraint('CHECK(length_mm > 0 AND width_mm >= 0 AND quantity > 0)', 'Enter positive numbers.')

    @api.depends('name', 'length_mm', 'width_mm')
    def _compute_display_name(self):
        for row in self:
            row.display_name = '%s · %g%s mm' % (row.name, row.length_mm, ' × %g' % row.width_mm if row.width_mm else '')

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create(vals_list)
        rows._changed()
        return rows

    def write(self, vals):
        self._changed()
        return super().write(vals)

    def unlink(self):
        self._changed()
        return super().unlink()

    def _changed(self):
        refuse_read_only(self.env)
        require_fabrication(self.env, PLANNERS)
        self.plan_id._check_open()
        self.plan_id._reset()


class CuttingStock(models.Model):
    _name = 'jakh.fabrication.cutting.stock'
    _description = 'Bar or sheet to cut from'
    _inherit = ['jakh.fabrication.cutting.piece']
    _order = 'is_offcut desc, length_mm, id'

    name = fields.Char(string='Remarks', required=False)
    quantity = fields.Integer(default=1)
    is_offcut = fields.Boolean(string='Offcut')
    lot_id = fields.Many2one('stock.lot', string='Lot', ondelete='restrict')
    available = fields.Integer(string='How many there are', help='Zero: as many as needed.')
    _available = models.Constraint('CHECK(available >= 0)', 'Enter positive numbers.')

    @api.constrains('is_offcut', 'available')
    def _check_offcut(self):
        for row in self:
            if row.is_offcut and not row.available:
                raise ValidationError(_('Enter how many of these offcuts there are.'))


class CuttingBar(models.Model):
    _name = 'jakh.fabrication.cutting.bar'
    _description = 'Bar or sheet in a cutting plan'
    _order = 'number, id'
    _rec_name = 'number'

    plan_id = fields.Many2one('jakh.fabrication.cutting', required=True, readonly=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='plan_id.company_id', store=True)
    number = fields.Integer(readonly=True, string='No.')
    lot_id = fields.Many2one('stock.lot', readonly=True, ondelete='restrict', string='Lot')
    is_offcut = fields.Boolean(readonly=True, string='Offcut')
    length_mm = fields.Float(readonly=True, digits=(16, 1), string='Length (mm)')
    width_mm = fields.Float(readonly=True, digits=(16, 1), string='Width (mm)')
    cuts = fields.Json(readonly=True)
    parts = fields.Float(readonly=True, digits=(16, 3), string='Pieces (mm or m²)')
    kept = fields.Float(readonly=True, digits=(16, 3), string='Offcut to keep (mm or m²)')
    summary = fields.Char(compute='_compute_summary', string='Cut')

    @api.depends('cuts')
    def _compute_summary(self):
        for row in self:
            count = {}
            for cut in row.cuts or []:
                key = '%s %g%s' % (cut['mark'], cut['length'], '×%g' % cut['width'] if cut['width'] else '')
                count[key] = count.get(key, 0) + 1
            row.summary = ' + '.join('%s × %s' % (number, key) if number > 1 else key for key, number in count.items())

    def _allowed(self):
        if self.env.context.get('_fabrication_plan') is not _PLAN:
            raise AccessError(_('The plan is calculated by the system.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._allowed()
        return super().create(vals_list)

    def write(self, vals):
        self._allowed()
        return super().write(vals)

    def unlink(self):
        self._allowed()
        return super().unlink()

    def _caption(self, times):
        size = '%g%s mm' % (self.length_mm, ' × %g' % self.width_mm if self.width_mm else '')
        words = [('%s × %s' % (times, size)) if times > 1 else size, self.lot_id.name or '', _('Offcut') if self.is_offcut else '', self.summary]
        if self.kept:
            words.append(_('Keep %s mm', '%g' % self.kept))
        return ' · '.join(filter(None, words))

    def _picture(self):
        """A drawing to scale. It always reads from the left, as the saw does."""
        self.ensure_one()
        high = self.width_mm or self.length_mm / 24
        text = min(self.length_mm / 55, high / 2.2)
        marks = {}
        shapes = []
        for cut in self.cuts or []:
            colour = COLOURS[marks.setdefault(cut['mark'], len(marks)) % len(COLOURS)]
            wide = cut['width'] or high
            size = '%g%s' % (cut['length'], '×%g' % cut['width'] if cut['width'] else '')
            label = '%s %s' % (cut['mark'], size)
            if len(label) * text * .56 > cut['length']:
                label = cut['mark'] if len(cut['mark']) * text * .56 <= cut['length'] else ''
            shapes.append(Markup(
                '<rect x="%s" y="%s" width="%s" height="%s" fill="%s" stroke="#33524d" stroke-width="%s"/>'
                '<text x="%s" y="%s" font-size="%s" text-anchor="middle" fill="#20333b">%s</text>') % (
                    cut['x'], cut['y'], cut['length'], wide, colour, self.length_mm / 900,
                    cut['x'] + cut['length'] / 2, cut['y'] + wide / 2 + text / 3, text, label))
        return Markup(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %s %s" direction="ltr" role="img" aria-label="%s" style="width:100%%;display:block">'
            '<rect width="%s" height="%s" fill="#eceff0" stroke="#33524d" stroke-width="%s"/>%s</svg>') % (
                self.length_mm, high, self.summary, self.length_mm, high, self.length_mm / 450, Markup().join(shapes))


class CuttingRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    cutting_ids = fields.One2many('jakh.fabrication.cutting', 'release_id', readonly=True, string='Cutting plans')
