"""Moulds and tools of the workshop (29 December 2026).

Each mould, jig or cutting tool has its own number and label. The system counts its uses from the operations that finished with it, and
says when it needs a service. A mould that is worn out, being serviced, or still holds a unit that cures cannot start a new operation.
"""
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_assurance.models.documents import claim_photos
from odoo.addons.jakh_operations.models.procurement import lock_records, refuse_read_only
from .access import require_fabrication

KEEPERS = ['group_production', 'group_manager']
_COUNT = object()  # In-process only: a finished operation or a completed service.


class Tool(models.Model):
    _name = 'jakh.fabrication.tool'
    _description = 'Mould or tool'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'jakh.audit.mixin']
    _check_company_auto = True
    _order = 'code, id'
    _rec_names_search = ['code', 'name']

    code = fields.Char(string='Number', required=True, tracking=True, copy=False)
    name = fields.Char(required=True, tracking=True)
    kind = fields.Selection([('mould', 'Mould or formwork'), ('jig', 'Jig or template'), ('die', 'Die or cutting tool'), ('lifting', 'Lifting device'),
                             ('other', 'Other')], required=True, default='mould', string='Type')
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    active = fields.Boolean(default=True, tracking=True)
    product_ids = fields.Many2many('product.product', 'jakh_fabrication_tool_product_rel', 'tool_id', 'product_id', string='Used for', check_company=True,
                                   help='Leave empty when it can be used for every product.')
    workcenter_id = fields.Many2one('mrp.workcenter', string='Work centre', check_company=True, ondelete='restrict')
    place = fields.Char(string='Where it is kept')
    responsible_id = fields.Many2one('res.users', string='Kept by', check_company=True)
    units_per_use = fields.Float(string='Units made in one use', default=1, digits='Product Unit')
    acquired_on = fields.Date(string='In use since', default=fields.Date.context_today)
    opening_uses = fields.Integer(string='Uses before it was recorded here')
    service_every = fields.Integer(string='Service after (uses)', tracking=True)
    service_days = fields.Integer(string='Service after (days)', tracking=True)
    life = fields.Integer(string='Expected life (uses)', help='As given by the maker or the responsible engineer.')
    stop_when_due = fields.Boolean(string='Do not use it when a service is due', default=True, tracking=True)
    photo_ids = fields.Many2many('ir.attachment', 'jakh_fabrication_tool_photo_rel', 'tool_id', 'attachment_id', string='Photos and drawings')
    note = fields.Text(string='Remarks')
    state = fields.Selection([('ready', 'Ready'), ('service', 'Being serviced'), ('retired', 'Out of use')], default='ready', required=True, readonly=True,
                             copy=False, tracking=True, string='Status')
    use_ids = fields.One2many('jakh.fabrication.tool.use', 'tool_id', readonly=True, string='Uses')
    service_ids = fields.One2many('jakh.fabrication.tool.service', 'tool_id', readonly=True, string='Services')
    uses = fields.Integer(compute='_compute_uses', store=True, string='Uses')
    uses_since = fields.Integer(compute='_compute_uses', store=True, string='Uses since the last service')
    last_service_on = fields.Date(compute='_compute_uses', store=True, string='Last service')
    next_service_on = fields.Date(compute='_compute_uses', store=True, string='Service before')
    uses_left = fields.Integer(compute='_compute_uses', store=True, string='Uses until the next service')
    due = fields.Boolean(compute='_compute_due', search='_search_due', string='Service is due')
    worn = fields.Boolean(compute='_compute_due', string='Past its expected life')
    curing_ids = fields.One2many('jakh.curing', 'tool_id', readonly=True, string='Units curing in it')
    occupied = fields.Boolean(compute='_compute_occupied', search='_search_occupied', string='Holds a unit that cures')
    _code = models.UniqueIndex('(company_id, code)', 'Another mould or tool has this number.')
    _limits = models.Constraint('CHECK(service_every >= 0 AND service_days >= 0 AND life >= 0 AND opening_uses >= 0 AND units_per_use > 0)',
                                'Enter positive numbers.')
    _server_fields = {'state', 'use_ids', 'service_ids', 'curing_ids'}
    _jakh_audit_fields = ('code', 'name', 'active', 'product_ids', 'service_every', 'service_days', 'life', 'stop_when_due', 'opening_uses')

    @api.depends('code', 'name')
    def _compute_display_name(self):
        for row in self:
            row.display_name = ' '.join(filter(None, ('[%s]' % row.code if row.code else '', row.name)))

    @api.depends('use_ids.times', 'service_ids.state', 'service_ids.done_on', 'service_ids.uses_at', 'opening_uses', 'service_every', 'service_days', 'acquired_on')
    def _compute_uses(self):
        for row in self:
            done = row.service_ids.filtered(lambda item: item.state == 'done').sorted('id')[-1:]
            row.uses = row.opening_uses + sum(row.use_ids.mapped('times'))
            row.uses_since = row.uses - done.uses_at
            row.last_service_on = done.done_on
            start = done.done_on or row.acquired_on
            row.next_service_on = start + timedelta(days=row.service_days) if row.service_days and start else False
            row.uses_left = max(0, row.service_every - row.uses_since) if row.service_every else 0

    @api.depends('uses', 'uses_since', 'next_service_on', 'service_every', 'life')
    def _compute_due(self):
        today = fields.Date.context_today(self)
        for row in self:
            row.due = bool(row.service_every and row.uses_since >= row.service_every or row.next_service_on and row.next_service_on < today)
            row.worn = bool(row.life and row.uses >= row.life)

    def _search_due(self, operator, value):
        if operator != 'in':
            return NotImplemented
        due = ['|', '&', ('service_every', '>', 0), ('uses_left', '=', 0), ('next_service_on', '<', fields.Date.context_today(self))]
        return [(1, '=', 1)] if {True, False} <= set(value) else due if True in value else ['!', *due]

    @api.depends('curing_ids.state', 'curing_ids.stripped_at')
    def _compute_occupied(self):
        for row in self:
            row.occupied = bool(row.sudo().curing_ids.filtered(lambda item: item._in_mould()))

    def _search_occupied(self, operator, value):
        if operator != 'in':
            return NotImplemented
        held = [('curing_ids', 'any', [('state', 'in', ('curing', 'failed')), ('stripped_at', '=', False)])]
        return [(1, '=', 1)] if {True, False} <= set(value) else held if True in value else ['!', *held]

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_fabrication(self.env, KEEPERS)
        if any(set(vals) & self._server_fields for vals in vals_list) or any('default_' + name in self.env.context for name in self._server_fields):
            raise AccessError(_('Uses and services are recorded by the system.'))
        rows = super().create(vals_list)
        claim_photos(rows, 'photo_ids')
        return rows

    def write(self, vals):
        refuse_read_only(self.env)
        if set(vals) & self._server_fields:
            raise AccessError(_('Uses and services are recorded by the system.'))
        if set(vals) - {'message_follower_ids', 'activity_ids', 'message_ids', 'place'}:
            require_fabrication(self.env, KEEPERS)
        if 'opening_uses' in vals and self.filtered('use_ids'):
            raise UserError(_('The first count cannot change after the tool was used.'))
        result = super().write(vals)
        if 'photo_ids' in vals:
            claim_photos(self, 'photo_ids')
        return result

    def unlink(self):
        if self.sudo().use_ids or self.sudo().service_ids:
            raise UserError(_('Keep a tool that was used. Archive it instead.'))
        return super().unlink()

    def _set(self, **vals):
        super(Tool, self.sudo()).write(vals)

    def _check_ready(self, product):
        """Refuse an operation that this tool cannot do now."""
        self.ensure_one()
        row = self.sudo()
        if row.state != 'ready' or not row.active:
            raise UserError(_('%s is not ready for use.', row.display_name))
        if row.product_ids and product not in row.product_ids:
            raise UserError(_('%(tool)s is not made for %(product)s.', tool=row.display_name, product=product.display_name))
        if row.due and row.stop_when_due:
            raise UserError(_('%s needs its service first.', row.display_name))
        if row.occupied:
            raise UserError(_('%s still holds a unit that cures. Take that unit out first.', row.display_name))

    def _count(self, workorder, units):
        self.ensure_one()
        lock_records(self.sudo(), touch=True)
        times = max(1, -int(-units // self.units_per_use))
        return self.env['jakh.fabrication.tool.use'].sudo().with_context(_fabrication_count=_COUNT).create({
            'tool_id': self.id, 'workorder_id': workorder.id, 'units': units, 'times': times, 'used_by': self.env.uid})

    # ------------------------------------------------------------ service

    def action_service(self):
        """Take it out of use and open its service record."""
        self.ensure_one()
        refuse_read_only(self.env)
        require_fabrication(self.env, KEEPERS)
        self.check_access('write')
        lock_records(self, touch=True)
        Service = self.env['jakh.fabrication.tool.service']
        row = Service.search([('tool_id', '=', self.id), ('state', '=', 'open')], limit=1)
        if not row:
            if self.state != 'ready':
                raise UserError(_('%s is not ready for use.', self.display_name))
            if self.occupied:
                raise UserError(_('%s still holds a unit that cures. Take that unit out first.', self.display_name))
            row = Service.sudo().with_context(_fabrication_count=_COUNT).create({'tool_id': self.id, 'started_by': self.env.uid})
            self._set(state='service')
        return {'type': 'ir.actions.act_window', 'res_model': Service._name, 'res_id': row.id, 'views': [(False, 'form')], 'target': 'current'}

    def action_retire(self):
        for row in self:
            refuse_read_only(self.env)
            require_fabrication(self.env, KEEPERS)
            row.check_access('write')
            if row.state == 'retired':
                raise UserError(_('This step does not fit the current stage. Refresh the page.'))
            if row.occupied:
                raise UserError(_('%s still holds a unit that cures. Take that unit out first.', row.display_name))
            row.sudo().service_ids.filtered(lambda item: item.state == 'open')._set(state='cancelled')
            row._set(state='retired')
        return True

    def action_return_to_use(self):
        for row in self:
            refuse_read_only(self.env)
            require_fabrication(self.env, KEEPERS)
            row.check_access('write')
            if row.state != 'retired':
                raise UserError(_('This step does not fit the current stage. Refresh the page.'))
            row._set(state='ready')
        return True

    @api.model
    def _cron_remind(self):
        soon = fields.Date.context_today(self) + timedelta(days=7)
        rows = self.search([('state', '=', 'ready'), '|', ('due', '=', True), ('next_service_on', '<=', soon)])
        for row in rows:
            people = row.responsible_id.filtered('active') or self._production_people(row.company_id)
            self.env['jakh.quality.check'].sudo()._remind_on(row, people, _('Service this mould or tool'))

    @api.model
    def _production_people(self, company):
        return self.env.ref('jakh_manufacturing.group_production').sudo().user_ids.filtered(
            lambda user: user.active and company in user.company_ids)[:10]


class ToolUse(models.Model):
    _name = 'jakh.fabrication.tool.use'
    _description = 'Use of a mould or tool'
    _order = 'id desc'
    _rec_name = 'tool_id'

    tool_id = fields.Many2one('jakh.fabrication.tool', required=True, readonly=True, ondelete='restrict', index=True, string='Mould or tool')
    company_id = fields.Many2one(related='tool_id.company_id', store=True)
    workorder_id = fields.Many2one('mrp.workorder', readonly=True, ondelete='set null', index='btree_not_null', string='Operation')
    production_id = fields.Many2one(related='workorder_id.production_id', store=True, string='Production order')
    product_id = fields.Many2one(related='production_id.product_id', store=True)
    units = fields.Float(readonly=True, digits='Product Unit', string='Units made')
    times = fields.Integer(readonly=True, string='Times used')
    used_by = fields.Many2one('res.users', readonly=True, string='Used by')

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('_fabrication_count') is not _COUNT:
            raise AccessError(_('Uses and services are recorded by the system.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(_('Uses and services are recorded by the system.'))

    def unlink(self):
        raise AccessError(_('Uses and services are recorded by the system.'))


class ToolService(models.Model):
    _name = 'jakh.fabrication.tool.service'
    _description = 'Service of a mould or tool'
    _inherit = ['mail.thread']
    _order = 'id desc'
    _rec_name = 'tool_id'

    tool_id = fields.Many2one('jakh.fabrication.tool', required=True, readonly=True, ondelete='restrict', index=True, string='Mould or tool')
    company_id = fields.Many2one(related='tool_id.company_id', store=True)
    work = fields.Text(string='What was done')
    result = fields.Selection([('ready', 'Ready for use'), ('retire', 'Take out of use')], string='Result', default='ready')
    file_ids = fields.Many2many('ir.attachment', 'jakh_fabrication_tool_service_file_rel', 'service_id', 'attachment_id', string='Photos and certificates')
    state = fields.Selection([('open', 'In progress'), ('done', 'Done'), ('cancelled', 'Cancelled')], default='open', readonly=True, required=True, tracking=True,
                             string='Status')
    started_by = fields.Many2one('res.users', readonly=True, string='Started by')
    done_by = fields.Many2one('res.users', readonly=True, string='Done by')
    done_on = fields.Date(readonly=True, string='Done on')
    uses_at = fields.Integer(readonly=True, string='Uses at that time')
    _editable = {'work', 'result', 'file_ids'}

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('_fabrication_count') is not _COUNT:
            raise AccessError(_('Uses and services are recorded by the system.'))
        return super().create(vals_list)

    def write(self, vals):
        refuse_read_only(self.env)
        if set(vals) - self._editable - {'message_follower_ids', 'message_ids'}:
            raise AccessError(_('Uses and services are recorded by the system.'))
        if set(vals) & self._editable:
            require_fabrication(self.env, KEEPERS)
            if self.filtered(lambda row: row.state != 'open'):
                raise UserError(_('This service is recorded already.'))
        result = super().write(vals)
        if 'file_ids' in vals:
            claim_photos(self, 'file_ids')
        return result

    def unlink(self):
        raise AccessError(_('Uses and services are recorded by the system.'))

    def _set(self, **vals):
        super(ToolService, self.sudo()).write(vals)

    def action_done(self):
        for row in self:
            refuse_read_only(self.env)
            require_fabrication(self.env, KEEPERS)
            row.check_access('write')
            lock_records(row, touch=True)
            if row.state != 'open':
                raise UserError(_('This service is recorded already.'))
            if not (row.work or '').strip() or not row.result:
                raise UserError(_('Describe the work and choose its result.'))
            tool = row.sudo().tool_id
            row._set(state='done', done_by=self.env.uid, done_on=fields.Date.context_today(row), uses_at=tool.uses)
            tool._set(state='ready' if row.result == 'ready' else 'retired')
            tool.activity_ids.unlink()
        return True


class ToolOperation(models.Model):
    _inherit = 'mrp.routing.workcenter'

    needs_tool = fields.Boolean(string='Needs a mould or tool')
    jakh_instructions = fields.Text(string='Instructions for the operator', translate=True, help='Shown on the workshop screen.')


class ToolWorkOrder(models.Model):
    _inherit = 'mrp.workorder'

    tool_id = fields.Many2one('jakh.fabrication.tool', string='Mould or tool', check_company=True, ondelete='restrict', copy=False,
                              domain="[('state', '=', 'ready'), '|', ('product_ids', '=', False), ('product_ids', 'in', product_id)]")
    needs_tool = fields.Boolean(related='operation_id.needs_tool')

    def button_start(self, raise_on_invalid_state=False):
        for work in self.filtered(lambda row: row.state not in ('progress', 'done', 'cancel')):
            work._check_tool()
        return super().button_start(raise_on_invalid_state=raise_on_invalid_state)

    def _check_tool(self):
        tool = self.sudo().tool_id
        if tool:
            tool._check_ready(self.sudo().product_id)
        elif self.sudo().needs_tool:
            raise UserError(_('Choose the mould or tool for %s first.', self.name))

    def write(self, vals):
        closing = self.browse()
        if 'tool_id' in vals and self.filtered(lambda row: row.state in ('done', 'cancel') and row.tool_id.id != vals['tool_id']):
            raise UserError(_('The mould or tool of a finished operation cannot change.'))
        if vals.get('state') == 'done':
            closing = self.filtered(lambda row: row.state not in ('done', 'cancel'))
            for work in closing.filtered(lambda row: row.state != 'progress'):
                work._check_tool()  # Finished at once, without a start.
        result = super().write(vals)
        for work in closing:
            units = work.qty_produced or work.qty_producing or work.qty_production
            if work.sudo().tool_id:
                work.sudo().tool_id.with_env(self.env)._count(work, units)
            work._start_curing(units)
        return result
