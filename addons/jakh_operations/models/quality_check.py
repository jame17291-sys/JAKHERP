"""Quality checks at the receiving deck (29 December 2026).

Goods from a supplier that a control point covers are received into the store's inspection place, not onto the shelf. They are
owned and valued from that moment, but nobody can reserve, issue or move them. The check then divides them: what passed goes to
the shelf the put-away rules chose when it arrived, what failed goes to quarantine with a record of its own (quality_rejection.py).
"""
from datetime import timedelta

from odoo import Command, _, api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.jakh_assurance.models.documents import claim_photos
from .procurement import form_action, lock_records, refuse_read_only, require_role
from .quality_points import _QUALITY_MOVE, KINDS, quality_move
from .stores import lent_product

INSPECTORS = ['group_quality', 'group_manager']
CAUSES = [('damaged', 'Damaged'), ('wrong', 'Wrong item'), ('specification', 'Not as specified'), ('measure', 'Outside the limits'),
          ('documents', 'Certificate or document missing'), ('missing', 'Missing from the delivery'), ('expired', 'Expired or too old'),
          ('other', 'Other')]


class QualityStock(models.AbstractModel):
    """What a check and a rejection share: the goods, and moving them by decision."""
    _name = 'jakh.quality.stock'
    _description = 'Goods under a quality decision'

    def _quality_move(self, quantity, source, target, **values):
        self.ensure_one()
        row = self.sudo()
        return self._move_goods(row.company_id, row.name, row.product_id, row.lot_id, row.owner_id, quantity, source, target, **values)

    @api.model
    def _move_goods(self, company, name, product, lot, owner, quantity, source, target, **values):
        """One finished movement of exactly these goods. ``quantity`` is in the product's own unit."""
        # Wait for anyone who counts these goods. Odoo skips a locked row and would go below zero.
        quants = self.env['stock.quant'].sudo().search([('product_id', '=', product.id), ('location_id', '=', source.id),
                                                        ('lot_id', '=', lot.id), ('owner_id', '=', owner.id)])
        lock_records(quants)
        if product.uom_id.compare(sum(quants.mapped('quantity')) - (0 if source.jakh_quality_hold else sum(quants.mapped('reserved_quantity'))),
                                  quantity) < 0:
            raise UserError(_('%(place)s no longer holds this quantity. Count the stock first.', place=source.display_name))
        unit = values.pop('unit', product.uom_id)
        clean = {key: value for key, value in self.env.context.items() if not key.startswith('default_')}
        moves = self.env['stock.move'].sudo().with_company(company).with_context(clean, _jakh_quality_move=_QUALITY_MOVE)
        lines, left = [], quantity
        for quant in quants.filtered(lambda item: item.quantity > 0):
            taken = product.uom_id.round(min(left, quant.quantity))
            if product.uom_id.compare(taken, 0) > 0:
                lines.append(Command.create({
                    'product_id': product.id, 'uom_id': unit.id, 'company_id': company.id, 'picked': True,
                    'quantity': product.uom_id._compute_quantity(taken, unit, rounding_method='HALF-UP'), 'lot_id': lot.id, 'owner_id': owner.id,
                    'package_id': quant.package_id.id, 'location_id': source.id, 'location_dest_id': target.id,
                    'picking_id': values.get('picking_id')}))
                left -= taken
        move = moves.create({
            'product_id': product.id, 'uom_id': unit.id, 'company_id': company.id, 'origin': name, 'reference': name,
            'product_uom_qty': product.uom_id._compute_quantity(quantity, unit, rounding_method='HALF-UP'),
            'location_id': source.id, 'location_dest_id': target.id, 'move_line_ids': lines, **values})
        if move.is_scrap:
            move._action_scrap()
        else:
            move.picked = True
            move._action_done()
        move = self.env['stock.move'].sudo().browse(move.id)
        moved = sum(line.quantity_product_uom for line in move.move_line_ids if line.lot_id == lot and line.location_dest_id == target)
        if move.state != 'done' or product.uom_id.compare(moved, quantity):
            raise UserError(_('The stock movement did not match this decision. Nothing was changed.'))
        return move

    def _open_records(self, model, records, name):
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model, 'view_mode': 'list,form',
                'domain': [('id', 'in', records.ids)], 'views': [(False, 'list'), (False, 'form')]}


class QualityCheck(models.Model):
    _name = 'jakh.quality.check'
    _description = 'Quality check'
    _inherit = ['jakh.quality.stock', 'mail.thread', 'mail.activity.mixin', 'jakh.audit.mixin']
    _check_company_auto = True
    _order = 'state desc, id desc'

    name = fields.Char(string='Number', readonly=True, copy=False, default='/')
    company_id = fields.Many2one('res.company', required=True, readonly=True, index=True)
    point_id = fields.Many2one('jakh.quality.point', string='Control point', required=True, readonly=True, ondelete='restrict', index=True)
    stage = fields.Selection(related='point_id.stage', store=True)
    instructions = fields.Text(related='point_id.instructions')
    product_id = fields.Many2one('product.product', required=True, readonly=True, ondelete='restrict', index=True)
    category_id = fields.Many2one(related='product_id.categ_id', store=True, string='Product category')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    lot_id = fields.Many2one('stock.lot', string='Lot', readonly=True, ondelete='restrict', index='btree_not_null')
    owner_id = fields.Many2one('res.partner', string='Owner of the goods', readonly=True, ondelete='restrict')
    partner_id = fields.Many2one('res.partner', string='Supplier', readonly=True, ondelete='restrict', index='btree_not_null')
    project_id = fields.Many2one('project.project', readonly=True, ondelete='restrict', index='btree_not_null')
    warehouse_id = fields.Many2one('stock.warehouse', string='Store', readonly=True, ondelete='restrict')
    picking_id = fields.Many2one(related='receipt_line_id.move_id.picking_id', string='Receipt', store=True)
    previous_id = fields.Many2one('jakh.quality.check', string='Earlier check', readonly=True, ondelete='restrict', index='btree_not_null')
    corrected_id = fields.Many2one('jakh.quality.rejection', string='Corrected goods', readonly=True, ondelete='restrict', index='btree_not_null')
    first_time = fields.Boolean(string='First check', compute='_compute_first_time', store=True)
    receipt_line_id = fields.Many2one('stock.move.line', string='Stock line', readonly=True, ondelete='restrict', index='btree_not_null')
    purchase_line_id = fields.Many2one('purchase.order.line', readonly=True, ondelete='restrict', groups='jakh_core.group_financial')
    hold_location_id = fields.Many2one('stock.location', string='Where it waits', readonly=True, ondelete='restrict')
    target_location_id = fields.Many2one('stock.location', string='Goes to when it passes', readonly=True, ondelete='restrict')
    quantity = fields.Float(string='Quantity to check', readonly=True, digits=(16, 6), min_display_digits=2)
    rejected_quantity = fields.Float(string='Rejected', digits=(16, 6), min_display_digits=2, tracking=True)
    accepted_quantity = fields.Float(string='Accepted', compute='_compute_accepted', store=True, digits=(16, 6), min_display_digits=2)
    pass_rate = fields.Float(string='Accepted (%)', readonly=True, copy=False, aggregator='avg')
    line_ids = fields.One2many('jakh.quality.check.line', 'check_id', string='Questions')
    failed = fields.Boolean(string='An answer is outside the limits', compute='_compute_failed')
    may_decide = fields.Boolean(string='This person may decide', compute='_compute_may_decide')
    cause = fields.Selection(CAUSES, string='Reason for rejection', tracking=True)
    note = fields.Text(string='What was found')
    evidence_ids = fields.Many2many('ir.attachment', 'jakh_quality_check_file_rel', 'check_id', 'attachment_id', string='Photos and certificates')
    state = fields.Selection([('waiting', 'Waiting for the check'), ('done', 'Checked')], default='waiting', required=True, readonly=True,
                             copy=False, tracking=True, string='Status', index=True)
    result = fields.Selection([('pass', 'Passed'), ('part', 'Partly rejected'), ('fail', 'Rejected')], readonly=True, copy=False, tracking=True)
    received_by = fields.Many2one('res.users', string='Received by', readonly=True)
    due_at = fields.Datetime(string='Check before', readonly=True)
    checked_by = fields.Many2one('res.users', string='Checked by', readonly=True, copy=False)
    checked_at = fields.Datetime(string='Checked on', readonly=True, copy=False)
    accepted_move_id = fields.Many2one('stock.move', readonly=True, copy=False, ondelete='restrict')
    rejected_move_id = fields.Many2one('stock.move', readonly=True, copy=False, ondelete='restrict')
    rejection_ids = fields.One2many('jakh.quality.rejection', 'check_id', string='Rejected goods')
    rejection_count = fields.Integer(compute='_compute_rejection_count')
    _share = models.Constraint('CHECK(quantity > 0 AND rejected_quantity >= 0 AND rejected_quantity <= quantity)',
                               'The rejected quantity lies between zero and the quantity to check.')
    dest_move_ids = fields.Many2many('stock.move', 'jakh_quality_check_dest_rel', 'check_id', 'move_id', string='Movements that wait', readonly=True)
    _editable = {'rejected_quantity', 'cause', 'note', 'evidence_ids', 'line_ids'}
    _jakh_audit_fields = ('rejected_quantity', 'cause', 'note')

    @api.depends('quantity', 'rejected_quantity')
    def _compute_accepted(self):
        for row in self:
            row.accepted_quantity = row.quantity - row.rejected_quantity

    @api.depends('previous_id', 'corrected_id')
    def _compute_first_time(self):
        for row in self:
            row.first_time = not row.previous_id and not row.corrected_id

    @api.depends('line_ids.outcome')
    def _compute_failed(self):
        for row in self:
            row.failed = 'fail' in row.line_ids.mapped('outcome')

    @api.depends('rejection_ids')
    def _compute_rejection_count(self):
        for row in self:
            row.rejection_count = len(row.rejection_ids)

    @api.model_create_multi
    def create(self, values_list):
        if not quality_move(self.env):
            raise AccessError(_('A quality check starts by itself when goods arrive.'))
        return super().create(values_list)

    def write(self, values):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        if set(values) - self._editable - {'message_follower_ids', 'activity_ids', 'message_ids'}:
            raise AccessError(_('The quality check sets this itself.'))
        if set(values) & self._editable:
            for row in self:
                row._require_inspector()
            if self.filtered(lambda row: row.state != 'waiting'):
                raise UserError(_('This check is complete.'))
        result = super().write(values)
        if 'evidence_ids' in values:
            claim_photos(self, 'evidence_ids')
        return result

    def unlink(self):
        raise UserError(_('Quality checks are kept as evidence.'))

    @api.depends_context('uid')
    def _compute_may_decide(self):
        for row in self:
            row.may_decide = row._is_inspector()

    def _is_inspector(self):
        return any(self.env.user.has_group('jakh_core.' + name) for name in INSPECTORS)

    def _require_inspector(self):
        if not self._is_inspector():
            require_role(self.env, INSPECTORS)

    def _set(self, **values):
        super(QualityCheck, self.sudo()).write(values)

    # ------------------------------------------------------------ start

    @api.model
    def _start(self, point, values):
        """One check with its questions. For the documents that hold goods."""
        now = fields.Datetime.now()
        row = self.sudo().with_context({key: value for key, value in self.env.context.items() if not key.startswith('default_')},
                                       _jakh_quality_move=_QUALITY_MOVE, mail_create_nosubscribe=True).create({
            'name': self.env['ir.sequence'].sudo().next_by_code('jakh.quality.check') or '/', 'point_id': point.id,
            'company_id': point.company_id.id, 'received_by': self.env.uid, 'due_at': now + timedelta(hours=point.hours_to_check),
            'line_ids': [Command.create(line._copy_values()) for line in point.line_ids], **values})
        return self.sudo().browse(row.id)

    # ------------------------------------------------------------ decide

    def _separate_person(self):
        return self.point_id.sudo().separate_person

    def _check_answers(self):
        self.ensure_one()
        today = fields.Date.context_today(self)
        for line in self.line_ids:
            if line.required and line.outcome == 'open':
                raise UserError(_('Answer this question first: %(question)s', question=line.name))
            if line.gauge_required and line.outcome != 'open':
                gauge = line.gauge_id.sudo()
                if not gauge:
                    raise UserError(_('Choose the measuring tool for: %(question)s', question=line.name))
                if not gauge.active or gauge.valid_until < today:
                    raise UserError(_('The calibration of %(tool)s has expired. Use another measuring tool.', tool=gauge.display_name))
        if self.failed and self.uom_id.is_zero(self.rejected_quantity):
            raise UserError(_('An answer is outside the limits. Enter the rejected quantity.'))
        if not self.uom_id.is_zero(self.rejected_quantity):
            if self.product_id.tracking == 'serial' and self.uom_id.compare(self.rejected_quantity, self.quantity):
                raise UserError(_('One serial number passes or is rejected as a whole.'))
            if self.uom_id.compare(self.uom_id.round(self.rejected_quantity), self.rejected_quantity):
                raise UserError(_('Enter the rejected quantity in whole steps of its unit.'))
            if not self.cause or not (self.note or '').strip():
                raise UserError(_('Choose the reason and describe what was found.'))
            if self.point_id.sudo().photo_required and self.cause != 'missing' and not self.evidence_ids:
                raise UserError(_('Add a photo or a document of what was rejected.'))

    def action_complete(self):
        """Accept and reject as entered, and move both parts at once."""
        refuse_read_only(self.env)
        for row in self:
            row._require_inspector()
            row.check_access('write')
            lock_records(row, touch=True)
            if row.state != 'waiting':
                raise UserError(_('This check is complete.'))
            if row._separate_person() and row.received_by == self.env.user:
                raise UserError(_('You recorded this yourself. Someone else checks it.'))
            row._check_answers()
            rejected = row.rejected_quantity if not row.uom_id.is_zero(row.rejected_quantity) else 0
            accepted = row.uom_id.round(row.quantity - rejected)
            result = 'pass' if not rejected else 'part' if row.uom_id.compare(accepted, 0) > 0 else 'fail'
            row._set(state='done', result=result, checked_by=self.env.uid, checked_at=fields.Datetime.now(),
                     pass_rate=100 * accepted / row.quantity)
            row._carry_out(accepted, rejected)
            row.sudo().activity_ids.unlink()
            self.env['jakh.audit.event']._append(row.company_id, 'quality_check.' + result, row, {
                'product': row.product_id.id, 'lot': row.lot_id.id, 'accepted': accepted, 'rejected': rejected, 'cause': row.cause})
        return True

    def _carry_out(self, accepted, rejected):
        """Put the accepted goods away and the rejected ones in quarantine."""
        self.ensure_one()
        row = self.sudo()
        if self.uom_id.compare(accepted, 0) > 0:
            receipt = row.receipt_line_id.move_id
            # A delivery or an order that these goods were made or bought for still gets them. Once some are rejected, it may
            # take other stock.
            waiting = row.dest_move_ids.filtered(lambda move: move.state not in ('done', 'cancel'))
            if rejected:
                waiting, _free = self.env['stock.move'].sudo(), waiting.write({'procure_method': 'make_to_stock'})
            move = self._quality_move(accepted, row.hold_location_id, row.target_location_id, move_dest_ids=[Command.set(waiting.ids)], jakh_quality_rejection_id=row.corrected_id.id,
                                      warehouse_id=row.warehouse_id.id, picking_type_id=receipt.picking_type_id.id, forecasted_location_id=receipt.forecasted_location_id.id)
            row._set(accepted_move_id=move.id)
            move._trigger_assign()  # Whoever waits for these goods can now have them.
        if rejected:
            place = row.warehouse_id._jakh_quality_place('quarantine')
            if place != row.hold_location_id:
                row._set(rejected_move_id=self._quality_move(rejected, row.hold_location_id, place).id)
            self.env['jakh.quality.rejection']._from_check(self, rejected, place)

    def action_pass_selected(self):
        """Several receipts without questions that are all in order."""
        for row in self:
            if row.line_ids.filtered('required') or row.rejected_quantity:
                raise UserError(_('%(number)s has questions or a rejected quantity. Open it to complete it.', number=row.name))
        return self.action_complete()

    def action_reject_all(self):
        self.ensure_one()
        self.rejected_quantity = self.quantity
        return True

    def action_open_rejections(self):
        self.ensure_one()
        return form_action(self.rejection_ids) if len(self.rejection_ids) == 1 else self._open_records(
            'jakh.quality.rejection', self.rejection_ids, _('Rejected goods'))

    # ------------------------------------------------------------ reminders

    @api.model
    def _cron_remind(self):
        """Once a day: checks, rejected goods and calibrations that are late."""
        late = self.search([('state', '=', 'waiting'), ('due_at', '<', fields.Datetime.now())])
        for row in late:
            row._remind(row.point_id._people(), _('Quality check is late'))
        self.env['jakh.quality.rejection']._remind_late()
        soon = fields.Date.context_today(self) + timedelta(days=14)
        for gauge in self.env['jakh.quality.gauge'].search([('valid_until', '<=', soon)]):
            people = gauge.kept_by.filtered('active') or self.env['jakh.quality.point'].new({'company_id': gauge.company_id.id})._people()
            self._remind_on(gauge, people, _('Calibrate this measuring tool'))

    def _remind(self, people, summary):
        self.ensure_one()
        self._remind_on(self, people, summary)

    @api.model
    def _remind_on(self, record, people, summary):
        if record.activity_ids.filtered(lambda activity: activity.summary == summary):
            return
        for user in people:
            if record.with_user(user).has_access('read'):
                record.activity_schedule('mail.mail_activity_data_todo', user_id=user.id, summary=summary)


class QualityCheckLine(models.Model):
    _name = 'jakh.quality.check.line'
    _description = 'Answer in a quality check'
    _order = 'sequence, id'

    check_id = fields.Many2one('jakh.quality.check', required=True, readonly=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='check_id.company_id', store=True)
    state = fields.Selection(related='check_id.state', string='Status')
    sequence = fields.Integer(readonly=True)
    name = fields.Char(string='Question', required=True, readonly=True)
    kind = fields.Selection(KINDS, string='Answer type', required=True, readonly=True)
    minimum = fields.Float(readonly=True, digits=(16, 4), min_display_digits=2)
    maximum = fields.Float(readonly=True, digits=(16, 4), min_display_digits=2)
    unit = fields.Char(string='Unit of the answer', readonly=True)
    clause = fields.Char(string='Standard or clause', readonly=True)
    required = fields.Boolean(readonly=True)
    gauge_required = fields.Boolean(string='Needs a measuring tool', readonly=True)
    limits = fields.Char(string='Accepted', compute='_compute_limits')
    answer = fields.Selection([('yes', 'Yes'), ('no', 'No')], string='Yes or no')
    value = fields.Float(string='Measured value', digits=(16, 4), min_display_digits=2)
    measured = fields.Boolean(string='Value entered')
    text = fields.Char(string='Written answer')
    gauge_id = fields.Many2one('jakh.quality.gauge', string='Measuring tool', ondelete='restrict',
                               domain="[('company_id', '=', company_id)]")
    outcome = fields.Selection([('open', 'Open'), ('ok', 'In order'), ('fail', 'Outside the limits')], compute='_compute_outcome', store=True)
    _editable = {'answer', 'value', 'measured', 'text', 'gauge_id'}

    @api.depends('kind', 'minimum', 'maximum', 'unit')
    def _compute_limits(self):
        for row in self:
            low, high, unit = '%g' % row.minimum, '%g' % row.maximum, row.unit or ''
            row.limits = {'yes_no': _('Yes'), 'record': '', 'minimum': '≥ %s %s' % (low, unit), 'maximum': '≤ %s %s' % (high, unit),
                          'between': '%s – %s %s' % (low, high, unit)}.get(row.kind, '').strip()

    @api.depends('kind', 'minimum', 'maximum', 'answer', 'value', 'measured', 'text')
    def _compute_outcome(self):
        for row in self:
            if row.kind == 'yes_no':
                row.outcome = {'yes': 'ok', 'no': 'fail'}.get(row.answer, 'open')
            elif row.kind == 'record':
                row.outcome = 'ok' if (row.text or '').strip() else 'open'
            elif not row.measured:
                row.outcome = 'open'
            else:
                low = row.kind == 'maximum' or row.value >= row.minimum
                high = row.kind == 'minimum' or row.value <= row.maximum
                row.outcome = 'ok' if low and high else 'fail'

    @api.onchange('value')
    def _onchange_value(self):
        if self.value:
            self.measured = True

    @api.model_create_multi
    def create(self, values_list):
        if not quality_move(self.env):
            raise AccessError(_('The questions come from the control point.'))
        return super().create(values_list)

    def write(self, values):
        refuse_read_only(self.env)
        if set(values) - self._editable:
            raise AccessError(_('The questions come from the control point.'))
        for row in self.check_id:
            row._require_inspector()
        lock_records(self.check_id, touch=True)
        if self.check_id.filtered(lambda check: check.state != 'waiting'):
            raise UserError(_('This check is complete.'))
        if 'value' in values and 'measured' not in values:
            values = dict(values, measured=True)
        return super().write(values)

    def unlink(self):
        raise UserError(_('Quality checks are kept as evidence.'))


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    def _jakh_refuse_held(self):
        """Goods that wait for quality move only by a quality decision. A stock count still corrects what is really there."""
        if quality_move(self.env):
            return
        held = self.filtered(lambda line: line.quantity > 0 and not line.move_id.is_inventory
                             and (line.location_id.jakh_quality_hold or line.location_dest_id.jakh_quality_hold))
        if held:
            raise UserError(_('%(goods)s: goods in a quality hold move only through their quality check or rejection.',
                              goods=held[0].product_id.display_name))

    def _jakh_quality_case(self):
        """Why these goods are checked on arrival: the moment, the partner and the project. Nothing: they are not checked."""
        move = self.move_id
        if move.location_id.usage != 'supplier' or lent_product(move.product_id):
            return None
        order_line = move.purchase_line_id
        partner = move.picking_id.partner_id or move.partner_id or order_line.order_id.partner_id
        return 'receipt', partner.commercial_partner_id, (
            order_line.jakh_request_line_id.request_id.project_id or order_line.jakh_wbs_id.project_id), {'purchase_line_id': order_line.id}

    def _jakh_hold_for_check(self):
        """Send what must be checked to the inspection place. Returns what each line needs once it is done."""
        plan = {}
        if quality_move(self.env):
            return plan
        for move, lines in self.filtered(lambda line: line.quantity > 0 and line.state not in ('done', 'cancel')).grouped('move_id').items():
            product = move.product_id
            if not move or move.location_dest_id.usage != 'internal' or move.is_scrap or move.is_inventory or not product.is_storable:
                continue
            case = lines.sudo()._jakh_quality_case()
            point = case and self.env['jakh.quality.point']._find(case[0], move.company_id, product, case[1])
            if not point:
                continue
            _stage, partner, project, links = case
            store = move.location_dest_id.warehouse_id
            if not store:
                raise UserError(_('%(place)s belongs to no store, so its goods cannot wait for their quality check.',
                                  place=move.location_dest_id.display_name))
            targets = {line.id: line.location_dest_id.id for line in lines}
            waiting = move.sudo().move_dest_ids.filtered(lambda item: item.state not in ('done', 'cancel') and item.location_id.usage == 'internal')
            if waiting:
                links = dict(links, dest_move_ids=[Command.set(waiting.ids)])
                move.sudo().move_dest_ids = [Command.unlink(item.id) for item in waiting]
            place = store._jakh_quality_place('inspection')
            move.sudo().location_dest_id = place.id
            # Opened for the check, so the outer package ends here.
            lines.sudo().write({'location_dest_id': place.id, 'result_package_id': False})
            for line in lines:
                plan[line.id] = (point, place, store, partner, project, links, targets[line.id])
        return plan

    def _action_done(self):
        self._jakh_refuse_held()
        plan = self._jakh_hold_for_check()
        result = super()._action_done()
        for line in self.browse(plan).exists():
            line.sudo()._jakh_start_check(*plan[line.id])
        return result

    def _jakh_start_check(self, point, place, store, partner, project, links, target):
        self.ensure_one()
        project = project or self.env['project.project']._jakh_store_owner(store)
        self.env['jakh.quality.check'].with_user(self.env.uid)._start(point, {
            'product_id': self.product_id.id, 'lot_id': self.lot_id.id, 'owner_id': self.owner_id.id, 'quantity': self.quantity_product_uom,
            'partner_id': partner.id, 'project_id': project.id, 'warehouse_id': store.id, 'receipt_line_id': self.id,
            'hold_location_id': place.id, 'target_location_id': target, **links})
