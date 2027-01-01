"""Reviewed site demand, shortage procurement and native valued stock issue.

Salvage credit (1 November 2026, plan M4; owner decision 9). A reusable bought for one project and issued to it is
charged to it in full. Where the company's policy says so (a Finance setting), what comes back to the store may be
credited at its assessed value instead of its issue cost: the return says what share of the issue cost it is still
worth and why, the project manager approves the return, and Finance approves that value before the items are taken
back. The native return move is then valued at that share of the issue's value, so its stock journal, the store's
stock value and the project's credit in the ledger all carry the assessed value; the rest of the issue cost stays
with the project. Nothing is credited before Finance approves. Separation of duties (critique 4): nobody who set the
value or the assessment (on creating the return or editing its draft), submitted it, approved it or decided a step of
its approval route approves its salvage credit, and managed read-only users neither approve nor reject it. Once the
return is approved, each member of Finance who may approve the credit gets a to-do, closed when one of them decides.
"""
import math
from odoo import api, fields, models, Command, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_assurance.models.documents import claim_photos
from odoo.addons.jakh_core.workflow import has_server_defaults
from .procurement import FINANCIAL, form_action, lock_records, refuse_read_only, require_role
from .construction_dimensions import check_dimensions

# What sets the value a return credits the project with (plan M4): whoever writes it does not approve its salvage credit.
ASSESSMENT = ('valuation', 'recoverable_percent', 'assessment_note')


# Only native/private stock workflow calls can carry these Python identities.
# An RPC context, even using the same key, cannot forge the capability.
_MATERIAL_FLOW = object()
_MATERIAL_POST = object()
_MATERIAL_FINISH = object()
_SOURCE_FIELDS = {'jakh_material_request_id', 'jakh_material_return_id'}
_QUANTITY_FIELDS = ('available_quantity', 'issued_quantity', 'remaining_quantity', 'shortage_quantity')


def _factory_model(model):
    # Approved source actions own their document values. Unrelated native form
    # defaults must not acquire the private stock capability of this factory.
    return model.with_context({key: value for key, value in model.env.context.items()
                               if not (isinstance(key, str) and key.startswith('default_'))})


def _source_create_guard(env, values_list):
    if env.context.get('_jakh_material_flow') is not _MATERIAL_FLOW and (
            any(any(values.get(name) for name in _SOURCE_FIELDS) for values in values_list)
            or has_server_defaults(env, _SOURCE_FIELDS)):
        raise AccessError(env._('Material stock links are created by approved issue or return actions only.'))


def _native_material_finish_date(moves, values):
    """Allow only the native first completion stamp, never later date edits."""
    payload = moves.env.context.get('_jakh_material_finish_date')
    if not (set(values) == {'date'} and isinstance(payload, tuple) and len(payload) == 3
            and payload[0] is _MATERIAL_FINISH):
        return False
    stamp = fields.Datetime.to_datetime(values['date'])
    return stamp == payload[2] and all(
        move.picking_id.id in payload[1] and move.picking_id.date_done == stamp for move in moves)


def _material_journal(move):
    return bool(move.stock_move_ids.filtered('jakh_material_request_id')
                or move.line_ids.stock_move_id.filtered('jakh_material_request_id'))


class MaterialRequest(models.Model):
    _name = 'jakh.material.request'
    _description = 'Site material demand and issue'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'jakh.audit.mixin']
    _check_company_auto = True
    name = fields.Char(required=True, tracking=True)
    project_id = fields.Many2one('project.project', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='project_id.company_id', store=True)
    wbs_id = fields.Many2one('jakh.wbs', string='WBS', required=True, check_company=True, ondelete='restrict')
    # Site-wide preliminaries (cabins, hoarding, temporary services) belong to no BOQ item and no building:
    # on a preliminaries WBS line both are optional (1 November 2026, critique 54 of the plant plan), except
    # the BOQ item of a line that carries one (a client's priced preliminaries item), which is filled in when
    # the line carries only that one and required otherwise (critique 48).
    wbs_is_prelims = fields.Boolean(related='wbs_id.jakh_is_prelims', string='Preliminaries WBS line')
    contract_line_id = fields.Many2one('jakh.project.contract.line', check_company=True, ondelete='restrict')
    location_id = fields.Many2one('jakh.project.location', check_company=True, ondelete='restrict')
    discipline_id = fields.Many2one('jakh.discipline', check_company=True, ondelete='restrict')
    product_id = fields.Many2one('product.product', required=True, check_company=True, ondelete='restrict')
    uom_id = fields.Many2one(related='product_id.uom_id', readonly=True)
    quantity = fields.Float(required=True, digits=(16, 6), min_display_digits=2, default=1)
    required_date = fields.Date(required=True, default=fields.Date.context_today)
    source_location_id = fields.Many2one('stock.location', required=True, check_company=True, ondelete='restrict')
    picking_type_id = fields.Many2one('stock.picking.type', string='Issue operation', check_company=True, ondelete='restrict',
        help='Optional dedicated active internal operation for this store. Otherwise the source warehouse internal operation is used.')
    consumption_location_id = fields.Many2one('stock.location', required=True, check_company=True, ondelete='restrict',
        help='Finance-configured project consumption location with a cost valuation account.')
    issue_quantity = fields.Float(digits=(16, 6), min_display_digits=2, help='Quantity for the next partial issue. Zero uses remaining demand.')
    available_quantity = fields.Float(compute='_compute_quantities', digits=(16, 6), min_display_digits=2)
    issued_quantity = fields.Float(compute='_compute_quantities', digits=(16, 6), min_display_digits=2)
    remaining_quantity = fields.Float(compute='_compute_quantities', digits=(16, 6), min_display_digits=2)
    shortage_quantity = fields.Float(compute='_compute_quantities', digits=(16, 6), min_display_digits=2)
    request_id = fields.Many2one('jakh.purchase.request', readonly=True, copy=False, check_company=True)
    picking_ids = fields.One2many('stock.picking', 'jakh_material_request_id', readonly=True)
    state = fields.Selection([('draft', 'Draft'), ('submitted', 'Submitted'), ('approved', 'Approved'),
        ('done', 'Fully issued'), ('cancelled', 'Cancelled')], readonly=True, required=True, default='draft', tracking=True, string='Status')
    approved_by = fields.Many2one('res.users', readonly=True)
    reason = fields.Text(required=True)
    _jakh_audit_fields = ('name', 'quantity', 'required_date', 'reason', 'issue_quantity')
    _server_fields = {'state', 'approved_by', 'request_id', 'picking_ids', 'company_id', 'uom_id'} | set(_QUANTITY_FIELDS)

    def _compute_quantities(self):
        for row in self:
            moves = row.picking_ids.move_ids.filtered(lambda move: move.state == 'done')
            row.issued_quantity = (sum(move.quantity for move in moves.filtered(lambda move: not move.jakh_material_return_id))
                                   - sum(move.quantity for move in moves.filtered('jakh_material_return_id')))
            row.remaining_quantity = max(0, row.quantity - row.issued_quantity)
            row.available_quantity = max(0, self.env['stock.quant']._get_available_quantity(
                row.product_id, row.source_location_id)) if row.product_id and row.source_location_id else 0
            row.shortage_quantity = max(0, row.remaining_quantity - row.available_quantity)

    def _refresh_quantities(self):
        # Let the ORM protect its computed-field assignment. Calling the compute
        # method directly would invoke public write() for these readonly fields.
        self.invalidate_recordset(list(_QUANTITY_FIELDS))
        return self.mapped('remaining_quantity')

    @api.model_create_multi
    def create(self, values_list):
        if (any(set(values) & self._server_fields for values in values_list)
                or has_server_defaults(self.env, self._server_fields)):
            raise AccessError(_('Create draft site demands; workflow fields are server assigned.'))
        for values in values_list:
            for name in ('quantity', 'issue_quantity'):
                if name in values and not math.isfinite(float(values[name] or 0)):
                    raise ValidationError(_('Site quantities must be finite numbers.'))
            self.env['jakh.wbs']._jakh_default_boq_item(values)
        records = super().create(values_list)
        records.project_id._jakh_assert_open()
        return records

    @api.onchange('wbs_id')
    def _onchange_wbs_boq_item(self):
        for row in self.filtered(lambda row: row.wbs_id and not row.contract_line_id):
            row.contract_line_id = self.env['jakh.wbs']._jakh_default_boq_item({'wbs_id': row.wbs_id.id}).get('contract_line_id', False)

    def write(self, values):
        if set(values) & self._server_fields:
            raise AccessError(_('Use controlled site-demand actions.'))
        lock_records(self, touch=True)
        self.project_id._jakh_assert_open()
        if self.filtered(lambda row: row.state not in ('draft', 'approved')):
            raise UserError(_('Submitted and completed site demands are immutable.'))
        if self.filtered(lambda row: row.state == 'approved') and set(values) - {'issue_quantity'}:
            raise UserError(_('Only the next partial-issue quantity can change after approval.'))
        if any(name in values and not math.isfinite(float(values[name] or 0)) for name in ('quantity', 'issue_quantity')):
            raise ValidationError(_('Site quantities must be finite numbers.'))
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('Retain submitted site demands and their evidence.'))
        return super().unlink()

    @api.constrains('project_id', 'wbs_id', 'contract_line_id', 'location_id', 'discipline_id',
        'product_id', 'quantity', 'issue_quantity', 'source_location_id', 'consumption_location_id', 'picking_type_id')
    def _check_scope(self):
        for row in self:
            check_dimensions(row, row.project_id, row.wbs_id, row.contract_line_id, row.location_id, row.discipline_id)
            if not (row.contract_line_id and row.location_id) and not row.wbs_id.jakh_is_prelims:
                raise ValidationError(_('Give the BOQ item and the building or zone. Only a preliminaries WBS line may go without them.'))
            if not row.contract_line_id and row.wbs_id.jakh_is_prelims and row.wbs_id._jakh_boq_items():
                raise ValidationError(_('Give the BOQ item: %s carries an item of the client\'s BOQ, and what is charged to it belongs to that item.',
                                        row.wbs_id.display_name))
            if row.quantity <= 0 or row.issue_quantity < 0 or not row.product_id.is_storable:
                raise ValidationError(_('Site material demand requires a positive quantity of a stocked product.'))
            if row.source_location_id.usage != 'internal' or row.consumption_location_id.usage != 'inventory':
                raise ValidationError(_('Issue from internal stores to a finance-configured consumption location.'))
            for place in row.source_location_id | row.consumption_location_id:
                if place.company_id != row.company_id:
                    raise ValidationError(_('Site stock locations must belong to the demand legal entity.'))
            operation = row.picking_type_id
            if operation and (not operation.active or operation.code != 'internal' or operation.company_id != row.company_id):
                raise ValidationError(_('Select an active internal issue operation for this legal entity.'))
            if operation.warehouse_id and operation.warehouse_id != row.source_location_id.warehouse_id:
                raise ValidationError(_('The issue operation must belong to the source store warehouse.'))

    def _transition(self, **values):
        self.check_access('write')
        result = super().write(values)
        for row in self:
            self.env['jakh.audit.event']._append(row.company_id, 'material.' + row.state, row,
                {'quantity': row.quantity, 'boq': row.contract_line_id.id, 'location': row.location_id.id})
        return result

    def action_submit(self):
        for row in self:
            lock_records(row); row.project_id._jakh_assert_open()
            if row.state != 'draft' or not (row.reason or '').strip():
                raise UserError(_('Submit a draft site demand with a documented basis.'))
            row._transition(state='submitted')
        return True

    def action_approve(self):
        require_role(self.env, ['group_manager', 'group_project_manager'])
        for row in self:
            lock_records(row); row.project_id._jakh_assert_open()
            if row.state == 'approved':
                continue
            if row.state != 'submitted' or row.wbs_id.state != 'released':
                raise UserError(_('Approve submitted site demand against a released WBS.'))
            row._transition(state='approved', approved_by=self.env.user.id)
        return True

    def action_prepare_shortage(self):
        require_role(self.env, ['group_manager', 'group_procurement', 'group_project_manager'])
        self.ensure_one(); lock_records(self); self.project_id._jakh_assert_open()
        if self.request_id and not (self.state == 'approved' and self.request_id._jakh_may_buy_again()):
            return form_action(self.request_id)
        if self.state != 'approved':
            raise UserError(_('Approve the site demand before preparing shortage procurement.'))
        self._refresh_quantities()
        if self.shortage_quantity <= 0:
            raise UserError(_('Available stores cover this demand. No shortage requisition is needed.'))
        request = _factory_model(self.env['jakh.purchase.request']).create({'name': self.name,
            'project_id': self.project_id.id, 'wbs_id': self.wbs_id.id, 'required_date': self.required_date,
            'material_plan_reference': self.name,
            'line_ids': [Command.create({'name': self.product_id.display_name, 'product_id': self.product_id.id,
                'uom_id': self.uom_id.id, 'quantity': self.shortage_quantity,
                'contract_line_id': self.contract_line_id.id, 'location_id': self.location_id.id,
                'discipline_id': self.discipline_id.id})]})
        self._transition(request_id=request.id)
        return form_action(request)

    def action_prepare_issue(self):
        require_role(self.env, ['group_manager', 'group_procurement', 'group_storekeeper'])
        self.ensure_one(); lock_records(self, touch=True); self.project_id._jakh_assert_open()
        if self.state != 'approved':
            raise UserError(_('Approve the site demand before reserving a material issue.'))
        pending = self.picking_ids.filtered(lambda pick: pick.state not in ('done', 'cancel'))
        if pending:
            return form_action(pending[0])
        self._refresh_quantities()
        quantity = self.issue_quantity or self.remaining_quantity
        if quantity <= 0 or self.uom_id.compare(quantity, self.remaining_quantity) > 0:
            raise UserError(_('The issue quantity cannot exceed remaining approved site demand.'))
        if self.uom_id.compare(quantity, self.available_quantity) > 0:
            raise UserError(self._jakh_short_of_stock())
        account = self.consumption_location_id.valuation_account_id
        product_accounts = self.product_id.with_company(self.company_id)._get_product_accounts()
        if (self.product_id.valuation != 'real_time' or not account
                or account.account_type not in ('expense', 'expense_direct_cost')
                or not product_accounts.get('stock_valuation') or not self.company_id.account_stock_journal_id):
            raise UserError(_('Finance must configure perpetual stock valuation, stock journal, inventory asset and site consumption expense accounts.'))
        # Use this store's configured operation, never an arbitrary company
        # warehouse. Native warehouses archive internal operations when storage
        # locations are not enabled; this action must not silently activate one.
        warehouse = self.source_location_id.warehouse_id
        picking_type = self.picking_type_id or (warehouse.int_type_id if warehouse else self.env['stock.picking.type'])
        if (not picking_type or not picking_type.active or picking_type.code != 'internal'
                or picking_type.company_id != self.company_id
                or picking_type.warehouse_id and picking_type.warehouse_id != warehouse):
            raise UserError(_('Configure an internal stock operation for this legal entity.'))
        picking = _factory_model(self.env['stock.picking']).with_context(_jakh_material_flow=_MATERIAL_FLOW).create({'picking_type_id': picking_type.id,
            'company_id': self.company_id.id, 'location_id': self.source_location_id.id,
            'location_dest_id': self.consumption_location_id.id, 'origin': self.name,
            'jakh_material_request_id': self.id,
            'move_ids': [Command.create({'product_id': self.product_id.id, 'origin': self.name,
                'product_uom_qty': quantity, 'uom_id': self.uom_id.id,
                'location_id': self.source_location_id.id, 'location_dest_id': self.consumption_location_id.id,
                'company_id': self.company_id.id, 'jakh_material_request_id': self.id})]})
        picking.action_confirm(); picking.action_assign()
        if picking.state != 'assigned':
            raise UserError(_('Stock could not be fully reserved. Refresh availability and retry.'))
        return form_action(picking)

    def _jakh_short_of_stock(self):
        return _('Insufficient unreserved stock. Prepare shortage procurement or a smaller partial issue.')

    def action_prepare_return(self):
        self.ensure_one(); self.check_access('read')
        require_role(self.env, ['group_manager', 'group_project_manager', 'group_procurement', 'group_storekeeper'])
        issues = self.picking_ids.move_ids.filtered(lambda move: move.state == 'done' and not move.jakh_material_return_id)
        if not issues:
            raise UserError(_('Complete an original site issue before requesting its material return.'))
        return {'type': 'ir.actions.act_window', 'name': _('Material return'), 'res_model': 'jakh.material.return',
                'view_mode': 'form', 'views': [(False, 'form')], 'context': {'default_issue_move_id': issues[-1].id}}

    def action_cancel(self):
        require_role(self.env, ['group_manager', 'group_project_manager'])
        for row in self:
            lock_records(row)
            if row.picking_ids.filtered(lambda pick: pick.state == 'done') or row.request_id.state in ('approved', 'released'):
                raise UserError(_('Issued or committed demand needs a controlled stock return or requisition correction.'))
            row.picking_ids.filtered(lambda pick: pick.state != 'cancel').action_cancel()
            row._transition(state='cancelled')
        return True


class Picking(models.Model):
    _inherit = 'stock.picking'
    jakh_material_request_id = fields.Many2one('jakh.material.request', string='Material request', readonly=True, copy=True, check_company=True)
    jakh_material_return_id = fields.Many2one('jakh.material.return', string='Material return', readonly=True, copy=True, check_company=True)

    @api.model_create_multi
    def create(self, values_list):
        _source_create_guard(self.env, values_list)
        return super().create(values_list)

    def write(self, values):
        if set(values) & _SOURCE_FIELDS:
            raise AccessError(_('Material picking provenance cannot be reassigned or removed.'))
        finish = self.env.context.get('_jakh_material_finish')
        if (isinstance(finish, tuple) and len(finish) == 2 and finish[0] is _MATERIAL_FINISH
                and values.get('date_done') and set(values) <= {'date_done', 'priority'}):
            eligible = self.filtered(lambda picking: picking.id in finish[1] and not picking.date_done)
            stamp = fields.Datetime.to_datetime(values['date_done'])
            return super(Picking, self.with_context(
                _jakh_material_finish_date=(_MATERIAL_FINISH, tuple(eligible.ids), stamp))).write(values)
        return super().write(values)

    def _action_done(self):
        self.check_access('write')
        # The native method first posts move valuation, then propagates its
        # completion stamp to those now-posted moves. Scope that one native
        # propagation to pending picking IDs captured before completion.
        pending = self.filtered(lambda picking: not picking.date_done and picking.state not in ('done', 'cancel'))
        return super(Picking, self.with_context(
            _jakh_material_finish=(_MATERIAL_FINISH, tuple(pending.ids))))._action_done()

    def _create_backorder_picking(self):
        return super(Picking, self.with_context(_jakh_material_flow=_MATERIAL_FLOW))._create_backorder_picking()


class StockMove(models.Model):
    _inherit = 'stock.move'
    jakh_material_request_id = fields.Many2one('jakh.material.request', string='Material request', readonly=True, copy=True, check_company=True)
    jakh_material_return_id = fields.Many2one('jakh.material.return', string='Material return', readonly=True, copy=True, check_company=True)

    @api.model_create_multi
    def create(self, values_list):
        _source_create_guard(self.env, values_list)
        for values in values_list:
            picking = self.env['stock.picking'].browse(values.get('picking_id') or self.env.context.get('default_picking_id')).exists()
            if picking and picking.jakh_material_request_id and (
                    values.get('jakh_material_request_id') != picking.jakh_material_request_id.id
                    or (values.get('jakh_material_return_id') or False) != (picking.jakh_material_return_id.id or False)):
                raise AccessError(_('A material move must stay in a picking with matching source provenance.'))
            original = self.env['stock.move'].browse(values.get('origin_returned_move_id') or self.env.context.get('default_origin_returned_move_id')).exists()
            if original and original.jakh_material_request_id and (
                    self.env.context.get('_jakh_material_flow') is not _MATERIAL_FLOW
                    or not values.get('jakh_material_return_id')
                    or values.get('jakh_material_request_id') != original.jakh_material_request_id.id):
                raise AccessError(_('Return a JAKH site issue through its reviewed material-return document.'))
        return super().create(values_list)

    def write(self, values):
        if set(values) & _SOURCE_FIELDS:
            raise AccessError(_('Material move provenance cannot be reassigned or removed.'))
        controlled = self.filtered('jakh_material_request_id')
        if controlled and values.get('state') == 'done' and self.env.context.get('_jakh_material_posting') is not _MATERIAL_POST:
            raise AccessError(_('Complete material moves through native stock validation, not a direct state edit.'))
        if values.get('origin_returned_move_id'):
            original = self.env['stock.move'].browse(values['origin_returned_move_id']).exists()
            if original.jakh_material_request_id and (not controlled or not self.jakh_material_return_id):
                raise AccessError(_('Return a JAKH site issue through its reviewed material-return document.'))
        if 'picking_id' in values:
            picking = self.env['stock.picking'].browse(values['picking_id']).exists()
            picking.check_access('read')
            if (controlled or picking.jakh_material_request_id) and any(picking.jakh_material_request_id != row.jakh_material_request_id
                   or picking.jakh_material_return_id != row.jakh_material_return_id for row in self):
                raise AccessError(_('A material move must stay in a picking with matching source provenance.'))
        protected = controlled.filtered(lambda row: row.state == 'done')
        sensitive = {'product_id', 'uom_id', 'product_uom_qty', 'quantity', 'location_id', 'location_dest_id',
                     'company_id', 'price_unit', 'value', 'remaining_value', 'remaining_qty', 'account_move_id',
                     'state', 'date', 'picking_id', 'origin_returned_move_id'}
        if protected and set(values) & sensitive and self.env.context.get('_jakh_material_posting') is not _MATERIAL_POST:
            if _native_material_finish_date(protected, values):
                return super().write(values)
            # A late, correctly matched AP bill can replay native valuation and
            # assign the same company-currency amount. Skip that write entirely:
            # no stock value, source, timestamp, journal or actual fact changes.
            from .material_matching import _native_material_value_refresh
            if (set(values) == {'value'} and _native_material_value_refresh(self.env)
                    and all(not move.company_currency_id.compare_amounts(values['value'], move.value) for move in self)):
                return True
            raise AccessError(_('Posted material issues require an approved return, not edits to their stock or accounting evidence.'))
        if controlled and 'account_move_id' in values and self.env.context.get('_jakh_material_posting') is not _MATERIAL_POST:
            raise AccessError(_('Material valuation journals are assigned by native stock posting only.'))
        return super().write(values)

    def unlink(self):
        if self.filtered('jakh_material_request_id'):
            raise AccessError(_('Retain material stock evidence; cancel unissued work or use an approved return.'))
        return super().unlink()

    def _create_backorder(self):
        return super(StockMove, self.with_context(_jakh_material_flow=_MATERIAL_FLOW))._create_backorder()

    def _create_account_move(self):
        return super(StockMove, self.with_context(_jakh_material_posting=_MATERIAL_POST))._create_account_move()

    def _get_account_move_line_vals(self):
        values = super()._get_account_move_line_vals()
        if self.jakh_material_request_id:
            for line in values:
                line['stock_move_id'] = self.id
        # The project is charged when its stock is used, never when the supplier bills it.
        project, cost_account = self._jakh_charged_project()
        if project.account_id:
            for line in values:
                if line['account_id'] == cost_account.id:
                    line['analytic_distribution'] = {str(project.account_id.id): 100}
        return values

    def _jakh_charged_project(self):
        """(project, cost account) that this movement charges through its own journal, both empty when it charges none."""
        self.ensure_one()
        request = self.sudo().jakh_material_request_id
        return request.project_id, request.consumption_location_id.valuation_account_id

    def _create_analytic_move(self):
        """The journal charges the project. Odoo's own entry for a transfer would charge it a second time."""
        return super(StockMove, self.filtered(lambda move: not move._jakh_charged_project()[0]))._create_analytic_move()

    def _get_value_from_returns(self, quantity):
        # A return at assessed value (decision 9) comes back at the share of its issue's value Finance approved: its
        # journal, the store's stock value and the project's credit all take that value (plan M4).
        data = super()._get_value_from_returns(quantity)
        document = self.sudo().jakh_material_return_id
        if document.valuation == 'assessed' and document.salvage_approved_at and data.get('quantity'):
            share = document.recoverable_percent / 100
            data = dict(data, value=data['value'] * share, description=self.env._(
                'Assessed value: %(percent)s%% of the issue value, approved by Finance on %(document)s',
                percent='%g' % document.recoverable_percent, document=document.name))
        return data

    def _action_done(self, cancel_backorder=False):
        pending = self.filtered(lambda move: move.jakh_material_request_id and move.state not in ('done', 'cancel'))
        issues = pending.filtered(lambda move: not move.jakh_material_return_id)
        returns = pending.filtered('jakh_material_return_id')
        for request, moves in issues.grouped('jakh_material_request_id').items():
            lock_records(request, touch=True); request._refresh_quantities()
            if request.uom_id.compare(sum(moves.mapped('quantity')), request.remaining_quantity) > 0:
                raise UserError(_('Combined stock issues cannot exceed remaining approved site demand.'))
        for document, moves in returns.grouped('jakh_material_return_id').items():
            lock_records(document, touch=True); lock_records(document.issue_move_id, budget=True, touch=True)
            document.material_request_id._refresh_quantities()
            if document.state != 'approved' or document.uom_id.compare(sum(moves.mapped('quantity')), document._remaining_return_quantity()) > 0:
                raise UserError(_('Combined stock returns cannot exceed the approved unreturned issue quantity.'))
            document._jakh_check_salvage_approved()
            # A return restores the same lot/serial and owner that left stores.
            # Locking the original issue above serializes competing returns.
            original = document.issue_move_id
            available = {}
            for line in original.move_line_ids:
                key = (line.lot_id.id, line.owner_id.id)
                available[key] = available.get(key, 0) + line.quantity_product_uom
            prior = self.search([('origin_returned_move_id', '=', original.id), ('state', '=', 'done')])
            for line in prior.move_line_ids:
                key = (line.lot_id.id, line.owner_id.id)
                available[key] = available.get(key, 0) - line.quantity_product_uom
            requested = {}
            for line in moves.move_line_ids:
                key = (line.lot_id.id, line.owner_id.id)
                requested[key] = requested.get(key, 0) + line.quantity_product_uom
            if any(original.product_id.uom_id.compare(quantity, available.get(key, 0)) > 0 for key, quantity in requested.items()):
                raise UserError(self.env._('Return only the unreturned quantity of the original issued lot, serial number and owner.'))
        for move in pending:
            row = move.jakh_material_request_id
            lock_records(row, touch=True); row.project_id._jakh_assert_open()
            row._refresh_quantities()
            returned = move.jakh_material_return_id
            source = row.consumption_location_id if returned else row.source_location_id
            destination = row.source_location_id if returned else row.consumption_location_id
            if (move.product_id != row.product_id or move.uom_id != row.uom_id or move.company_id != row.company_id
                    or move.picking_id.jakh_material_request_id != row or move.picking_id.jakh_material_return_id != returned
                    or move.location_id != source or move.location_dest_id != destination
                    or not returned and (row.state != 'approved' or row.uom_id.compare(move.quantity, row.remaining_quantity) > 0)
                    or returned and (returned.state != 'approved' or move.origin_returned_move_id != returned.issue_move_id)):
                raise UserError(_('The stock issue must match its approved site demand and remaining quantity.'))
        result = super(StockMove, self.with_context(_jakh_material_posting=_MATERIAL_POST))._action_done(cancel_backorder=cancel_backorder)
        for move in result.filtered('jakh_material_request_id'):
            row = move.jakh_material_request_id
            journal = move.account_move_id
            expense = journal.line_ids.filtered(lambda line: line.stock_move_id == move and line.account_id == row.consumption_location_id.valuation_account_id)
            if journal.state != 'posted' or len(expense) != 1:
                raise UserError(_('A site issue must produce one posted, balanced native stock-cost journal.'))
            returned = move.jakh_material_return_id
            if expense.balance < 0 and not returned or expense.balance > 0 and returned:
                raise UserError(_('The native material valuation must match the issue or approved return direction.'))
            entry = self.env['jakh.project.control.entry']._record(name=move.reference or row.name,
                company=row.company_id, project=row.project_id, wbs=row.wbs_id,
                entry_type='actual_cost', amount=expense.balance, quantity=-move.quantity if returned else move.quantity,
                source_model=move._name, source_id=move.id, source_key='stock.move:%s:%s' % (move.id, 'site_return' if returned else 'site_issue'),
                entry_date=journal.date, contract=row.contract_line_id.contract_id, contract_line=row.contract_line_id,
                location=row.location_id, discipline=row.discipline_id,
                # A return credits the cost type its issue was charged to, whatever its category says now.
                reverses='stock.move:%s:site_issue' % returned.issue_move_id.id if returned else None)
            entry._attach_posting(expense)
            row._refresh_quantities()
            if returned:
                if returned.uom_id.is_zero(returned._remaining_return_quantity()):
                    returned._transition(state='done')
                if row.state == 'done':
                    row._transition(state='approved')
            if row.uom_id.is_zero(row.remaining_quantity):
                row._transition(state='done')
        return result


class MaterialStockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    @api.model_create_multi
    def create(self, values_list):
        if self.env.context.get('_jakh_material_posting') is not _MATERIAL_POST:
            for values in values_list:
                move = self.env['stock.move'].browse(values.get('move_id') or self.env.context.get('default_move_id')).exists()
                if move and move.jakh_material_request_id and (
                        move.state == 'done' or 'state' in values or self.env.context.get('default_state')):
                    raise AccessError(_('Material operation-line states derive from native stock validation.'))
        return super().create(values_list)

    def write(self, values):
        controlled = self.filtered('move_id.jakh_material_request_id')
        if controlled and 'state' in values and self.env.context.get('_jakh_material_posting') is not _MATERIAL_POST:
            raise AccessError(_('Material operation-line states derive from native stock validation.'))
        sensitive = {'quantity', 'product_id', 'uom_id', 'location_id', 'location_dest_id', 'company_id',
                     'picking_id', 'move_id', 'lot_id', 'lot_name', 'package_id', 'result_package_id', 'owner_id', 'state'}
        if (controlled.filtered(lambda line: line.move_id.state == 'done') and set(values) & sensitive
                and self.env.context.get('_jakh_material_posting') is not _MATERIAL_POST):
            raise AccessError(_('Completed material operation lines are immutable; use an approved return.'))
        if 'move_id' in values:
            target = self.env['stock.move'].browse(values['move_id']).exists()
            target.check_access('read')
            if (controlled or target.jakh_material_request_id) and any(
                    line.move_id.jakh_material_request_id != target.jakh_material_request_id
                    or line.move_id.jakh_material_return_id != target.jakh_material_return_id for line in self):
                raise AccessError(_('A material operation line must retain matching issue or return provenance.'))
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda line: line.move_id.jakh_material_request_id and line.move_id.state == 'done'):
            raise AccessError(_('Retain completed material operation lines and their source evidence.'))
        return super().unlink()


class MaterialReturn(models.Model):
    _name = 'jakh.material.return'
    _description = 'Reviewed material return and job-cost correction'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'jakh.audit.mixin']
    _check_company_auto = True

    name = fields.Char(string='Number', required=True, tracking=True, copy=False,
                       default=lambda self: self.env['ir.sequence'].next_by_code('jakh.material.return'))
    issue_move_id = fields.Many2one('stock.move', required=True, check_company=True, ondelete='restrict')
    material_request_id = fields.Many2one(related='issue_move_id.jakh_material_request_id', store=True)
    project_id = fields.Many2one(related='material_request_id.project_id', store=True)
    company_id = fields.Many2one(related='material_request_id.company_id', store=True)
    contract_line_id = fields.Many2one(related='material_request_id.contract_line_id', readonly=True)
    location_id = fields.Many2one(related='material_request_id.location_id', readonly=True)
    wbs_id = fields.Many2one(related='material_request_id.wbs_id', readonly=True)
    product_id = fields.Many2one(related='issue_move_id.product_id', readonly=True)
    uom_id = fields.Many2one(related='issue_move_id.uom_id', readonly=True)
    quantity = fields.Float(required=True, digits=(16, 6), min_display_digits=2, default=1)
    reason = fields.Text(required=True, tracking=True)
    evidence_attachment_ids = fields.Many2many('ir.attachment', 'jakh_material_return_evidence_rel',
        'material_return_id', 'attachment_id', check_company=True, string='Return evidence')
    picking_ids = fields.One2many('stock.picking', 'jakh_material_return_id', readonly=True)
    state = fields.Selection([('draft', 'Draft'), ('submitted', 'Submitted'), ('approved', 'Approved'),
                              ('done', 'Returned'), ('rejected', 'Rejected')], default='draft', readonly=True, required=True, tracking=True, string='Status')
    approved_by = fields.Many2one('res.users', readonly=True)
    approved_at = fields.Datetime(readonly=True)
    # Salvage credit (plan M4, decision 9): the share of the issue cost the project is credited with, as assessed and
    # approved by Finance, where the company's policy allows it.
    valuation = fields.Selection([('issue_cost', 'At issue cost'), ('assessed', 'At assessed value')], string='Credit the project',
                                 required=True, default='issue_cost', tracking=True,
                                 help='At issue cost: the project gets back what the issue cost it. At assessed value: a reusable '
                                      'bought for the project and charged to it in full comes back at the share of its issue cost '
                                      'it is still worth, once Finance approves it (where the company\'s policy allows it).')
    recoverable_percent = fields.Float(string='Value recovered (%)', digits=(5, 2), default=100, tracking=True,
                                       help='At assessed value: the share of the issue cost the returned items are still worth. '
                                            'The project is credited with it, and the store takes them back at that value.')
    assessment_note = fields.Text(string='Assessment', tracking=True,
                                  help='At assessed value: the condition of the items and how their value was assessed.')
    assessed_by = fields.Many2one('res.users', string='Assessed by', readonly=True, copy=False,
                                  help='Who submitted the return at assessed value.')
    assessor_ids = fields.Many2many('res.users', 'jakh_material_return_assessor_rel', 'material_return_id', 'user_id',
                                    string='Value set by', readonly=True, copy=False,
                                    help='Who set the credit, the value recovered or the assessment of this return, or submitted it at '
                                         'assessed value: none of them approves its salvage credit.')
    salvage_activity_ids = fields.Many2many('mail.activity', 'jakh_material_return_salvage_activity_rel', 'material_return_id',
                                            'activity_id', string='Salvage credit to-dos', readonly=True, copy=False)
    salvage_approved_by = fields.Many2one('res.users', string='Salvage credit approved by', readonly=True, copy=False)
    salvage_approved_at = fields.Datetime(string='Salvage credit approved on', readonly=True, copy=False)
    salvage_status = fields.Selection([('none', 'Not needed'), ('to_approve', 'Waiting for Finance'), ('approved', 'Approved by Finance'),
                                       ('rejected', 'Not credited')],
                                      string='Salvage credit', compute='_compute_salvage_status', store=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id', readonly=True)
    issue_value = fields.Monetary(string='Issue cost of the quantity', compute='_compute_values', compute_sudo=True, groups=FINANCIAL,
                                  help='What the returned quantity cost the project when it was issued.')
    credit_value = fields.Monetary(string='Credit to the project', compute='_compute_values', compute_sudo=True, groups=FINANCIAL,
                                   help='At issue cost, the issue cost of the quantity; at assessed value, its assessed share.')
    _server_fields = {'state', 'approved_by', 'approved_at', 'picking_ids', 'material_request_id',
                      'project_id', 'company_id', 'contract_line_id', 'location_id', 'wbs_id', 'product_id', 'uom_id',
                      'assessed_by', 'salvage_approved_by', 'salvage_approved_at', 'salvage_status', 'issue_value', 'credit_value',
                      'assessor_ids', 'salvage_activity_ids'}
    _jakh_audit_fields = ('name', 'quantity', 'reason', 'evidence_attachment_ids', 'valuation', 'recoverable_percent', 'assessment_note')

    @api.depends('valuation', 'salvage_approved_at', 'state')
    def _compute_salvage_status(self):
        for row in self:
            # A rejected return (by its project manager, or its value by Finance) credits nothing.
            row.salvage_status = ('none' if row.valuation != 'assessed' else 'approved' if row.salvage_approved_at
                                  else 'rejected' if row.state == 'rejected' else 'to_approve')

    @api.depends('issue_move_id', 'quantity', 'valuation', 'recoverable_percent')
    def _compute_values(self):
        for row in self:
            move = row.issue_move_id
            value = abs(move.value) * row.quantity / move.quantity if move.quantity else 0.0
            row.issue_value = value
            row.credit_value = value * row.recoverable_percent / 100 if row.valuation == 'assessed' else value

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, ['group_manager', 'group_project_manager', 'group_procurement', 'group_storekeeper'])
        if has_server_defaults(self.env, self._server_fields):
            raise AccessError(_('Return provenance and approval are assigned by the material workflow only.'))
        for values in values_list:
            if set(values) & self._server_fields:
                raise AccessError(_('Return provenance and approval are assigned by the material workflow only.'))
            if 'quantity' in values and not math.isfinite(float(values['quantity'] or 0)):
                raise ValidationError(_('A material return needs a finite positive quantity.'))
        records = super().create(values_list)
        records.project_id._jakh_assert_open()
        claim_photos(records, 'evidence_attachment_ids')
        # Its creator set its value when it starts at assessed value or with a share or assessment of its own, given or
        # taken from the caller's defaults (plan M4). A return created at issue cost names nobody yet.
        records.filtered(lambda record: record.valuation == 'assessed' or record.assessment_note
                         or record.recoverable_percent != 100)._jakh_add_assessor()
        return records

    def write(self, values):
        if set(values) & (self._server_fields | {'issue_move_id'}):
            raise AccessError(_('A material return cannot move or rewrite its source and approval evidence.'))
        lock_records(self, touch=True)
        self.project_id._jakh_assert_open()
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('Submitted material returns are immutable.'))
        if 'quantity' in values and not math.isfinite(float(values['quantity'] or 0)):
            raise ValidationError(_('A material return needs a finite positive quantity.'))
        result = super().write(values)
        if 'evidence_attachment_ids' in values:
            claim_photos(self, 'evidence_attachment_ids')
        if set(values) & set(ASSESSMENT):
            self._jakh_add_assessor()
        return result

    def _jakh_add_assessor(self):
        """Record the current user among those who set the value of these draft returns."""
        if self:
            super(MaterialReturn, self).write({'assessor_ids': [Command.link(self.env.uid)]})

    def unlink(self):
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('Retain submitted material-return evidence.'))
        return super().unlink()

    @api.constrains('issue_move_id', 'quantity')
    def _check_source(self):
        for row in self:
            row.issue_move_id.check_access('read')
            row.material_request_id.check_access('read')
            if (not row.material_request_id or row.issue_move_id.state != 'done' or row.issue_move_id.jakh_material_return_id
                    or row.quantity <= 0 or not math.isfinite(row.quantity)):
                raise ValidationError(_('A material return must reference a completed original site issue with a finite positive quantity.'))

    @api.constrains('valuation', 'recoverable_percent')
    def _check_valuation(self):
        for row in self.filtered(lambda row: row.valuation == 'assessed'):
            if not math.isfinite(row.recoverable_percent) or not 0 < row.recoverable_percent <= 100:
                raise ValidationError(_('A return at assessed value recovers part of its issue cost: more than 0 and at most 100 percent.'))
            row._jakh_check_salvage_policy()

    def _jakh_check_salvage_policy(self):
        """Returns at assessed value only where the company's policy charges reusables in full (decision 9)."""
        for row in self:
            company = row.company_id.sudo()
            if not company.jakh_salvage_credit:
                raise ValidationError(_('Returns at assessed value are not the policy of %s: Finance allows them in Purchase settings '
                                        '(Salvage credit on material returns).', company.name))

    def _jakh_salvage_excluded(self):
        """Who may not approve the salvage credit of this return (critique 4): whoever set its value or assessment,
        submitted it or approved it, and whoever decided a step of its approval route, or submitted it there."""
        self.ensure_one()
        row = self.sudo()
        requests = self.env['jakh.approval.request'].sudo().search([('res_model', '=', self._name), ('res_id', '=', self.id)])
        decisions = requests.decision_ids.filtered(lambda decision: decision.decision != 'skipped')
        return (row.assessor_ids | row.assessed_by | row.approved_by | requests.submitted_by_id
                | decisions.user_id | decisions.acting_for_id)

    def _jakh_salvage_todos(self):
        """A to-do for each member of Finance who may approve the salvage credit of this approved return and read it: My
        Approvals lists the return's own route only, so Finance would not otherwise know it waits (plan M4)."""
        self.ensure_one()
        _ = self.env._
        excluded = self._jakh_salvage_excluded()
        finance = self.env.ref('jakh_core.group_finance').sudo().all_user_ids.filtered(
            lambda user: user.active and not user.share and self.company_id in user.company_ids
            and not (user.jakh_access_managed and user.jakh_access_readonly)) - excluded
        activities = self.env['mail.activity']
        for user in finance.sorted('id'):
            if not self.with_user(user).has_access('read'):
                continue
            activities |= self.sudo().activity_schedule(
                'mail.mail_activity_data_todo', user_id=user.id, summary=_('Approve the salvage credit'),
                note=_('%s was approved at assessed value: Finance approves its salvage credit before the store takes the items back.',
                       self.name))
        super(MaterialReturn, self.sudo()).write({'salvage_activity_ids': [Command.set(activities.ids)]})

    def _jakh_close_salvage_todos(self):
        """Finance decided the salvage credit: its to-dos are closed."""
        for row in self.sudo():
            todos = row.salvage_activity_ids.exists()
            super(MaterialReturn, row).write({'salvage_activity_ids': [Command.clear()]})
            todos.unlink()

    def _jakh_check_salvage_approved(self):
        """Nothing returned at assessed value is credited before Finance approves that value."""
        for row in self.sudo():
            if row.valuation == 'assessed' and not row.salvage_approved_at:
                raise UserError(_('Finance approves the salvage credit of %s before its items are taken back into the store.', row.name))

    def _remaining_return_quantity(self):
        self.ensure_one()
        returned = sum(self.picking_ids.move_ids.filtered(lambda move: move.state == 'done').mapped('quantity'))
        return max(0, self.quantity - returned)

    def _transition(self, **values):
        self.check_access('write')
        result = super().write(values)
        for row in self:
            self.env['jakh.audit.event']._append(row.company_id, 'material_return.' + row.state, row,
                {'issue_move_id': row.issue_move_id.id, 'quantity': row.quantity, 'reason': row.reason})
        return result

    def action_submit(self):
        for row in self:
            lock_records(row); row.project_id._jakh_assert_open()
            if row.state != 'draft' or not (row.reason or '').strip() or not row.evidence_attachment_ids:
                raise UserError(_('Submit a draft material return with a reason and supporting evidence.'))
            row.evidence_attachment_ids.check_access('read')
            if row.evidence_attachment_ids.filtered(lambda attachment: attachment.res_model != row._name or attachment.res_id != row.id):
                raise UserError(_('Return evidence must be attached to this return document.'))
            if row.evidence_attachment_ids.filtered('public'):
                raise UserError(_('Material-return evidence must remain private.'))
            if row.valuation == 'assessed':
                row._jakh_check_salvage_policy()
                if not (row.assessment_note or '').strip():
                    raise UserError(_('Say in the assessment what condition the items are in and how their value was assessed.'))
                # Whoever assessed the value does not approve it (plan M4).
                super(MaterialReturn, row).write({'assessed_by': self.env.uid, 'assessor_ids': [Command.link(self.env.uid)]})
            row._transition(state='submitted')
        return True

    def action_approve(self):
        require_role(self.env, ['group_manager', 'group_project_manager'])
        for row in self:
            lock_records(row); row.project_id._jakh_assert_open()
            lock_records(row.issue_move_id, budget=True, touch=True)
            if row.state == 'approved':
                continue
            if row.state != 'submitted':
                raise UserError(_('Approve a submitted material return.'))
            original = row.issue_move_id
            returned = self.env['stock.move'].search([
                ('origin_returned_move_id', '=', original.id), ('state', '=', 'done'),
            ])
            pending = self.search([('issue_move_id', '=', original.id), ('state', '=', 'approved'), ('id', '!=', row.id)])
            available = original.quantity - sum(returned.mapped('quantity')) - sum(document._remaining_return_quantity() for document in pending)
            if row.uom_id.compare(row.quantity, available) > 0:
                raise UserError(_('Return approvals cannot exceed the original issue less completed and pending approved returns.'))
            row._transition(state='approved', approved_by=self.env.uid, approved_at=fields.Datetime.now())
            if row.valuation == 'assessed':
                row.message_post(body=_('Approved at assessed value: Finance approves its salvage credit before its items are taken '
                                        'back into the store.'))
                row._jakh_salvage_todos()
        return True

    def action_approve_salvage(self):
        """Finance approves the assessed value of an approved return (decision 9): only then is it taken back into the
        store and the project credited, at that value. Finance reads returns only, so the approval is written as
        superuser once its role, read-only access and the separation of duties are checked."""
        require_role(self.env, ['group_finance'])
        refuse_read_only(self.env)
        for row in self:
            # Finance reads returns: the lock checks read access.
            lock_records(row, budget=True); row.project_id._jakh_assert_open()
            if row.valuation != 'assessed' or row.state != 'approved' or row.salvage_approved_at:
                raise UserError(_('Finance approves the salvage credit of an approved return at assessed value, once.'))
            if self.env.user in row._jakh_salvage_excluded():
                raise AccessError(_('You assessed or approved %s: another member of Finance approves its salvage credit.', row.name))
            row._jakh_check_salvage_policy()
            now = fields.Datetime.now()
            super(MaterialReturn, row.sudo()).write({'salvage_approved_by': self.env.uid, 'salvage_approved_at': now})
            row._jakh_close_salvage_todos()
            self.env['jakh.audit.event']._append(row.company_id, 'material_return.salvage_approved', row, {
                'issue_move_id': row.issue_move_id.id, 'quantity': row.quantity, 'recoverable_percent': row.recoverable_percent,
                'credit_value': row.sudo().credit_value})
            row.sudo().message_post(body=_('Salvage credit approved by %(user)s at %(percent)s%% of the issue cost.',
                                           user=self.env.user.name, percent='%g' % row.recoverable_percent),
                                    author_id=self.env.user.partner_id.id)
        return True

    def action_reject_salvage(self):
        """Finance does not accept the assessed value: the return is rejected, and a new one is raised at issue cost or
        assessed again."""
        require_role(self.env, ['group_finance'])
        refuse_read_only(self.env)
        for row in self:
            lock_records(row, budget=True)
            if row.valuation != 'assessed' or row.state != 'approved' or row.salvage_approved_at:
                raise UserError(_('Finance rejects the salvage credit of an approved return at assessed value that it has not approved.'))
            if row.picking_ids.filtered(lambda pick: pick.state not in ('done', 'cancel')):
                raise UserError(_('Cancel the return transfer of %s first.', row.name))
            super(MaterialReturn, row.sudo()).write({'state': 'rejected'})
            row._jakh_close_salvage_todos()
            self.env['jakh.audit.event']._append(row.company_id, 'material_return.salvage_rejected', row, {
                'issue_move_id': row.issue_move_id.id, 'quantity': row.quantity, 'recoverable_percent': row.recoverable_percent})
            row.sudo().message_post(body=_('Salvage credit rejected by %s: raise a new return, at issue cost or assessed again.',
                                           self.env.user.name), author_id=self.env.user.partner_id.id)
        return True

    def action_prepare_picking(self):
        require_role(self.env, ['group_manager', 'group_procurement', 'group_storekeeper'])
        self.ensure_one(); lock_records(self, touch=True); self.project_id._jakh_assert_open()
        pending = self.picking_ids.filtered(lambda pick: pick.state not in ('done', 'cancel'))
        if pending:
            return form_action(pending[:1])
        if self.state == 'done' and self.picking_ids:
            return form_action(self.picking_ids.filtered(lambda pick: pick.state == 'done')[-1:])
        if self.state != 'approved':
            raise UserError(_('Approve the material return before preparing its native stock transfer.'))
        self._jakh_check_salvage_approved()
        quantity = self._remaining_return_quantity()
        if self.uom_id.compare(quantity, 0) <= 0:
            raise UserError(_('Combined stock returns cannot exceed the approved unreturned issue quantity.'))
        previous = self.picking_ids.ids
        row = self.material_request_id
        picking = _factory_model(self.env['stock.picking']).with_context(_jakh_material_flow=_MATERIAL_FLOW).create({
            'picking_type_id': self.issue_move_id.picking_id.picking_type_id.id, 'company_id': self.company_id.id,
            'location_id': row.consumption_location_id.id, 'location_dest_id': row.source_location_id.id,
            'origin': self.name, 'jakh_material_request_id': row.id, 'jakh_material_return_id': self.id,
            'move_ids': [Command.create({'origin': self.name, 'product_id': self.product_id.id,
                'product_uom_qty': quantity, 'uom_id': self.uom_id.id, 'company_id': self.company_id.id,
                'location_id': row.consumption_location_id.id, 'location_dest_id': row.source_location_id.id,
                'origin_returned_move_id': self.issue_move_id.id,
                'jakh_material_request_id': row.id, 'jakh_material_return_id': self.id})],
        })
        picking.action_confirm(); picking.action_assign()
        self.env['jakh.audit.event']._append(self.company_id, 'material_return.transfer_prepared', self,
            {'picking_id': picking.id, 'previous_picking_ids': previous,
             'quantity': quantity, 'issue_move_id': self.issue_move_id.id})
        return form_action(picking)

    def action_reject(self):
        require_role(self.env, ['group_manager', 'group_project_manager'])
        for row in self:
            lock_records(row)
            if row.state != 'submitted':
                raise UserError(_('Only submitted material returns can be rejected.'))
            row._transition(state='rejected')
        return True


class MaterialValuationJournal(models.Model):
    _inherit = 'account.move'

    def write(self, values):
        sealed = self.filtered(lambda move: move.state == 'posted' and _material_journal(move))
        if sealed and set(values) & {'state', 'journal_id', 'company_id', 'currency_id', 'date', 'line_ids', 'stock_move_ids',
                                     'move_type', 'partner_id'} and self.env.context.get('_jakh_material_posting') is not _MATERIAL_POST:
            raise AccessError(_('Posted material valuation requires an approved stock return, not journal edits.'))
        if 'stock_move_ids' in values and self.env.context.get('_jakh_material_posting') is not _MATERIAL_POST:
            raise AccessError(_('Stock valuation source links are assigned by native stock posting.'))
        return super().write(values)

    def unlink(self):
        if self.filtered(_material_journal):
            raise AccessError(_('Material valuation evidence cannot be deleted.'))
        return super().unlink()

    def button_draft(self):
        if self.filtered(_material_journal):
            raise UserError(_('Correct material cost through an approved stock return.'))
        return super().button_draft()

    def button_cancel(self):
        if self.filtered(_material_journal):
            raise UserError(_('Correct material cost through an approved stock return.'))
        return super().button_cancel()

    def _reverse_moves(self, default_values_list=None, cancel=False):
        if self.filtered(_material_journal):
            raise UserError(_('Correct material cost through an approved stock return.'))
        return super()._reverse_moves(default_values_list=default_values_list, cancel=cancel)

    def _post(self, soft=True):
        if self.filtered(_material_journal) and self.env.context.get('_jakh_material_posting') is not _MATERIAL_POST:
            raise AccessError(_('Material valuation is posted by the approved native stock workflow only.'))
        return super()._post(soft=soft)


class MaterialValuationJournalLine(models.Model):
    _inherit = 'account.move.line'

    @api.model_create_multi
    def create(self, values_list):
        if self.env.context.get('_jakh_material_posting') is not _MATERIAL_POST:
            for values in values_list:
                source = self.env['stock.move'].browse(values.get('stock_move_id') or self.env.context.get('default_stock_move_id')).exists()
                if source and source.jakh_material_request_id:
                    raise AccessError(_('Material valuation journal items come from approved native stock posting only.'))
                move = self.env['account.move'].browse(values.get('move_id') or self.env.context.get('default_move_id')).exists()
                if move and move.state == 'posted' and _material_journal(move):
                    raise AccessError(_('Posted material valuation cannot accept additional journal items.'))
        return super().create(values_list)

    def write(self, values):
        if self.env.context.get('_jakh_material_posting') is not _MATERIAL_POST:
            if 'stock_move_id' in values and (self.stock_move_id.filtered('jakh_material_request_id')
                    or self.env['stock.move'].browse(values['stock_move_id']).exists().filtered('jakh_material_request_id')):
                raise AccessError(_('Material valuation source links cannot be reassigned or removed.'))
            destination = self.env['account.move'].browse(values.get('move_id')).exists()
            if destination and destination.state == 'posted' and _material_journal(destination):
                raise AccessError(_('Posted material valuation cannot accept additional journal items.'))
            sealed = self.filtered(lambda line: line.move_id.state == 'posted' and _material_journal(line.move_id))
            if sealed and set(values) & {'move_id', 'account_id', 'partner_id', 'company_id', 'currency_id', 'stock_move_id',
                    'product_id', 'product_uom_id', 'quantity', 'price_unit', 'discount', 'debit', 'credit', 'balance',
                    'amount_currency', 'tax_ids', 'tax_tag_ids', 'analytic_distribution', 'date'}:
                raise AccessError(_('Posted material-cost journal items are immutable; use an approved return.'))
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda line: _material_journal(line.move_id)):
            raise AccessError(_('Retain material valuation journal items and their source evidence.'))
        return super().unlink()


class MaterialReturnAttachment(models.Model):
    _inherit = 'ir.attachment'

    def _jakh_controlled_attachment_states(self):
        # Reuse the same source/destination locks, context-default resolution
        # and privacy checks as controlled Quality/HSE documents.
        return {**super()._jakh_controlled_attachment_states(), 'jakh.material.return': ('draft',)}


class ResCompany(models.Model):
    _inherit = 'res.company'

    jakh_salvage_credit = fields.Boolean(
        string='Salvage credit on material returns', groups='jakh_core.group_finance',
        help='Reusables bought for one project are charged to it in full when issued. On: a material return may credit the '
             'project at the value the items are assessed to keep, which Finance approves, instead of their issue cost '
             '(decision 9). Off: returns are credited at issue cost.')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_salvage_credit = fields.Boolean(related='company_id.jakh_salvage_credit', readonly=False, groups='jakh_core.group_finance')
