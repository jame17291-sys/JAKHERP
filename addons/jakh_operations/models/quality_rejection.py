"""Rejected goods (29 December 2026): from quarantine to a settled end.

One person proposes what happens and another one approves it. Then the goods and the money follow the decision:

- Return for credit: the goods go back, which lowers the received quantity of the order, so only what was kept can be billed. What
  the supplier billed already is credited by a draft credit note of that same bill. Finance posts it, and that closes the case.
- Return for replacement: the goods go back and a new receipt waits for the replacement. Its arrival closes the case. If it never
  comes, the case is changed to a credit.
- Accept as it is: an engineer or a Director takes responsibility, and the goods go to their shelf.
- Correct it here: the goods stay in quarantine until they are corrected, and are then checked again.
- Recycle: the goods are scrapped, and the material that is recovered enters the store without value.
- Scrap: the company bears the loss, so Finance or a Director approves it. The native scrap movement posts it.

Damage that is found later in the store starts here as well: the goods are first moved to quarantine.
"""
from datetime import timedelta

from odoo import Command, _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Domain
from odoo.tools.image import image_data_uri, image_process

from odoo.addons.jakh_assurance.models.documents import claim_photos
from odoo.addons.jakh_core.workflow import has_server_defaults
from .procurement import form_action, lock_records, refuse_read_only, require_role
from .material_workflow import _MATERIAL_FINISH
from .quality_check import CAUSES

REPORTERS = ['group_quality', 'group_storekeeper', 'group_procurement', 'group_project_manager', 'group_manager']
DECISIONS = [('credit', 'Return to the supplier for a credit'), ('replace', 'Return to the supplier for a replacement'),
             ('rework', 'Correct it here, then check again'), ('concession', 'Accept as it is'),
             ('recycle', 'Scrap and recycle the material'), ('scrap', 'Throw away at our cost')]
# Who approves each decision. The person who proposed it never does.
APPROVERS = {'credit': ['group_procurement', 'group_manager'], 'replace': ['group_procurement', 'group_manager'],
             'rework': ['group_quality', 'group_technical', 'group_manager'], 'concession': ['group_technical', 'group_manager'],
             'recycle': ['group_finance', 'group_manager'], 'scrap': ['group_finance', 'group_manager']}
BUYERS = ['group_procurement', 'group_manager']
SENDERS = ['group_storekeeper', 'group_procurement', 'group_manager']
FINANCE = ['group_finance', 'group_ap_clerk', 'group_manager']
CORRECTORS = ['group_quality', 'group_storekeeper', 'group_technical', 'group_manager']
OPEN = ('open', 'proposed', 'return', 'rework', 'settling')


class ResCompany(models.Model):
    _inherit = 'res.company'

    jakh_quality_repeat = fields.Integer(string='Rejections before a corrective action', default=3,
                                         help='When a supplier\'s product is rejected this often within six months, the next step is a '
                                              'corrective action. Zero switches this off.')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_quality_repeat = fields.Integer(related='company_id.jakh_quality_repeat', readonly=False)


class QualityRejection(models.Model):
    _name = 'jakh.quality.rejection'
    _description = 'Rejected goods'
    _inherit = ['jakh.quality.stock', 'mail.thread', 'mail.activity.mixin', 'jakh.audit.mixin']
    _check_company_auto = True
    _order = 'id desc'

    name = fields.Char(string='Number', readonly=True, copy=False, default='/')
    company_id = fields.Many2one('res.company', required=True, readonly=True, default=lambda self: self.env.company, index=True)
    check_id = fields.Many2one('jakh.quality.check', string='Quality check', readonly=True, ondelete='restrict', index='btree_not_null')
    product_id = fields.Many2one('product.product', required=True, ondelete='restrict', index=True, check_company=True,
                                 domain=[('is_storable', '=', True)])
    category_id = fields.Many2one(related='product_id.categ_id', store=True, string='Product category')
    tracking = fields.Selection(related='product_id.tracking')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    lot_id = fields.Many2one('stock.lot', string='Lot', ondelete='restrict', check_company=True, domain="[('product_id', '=', product_id)]")
    owner_id = fields.Many2one('res.partner', string='Owner of the goods', readonly=True, ondelete='restrict')
    quantity = fields.Float(required=True, digits=(16, 6), min_display_digits=2, tracking=True)
    source_location_id = fields.Many2one('stock.location', string='Found in', ondelete='restrict', check_company=True,
                                         domain="[('usage', '=', 'internal'), ('jakh_quality_hold', '=', False)]")
    location_id = fields.Many2one('stock.location', string='Quarantine', readonly=True, copy=False, ondelete='restrict')
    warehouse_id = fields.Many2one('stock.warehouse', string='Store', readonly=True, ondelete='restrict')
    receipt_move_id = fields.Many2one('stock.move', string='Receipt it came with', ondelete='restrict', check_company=True, index='btree_not_null',
                                      domain="[('product_id', '=', product_id), ('state', '=', 'done'), ('location_id.usage', '=', 'supplier')]")
    partner_id = fields.Many2one('res.partner', string='Supplier', compute='_compute_source', store=True, index='btree_not_null')
    purchase_line_id = fields.Many2one('purchase.order.line', compute='_compute_source', store=True, index='btree_not_null',
                                       groups='jakh_core.group_financial')
    order_id = fields.Many2one(related='purchase_line_id.order_id', string='Purchase order', groups='jakh_core.group_financial')
    project_id = fields.Many2one('project.project', ondelete='restrict', check_company=True, index='btree_not_null')
    cause = fields.Selection(CAUSES, string='Reason for rejection', required=True, tracking=True)
    note = fields.Text(string='What was found', required=True)
    evidence_ids = fields.Many2many('ir.attachment', 'jakh_quality_rejection_file_rel', 'rejection_id', 'attachment_id',
                                    string='Photos and documents')
    state = fields.Selection([('draft', 'Draft'), ('open', 'Decision needed'), ('proposed', 'Waiting for approval'), ('return', 'To send back'),
                              ('rework', 'Being corrected'), ('settling', 'With the supplier'), ('done', 'Closed')], default='draft', required=True, readonly=True,
                             copy=False, tracking=True, string='Status', index=True)
    due_date = fields.Date(string='Decide before', readonly=True, copy=False)
    late = fields.Boolean(compute='_compute_late', search='_search_late')
    decision = fields.Selection(DECISIONS, tracking=True, copy=False)
    decision_reason = fields.Text(string='Reason for the decision', copy=False)
    proposed_by = fields.Many2one('res.users', string='Proposed by', readonly=True, copy=False)
    proposed_at = fields.Datetime(string='Proposed on', readonly=True, copy=False)
    approved_by = fields.Many2one('res.users', string='Approved by', readonly=True, copy=False)
    approved_at = fields.Datetime(string='Approved on', readonly=True, copy=False)
    refusal = fields.Char(string='Why it was refused', copy=False)
    can_approve = fields.Boolean(compute='_compute_can_approve')
    split_quantity = fields.Float(string='Quantity to split off', digits=(16, 6), min_display_digits=2, copy=False)
    split_from_id = fields.Many2one('jakh.quality.rejection', string='Split from', readonly=True, copy=False, ondelete='restrict')
    delivery_reference = fields.Char(string='Delivery note of the return', copy=False, tracking=True)
    stock_move_ids = fields.One2many('stock.move', 'jakh_quality_rejection_id', string='Stock movements', readonly=True)
    return_picking_id = fields.Many2one('stock.picking', string='Return', readonly=True, copy=False, ondelete='restrict')
    replacement_picking_id = fields.Many2one('stock.picking', string='Replacement receipt', readonly=True, copy=False, ondelete='restrict')
    replaced_quantity = fields.Float(string='Replacement received', compute='_compute_settlement', compute_sudo=True, digits=(16, 6),
                                     min_display_digits=2)
    credit_quantity = fields.Float(string='Quantity to credit', readonly=True, copy=False, digits=(16, 6), min_display_digits=2,
                                   help='What the supplier had billed and is no longer owed, in the unit of the order.')
    credit_ids = fields.One2many('account.move', 'jakh_quality_rejection_id', string='Credit notes', readonly=True,
                                 groups='account.group_account_invoice,account.group_account_readonly,jakh_core.group_finance,jakh_core.group_ap_clerk')
    recovery_ids = fields.One2many('jakh.quality.recovery', 'rejection_id', string='Recovered material', readonly=True)
    recheck_ids = fields.One2many('jakh.quality.check', 'corrected_id', string='Checks after correction', readonly=True)
    correction = fields.Text(string='What was corrected', copy=False)
    settlement = fields.Selection([('return', 'To send back'), ('rework', 'Being corrected'), ('checked_again', 'Checked again'),
                                   ('recovery', 'Material to recover'), ('recovered', 'Material recovered'), ('credit_due', 'Credit note to prepare'), ('credit_draft', 'Credit note to post'),
                                   ('replacement', 'Waiting for the replacement'), ('not_billed', 'Nothing had been billed'),
                                   ('credited', 'Credited'), ('replaced', 'Replaced'), ('accepted', 'Accepted'), ('scrapped', 'Scrapped')],
                                  compute='_compute_settlement', compute_sudo=True)
    company_currency_id = fields.Many2one(related='company_id.currency_id')
    loss_amount = fields.Monetary(string='Loss', readonly=True, copy=False, currency_field='company_currency_id',
                                  groups='jakh_core.group_financial')
    repeated = fields.Boolean(string='Happens again and again', readonly=True, copy=False,
                              help='This product of this supplier was rejected several times within six months.')
    case_id = fields.Many2one('jakh.assurance.case', string='Corrective action', copy=False, check_company=True, ondelete='restrict',
                              domain="[('kind', 'in', ('ncr', 'corrective'))]")
    closed_at = fields.Datetime(string='Closed on', readonly=True, copy=False)
    _positive = models.Constraint('CHECK(quantity > 0)', 'Enter a quantity above zero.')
    _found = {'product_id', 'lot_id', 'quantity', 'source_location_id', 'receipt_move_id', 'cause', 'note', 'evidence_ids', 'project_id', 'case_id'}
    _jakh_audit_fields = ('product_id', 'lot_id', 'quantity', 'cause', 'note', 'decision', 'decision_reason', 'case_id')

    # ------------------------------------------------------------ computed

    @api.depends('receipt_move_id')
    def _compute_source(self):
        for row in self:
            move = row.receipt_move_id.sudo()
            row.purchase_line_id = move.purchase_line_id
            row.partner_id = (move.picking_id.partner_id or move.partner_id or move.purchase_line_id.order_id.partner_id).commercial_partner_id

    @api.depends('due_date', 'state')
    def _compute_late(self):
        today = fields.Date.context_today(self)
        for row in self:
            row.late = row.state in ('open', 'proposed', 'return') and bool(row.due_date) and row.due_date < today

    @api.model
    def _search_late(self, operator, value):
        if operator != 'in':
            return NotImplemented
        late = Domain('state', 'in', ('open', 'proposed', 'return')) & Domain('due_date', '<', fields.Date.context_today(self))
        return Domain.OR(late if wanted else ~late for wanted in value)

    @api.depends_context('uid')
    @api.depends('state', 'decision', 'proposed_by')
    def _compute_can_approve(self):
        for row in self:
            row.can_approve = row.state == 'proposed' and row._may_approve()

    @api.depends('state', 'decision', 'quantity', 'credit_quantity', 'credit_ids.state', 'stock_move_ids.state', 'stock_move_ids.quantity')
    def _compute_settlement(self):
        for row in self:
            arrived = row.stock_move_ids.filtered(lambda move: move.state == 'done' and move.location_id.usage == 'supplier')
            row.replaced_quantity = sum(line.quantity_product_uom for line in arrived.move_line_ids)
            row.settlement = False
            if row.state in ('return', 'rework'):
                row.settlement = row.state
            elif row.state in ('settling', 'done'):
                if row.decision == 'replace':
                    row.settlement = 'replaced' if row.uom_id.compare(row.replaced_quantity, row.quantity) >= 0 else 'replacement'
                elif row.decision == 'credit':
                    row.settlement = ('not_billed' if not row.credit_quantity else 'credited' if row._to_credit() <= 0
                                      else 'credit_draft' if row.credit_ids.filtered(lambda bill: bill.state == 'draft') else 'credit_due')
                elif row.recovery_ids:
                    row.settlement = 'recovered' if set(row.recovery_ids.mapped('state')) == {'done'} else 'recovery'
                else:
                    row.settlement = {'concession': 'accepted', 'scrap': 'scrapped', 'rework': 'checked_again'}.get(row.decision)

    def _to_credit(self, drafts=False):
        """What the supplier still has to credit, in the unit of the order."""
        self.ensure_one()
        row = self.sudo()
        lines = row.credit_ids.filtered(lambda bill: bill.state == 'posted' or drafts and bill.state == 'draft').invoice_line_ids.filtered(
            lambda line: line.purchase_line_id == row.purchase_line_id)
        unit = row.purchase_line_id.uom_id
        credited = sum(line.product_uom_id._compute_quantity(line.quantity, unit, round=False) for line in lines)
        left = row.credit_quantity - credited
        return left if unit and unit.compare(left, 0) > 0 else 0

    # ------------------------------------------------------------ records

    @api.model_create_multi
    def create(self, values_list):
        refuse_read_only(self.env)
        self._require(REPORTERS)
        # A new form sends every field it shows, empty ones too.
        values_list = [{key: value for key, value in values.items() if value or key in self._found} for values in values_list]
        if any(set(values) - self._found - {'company_id'} for values in values_list) or has_server_defaults(
                self.env, set(self._fields) - self._found - {'company_id'}):
            raise AccessError(_('Rejected goods follow their workflow.'))
        for values in values_list:
            place = self.env['stock.location'].browse(values.get('source_location_id') or self.env.context.get('default_source_location_id'))
            if not place.exists():
                raise UserError(_('Choose where the goods are.'))
            values.update(name=self.env['ir.sequence'].sudo().next_by_code('jakh.quality.rejection') or '/',
                          company_id=(place.sudo().company_id or self.env.company).id)
        rows = super().create(values_list)
        claim_photos(rows, 'evidence_ids')
        return rows

    def write(self, values):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        plain = {'message_follower_ids', 'activity_ids', 'message_ids'}
        allowed = {'draft': self._found, 'open': {'decision', 'decision_reason', 'split_quantity', 'evidence_ids', 'project_id', 'case_id'},
                   'proposed': {'refusal', 'evidence_ids', 'case_id', 'project_id'}, 'return': {'delivery_reference', 'evidence_ids', 'case_id', 'project_id'},
                   'rework': {'correction', 'evidence_ids', 'case_id', 'project_id'}, 'settling': {'evidence_ids', 'case_id', 'project_id'}, 'done': {'case_id', 'project_id'}}
        if set(values) - plain:
            self._require(REPORTERS + ['group_technical', 'group_finance'])
        for row in self:
            if set(values) - plain - allowed[row.state]:
                raise UserError(_('This cannot be changed at this stage.'))
            if 'project_id' in values and row.check_id.sudo().project_id:
                raise UserError(_('The project comes from the receipt.'))
        result = super().write(values)
        if 'evidence_ids' in values:
            claim_photos(self, 'evidence_ids')
        return result

    def unlink(self):
        refuse_read_only(self.env)
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('Keep what was rejected and decided. Only a draft can be deleted.'))
        return super().unlink()

    @api.constrains('product_id', 'lot_id', 'source_location_id', 'receipt_move_id', 'quantity')
    def _check_goods(self):
        for row in self:
            if not row.product_id.is_storable or row.lot_id and row.lot_id.product_id != row.product_id:
                raise ValidationError(_('Choose a stocked product and a lot of that product.'))
            if row.source_location_id and (row.source_location_id.usage != 'internal' or row.source_location_id.company_id != row.company_id):
                raise ValidationError(_('Choose a store of this company.'))
            move = row.receipt_move_id.sudo()
            if move and (move.product_id != row.product_id or move.company_id != row.company_id or move.state != 'done'
                         or move.location_id.usage != 'supplier' or row.lot_id and row.lot_id not in move.move_line_ids.lot_id):
                raise ValidationError(_('Choose the completed receipt these goods came with.'))
            if row.tracking == 'serial' and row.quantity != 1:
                raise ValidationError(_('One serial number is one unit.'))

    def _set(self, **values):
        super(QualityRejection, self.sudo()).write(values)

    def _require(self, roles):
        require_role(self.env, roles)

    def _log(self, step, **details):
        for row in self:
            self.env['jakh.audit.event']._append(row.company_id, 'quality_rejection.' + step, row, {
                'product': row.product_id.id, 'lot': row.lot_id.id, 'quantity': row.quantity, 'decision': row.decision, **details})

    def _new(self, values):
        clean = {key: value for key, value in self.env.context.items() if not key.startswith('default_')}
        row = super(QualityRejection, self.sudo().with_context(clean, mail_create_nosubscribe=True)).create(dict(
            values, name=self.env['ir.sequence'].sudo().next_by_code('jakh.quality.rejection') or '/'))
        return self.sudo().browse(row.id)

    @api.model
    def _from_check(self, check, quantity, place):
        source = check.sudo()
        row = self._new({
            'company_id': source.company_id.id, 'check_id': source.id, 'product_id': source.product_id.id, 'lot_id': source.lot_id.id,
            'owner_id': source.owner_id.id, 'quantity': quantity, 'location_id': place.id, 'warehouse_id': source.warehouse_id.id,
            'receipt_move_id': source.receipt_line_id.move_id.id if source.stage == 'receipt' else False, 'project_id': source.project_id.id, 'cause': source.cause, 'note': source.note,
            'state': 'open', 'due_date': fields.Date.context_today(source) + timedelta(days=source.point_id.days_to_decide)})
        files = [file.copy({'res_model': row._name, 'res_id': row.id}).id for file in source.evidence_ids]
        row._set(evidence_ids=[Command.set(files)])
        row._after_opening()
        return row

    def _after_opening(self):
        """Remind the people of quality, and notice what keeps going wrong."""
        for row in self.sudo():
            row._note_repetition()
            row._remind(_('Decide on rejected goods'))
            row._log('opened')

    def _note_repetition(self):
        self.ensure_one()
        limit = self.company_id.jakh_quality_repeat
        if limit and self.partner_id:
            since = fields.Datetime.now() - timedelta(days=182)
            count = self.search_count([('partner_id', '=', self.partner_id.id), ('product_id', '=', self.product_id.id), ('state', '!=', 'draft'),
                                       ('company_id', '=', self.company_id.id), ('create_date', '>=', since), ('split_from_id', '=', False)])
            if count >= limit:
                self._set(repeated=True)
                self._remind(_('Start a corrective action with this supplier'))

    def _people(self):
        self.ensure_one()
        point = self.check_id.point_id or self.env['jakh.quality.point']._find('receipt', self.company_id, self.product_id, self.partner_id)
        return (point or self.env['jakh.quality.point'].new({'company_id': self.company_id.id}))._people()

    def _remind(self, summary, people=None):
        for row in self.sudo():
            self.env['jakh.quality.check'].sudo()._remind_on(row, people if people is not None else row._people(), summary)

    @api.model
    def _remind_late(self):
        for row in self.search([('late', 'in', [True])]):
            row._remind(_('Rejected goods wait too long'))

    # ------------------------------------------------------------ workflow

    def _step(self, state, roles, message):
        """Shared start of every action: one record, the right person, the right moment."""
        self.ensure_one()
        refuse_read_only(self.env)
        self._require(roles)
        self.check_access('read')
        lock_records(self.sudo(), touch=True)
        if self.state != state:
            raise UserError(message)

    def action_quarantine(self):
        """Goods found damaged in the store."""
        for row in self:
            row._step('draft', REPORTERS, _('These goods are already in quarantine.'))
            if row.tracking in ('lot', 'serial') and not row.lot_id:
                raise UserError(_('Choose the lot.'))
            store = row.source_location_id.sudo().warehouse_id
            if not store or row.source_location_id.sudo().jakh_quality_hold:
                raise UserError(_('Choose a store of this company.'))
            if row.sudo().check_id or row.receipt_move_id and row.uom_id.compare(row.quantity, row._returnable()) > 0:
                raise UserError(_('This is more than is left of that receipt.'))
            place = store._jakh_quality_place('quarantine')
            row._quality_move(row.quantity, row.source_location_id.sudo(), place)
            row._set(state='open', location_id=place.id, warehouse_id=store.id, due_date=fields.Date.context_today(row) + timedelta(days=7))
            row._after_opening()
        return True

    def _returnable(self):
        """What is left of the receipt, in the product's unit: received less what already went back."""
        self.ensure_one()
        move = self.receipt_move_id.sudo()
        lines = move.move_line_ids.filtered(lambda line: line.lot_id == self.lot_id)
        back = move.returned_move_ids.filtered(lambda row: row.state == 'done').move_line_ids.filtered(lambda line: line.lot_id == self.lot_id)
        return sum(lines.mapped('quantity_product_uom')) - sum(back.mapped('quantity_product_uom'))

    def action_propose(self):
        for row in self:
            row._step('open', REPORTERS + ['group_technical'], _('These goods already have a decision.'))
            if not row.decision or not (row.decision_reason or '').strip():
                raise UserError(_('Choose what happens with the goods, and give the reason.'))
            row._check_decision()
            row.sudo().activity_ids.unlink()
            row._set(state='proposed', proposed_by=self.env.uid, proposed_at=fields.Datetime.now(), refusal=False)
            row._log('proposed', reason=row.decision_reason)
            row._remind(_('Approve what happens with rejected goods'), row._approvers())
        return True

    def _check_decision(self):
        self.ensure_one()
        row = self.sudo()
        if row.decision in ('credit', 'replace'):
            if not row.receipt_move_id:
                raise UserError(_('Goods can go back only against the receipt they came with. Choose another decision.'))
            if row.decision == 'replace' and not row.purchase_line_id:
                raise UserError(_('A replacement needs a purchase order. Choose a credit instead.'))
        if row.cause == 'missing' and row.decision == 'concession':
            raise UserError(_('Missing goods cannot be accepted.'))

    def _approver_groups(self):
        return APPROVERS[self.decision]

    def _approvers(self):
        self.ensure_one()
        people = self.env['res.users'].sudo()
        for name in self._approver_groups():
            group = self.env.ref('jakh_core.' + name).sudo()
            people = group.user_ids.filtered(lambda user: user.active and not user.share and self.company_id in user.company_ids
                                             and self.with_user(user)._may_approve())
            if people:
                break
        return people[:10]

    def _may_approve(self):
        self.ensure_one()
        user = self.env.user
        return bool(self.decision) and user != self.proposed_by and not (user.jakh_access_managed and user.jakh_access_readonly) and any(
            user.has_group('jakh_core.' + name) for name in self._approver_groups())

    def action_approve(self):
        for row in self:
            row._step('proposed', REPORTERS + ['group_technical', 'group_finance'], _('This has already been decided.'))
            if not row._may_approve():
                raise AccessError(_('Someone else with the right role approves this decision.'))
            row._check_decision()
            row.sudo().activity_ids.unlink()
            row._set(approved_by=self.env.uid, approved_at=fields.Datetime.now())
            row._log('approved')
            getattr(row, '_carry_out_' + row.decision)()
        return True

    def action_refuse(self):
        for row in self:
            row._step('proposed', REPORTERS + ['group_technical', 'group_finance'], _('This has already been decided.'))
            if not row._may_approve():
                raise AccessError(_('Someone else with the right role approves this decision.'))
            if not (row.refusal or '').strip():
                raise UserError(_('Give the reason for the refusal.'))
            row.sudo().activity_ids.unlink()
            row._log('refused', reason=row.refusal)
            row._set(state='open')
            row._remind(_('Decide on rejected goods'))
        return True

    def action_split(self):
        """Different ends for parts of the goods, such as returning most and scrapping one."""
        self._step('open', REPORTERS, _('Split the goods before the decision.'))
        part = self.uom_id.round(self.split_quantity)
        if self.tracking == 'serial' or self.uom_id.compare(part, 0) <= 0 or self.uom_id.compare(part, self.quantity) >= 0:
            raise UserError(_('Split off less than the whole quantity.'))
        row = self.sudo()
        new = self._new({name: row[name].id for name in ('company_id', 'check_id', 'product_id', 'lot_id', 'owner_id', 'location_id',
                                                         'source_location_id', 'warehouse_id', 'receipt_move_id', 'project_id')} | {
            'cause': row.cause, 'note': row.note, 'due_date': row.due_date, 'state': 'open', 'quantity': part, 'split_from_id': row.id})
        self._set(quantity=row.uom_id.round(row.quantity - part), split_quantity=0)
        self._log('split', into=new.id, part=part)
        return form_action(new.with_env(self.env))

    def _close(self):
        self._set(state='done', closed_at=fields.Datetime.now())
        self.sudo().activity_ids.unlink()
        self._log('closed', settlement=self.settlement)

    # ------------------------------------------------------------ the four ends

    def _carry_out_concession(self):
        row = self.sudo()
        target = row.check_id.target_location_id or row.source_location_id
        self._quality_move(row.quantity, row.location_id, target, jakh_quality_rejection_id=row.id)._trigger_assign()
        self._close()

    def _carry_out_rework(self):
        self._set(state='rework')
        self._remind(_('Correct rejected goods'), self._senders())

    def action_corrected(self):
        """The goods are checked again by the same rule, from where they are."""
        for row in self:
            row._step('rework', CORRECTORS, _('These goods are not being corrected.'))
            if not (row.correction or '').strip():
                raise UserError(_('Describe what was corrected.'))
            source = row.sudo()
            earlier = source.check_id
            stage = earlier.stage or 'receipt'
            point = self.env['jakh.quality.point']._find(stage, source.company_id, source.product_id, source.partner_id) or earlier.point_id
            if not point:
                raise UserError(_('No quality control point covers these goods, so nobody can check them again.'))
            self.env['jakh.quality.check'].with_user(self.env.uid)._start(point, {
                'product_id': source.product_id.id, 'lot_id': source.lot_id.id, 'owner_id': source.owner_id.id, 'quantity': source.quantity,
                'partner_id': source.partner_id.id, 'project_id': source.project_id.id, 'warehouse_id': source.warehouse_id.id,
                'receipt_line_id': earlier.receipt_line_id.id, 'purchase_line_id': source.purchase_line_id.id,
                'hold_location_id': source.location_id.id, 'target_location_id': (earlier.target_location_id or source.source_location_id).id,
                'previous_id': earlier.id, 'corrected_id': source.id, **row._recheck_values()})
            row._close()
        return True

    def _recheck_values(self):
        return {}

    def _carry_out_recycle(self):
        self._write_off()
        self._set(state='settling')
        self.env['jakh.quality.recovery']._open(self, 'recycle')

    def _carry_out_scrap(self):
        self._write_off()
        self._close()

    def _write_off(self):
        row = self.sudo()
        company = row.company_id
        move = self._quality_move(row.quantity, row.location_id, company.scrap_location_id, is_scrap=True, jakh_quality_rejection_id=row.id)
        loss, journal = abs(move.value), move.account_move_id
        if (not company.currency_id.is_zero(loss) and row.product_id.with_company(company).valuation == 'real_time'
                and journal.state != 'posted'):
            raise UserError(_('Set an expense account on the scrap location before posting this cost.'))
        self._set(loss_amount=loss)

    def _carry_out_credit(self):
        self._set(state='return')
        self._remind(_('Send rejected goods back to the supplier'), self._senders())

    _carry_out_replace = _carry_out_credit

    def _senders(self):
        group = self.env.ref('jakh_core.group_storekeeper').sudo()
        return group.user_ids.filtered(lambda user: user.active and self.company_id in user.company_ids)[:10] or self._people()

    def action_send_back(self):
        """The goods leave with a delivery note. The received quantity of the order falls at the same moment."""
        for row in self:
            row._step('return', SENDERS, _('These goods are not waiting to be sent back.'))
            if not (row.delivery_reference or '').strip():
                raise UserError(_('Enter the number of the delivery note first.'))
            row._send_back()
        return True

    def _send_back(self):
        self.ensure_one()
        row = self.sudo()
        receipt, order_line = row.receipt_move_id, row.purchase_line_id
        lock_records(order_line, touch=True)
        lock_records(receipt, budget=True, touch=True)
        if row.uom_id.compare(row.quantity, row._returnable()) > 0:
            raise UserError(_('This is more than is left of that receipt.'))
        kind = receipt.picking_type_id.return_picking_type_id or row.warehouse_id.out_type_id
        picking = self.env['stock.picking'].sudo().create({
            'picking_type_id': kind.id, 'partner_id': (receipt.picking_id.partner_id or row.partner_id).id, 'company_id': row.company_id.id,
            'location_id': row.location_id.id, 'location_dest_id': receipt.location_id.id, 'return_id': receipt.picking_id.id,
            'origin': '%s, %s' % (row.name, row.delivery_reference)})
        self._quality_move(
            row.quantity, row.location_id, receipt.location_id, unit=order_line.uom_id or row.uom_id, picking_id=picking.id,
            picking_type_id=kind.id, partner_id=picking.partner_id.id, origin_returned_move_id=receipt.id, to_refund=True,
            purchase_line_id=order_line.id, jakh_quality_rejection_id=row.id)
        # The moves above are already posted. Goods bought through a requisition are controlled: their moves take a new date
        # only as the first completion stamp of their own delivery, as when a delivery is validated. Until January 2027 this
        # line was refused for them, so rejected material of a project could not be sent back.
        if not picking.date_done:
            stamp = fields.Datetime.now().replace(microsecond=0)
            picking.with_context(_jakh_material_finish_date=(_MATERIAL_FINISH, tuple(picking.ids), stamp)).date_done = stamp
        self._set(state='settling', return_picking_id=picking.id)
        self._log('returned', picking=picking.id, reference=row.delivery_reference)
        row.activity_ids.unlink()
        if row.decision == 'replace':
            self._order_replacement(row.quantity)
        else:
            self._start_credit(row.quantity)

    def _start_credit(self, quantity):
        """What was billed and is no longer covered by goods. Nothing billed yet: the supplier bills only what was kept."""
        self.ensure_one()
        row = self.sudo()
        line = row.purchase_line_id
        owed = 0
        if line:
            self.env.flush_all()
            line.invalidate_recordset(['qty_received'])
            billed = sum((-1 if item.move_type == 'in_refund' else 1) * item.product_uom_id._compute_quantity(item.quantity, line.uom_id, round=False)
                         for item in line.invoice_lines if item.parent_state == 'posted')
            others = self.sudo().search([('purchase_line_id', '=', line.id), ('decision', '=', 'credit'), ('state', '=', 'settling'), ('id', '!=', row.id)])
            waiting = self.sudo().search([('purchase_line_id', '=', line.id), ('decision', '=', 'replace'), ('state', '=', 'settling'), ('id', '!=', row.id)])
            due = sum(other.uom_id._compute_quantity(max(0, other.quantity - other.replaced_quantity), line.uom_id, round=False) for other in waiting)
            excess = billed - line.qty_received - due - sum(other._to_credit() for other in others)
            owed = min(row.uom_id._compute_quantity(quantity, line.uom_id, rounding_method='HALF-UP'), max(0, excess))
            owed = owed if line.uom_id.compare(owed, 0) > 0 else 0
            for bill in line.invoice_lines.filtered(lambda item: item.parent_state == 'draft' and item.move_type == 'in_invoice').move_id:
                bill.message_post(body=_('%(quantity)s %(unit)s of %(product)s went back to the supplier. Check the quantity before posting.',
                                         quantity='%g' % quantity, unit=row.uom_id.name, product=row.product_id.display_name))
        self._set(credit_quantity=owed)
        if owed:
            group = self.env.ref('jakh_core.group_finance').sudo()
            self._remind(_('Prepare the supplier\'s credit note'), group.user_ids.filtered(
                lambda user: user.active and row.company_id in user.company_ids)[:10])
        else:
            self._close()

    def action_prepare_credit(self):
        """Draft credit notes of the bills that charged these goods. Finance checks and posts them."""
        self._step('settling', FINANCE, _('These goods are not waiting for a credit.'))
        row, left = self.sudo(), self._to_credit(drafts=True)
        if row.decision != 'credit' or not left:
            raise UserError(_('Nothing is left to credit.'))
        line = row.purchase_line_id
        bills = line.invoice_lines.filtered(lambda item: item.parent_state == 'posted' and item.move_type == 'in_invoice').move_id.sorted('id', reverse=True)
        lock_records(bills, budget=True)
        for bill in bills:
            charged = bill.invoice_line_ids.filtered(lambda item: item.purchase_line_id == line)
            size = lambda items: sum(item.product_uom_id._compute_quantity(item.quantity, line.uom_id, round=False) for item in items)
            earlier = self.env['account.move'].sudo().search([('reversed_entry_id', '=', bill.id), ('state', '!=', 'cancel')])
            part = min(left, size(charged) - size(earlier.invoice_line_ids.filtered(lambda item: item.purchase_line_id == line)))
            if line.uom_id.compare(part, 0) <= 0:
                continue
            note = bill._reverse_moves([{'invoice_date': False, 'journal_id': bill.journal_id.id, 'date': fields.Date.context_today(row),
                                         'ref': _('Return %(number)s, %(reference)s', number=row.name, reference=row.delivery_reference),
                                         'jakh_quality_rejection_id': row.id}])
            kept = note.invoice_line_ids.filtered(lambda item: item.purchase_line_id == line)[:1]
            unit = kept.product_uom_id
            note.write({'invoice_line_ids': [
                *(Command.delete(item.id) for item in note.invoice_line_ids - kept),
                Command.update(kept.id, {'quantity': line.uom_id._compute_quantity(part, unit, rounding_method='HALF-UP')})]})
            left -= part
        if line.uom_id.compare(left, 0) > 0:
            raise UserError(_('The posted bills no longer cover this quantity. Correct the credit notes first.'))
        self._log('credit_prepared', documents=row.credit_ids.ids)
        row.activity_ids.unlink()
        return self.action_open_credits()

    def action_open_credits(self):
        self.ensure_one()
        notes = self.sudo().credit_ids.with_env(self.env)
        return {'type': 'ir.actions.act_window', 'name': _('Credit notes'), 'res_model': 'account.move', 'domain': [('id', 'in', notes.ids)],
                'view_mode': 'form' if len(notes) == 1 else 'list,form', 'res_id': notes.id if len(notes) == 1 else False,
                'views': [(False, 'form')] if len(notes) == 1 else [(False, 'list'), (False, 'form')]}

    def _order_replacement(self, quantity):
        """A receipt of its own for the same order line, so its arrival is known from any other delivery."""
        self.ensure_one()
        row, line = self.sudo(), self.sudo().purchase_line_id
        order = line.order_id
        amount = row.uom_id._compute_quantity(quantity, line.uom_id, rounding_method='HALF-UP')
        move = self.env['stock.move'].sudo().create(dict(
            line._prepare_stock_move_vals(self.env['stock.picking'], line._get_stock_move_price_unit(), amount, line.uom_id),
            jakh_quality_rejection_id=row.id, move_dest_ids=False, origin='%s, %s' % (order.name, row.name)))
        move = move._action_confirm(merge=False)
        move._action_assign()
        move.picking_id.action_confirm()
        self._set(replacement_picking_id=move.picking_id.id)

    def action_change_to_credit(self):
        """The replacement does not come. What is still missing is credited instead."""
        for row in self:
            row._step('settling', BUYERS, _('These goods are not waiting for a replacement.'))
            source = row.sudo()
            left = source.quantity - source.replaced_quantity
            if source.decision != 'replace' or source.uom_id.compare(left, 0) <= 0:
                raise UserError(_('These goods are not waiting for a replacement.'))
            source.stock_move_ids.filtered(lambda move: move.state not in ('done', 'cancel'))._action_cancel()
            row._set(decision='credit')
            row._log('changed_to_credit', left=left)
            row._start_credit(left)
        return True

    def _settle(self):
        """Close what the supplier has settled. Called when a replacement arrives or a credit note is posted."""
        for row in self.sudo().filtered(lambda item: item.state == 'settling'):
            row.invalidate_recordset(['settlement', 'replaced_quantity', 'recovery_ids'])
            if row.settlement in ('replaced', 'credited', 'recovered'):
                row.with_env(self.env)._close()

    def _supplier_language(self):
        """The report is written for the supplier, in the supplier's language when this system has it."""
        installed = dict(self.env['res.lang'].get_installed())
        wanted = self.sudo().partner_id.lang
        return wanted if self.partner_id and wanted in installed else self.env.lang or 'en_US'

    def _supplier_facts(self):
        """What the printed report shows besides the record itself. Never a price or a cost."""
        self.ensure_one()
        self.check_access('read')
        row = self.sudo()
        picking = row.receipt_move_id.picking_id
        answers = [{
            'question': line.name, 'clause': line.clause or '', 'limits': line.limits or '', 'gauge': line.gauge_id.display_name or '',
            'found': (dict(line._fields['answer']._description_selection(self.env)).get(line.answer) if line.kind == 'yes_no'
                      else line.text if line.kind == 'record' else f'{line.value:g} {line.unit or ""}'.strip()) or '',
        } for line in row.check_id.line_ids if line.outcome == 'fail']
        photos = []
        for file in row.evidence_ids | row.check_id.evidence_ids:
            if (file.mimetype or '') in ('image/jpeg', 'image/png', 'image/webp') and len(photos) < 6:
                photos.append(image_data_uri(image_process(file.raw.content if hasattr(file.raw, 'content') else file.raw, size=(1000, 1000), output_format='JPEG')))
        return {'order': row.order_id.name, 'receipt': picking.name, 'received': picking.date_done and fields.Datetime.context_timestamp(row, picking.date_done).date(),
                'answers': answers, 'photos': photos}

    def action_open_receipt(self):
        self.ensure_one()
        return form_action(self.receipt_move_id.picking_id)

    def action_open_order(self):
        self.ensure_one()
        return form_action(self.sudo().order_id.with_env(self.env))

    def action_open_check(self):
        self.ensure_one()
        return form_action(self.check_id)

    def action_open_recovery(self):
        self.ensure_one()
        return form_action(self.recovery_ids[-1:])

    def action_open_rechecks(self):
        self.ensure_one()
        return self._open_records('jakh.quality.check', self.recheck_ids, _('Quality checks'))

    def action_corrective(self):
        """A non-conformance report for the supplier, filled in from this record."""
        self.ensure_one()
        refuse_read_only(self.env)
        require_role(self.env, ['group_quality', 'group_manager'])
        if self.case_id:
            return form_action(self.case_id)
        if self.state == 'draft':
            raise UserError(_('Move the goods to quarantine first.'))
        if not self.project_id:
            raise UserError(_('Choose the project that follows up this report.'))
        cause = dict(self._fields['cause']._description_selection(self.env))[self.cause]
        self.case_id = self.env['jakh.assurance.case'].create({
            'name': _('%(number)s: %(product)s, %(cause)s', number=self.name, product=self.product_id.display_name, cause=cause), 'kind': 'ncr',
            'project_id': self.project_id.id, 'severity': 'high' if self.repeated else 'medium', 'responsible_partner_id': self.partner_id.id,
            'due_date': fields.Date.context_today(self) + timedelta(days=14), 'description': self.note})
        return form_action(self.case_id)


class StockMove(models.Model):
    _inherit = 'stock.move'

    # Copied, so that the rest of a replacement that arrives in parts still belongs to it.
    jakh_quality_rejection_id = fields.Many2one('jakh.quality.rejection', string='Rejected goods', readonly=True, copy=True, index='btree_not_null',
                                                ondelete='restrict')

    def _action_done(self, cancel_backorder=False):
        moves = super()._action_done(cancel_backorder=cancel_backorder)
        moves.sudo().jakh_quality_rejection_id.with_env(self.env)._settle()
        return moves


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    jakh_check_ids = fields.One2many('jakh.quality.check', 'picking_id', string='Quality checks', readonly=True)
    jakh_check_count = fields.Integer('Quality checks', compute='_compute_jakh_checks')
    jakh_check_waiting = fields.Integer('Checks to complete', compute='_compute_jakh_checks')

    @api.depends('jakh_check_ids.state')
    def _compute_jakh_checks(self):
        for row in self:
            checks = row.jakh_check_ids
            row.jakh_check_count, row.jakh_check_waiting = len(checks), len(checks.filtered(lambda check: check.state == 'waiting'))

    def action_open_jakh_checks(self):
        self.ensure_one()
        return self.env['jakh.quality.check']._open_records('jakh.quality.check', self.jakh_check_ids, _('Quality checks'))


class AccountMove(models.Model):
    _inherit = 'account.move'

    jakh_quality_rejection_id = fields.Many2one('jakh.quality.rejection', string='Rejected goods', readonly=True, copy=False, index='btree_not_null',
                                                ondelete='restrict', groups='jakh_core.group_financial,account.group_account_readonly')

    def _post(self, soft=True):
        posted = super()._post(soft=soft)
        self.sudo().jakh_quality_rejection_id.with_env(self.env)._settle()
        return posted


class Attachment(models.Model):
    _inherit = 'ir.attachment'

    def _jakh_controlled_attachment_states(self):
        return dict(super()._jakh_controlled_attachment_states(), **{
            'jakh.quality.check': ('waiting',), 'jakh.quality.rejection': ('draft', *OPEN)})
