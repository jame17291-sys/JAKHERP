"""Quality in the workshop (29 December 2026).

Control points reach two more moments: during an operation, and when goods are finished. An operation cannot be finished before its
check is passed. A failed check is repeated after the correction, and every attempt stays on record.

Finished goods that no project batch controls wait in the inspection place like goods that arrive. A project batch keeps its own
inspection. What fails there follows the same routes: an engineer accepts it as it is, it is repaired, or it is rejected and then
thrown away, recycled or dismantled.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_assurance.models.documents import claim_photos
from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, refuse_read_only
from odoo.addons.jakh_operations.models.quality_points import _QUALITY_MOVE, quality_move
from .access import PRODUCTION, _posting, authorise, require_fabrication

OPERATOR = 'mrp.group_mrp_user'
ROUTES = [('dispose', 'Throw away'), ('recycle', 'Recycle the material'), ('dismantle', 'Dismantle and keep usable parts')]


def contained(orders, quantity):
    """{(component, lot): quantity} inside ``quantity`` finished units of these orders, from what they really used."""
    made = sum(orders._fabrication_output().mapped('quantity_product_uom'))
    found = {}
    for line in orders.move_raw_ids.filtered(lambda move: move.state == 'done' and not move.is_scrap).move_line_ids:
        key = line.product_id, line.lot_id
        found[key] = found.get(key, 0) + line.quantity_product_uom
    return {key: key[0].uom_id.round(total * quantity / made, rounding_method='DOWN') for key, total in found.items()} if made else {}


class Point(models.Model):
    _inherit = 'jakh.quality.point'

    stage = fields.Selection(selection_add=[('operation', 'During an operation in the workshop'), ('finished', 'When goods are finished')],
                             ondelete={'operation': 'cascade', 'finished': 'cascade'})
    workcenter_ids = fields.Many2many('mrp.workcenter', 'jakh_quality_point_workcenter_rel', 'point_id', 'workcenter_id', string='Work centres',
                                      check_company=True)
    operation_name = fields.Char(string='Operation name contains', help='For example "Welding". Leave empty for every operation.')
    operator_checks = fields.Boolean(string='The operator may do this check', tracking=True)

    @api.depends('workcenter_ids', 'operation_name', 'stage')
    def _compute_applies_to(self):
        super()._compute_applies_to()
        for row in self.filtered(lambda row: row.stage == 'operation'):
            places = [*row.workcenter_ids.mapped('display_name'), *([row.operation_name] if row.operation_name else [])]
            if places:
                row.applies_to = _('%(goods)s, at %(places)s', goods=row.applies_to, places=', '.join(places[:3]) + ('…' if len(places) > 3 else ''))

    def _rank(self, product, partner, workorder=None, **facts):
        rank = super()._rank(product, partner, **facts)
        if rank is None or not workorder:
            return rank
        name = (self.operation_name or '').strip().lower()
        if self.workcenter_ids and workorder.workcenter_id not in self.workcenter_ids or name and name not in workorder.name.lower():
            return None
        return (rank[0], bool(name), bool(self.workcenter_ids), *rank[1:])


class Check(models.Model):
    _inherit = 'jakh.quality.check'

    production_id = fields.Many2one('mrp.production', string='Production order', readonly=True, ondelete='restrict', index='btree_not_null')
    workorder_id = fields.Many2one('mrp.workorder', string='Operation', readonly=True, ondelete='restrict', index='btree_not_null')
    workcenter_id = fields.Many2one(related='workorder_id.workcenter_id', store=True, string='Work centre')
    correction = fields.Text(string='What was corrected before this check')

    @property
    def _editable(self):
        return super()._editable | {'correction'}

    def _is_inspector(self):
        own_work = self.stage == 'operation' and self.point_id.sudo().operator_checks and self.env.user.has_group(OPERATOR)
        return own_work or super()._is_inspector()

    @api.depends('stage', 'point_id.operator_checks')
    def _compute_may_decide(self):
        super()._compute_may_decide()

    def _separate_person(self):
        return super()._separate_person() and not (self.stage == 'operation' and self.point_id.sudo().operator_checks)

    def _check_answers(self):
        if self.stage == 'operation' and self.failed and self.uom_id.is_zero(self.rejected_quantity):
            self.rejected_quantity = self.quantity  # An operation passes or fails as a whole.
        super()._check_answers()
        if self.stage == 'operation' and self.previous_id and not (self.correction or '').strip():
            raise UserError(_('Describe what was corrected since the last check.'))

    def _carry_out(self, accepted, rejected):
        """A failed operation is corrected and checked again. Nothing moves in stock."""
        if self.stage != 'operation':
            return super()._carry_out(accepted, rejected)
        if rejected:
            row = self.sudo()
            self._set(result='fail', pass_rate=0)
            point = row.workorder_id._quality_point() or row.point_id
            row.workorder_id._start_quality_check(point, previous=row)


class WorkOrder(models.Model):
    _inherit = 'mrp.workorder'

    quality_check_ids = fields.One2many('jakh.quality.check', 'workorder_id', string='Quality checks', readonly=True)
    quality_state = fields.Selection([('none', 'No check needed'), ('waiting', 'Waiting for its check'), ('failed', 'Correct it, then check again'),
                                      ('passed', 'Passed')], string='Quality', compute='_compute_quality_state', compute_sudo=True)

    def _quality_point(self):
        """The rule for this operation, or nothing."""
        self.ensure_one()
        order = self.sudo()
        return self.env['jakh.quality.point']._find('operation', order.company_id, order.product_id, workorder=order)

    @api.depends('quality_check_ids.state', 'quality_check_ids.result', 'state')
    def _compute_quality_state(self):
        for row in self:
            last = row.quality_check_ids.sorted('id')[-1:]
            if not last:
                row.quality_state = 'waiting' if row.state not in ('done', 'cancel') and row._quality_point() else 'none'
            elif last.state == 'done':
                row.quality_state = 'passed' if last.result == 'pass' else 'failed'
            else:
                row.quality_state = 'failed' if last.previous_id else 'waiting'

    def _start_quality_check(self, point, previous=None):
        self.ensure_one()
        work = self.sudo()
        order = work.production_id
        quantity = work.qty_producing or work.qty_remaining or order.product_qty
        return self.env['jakh.quality.check'].with_user(self.env.uid)._start(point, {
            'product_id': order.product_id.id, 'lot_id': order.lot_producing_ids.id if len(order.lot_producing_ids) == 1 else False,
            'quantity': quantity, 'project_id': order._quality_project().id, 'warehouse_id': order.warehouse_id.id, 'production_id': order.id,
            'workorder_id': work.id, 'previous_id': previous.id if previous else False,
            # Whoever did the work does not check it, also after a correction.
            **({'received_by': previous.received_by.id} if previous else {})})

    def _ensure_quality_check(self):
        for work in self:
            if work.state not in ('done', 'cancel') and not work.sudo().quality_check_ids:
                point = work._quality_point()
                if point:
                    work._start_quality_check(point)

    def button_start(self, raise_on_invalid_state=False):
        result = super().button_start(raise_on_invalid_state=raise_on_invalid_state)
        self._ensure_quality_check()
        return result

    def write(self, vals):
        if vals.get('state') == 'done':
            for work in self.filtered(lambda row: row.state not in ('done', 'cancel')):
                if work.quality_state in ('waiting', 'failed'):
                    raise UserError(_('%(operation)s of %(order)s must pass its quality check before it is finished.',
                                      operation=work.name, order=work.production_id.name))
        return super().write(vals)

    def action_quality_check(self):
        """Open the check that waits, or start it."""
        self.ensure_one()
        self.check_access('read')
        refuse_read_only(self.env)
        self._ensure_quality_check()
        check = self.sudo().quality_check_ids.sorted('id')[-1:]
        if not check:
            raise UserError(_('No quality control point covers this operation.'))
        return form_action(check.with_env(self.env))


class Production(models.Model):
    _inherit = 'mrp.production'

    quality_check_ids = fields.One2many('jakh.quality.check', 'production_id', string='Quality checks', readonly=True)
    quality_check_count = fields.Integer(compute='_compute_quality_check_count')

    @api.depends('quality_check_ids')
    def _compute_quality_check_count(self):
        for row in self:
            row.quality_check_count = len(row.quality_check_ids)

    def action_open_quality_checks(self):
        self.ensure_one()
        return dict(self.env['jakh.quality.check']._open_records('jakh.quality.check', self.quality_check_ids, _('Quality checks')),
                    domain=[('production_id', '=', self.id)])


class FinishedLine(models.Model):
    _inherit = 'stock.move.line'

    def _jakh_quality_case(self):
        """Finished goods, unless a project batch inspects them itself."""
        move = self.move_id
        order = move.production_id
        if order and move.product_id == order.product_id and move.location_id.usage == 'production' and not order._controlled():
            return 'finished', self.env['res.partner'], order._quality_project(), {'production_id': order.id}
        return super()._jakh_quality_case()

    def _jakh_refuse_held(self):
        """A rejected unit of a batch leaves its place through the scrap record or the reversal of that batch."""
        from .scrap import _pass
        if not _pass(self.env) and not _posting(self):
            super()._jakh_refuse_held()

    def _held_on_leaving(self):
        return set() if quality_move(self.env) else super()._held_on_leaving()


# ---------------------------------------------------------------- goods that no batch controls


class Rejection(models.Model):
    _inherit = 'jakh.quality.rejection'

    decision = fields.Selection(selection_add=[('dismantle', 'Scrap and keep usable parts')], ondelete={'dismantle': 'set null'})
    production_id = fields.Many2one(related='check_id.production_id', store=True, string='Production order')

    def _require(self, roles):
        """The production manager reports, proposes and corrects like the store does. Stores alone send goods back."""
        if {'group_quality', 'group_storekeeper'} <= set(roles) and self.env.user.has_group(PRODUCTION):
            return
        super()._require(roles)

    def _approver_groups(self):
        return ['group_finance', 'group_manager'] if self.decision == 'dismantle' else super()._approver_groups()

    def _check_decision(self):
        super()._check_decision()
        if self.decision == 'dismantle' and not self.sudo().production_id:
            raise UserError(_('Only goods made in the workshop can be dismantled. Choose another decision.'))

    def _recheck_values(self):
        return dict(super()._recheck_values(), production_id=self.sudo().production_id.id)

    def _carry_out_dismantle(self):
        self._write_off()
        self._set(state='settling')
        self.env['jakh.quality.recovery']._open(self, 'dismantle')

    def action_quarantine(self):
        if self.lot_id.sudo()._fabricated():
            raise UserError(_('This unit belongs to a project batch. Record it there.'))
        return super().action_quarantine()


class Recovery(models.Model):
    _inherit = 'jakh.quality.recovery'

    kind = fields.Selection(selection_add=[('dismantle', 'Dismantle')], ondelete={'dismantle': 'cascade'})
    scrap_id = fields.Many2one('jakh.fabrication.scrap', string='Scrap record', readonly=True, ondelete='restrict', index='btree_not_null')

    def _require(self, roles):
        if not self.env.user.has_group(PRODUCTION):
            super()._require(roles)

    def _made_by(self):
        """The orders that made the scrapped goods."""
        source = self.sudo()
        if source.scrap_id:
            batch, lot = source.scrap_id.release_id, source.lot_id
            return batch._made_orders().filtered(lambda order: batch._origins(lot) & order._fabrication_output().lot_id)
        return source.rejection_id.production_id

    def _prefill(self):
        super()._prefill()
        for row in self.filtered(lambda row: row.kind == 'dismantle'):
            row.env['jakh.quality.recovery.line'].with_context(_jakh_quality_move=_QUALITY_MOVE).create([{
                'recovery_id': row.id, 'product_id': product.id, 'lot_id': lot.id, 'expected': quantity, 'quantity': 0}
                for (product, lot), quantity in contained(row._made_by(), row.quantity).items() if product.is_storable and quantity > 0])

    def _check_line(self, line):
        super()._check_line(line)
        if self.kind == 'dismantle':
            same = self.line_ids.filtered(lambda row: row.product_id == line.product_id and row.lot_id == line.lot_id)
            most = contained(self._made_by(), self.quantity).get((line.product_id, line.lot_id), 0)
            if line.uom_id.compare(sum(same.mapped('quantity')), most) > 0:
                raise UserError(_('%(product)s: these goods contained only %(most)s %(unit)s.', product=line.product_id.display_name,
                                  most='%g' % most, unit=line.uom_id.name))


class RecoveryLine(models.Model):
    _inherit = 'jakh.quality.recovery.line'

    def _receive(self):
        """Usable parts lower what the project was charged for the scrapped unit."""
        scrap = self.recovery_id.scrap_id
        if scrap.charge != 'project':
            return super()._receive()
        account = scrap.project_id.account_id
        value = super(RecoveryLine, self.with_context(_fabrication_recovery=_RecoveryPass(self.product_id, account)))._receive()
        credit = self.move_id.account_move_id.line_ids.filtered(lambda line: line.balance < 0 and line.account_id.account_type in (
            'expense', 'expense_direct_cost'))
        if credit:
            scrap._charge_loss(credit, 'stock.move:%s:fabrication_recovery' % self.move_id.id, -self.quantity, self.move_id)
        return value


class _RecoveryPass:
    """In-process only: the project account of one gain."""
    __slots__ = ('product', 'account')

    def __init__(self, product, account):
        self.product, self.account = product.id, account.id


class RecoveryMove(models.Model):
    _inherit = 'stock.move'

    def _get_account_move_line_vals(self):
        values, token = super()._get_account_move_line_vals(), self.env.context.get('_fabrication_recovery')
        if isinstance(token, _RecoveryPass) and token.product == self.product_id.id:
            for line in values:
                line['stock_move_id'] = self.id
                if token.account and line['credit'] > 0:
                    line['analytic_distribution'] = {str(token.account): 100}
        return values


# ---------------------------------------------------------------- units of a project batch


class Inspection(models.Model):
    _inherit = 'jakh.fabrication.inspection'

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create(vals_list)
        for row in rows.filtered(lambda row: row.result == 'reject'):
            row._set_aside()
        return rows

    def _set_aside(self):
        """Rejected units leave the shelf at once, so nobody takes one by mistake."""
        row = self.sudo()
        shelf = row.release_id._workshop_place()
        quants = self.env['stock.quant'].sudo().search([
            ('lot_id', '=', row.lot_id.id), ('location_id', 'child_of', shelf.id), ('location_id.jakh_quality_hold', '=', False), ('quantity', '>', 0)])
        if quants:
            place = self._rejects_place(shelf)
            for (location, owner), found in quants.grouped(lambda quant: (quant.location_id, quant.owner_id)).items():
                self.env['jakh.quality.stock']._move_goods(
                    row.company_id, row.reference, row.lot_id.product_id, row.lot_id, owner, sum(found.mapped('quantity')), location, place)

    @api.model
    def _rejects_place(self, shelf):
        Location = self.env['stock.location'].sudo().with_context(active_test=False, _jakh_quality_move=_QUALITY_MOVE)
        domain = [('location_id', '=', shelf.id), ('jakh_quality_hold', '=', 'quarantine')]
        place = Location.search(domain, limit=1)
        if not place:
            lock_records(shelf, touch=True)
            place = Location.search(domain, limit=1) or Location.create({
                'name': _('Rejected units'), 'usage': 'internal', 'location_id': shelf.id, 'company_id': shelf.company_id.id, 'jakh_quality_hold': 'quarantine'})
        return self.env['stock.location'].sudo().browse(place.id)


class Concession(models.Model):
    _name = 'jakh.fabrication.concession'
    _description = 'Unit accepted as it is'
    _inherit = ['mail.thread', 'jakh.audit.mixin']
    _order = 'id desc'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, check_company=True, ondelete='restrict', index=True,
                                 string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    project_id = fields.Many2one(related='release_id.demand_id.project_id', store=True, string='Project')
    lot_id = fields.Many2one('stock.lot', required=True, check_company=True, ondelete='restrict', string='Output lot')
    choice_lots = fields.Many2many('stock.lot', compute='_compute_choice_lots', compute_sudo=True, string='Lots to choose from')
    deviation = fields.Text(required=True, string='What is different from the drawing')
    reason = fields.Text(required=True, string='Why it can be used')
    condition = fields.Text(string='Conditions', help='For example a location or a load where this unit may be used.')
    evidence_ids = fields.Many2many('ir.attachment', 'jakh_fabrication_concession_file_rel', 'concession_id', 'attachment_id', string='Calculations and photos')
    state = fields.Selection([('requested', 'Waiting for the engineer'), ('approved', 'Accepted as it is'), ('refused', 'Refused')],
                             default='requested', required=True, readonly=True, tracking=True, string='Stage')
    decided_by = fields.Many2one('res.users', readonly=True, string='Decided by')
    decided_at = fields.Datetime(readonly=True, string='Decided on')
    decision_note = fields.Char(string='Decision note')
    can_decide = fields.Boolean(compute='_compute_can_decide')
    _asked = {'release_id', 'lot_id', 'deviation', 'reason', 'condition', 'evidence_ids'}
    _jakh_audit_fields = ('lot_id', 'deviation', 'reason', 'condition', 'decision_note')

    @api.depends('release_id', 'lot_id')
    def _compute_display_name(self):
        for row in self:
            row.display_name = _('Concession for %s', row.lot_id.name or '')

    @api.depends('release_id')
    def _compute_choice_lots(self):
        for row in self:
            batch = row.release_id
            row.choice_lots = batch._batch_lots() - batch.inspections.filtered(lambda item: item.result in ('pass', 'reject')).lot_id if batch else False

    @api.depends_context('uid')
    @api.depends('state')
    def _compute_can_decide(self):
        user = self.env.user
        engineer = user.has_group('jakh_core.group_technical') or user.has_group('jakh_core.group_manager')
        for row in self:
            row.can_decide = engineer and row.state == 'requested' and row.create_uid != user

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_fabrication(self.env, ['group_quality', 'group_production', 'group_manager'])
        for vals in vals_list:
            if set(vals) - self._asked or any('default_' + name in self.env.context for name in set(self._fields) - self._asked):
                raise AccessError(_('This decision follows its workflow.'))
            batch = authorise(self.env['jakh.fabrication.release'].browse(
                vals.get('release_id') or self.env.context.get('default_release_id')).exists(), ['group_quality', 'group_production', 'group_manager'], 'read')
            lock_records(batch, touch=True)
            batch._check_stage(batch._open_stage())
            lot = self.env['stock.lot'].sudo().browse(vals.get('lot_id') or [])
            if lot not in batch._batch_lots() or batch.inspections.filtered(lambda item: item.lot_id == lot and item.result in ('pass', 'reject')):
                raise UserError(_('Choose a lot of this batch that has no final decision yet.'))
        rows = super().create(vals_list)
        claim_photos(rows, 'evidence_ids')
        return rows

    def write(self, vals):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        plain = {'message_follower_ids', 'activity_ids', 'message_ids'}
        for row in self:
            if row.state != 'requested' or set(vals) - plain - {'decision_note', 'evidence_ids'}:
                raise AccessError(_('This decision follows its workflow.'))
        result = super().write(vals)
        if 'evidence_ids' in vals:
            claim_photos(self, 'evidence_ids')
        return result

    def unlink(self):
        raise AccessError(_('This decision follows its workflow.'))

    def _decide(self, state):
        row = authorise(self, ['group_technical', 'group_manager'])
        lock_records(row.release_id, touch=True)
        lock_records(row, touch=True)
        if row.state != 'requested':
            raise UserError(_('This has already been decided.'))
        if row.create_uid == self.env.user:
            raise AccessError(_('Someone else decides this.'))
        super(Concession, row).write({'state': state, 'decided_by': self.env.uid, 'decided_at': fields.Datetime.now()})
        self.env['jakh.audit.event']._append(row.company_id, 'concession.' + state, row, {
            'lot': row.lot_id.id, 'deviation': row.deviation, 'reason': row.reason, 'note': row.decision_note})
        return True

    def action_approve(self):
        return self._decide('approved')

    def action_refuse(self):
        if not (self.decision_note or '').strip():
            raise UserError(_('Give the reason for the refusal.'))
        return self._decide('refused')


class Release(models.Model):
    _inherit = 'jakh.fabrication.release'

    concessions = fields.One2many('jakh.fabrication.concession', 'release_id', readonly=True, string='Units accepted as they are')

    def _accepted_as_is(self, lot, since):
        """An engineer accepted this lot after its last measurement or repair."""
        return bool(self.concessions.filtered(lambda row: row.lot_id == lot and row.state == 'approved' and (not since or row.decided_at >= since)))

    def action_concession(self):
        self.ensure_one()
        self.check_access('read')
        return dict(type='ir.actions.act_window', name=_('Accept as it is'), res_model='jakh.fabrication.concession', views=[(False, 'form')],
                    target='new', context=dict(default_release_id=self.id))


class Scrap(models.Model):
    _inherit = 'jakh.fabrication.scrap'

    route = fields.Selection(ROUTES, required=True, default='dispose', string='What happens with it', tracking=True)
    recovery_ids = fields.One2many('jakh.quality.recovery', 'scrap_id', readonly=True, string='Recovered material')

    @api.model
    def _asked_fields(self):
        return super()._asked_fields() | {'route'}

    def _prepare(self, vals):
        route = vals.setdefault('route', self.env.context.get('default_route') or 'dispose')
        values = super()._prepare(vals)
        if route == 'dismantle' and values['kind'] not in ('reject', 'finished'):
            raise UserError(_('Only a finished unit can be dismantled.'))
        return values

    def action_post(self):
        waiting = self.state == 'requested'
        result = super().action_post()
        row = self.sudo()
        if waiting and row.state == 'posted' and row.route != 'dispose':
            self.env['jakh.quality.recovery']._open(row, row.route, scrap_id=row.id, warehouse_id=row.location_id.warehouse_id.id)
        return result

    def action_open_recovery(self):
        self.ensure_one()
        return form_action(self.recovery_ids[-1:])
