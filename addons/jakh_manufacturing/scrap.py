"""Scrap leaves stock once. Waste leaves the yard with evidence. No second stock or cost ledger.

One record asks for the disposal of a rejected, finished, component or offcut lot. A different
person decides. When the stock has a value, that person is Finance, who also says who bears the
cost. The native scrap movement posts it once, and a project loss reaches the ERP's own
project-control entry. A rejection and the approved quantity never change. A good unit that was
scrapped needs an authorised replacement, like a rejected one.
"""
import math
from odoo import Command, _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL
from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, refuse_read_only
from .access import authorise, require_fabrication
from .loss import CHARGES, usual_charge


CAUSES = [('material', 'Material'), ('workmanship', 'Workmanship'), ('cutting', 'Cutting or setting out'),
          ('machine', 'Machine or mould'), ('drawing', 'Drawing or specification'),
          ('handling', 'Handling or storage'), ('test', 'Test or trial piece'),
          ('offcut', 'Offcut too small to reuse'), ('recall', 'Supplier recall'),
          ('subcontract', 'Work at a subcontractor'), ('other', 'Other')]
MONEY = 'jakh_core.group_finance,jakh_core.group_auditor'
DECIDERS = ['group_finance', 'group_storekeeper', 'group_quality', 'group_manager']


class _ScrapPass:
    """In-process permission to scrap one lot. A remote caller can only send plain values."""
    __slots__ = ('product', 'lot', 'account')

    def __init__(self, product, lot, account):
        self.product, self.lot, self.account = product.id, lot.id, account.id


def _pass(env):
    token = env.context.get('_fabrication_scrap')
    return token if isinstance(token, _ScrapPass) else None


class Scrap(models.Model):
    _name = 'jakh.fabrication.scrap'
    _inherit = ['mail.thread', 'jakh.fabrication.charged']
    _description = 'Fabrication scrap'
    _order = 'id desc'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, readonly=True, check_company=True,
                                 ondelete='restrict', index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    project_id = fields.Many2one(related='release_id.demand_id.project_id', store=True, string='Project')
    trade = fields.Selection(related='release_id.trade', store=True)
    kind = fields.Selection([('reject', 'Rejected unit'), ('finished', 'Finished unit'), ('component', 'Component'),
                             ('offcut', 'Offcut')], required=True, default='component', string='What is scrapped')
    inspection_id = fields.Many2one('jakh.fabrication.inspection', check_company=True, ondelete='restrict',
                                    string='Rejection')
    product_id = fields.Many2one('product.product', required=True, check_company=True, ondelete='restrict', string='Product')
    lot_id = fields.Many2one('stock.lot', check_company=True, ondelete='restrict', string='Lot')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    quantity = fields.Float(required=True, digits=(16, 6), min_display_digits=2, string='Quantity')
    location_id = fields.Many2one('stock.location', readonly=True, required=True, check_company=True,
                                  ondelete='restrict', string='Taken from')
    cause = fields.Selection(CAUSES, required=True, string='Cause')
    note = fields.Char(required=True, string='What happened')
    state = fields.Selection([('requested', 'Awaiting decision'), ('posted', 'Scrapped'), ('refused', 'Refused')],
                             default='requested', readonly=True, required=True, tracking=True, string='Stage')
    charge = fields.Selection(CHARGES, tracking=True, string='Cost borne by')
    usual = fields.Selection(CHARGES, compute='_usual', string='Usually borne by')
    decision_note = fields.Char(string='Decision note', tracking=True)
    decided_by = fields.Many2one('res.users', readonly=True, string='Decided by', tracking=True)
    posted_on = fields.Datetime(readonly=True, string='Scrapped on')
    move_id = fields.Many2one('stock.move', readonly=True, copy=False, check_company=True, ondelete='restrict',
                              string='Stock movement', groups='stock.group_stock_user,' + MONEY)
    entry_id = fields.Many2one('jakh.project.control.entry', readonly=True, copy=False, check_company=True,
                               ondelete='restrict', string='Project cost entry', groups=MONEY)
    shortage_id = fields.Many2one('jakh.purchase.request', readonly=True, copy=False, check_company=True,
                                  ondelete='restrict', string='Component requisition')
    currency_id = fields.Many2one(related='company_id.currency_id')
    cost = fields.Monetary(readonly=True, copy=False, groups=MONEY, string='Posted cost')
    estimate = fields.Monetary(compute='_estimate', compute_sudo=True, groups=MONEY, string='Stock value now')
    needs_finance = fields.Boolean(compute='_estimate', compute_sudo=True, string='Finance decides')
    waste_ids = fields.Many2many('jakh.fabrication.waste', 'jakh_fab_waste_scrap_rel', 'scrap_id', 'waste_id',
                                 readonly=True, string='Waste transfers')
    replacements = fields.One2many('jakh.fabrication.replacement', 'scrap_id', readonly=True, string='Replacements')
    scrap_rate = fields.Float(compute='_rates', compute_sudo=True, string='Scrap against need (%)')
    allowance = fields.Float(compute='_rates', compute_sudo=True, string='Planned allowance (%)')
    over_allowance = fields.Boolean(compute='_rates', compute_sudo=True, string='Above planned allowance')

    _positive = models.Constraint('CHECK(quantity > 0)', 'Enter a quantity above zero.')

    @api.depends('product_id', 'lot_id', 'quantity')
    def _compute_display_name(self):
        for row in self:
            row.display_name = _('Scrap of %s', row.lot_id.name or row.product_id.display_name or '')

    @api.depends('cause')
    def _usual(self):
        for row in self:
            row.usual = usual_charge(row.cause)

    @api.depends('product_id', 'lot_id', 'quantity', 'state')
    def _estimate(self):
        for row in self:
            product = row.product_id.with_company(row.company_id)
            source = row.lot_id if product.lot_valuated and row.lot_id else product
            row.estimate = 0 if row.state == 'posted' else source.standard_price * row.quantity
            row.needs_finance = bool(row.currency_id) and not row.currency_id.is_zero(row.estimate)

    @api.depends('product_id', 'kind', 'state', 'quantity', 'release_id.scraps.state')
    def _rates(self):
        """Scrap against the quantity needed, the same basis as the approved material plan's allowance."""
        for row in self:
            row.scrap_rate = row.allowance = 0
            row.over_allowance = False
            if row.kind == 'component' and row.release_id and row.product_id:
                batch = row.release_id
                scrapped = sum(batch.scraps.filtered(lambda item: item.state == 'posted' and item.kind == 'component'
                                                     and item.product_id == row.product_id).mapped('quantity'))
                needed = sum(move.product_uom_qty for move in batch.orders.move_raw_ids
                             if move.product_id == row.product_id and move.state != 'cancel')
                row.scrap_rate = 100 * scrapped / needed if needed else 0
                plan = self.env['jakh.material.plan']._for_demand(batch.demand_id.wbs_id, row.product_id)
                row.allowance = plan[:1].waste_percent
                row.over_allowance = bool(plan) and row.scrap_rate > row.allowance

    choice_products = fields.Many2many('product.product', compute='_choices', compute_sudo=True, string='Products to choose from')
    choice_lots = fields.Many2many('stock.lot', compute='_choices', compute_sudo=True, string='Lots to choose from')

    @api.depends('release_id', 'kind', 'product_id')
    def _choices(self):
        """Only what this batch used or made can be chosen."""
        for row in self:
            batch, lots = row.release_id, self.env['stock.lot']
            products = self.env['product.product']
            if row.kind == 'component':
                moves = batch.orders.move_raw_ids.filtered(lambda move: move.state != 'cancel')
                products = moves.product_id
                lots = self.env['stock.quant'].search([
                    ('product_id', '=', row.product_id.id), ('location_id', 'child_of', batch.production_id.location_src_id.id),
                    ('quantity', '>', 0)]).lot_id if row.product_id else moves.move_line_ids.lot_id
            elif row.kind == 'offcut':
                lots = batch.remnant_lots
                products = lots.product_id
            else:
                rejected = batch.inspections.filtered(lambda item: item.result == 'reject').lot_id
                lots = rejected if row.kind == 'reject' else (batch.output_lots | batch._received().lot_id) - rejected
                products = batch.bom_id.product_id
            row.choice_products, row.choice_lots = products, lots

    @api.onchange('kind', 'inspection_id', 'lot_id')
    def _fill_from_lot(self):
        for row in self:
            if row.kind == 'reject':
                row.lot_id = row.inspection_id.lot_id
            else:
                row.inspection_id = False
            if row.lot_id:
                row.product_id = row.lot_id.product_id
                batch = row.release_id.sudo()
                if row.kind != 'component' and batch:
                    row.quantity = max(0, self.sudo()._free(batch, row.product_id, row.lot_id,
                                                            batch._workshop_place()))

    @api.model
    def _stock(self, product, lot, location, company):
        """The company's own units of this lot, in the workshop location or below it."""
        return self.env['stock.quant'].search([
            ('product_id', '=', product.id), ('lot_id', '=', lot.id), ('company_id', '=', company.id),
            ('owner_id', '=', False), ('location_id', 'child_of', location.id)])

    @api.model
    def _free(self, batch, product, lot, location, but=False):
        """Units still in the workshop, not promised to another request and not picked on another document."""
        company = batch.company_id
        quants = self._stock(product, lot, location, company)
        picked = self.env['stock.move.line'].search([
            ('product_id', '=', product.id), ('lot_id', '=', lot.id), ('company_id', '=', company.id), ('picked', '=', True),
            ('state', 'not in', ('done', 'cancel')), ('location_id', 'child_of', location.id),
            ('move_id.raw_material_production_id', 'not in', batch.orders.ids)])
        waiting = self.search([
            ('state', '=', 'requested'), ('product_id', '=', product.id), ('lot_id', '=', lot.id),
            ('location_id', '=', location.id), ('id', '!=', but)])
        return sum(quants.mapped('quantity')) - sum(waiting.mapped('quantity')) - sum(picked.mapped('quantity_product_uom'))

    @api.model
    def _asked_fields(self):
        return {'release_id', 'kind', 'inspection_id', 'product_id', 'lot_id', 'quantity', 'cause', 'note', 'custody_id'}

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        allowed = self._asked_fields()
        rows = self.browse()
        for vals in vals_list:
            if set(vals) - allowed or any('default_' + name in self.env.context for name in set(self._fields) - allowed):
                raise AccessError(_('Scrap records are controlled by workflow.'))
            rows |= super().create(self._prepare(dict(vals)))
        return rows

    def _scrap_place(self, batch, vals):
        return batch.production_id.location_src_id if vals['kind'] == 'component' else batch._workshop_place()

    def _prepare(self, vals):
        kind = vals.setdefault('kind', self.env.context.get('default_kind') or 'component')
        # Disposal of a rejected unit is a quality decision. Workshop and stores record the rest.
        roles = ['group_quality', 'group_manager'] + (
            [] if kind == 'reject' else ['group_production', 'group_storekeeper'])
        batch = authorise(self.env['jakh.fabrication.release'].browse(
            vals.get('release_id') or self.env.context.get('default_release_id')).exists(), roles, 'read')
        refuse_read_only(self.env)
        lock_records(batch, touch=True)
        if batch.company_id != self.env.company or batch.state not in ('work', 'released'):
            raise UserError(_('Select a batch in production or released, in the active company.'))
        if batch.recalled and not self.env.user.has_groups('jakh_core.group_quality,jakh_core.group_manager'):
            raise UserError(_('This fabrication lot is on quality hold.'))
        batch.project_id._jakh_assert_open()
        orders, lot = batch.orders, self.env['stock.lot'].sudo().browse(vals.get('lot_id') or []).exists()
        product = self.env['product.product'].sudo().browse(vals.get('product_id') or []).exists()
        location = self._scrap_place(batch, vals)
        decided = batch.inspections.filtered(lambda item: item.result in ('pass', 'reject'))
        if kind == 'reject':
            rejection = self.env['jakh.fabrication.inspection'].sudo().browse(vals.get('inspection_id') or []).exists()
            if rejection.release_id != batch or rejection.result != 'reject':
                raise UserError(_('Choose a rejected lot of this batch.'))
            lot, product = rejection.lot_id, rejection.lot_id.product_id
        else:
            vals['inspection_id'] = False
            product = product or lot.product_id
            if kind == 'finished':
                # Output still waiting for its inspection is judged first, not scrapped.
                valid = lot in batch._received().lot_id or lot in batch.output_lots and lot not in decided.filtered(lambda item: item.result == 'reject').lot_id \
                    and (lot in decided.lot_id or batch.state == 'released' and lot not in batch.replacements.output_lots)
            elif kind == 'offcut':
                valid = lot in batch.remnant_lots
            else:
                active = orders if batch.state == 'work' else orders.filtered(lambda order: order.state not in ('done', 'cancel'))
                valid = product in active.move_raw_ids.product_id \
                    and (product.tracking not in ('lot', 'serial') or lot)
            if not valid or (lot and lot.product_id != product):
                raise UserError(_('Choose a product and lot that belong to this batch.'))
        available = self.sudo()._free(batch, product, lot, location)
        quantity = vals.get('quantity')
        if quantity is None and lot and kind != 'component':
            quantity = available
        if not (isinstance(quantity, (int, float)) and math.isfinite(quantity) and product.uom_id.compare(quantity, 0) > 0):
            raise UserError(_('Enter a quantity above zero.'))
        if product.uom_id.compare(quantity, available) > 0:
            raise UserError(_('Only %(free)s %(unit)s can be scrapped from this lot.', free=product.uom_id.round(max(0, available)),
                              unit=product.uom_id.name))
        if not vals.get('cause') or not (vals.get('note') or '').strip():
            raise UserError(_('Record the cause and what happened.'))
        return dict(vals, release_id=batch.id, product_id=product.id, lot_id=lot.id, location_id=location.id,
                    quantity=product.uom_id.round(quantity), note=vals['note'].strip())

    def _set(self, vals):
        return super().write(vals)

    def write(self, vals):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        for row in self:
            if row.state != 'requested' or set(vals) - {'charge', 'decision_note'}:
                raise AccessError(_('Scrap records are controlled by workflow.'))
            require_fabrication(self.env, ['group_finance'] if 'charge' in vals or row.needs_finance else DECIDERS)
        return super().write(vals)

    def unlink(self):
        raise AccessError(_('Scrap records are controlled by workflow.'))

    def _decide(self):
        """Lock the batch first, then this record. Every path uses the same order."""
        batch = self.release_id
        lock_records(batch, touch=True)
        lock_records(self, touch=True)
        if self.state != 'requested':
            raise UserError(_('This scrap record has already been decided.'))
        if self.env.user in (self.create_uid, self.inspection_id.create_uid):
            raise AccessError(_('A different person must decide this scrap record.'))
        return batch

    def _authorise_decision(self):
        """Finance decides on stock with a value. A zero-value offcut only needs a second person."""
        row = authorise(self, DECIDERS)
        if row.needs_finance:
            require_fabrication(self.env, ['group_finance'])
        return row

    def action_refuse(self):
        self = self._authorise_decision()  # noqa: PLW0642
        self._decide()
        if not (self.decision_note or '').strip():
            raise UserError(_('Record why the scrap is refused.'))
        return self._set(dict(state='refused', decided_by=self.env.uid))

    def action_post(self):
        self = self._authorise_decision()  # noqa: PLW0642
        if self.state == 'posted':
            return True
        batch = self._decide()
        self.project_id._jakh_assert_open()
        if self.needs_finance and not self.charge:
            raise UserError(_('Choose who bears the cost.'))
        product, lot = self.product_id, self.lot_id
        if product.uom_id.compare(self.quantity, self._free(batch, product, lot, self.location_id, but=self.id)) > 0:
            raise UserError(_('The stock changed. Refuse this record and request the remaining quantity.'))
        move, cost, expense = self._post_scrap(batch)
        if cost:
            require_fabrication(self.env, ['group_finance'])
        entry = self.env['jakh.project.control.entry']
        if self.charge == 'project' and expense:
            entry = self._charge_loss(expense, 'stock.move:%s:fabrication_scrap' % move.id, self.quantity, move)
        self._set(dict(state='posted', decided_by=self.env.uid, posted_on=fields.Datetime.now(), move_id=move.id,
                       cost=cost, entry_id=entry.id))
        if self.kind == 'component':
            batch._repeat_component_check(product)
        return True

    def _take_back_entry(self, batch, unreserved):
        """Material already entered as used stays reserved in Odoo, even when it is gone. Clear that
        entry, so the order reserves again, the components are inspected again and output is entered again."""
        if self.kind != 'component' or self.product_id.uom_id.compare(self.quantity, unreserved) <= 0:
            return
        for order in batch.orders.filtered(lambda row: row.state not in ('done', 'cancel')):
            moves = order.move_raw_ids.filtered(lambda move: move.state not in ('done', 'cancel') and move.picked)
            if moves.move_line_ids.filtered(lambda line: line.product_id == self.product_id and line.lot_id == self.lot_id):
                order.qty_producing = 0
                moves.picked = False

    def _post_scrap(self, batch):
        """One native scrap movement. Its own posted journal is the only cost."""
        product, lot, company = self.product_id, self.lot_id, self.company_id
        account = self.project_id.account_id if self.charge == 'project' else self.env['account.analytic.account']
        # Wait for anyone else using these quantities. Odoo skips a locked row and would go below zero.
        quants = self._stock(product, lot, self.location_id, company)
        self.env.cr.execute(SQL('SELECT id FROM stock_quant WHERE id=ANY(%s) ORDER BY id FOR NO KEY UPDATE', quants.ids))
        self._take_back_entry(batch, sum(quants.mapped('quantity')) - sum(quants.mapped('reserved_quantity')))
        left, lines = self.quantity, []
        for quant in quants.filtered(lambda row: row.quantity > 0).sorted(
                lambda row: (row.location_id != self.location_id, row.reserved_quantity > 0, row.id)):
            taken = product.uom_id.round(min(left, quant.quantity))
            if product.uom_id.compare(taken, 0) > 0:
                # The exact lot line. Left to guess, Odoo takes reserved units from stock without a lot.
                lines.append(Command.create(dict(
                    product_id=product.id, uom_id=product.uom_id.id, lot_id=lot.id, package_id=quant.package_id.id,
                    quantity=taken, picked=True, company_id=company.id, location_id=quant.location_id.id,
                    location_dest_id=company.scrap_location_id.id)))
                left -= taken
        moves = self.env['stock.move'].with_company(company).with_context(
            _fabrication_scrap=_ScrapPass(product, lot, account))
        move = moves.create(dict(
            product_id=product.id, uom_id=product.uom_id.id, is_scrap=True, company_id=company.id,
            # No native order link: Odoo would then take a finished lot from the virtual production location.
            location_id=self.location_id.id, location_dest_id=company.scrap_location_id.id,
            origin=batch.production_id.name, move_line_ids=lines))
        move._action_scrap()
        move = moves.browse(move.id).with_env(self.env)
        lines = move.move_line_ids
        if (move.state != 'done' or any(line.lot_id != lot for line in lines) or move.location_dest_id != company.scrap_location_id
                or any(not line.location_id._child_of(self.location_id) for line in lines)
                or product.uom_id.compare(sum(lines.mapped('quantity_product_uom')), self.quantity)):
            raise UserError(_('The scrap movement did not match this record. Nothing was posted.'))
        cost = abs(move.value)
        journal = move.account_move_id
        expense = journal.line_ids.filtered(lambda line: line.balance > 0 and line.account_id.account_type in (
            'expense', 'expense_direct_cost'))
        if not company.currency_id.is_zero(cost) and (product.valuation == 'real_time' or self.charge == 'project') and (
                journal.state != 'posted' or len(expense) != 1 or company.currency_id.compare_amounts(expense.balance, cost)):
            raise UserError(_('Set an expense account on the scrap location before posting this cost.'))
        return move, cost, expense

    def action_shortage(self):
        """Buy again only what this scrap left uncovered."""
        row = authorise(self, ['group_manager'], 'read')
        refuse_read_only(self.env)
        lock_records(row.release_id, touch=True)
        earlier = row.shortage_id
        if earlier and not earlier._jakh_may_buy_again():
            return form_action(self.env['jakh.purchase.request'].browse(earlier.id))
        if row.state != 'posted' or row.kind != 'component' or row.release_id.state != row.release_id._open_stage():
            raise UserError(_('Post the scrapped component before buying it again.'))
        batch = self.env['jakh.fabrication.release'].browse(row.release_id.id)
        product = row.product_id
        request = batch._requisition(row.release_id.orders, row.release_id.production_id.name, limits={
            product: (row.quantity, row.release_id._outstanding_components(product))})
        row._set(dict(shortage_id=request.id))
        row.release_id._keep_requisition(earlier)
        return form_action(request)


class ScrapLine(models.Model):
    _inherit = 'stock.move.line'

    @api.model
    def _held_fabrication_lots(self, lots):
        held, token = super()._held_fabrication_lots(lots), _pass(self.env)
        return held - {token.lot} if token else held

    def _action_done(self):
        if not _pass(self.env):
            # Counts keep their own rules, and a site issue carries its own demand.
            leaving = self.filtered(lambda line: line.lot_id and line.quantity > 0 and not line.move_id.is_inventory
                                    and not line.move_id.jakh_material_request_id
                                    and line.location_id.usage in ('internal', 'transit')
                                    and line.location_dest_id.usage == 'inventory')
            # A hold keeps its own, clearer message.
            free = leaving.lot_id.filtered(lambda lot: lot.id not in self._held_fabrication_lots(leaving.lot_id))
            if free.sudo()._fabricated():
                raise UserError(_('Record this scrap from its fabrication batch.'))
        return super()._action_done()


class ScrapMove(models.Model):
    _inherit = 'stock.move'

    def _get_account_move_line_vals(self):
        """Put the project's analytic account on its loss, so accounts and project control agree."""
        values, token = super()._get_account_move_line_vals(), _pass(self.env)
        if token:
            for line in values:
                line['stock_move_id'] = self.id
                if token.account and line['debit'] > 0:
                    line['analytic_distribution'] = {str(token.account): 100}
        return values

    def _action_scrap(self):
        token = _pass(self.env)
        for move in self:
            lots = move.lot_ids | move.move_line_ids.lot_id
            if token and move.product_id.id == token.product and set(lots.ids) <= {token.lot}:
                continue
            orders = (move.production_id | move.raw_material_production_id).sudo()
            if orders._controlled() or lots.sudo()._fabricated():
                raise UserError(_('Record this scrap from its fabrication batch.'))
        return super()._action_scrap()


class ScrappedRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    scraps = fields.One2many('jakh.fabrication.scrap', 'release_id', readonly=True, string='Scrap records')
    scrap_cost = fields.Monetary(compute='_scrap_cost', compute_sudo=True, groups=MONEY, string='Posted scrap cost')
    rejected_value = fields.Monetary(compute='_rejected_value', compute_sudo=True, groups=MONEY, string='Rejected units still in stock',
                                     help='They keep their cost until Finance writes them off as scrap or the supplier credits them.')

    @api.depends('scraps.state', 'scraps.kind', 'scraps.quantity', 'replacements.scrap_id')
    def _quantities(self):
        """A good unit that was scrapped no longer counts as released. It needs a replacement."""
        super()._quantities()
        for row in self:
            lost = sum(row.scraps.filtered(lambda item: item.state == 'posted' and item.kind == 'finished').mapped('quantity'))
            row.cleared -= lost
            row.to_replace += lost

    def _to_replace(self):
        waiting = self.scraps.filtered(lambda item: item.state == 'posted' and item.kind == 'finished' and not
                                       item.replacements.filtered(lambda row: row.state != 'refused'))
        return super()._to_replace() or (waiting and dict(default_scrap_id=waiting[-1:].id))

    @api.depends('scraps.state', 'scraps.cost')
    def _scrap_cost(self):
        for row in self:
            row.scrap_cost = sum(row.scraps.filtered(lambda item: item.state == 'posted').mapped('cost'))

    @api.depends('inspections.result', 'scraps.state')
    def _rejected_value(self):
        for row in self:
            lots = row.inspections.filtered(lambda item: item.result == 'reject').lot_id
            row.rejected_value = sum(row._units_on_hand(lot) * lot.product_id.with_company(row.company_id).standard_price for lot in lots)

    def action_scrap(self):
        batch = authorise(self, ['group_quality', 'group_manager', 'group_production', 'group_storekeeper'], 'read')
        context = dict(default_release_id=self.id)
        if self.env.user.has_group('jakh_core.group_quality'):
            scraps, place = self.env['jakh.fabrication.scrap'].sudo(), batch.production_id.location_dest_id
            waiting = batch.inspections.filtered(lambda item: item.result == 'reject' and item.lot_id.product_id.uom_id.compare(
                scraps._free(batch, item.lot_id.product_id, item.lot_id, place), 0) > 0)
            if waiting:
                context.update(default_kind='reject', default_inspection_id=waiting[-1:].id)
        return dict(type='ir.actions.act_window', res_model='jakh.fabrication.scrap', name=_('Record scrap'),
                    views=[(False, 'form')], target='new', context=context)

    @api.model
    def action_offcuts(self):
        """Recovered lengths in stock, from project batches and from ordinary orders. Look here before cutting a new bar."""
        moves = self.env['stock.move'].sudo().search([
            ('byproduct_id', '!=', False), ('state', '=', 'done'), ('company_id', 'in', self.env.companies.ids),
            ('product_id.uom_id', '=', self.env.ref('uom.product_uom_millimeter').id)])
        lots = moves.move_line_ids.lot_id | self.search([('state', 'in', ('work', 'released'))]).sudo().remnant_lots
        return dict(type='ir.actions.act_window', res_model='stock.quant', name=_('Reusable offcuts'), view_mode='list',
                    views=[(self.env.ref('jakh_manufacturing.offcut_list').id, 'list')], context={'create': False, 'edit': False},
                    domain=[('lot_id', 'in', lots.ids), ('location_id.usage', '=', 'internal'), ('quantity', '>', 0)])

    def _outstanding_components(self, product):
        self.ensure_one()
        return self._outstanding(product, self._requisitions())

    def _outstanding(self, product, requests):
        """Ordered on these requisitions and still expected, in the product's stock unit."""
        total = 0
        for line in requests.filtered(lambda request: request.state != 'cancelled').line_ids:
            if line.product_id == product:
                bought = line.request_id.purchase_order_id.order_line.filtered(lambda item: item.jakh_request_line_id == line)
                got = sum(item.uom_id._compute_quantity(item.qty_received + item.jakh_closed_quantity, product.uom_id, round=False) for item in bought)
                total += max(0, line.uom_id._compute_quantity(line.quantity, product.uom_id, round=False) - got)
        return total

    def _repeat_component_check(self, product):
        """Inspected material was lost. Keep the first check on record and ask for a new one."""
        for holder, orders, _quantity in self._buckets():
            active = orders.filtered(lambda order: order.state not in ('done', 'cancel') and product in order.move_raw_ids.product_id)
            if holder.checked_by and active:
                holder._set_change(dict(checked_by=False, checked_lines=False, check_reference=False,
                                        check_log=holder._logged_check()))
