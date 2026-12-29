"""Quality control points: what is checked, when, and by which questions (29 December 2026).

A control point says at which moment goods are checked. The first moment is the receiving deck; the fabrication workshop adds
its own. The points themselves are the switch: a company without an active one works exactly as before. When several points fit,
the most specific one is used: the product first, then its category, then the supplier, then a point for all goods.

Only the people who are responsible for quality enter limits. The software never suggests one.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.jakh_assurance.models.documents import claim_photos
from .procurement import lock_records, refuse_read_only, require_role

EDITORS = ['group_quality', 'group_manager']
HOLDS = [('inspection', 'Waiting for its quality check'), ('quarantine', 'Quarantine')]
KINDS = [('yes_no', 'Yes or no'), ('minimum', 'Measured, at least'), ('maximum', 'Measured, at most'),
         ('between', 'Measured, between two limits'), ('record', 'Written answer')]
MEASURED = ('minimum', 'maximum', 'between')
_QUALITY_MOVE = object()


def quality_move(env):
    """Private pass for the stock movements that a quality decision makes itself."""
    return env.context.get('_jakh_quality_move') is _QUALITY_MOVE


class StockLocation(models.Model):
    _inherit = 'stock.location'

    jakh_quality_hold = fields.Selection(HOLDS, string='Held for quality', readonly=True, copy=False, index='btree_not_null',
                                         help='Goods leave this place only through a quality decision.')

    def write(self, values):
        if ('jakh_quality_hold' in values or set(values) & {'usage', 'location_id', 'company_id'} and self.filtered('jakh_quality_hold')) \
                and not quality_move(self.env):
            raise AccessError(_('The places where goods wait for quality are managed by the quality workflow.'))
        return super().write(values)


class StockWarehouse(models.Model):
    _inherit = 'stock.warehouse'

    def _jakh_quality_place(self, kind):
        """The store's own place for goods that wait. Beside its stock, so nothing can be reserved or issued from there."""
        self.ensure_one()
        store = self.sudo()
        Location = self.env['stock.location'].sudo().with_context(active_test=False, _jakh_quality_move=_QUALITY_MOVE)
        domain = [('warehouse_id', '=', store.id), ('jakh_quality_hold', '=', kind)]
        place = Location.search(domain, limit=1)
        if not place:
            lock_records(store, touch=True)
            place = Location.search(domain, limit=1) or Location.create({
                'name': _('Receiving inspection') if kind == 'inspection' else _('Quarantine'), 'usage': 'internal',
                'location_id': store.view_location_id.id, 'company_id': store.company_id.id, 'jakh_quality_hold': kind})
        if not place.active:
            place.active = True
        return self.env['stock.location'].sudo().browse(place.id)


class QualityGauge(models.Model):
    _name = 'jakh.quality.gauge'
    _description = 'Measuring tool'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'jakh.audit.mixin']
    _check_company_auto = True
    _order = 'valid_until, name'

    name = fields.Char(string='Measuring tool', required=True, tracking=True)
    serial = fields.Char(string='Serial number', required=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    kept_by = fields.Many2one('res.users', string='Kept by', check_company=True, tracking=True)
    calibrated_on = fields.Date(string='Last calibrated', tracking=True)
    valid_until = fields.Date(string='Calibration valid until', required=True, tracking=True)
    laboratory = fields.Char(string='Calibrated by', tracking=True)
    certificate = fields.Char(string='Certificate number', tracking=True)
    certificate_ids = fields.Many2many('ir.attachment', 'jakh_quality_gauge_file_rel', 'gauge_id', 'attachment_id', string='Certificates')
    active = fields.Boolean(default=True)
    expired = fields.Boolean(string='Calibration expired', compute='_compute_expired', search='_search_expired')
    _unique_serial = models.Constraint('UNIQUE(company_id, serial)', 'This serial number is already in the register.')
    _jakh_audit_fields = ('name', 'serial', 'calibrated_on', 'valid_until', 'certificate', 'active')

    @api.depends('valid_until')
    def _compute_expired(self):
        today = fields.Date.context_today(self)
        for row in self:
            row.expired = bool(row.valid_until and row.valid_until < today)

    @api.model
    def _search_expired(self, operator, value):
        if operator != 'in':
            return NotImplemented
        today = fields.Date.context_today(self)
        past, valid = [('valid_until', '<', today)], ['|', ('valid_until', '>=', today), ('valid_until', '=', False)]
        return [(1, '=', 1)] if {True, False} <= set(value) else past if True in value else valid

    @api.constrains('calibrated_on', 'valid_until')
    def _check_dates(self):
        for row in self:
            if row.calibrated_on and (row.calibrated_on > fields.Date.context_today(row) or row.valid_until < row.calibrated_on):
                raise ValidationError(_('The calibration date cannot be in the future or after its last valid day.'))

    @api.model_create_multi
    def create(self, values_list):
        rows = super().create(values_list)
        claim_photos(rows, 'certificate_ids')
        return rows

    def write(self, values):
        result = super().write(values)
        if 'certificate_ids' in values:
            claim_photos(self, 'certificate_ids')
        return result


class QualityPoint(models.Model):
    _name = 'jakh.quality.point'
    _description = 'Quality control point'
    _inherit = ['mail.thread', 'jakh.audit.mixin']
    _check_company_auto = True
    _order = 'stage, sequence, id'

    name = fields.Char(required=True, translate=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True, tracking=True)
    stage = fields.Selection([('receipt', 'When goods arrive from a supplier')], string='When', required=True, default='receipt', tracking=True)
    product_ids = fields.Many2many('product.product', 'jakh_quality_point_product_rel', 'point_id', 'product_id', string='Products',
                                   check_company=True, domain=[('is_storable', '=', True)])
    category_ids = fields.Many2many('product.category', 'jakh_quality_point_category_rel', 'point_id', 'category_id', string='Product categories')
    partner_ids = fields.Many2many('res.partner', 'jakh_quality_point_partner_rel', 'point_id', 'partner_id', string='Suppliers')
    instructions = fields.Text(string='What to check', translate=True)
    line_ids = fields.One2many('jakh.quality.point.line', 'point_id', string='Questions', copy=True)
    responsible_id = fields.Many2one('res.users', string='Reminders go to', check_company=True, tracking=True,
                                     help='Leave empty to remind everyone who has the quality role.')
    separate_person = fields.Boolean(string='Checked by someone else', default=True, tracking=True,
                                     help='The person who recorded the receipt or the work cannot check it.')
    photo_required = fields.Boolean(string='A photo is needed for rejected goods', default=True, tracking=True)
    hours_to_check = fields.Integer(string='Check within (hours)', default=24, required=True)
    days_to_decide = fields.Integer(string='Decide on rejected goods within (days)', default=7, required=True)
    applies_to = fields.Char(string='Applies to', compute='_compute_applies_to')
    _hours = models.Constraint('CHECK(hours_to_check > 0 AND days_to_decide > 0)', 'Enter a time above zero.')
    _jakh_audit_fields = ('name', 'active', 'stage', 'product_ids', 'category_ids', 'partner_ids', 'line_ids', 'separate_person',
                          'photo_required', 'hours_to_check', 'days_to_decide')

    @api.depends('product_ids', 'category_ids', 'partner_ids')
    def _compute_applies_to(self):
        for row in self:
            names = [*row.product_ids.mapped('display_name'), *row.category_ids.mapped('display_name')]
            what = ', '.join(names[:3]) + ('…' if len(names) > 3 else '') if names else _('All goods')
            suppliers = row.partner_ids.mapped('display_name')
            row.applies_to = _('%(goods)s from %(suppliers)s', goods=what, suppliers=', '.join(suppliers[:3]) + (
                '…' if len(suppliers) > 3 else '')) if suppliers else what

    def _rank(self, product, partner, **facts):
        """How closely this point fits, or None when it does not."""
        self.ensure_one()
        if self.partner_ids and partner.commercial_partner_id not in self.partner_ids.commercial_partner_id:
            return None
        if self.product_ids or self.category_ids:
            if product in self.product_ids:
                goods = 2
            elif any(product.categ_id == category or product.categ_id._child_of(category) for category in self.category_ids):
                goods = 1
            else:
                return None
        else:
            goods = 0
        return goods, bool(self.partner_ids), -self.sequence, -self.id

    @api.model
    def _find(self, stage, company, product, partner=None, **facts):
        """The active point that fits best. Read as superuser: a storekeeper cannot skip a check by not seeing its rule."""
        partner = partner or self.env['res.partner']
        ranked = [(rank, row) for row in self.sudo().search([('stage', '=', stage), ('company_id', '=', company.id)])
                  if (rank := row._rank(product.sudo(), partner.sudo(), **facts)) is not None]
        return max(ranked, key=lambda pair: pair[0])[1] if ranked else self.sudo().browse()

    def _people(self):
        """Who is reminded about work at this point."""
        self.ensure_one()
        named = self.responsible_id.filtered('active')
        if named:
            return named
        group = self.env.ref('jakh_core.group_quality').sudo()
        return (group.user_ids or group.all_user_ids).filtered(
            lambda user: user.active and not user.share and self.company_id in user.company_ids)[:10]


class QualityPointLine(models.Model):
    _name = 'jakh.quality.point.line'
    _description = 'Question of a quality control point'
    _order = 'sequence, id'

    point_id = fields.Many2one('jakh.quality.point', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='point_id.company_id', store=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(string='Question', required=True, translate=True)
    kind = fields.Selection(KINDS, string='Answer', required=True, default='yes_no')
    minimum = fields.Float(string='Lowest accepted', digits=(16, 4), min_display_digits=2)
    maximum = fields.Float(string='Highest accepted', digits=(16, 4), min_display_digits=2)
    unit = fields.Char(string='Unit of the answer')
    clause = fields.Char(string='Standard or clause', help='Where the limit comes from, as given by the responsible engineer.')
    required = fields.Boolean(default=True)
    gauge_required = fields.Boolean(string='Needs a measuring tool')

    @api.constrains('kind', 'minimum', 'maximum', 'gauge_required')
    def _check_limits(self):
        for row in self:
            if row.kind == 'between' and row.minimum >= row.maximum:
                raise ValidationError(_('The lowest accepted value must be below the highest one.'))
            if row.gauge_required and row.kind not in MEASURED:
                raise ValidationError(_('Only a measured answer can need a measuring tool.'))

    def _copy_values(self):
        """The question as it was when the check was made. A later change of the rule leaves old checks as they are."""
        self.ensure_one()
        return {'sequence': self.sequence, 'name': self.name, 'kind': self.kind, 'minimum': self.minimum, 'maximum': self.maximum,
                'unit': self.unit, 'clause': self.clause, 'required': self.required, 'gauge_required': self.gauge_required}
