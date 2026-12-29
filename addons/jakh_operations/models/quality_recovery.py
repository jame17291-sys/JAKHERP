"""What is recovered from scrapped goods (29 December 2026).

Rejected goods are written off first. What can still be used then comes back into the store: recycled material without a value,
or parts of a dismantled unit at the cost they carry in stock. Each goes where the store's put-away rules send it.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.jakh_core.workflow import has_server_defaults
from .procurement import lock_records, refuse_read_only, require_role
from .quality_points import _QUALITY_MOVE, quality_move

HANDLERS = ['group_storekeeper', 'group_quality', 'group_manager']


class QualityRecovery(models.Model):
    _name = 'jakh.quality.recovery'
    _description = 'Recovered material'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'jakh.audit.mixin']
    _check_company_auto = True
    _order = 'state, id desc'

    name = fields.Char(string='Number', readonly=True, copy=False, default='/')
    company_id = fields.Many2one('res.company', required=True, readonly=True, index=True)
    kind = fields.Selection([('recycle', 'Recycle')], string='What happens', required=True, readonly=True)
    rejection_id = fields.Many2one('jakh.quality.rejection', string='Rejected goods', readonly=True, ondelete='restrict', index='btree_not_null')
    product_id = fields.Many2one('product.product', string='Scrapped product', required=True, readonly=True, ondelete='restrict')
    lot_id = fields.Many2one('stock.lot', string='Lot', readonly=True, ondelete='restrict')
    quantity = fields.Float(string='Scrapped quantity', readonly=True, digits=(16, 6), min_display_digits=2)
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    project_id = fields.Many2one('project.project', readonly=True, ondelete='restrict', index='btree_not_null')
    warehouse_id = fields.Many2one('stock.warehouse', string='Store', required=True, readonly=True, ondelete='restrict')
    line_ids = fields.One2many('jakh.quality.recovery.line', 'recovery_id', string='What was recovered')
    note = fields.Text(string='Remarks')
    state = fields.Selection([('draft', 'To do'), ('done', 'Done')], default='draft', required=True, readonly=True, copy=False, tracking=True, string='Status')
    done_by = fields.Many2one('res.users', readonly=True, copy=False)
    done_at = fields.Datetime(string='Done on', readonly=True, copy=False)
    company_currency_id = fields.Many2one(related='company_id.currency_id')
    value = fields.Monetary(string='Value recovered', readonly=True, copy=False, currency_field='company_currency_id',
                            groups='jakh_core.group_financial')
    _editable = {'line_ids', 'note'}
    _jakh_audit_fields = ('note', 'line_ids')

    def _require(self, roles):
        require_role(self.env, roles)

    @api.model_create_multi
    def create(self, values_list):
        if not quality_move(self.env):
            raise AccessError(_('This starts from the decision on rejected goods.'))
        return super().create(values_list)

    def write(self, values):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        if set(values) - self._editable - {'message_follower_ids', 'activity_ids', 'message_ids'}:
            raise AccessError(_('This starts from the decision on rejected goods.'))
        if set(values) & self._editable:
            self._require(HANDLERS)
            if self.filtered(lambda row: row.state != 'draft'):
                raise UserError(_('What was recovered is recorded already.'))
        return super().write(values)

    def unlink(self):
        raise UserError(_('Recovered material is kept as evidence.'))

    def _set(self, **values):
        super(QualityRecovery, self.sudo()).write(values)

    @api.model
    def _open(self, source, kind, **values):
        """For a decision that was approved. ``source`` holds the goods."""
        goods = source.sudo()
        clean = {key: value for key, value in self.env.context.items() if not key.startswith('default_')}
        row = self.sudo().with_context(clean, _jakh_quality_move=_QUALITY_MOVE, mail_create_nosubscribe=True).create({
            'name': self.env['ir.sequence'].sudo().next_by_code('jakh.quality.recovery') or '/', 'company_id': goods.company_id.id, 'kind': kind,
            'product_id': goods.product_id.id, 'lot_id': goods.lot_id.id, 'quantity': goods.quantity, 'project_id': goods.project_id.id,
            **({'rejection_id': goods.id, 'warehouse_id': goods.warehouse_id.id} if goods._name == 'jakh.quality.rejection' else {}), **values})
        row = self.sudo().browse(row.id)
        row._prefill()
        row._remind_people()
        return row

    def _prefill(self):
        """Suggested lines, where the goods are known to contain something."""

    def _remind_people(self):
        group = self.env.ref('jakh_core.group_storekeeper').sudo()
        for row in self:
            people = group.user_ids.filtered(lambda user: user.active and row.company_id in user.company_ids)[:10]
            self.env['jakh.quality.check'].sudo()._remind_on(row, people, _('Record what was recovered'))

    def _check_line(self, line):
        if self.kind == 'recycle' and not self.company_id.currency_id.is_zero(line.product_id.with_company(self.company_id).standard_price):
            raise UserError(_('Recycled material enters without value. Use a product that has no cost, such as scrap metal by weight.'))

    def action_done(self):
        for row in self:
            refuse_read_only(self.env)
            row._require(HANDLERS)
            row.check_access('write')
            lock_records(row, touch=True)
            if row.state != 'draft':
                raise UserError(_('What was recovered is recorded already.'))
            source = row.sudo()
            lines = source.line_ids.filtered(lambda line: line.uom_id.compare(line.quantity, 0) > 0)
            if not lines and not (row.note or '').strip():
                raise UserError(_('Enter what was recovered, or explain why nothing was.'))
            value = 0
            for line in lines:
                source._check_line(line)
                if line.product_id.tracking in ('lot', 'serial') and not line.lot_id:
                    raise UserError(_('Choose the lot of %(product)s.', product=line.product_id.display_name))
                value += line._receive()
            row._set(state='done', done_by=self.env.uid, done_at=fields.Datetime.now(), value=value)
            row.sudo().activity_ids.unlink()
            self.env['jakh.audit.event']._append(row.company_id, 'quality_recovery.done', row, {
                'kind': row.kind, 'lines': [[line.product_id.id, line.lot_id.id, line.quantity] for line in lines]})
            row._after_recovery()
        return True

    def _after_recovery(self):
        self.sudo().rejection_id.with_env(self.env)._settle()


class QualityRecoveryLine(models.Model):
    _name = 'jakh.quality.recovery.line'
    _description = 'Recovered item'

    recovery_id = fields.Many2one('jakh.quality.recovery', required=True, readonly=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='recovery_id.company_id', store=True)
    state = fields.Selection(related='recovery_id.state')
    kind = fields.Selection(related='recovery_id.kind')
    product_id = fields.Many2one('product.product', required=True, ondelete='restrict', domain=[('is_storable', '=', True)])
    tracking = fields.Selection(related='product_id.tracking')
    lot_id = fields.Many2one('stock.lot', string='Lot', ondelete='restrict', domain="[('product_id', '=', product_id)]",
                             context="{'default_product_id': product_id}")
    expected = fields.Float(string='Contained', readonly=True, digits=(16, 6), min_display_digits=2)
    quantity = fields.Float(string='Usable quantity', digits=(16, 6), min_display_digits=2)
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    location_id = fields.Many2one('stock.location', string='Stored in', readonly=True)
    move_id = fields.Many2one('stock.move', readonly=True, copy=False, ondelete='restrict')
    _quantity = models.Constraint('CHECK(quantity >= 0)', 'Enter zero or a positive quantity.')
    _editable = {'product_id', 'lot_id', 'quantity'}

    @api.model_create_multi
    def create(self, values_list):
        if not quality_move(self.env):
            if any(set(values) - self._editable - {'recovery_id'} for values in values_list) or has_server_defaults(
                    self.env, set(self._fields) - self._editable - {'recovery_id', 'state', 'kind', 'company_id'}):
                raise AccessError(_('This starts from the decision on rejected goods.'))
        rows = super().create(values_list)
        rows._check_open()
        return rows

    def write(self, values):
        if set(values) - self._editable:
            raise AccessError(_('This starts from the decision on rejected goods.'))
        self._check_open()
        return super().write(values)

    def unlink(self):
        self._check_open()
        return super().unlink()

    def _check_open(self):
        if quality_move(self.env):
            return
        refuse_read_only(self.env)
        for row in self.recovery_id:
            row._require(HANDLERS)
            lock_records(row, touch=True)
            if row.state != 'draft':
                raise UserError(_('What was recovered is recorded already.'))

    def _target(self):
        """The shelf that the store's put-away rules give this product."""
        self.ensure_one()
        store = self.recovery_id.warehouse_id.lot_stock_id
        return store._get_putaway_strategy(self.product_id, self.quantity) or store

    def _receive(self):
        """One gain from the scrap place. It credits the account that carried the loss."""
        self.ensure_one()
        document, product, target = self.recovery_id, self.product_id, self._target()
        company = document.company_id
        clean = {key: value for key, value in self.env.context.items() if not key.startswith('default_')}
        move = self.env['stock.move'].sudo().with_company(company).with_context(clean, _jakh_quality_move=_QUALITY_MOVE).create({
            'product_id': product.id, 'uom_id': product.uom_id.id, 'product_uom_qty': self.quantity, 'company_id': company.id, 'origin': document.name, 'reference': document.name,
            'location_id': company.scrap_location_id.id, 'location_dest_id': target.id, 'warehouse_id': document.warehouse_id.id,
            'move_line_ids': [fields.Command.create({
                'product_id': product.id, 'uom_id': product.uom_id.id, 'quantity': self.quantity, 'lot_id': self.lot_id.id, 'company_id': company.id,
                'location_id': company.scrap_location_id.id, 'location_dest_id': target.id, 'picked': True})]})
        move.picked = True
        move._action_done()
        if move.state != 'done' or product.uom_id.compare(move.quantity, self.quantity):
            raise UserError(_('The stock movement did not match this decision. Nothing was changed.'))
        super(QualityRecoveryLine, self).write({'move_id': move.id, 'location_id': target.id})
        move._trigger_assign()
        return move.value
