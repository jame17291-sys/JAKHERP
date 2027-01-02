"""Landed costs (30 October 2026): freight, customs, insurance and handling billed separately
from the goods, spread over the received lines of the purchase orders they belong to.

The charges are lines of posted vendor bills. Each received purchase line takes a share by
purchase value, by quantity or equally. A share on goods still fully in stock at an average or
FIFO cost is added to their stock value (the engine's extra-value hook), so the average cost
and later site issues carry it. Every other share is charged to the purchase line's WBS line as
project cost. One reclass journal moves the charges from the bill accounts to stock valuation
or the product cost accounts.
"""
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

from .late_prices import reprice
from .procurement import FINANCIAL, lock_records, require_role

SPLITS = [('by_value', 'By purchase value'), ('by_quantity', 'By quantity'), ('equal', 'Equally')]
ROLES = ['group_manager', 'group_finance']


class LandedCost(models.Model):
    _name = 'jakh.landed.cost'
    _description = 'Landed cost allocation'
    _inherit = ['mail.thread']
    _check_company_auto = True
    _order = 'date desc, id desc'

    name = fields.Char(string='Number', required=True, readonly=True, copy=False, default=lambda self: _('New'))
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    date = fields.Date(required=True, default=fields.Date.context_today)
    description = fields.Char(required=True, help='For example: sea freight and customs, shipment 14.')
    charge_line_ids = fields.Many2many('account.move.line', 'jakh_landed_cost_charge_rel', 'landed_cost_id', 'move_line_id',
                                       string='Charges', groups=FINANCIAL, check_company=True,
                                       domain="[('move_id.move_type', 'in', ('in_invoice', 'in_refund')), ('parent_state', '=', 'posted'), "
                                              "('display_type', '=', 'product'), ('company_id', '=', company_id)]",
                                       help='Lines of posted vendor bills for freight, customs, insurance or handling.')
    amount = fields.Monetary(compute='_compute_amount', groups=FINANCIAL)
    order_ids = fields.Many2many('purchase.order', string='Purchase orders', check_company=True,
                                 domain="[('state', '=', 'purchase'), ('company_id', '=', company_id)]")
    split_method = fields.Selection(SPLITS, string='Split', required=True, default='by_value')
    journal_id = fields.Many2one('account.journal', check_company=True, domain="[('type', '=', 'general')]", groups=FINANCIAL,
                                 default=lambda self: self.env.company.sudo().account_stock_journal_id.filtered(lambda row: row.type == 'general'))
    line_ids = fields.One2many('jakh.landed.cost.line', 'landed_cost_id', string='Allocation', readonly=True)
    state = fields.Selection([('draft', 'Draft'), ('done', 'Posted'), ('cancelled', 'Cancelled')], default='draft', required=True,
                             readonly=True, tracking=True, string='Status')
    move_id = fields.Many2one('account.move', string='Journal entry', readonly=True, copy=False, check_company=True, groups=FINANCIAL)

    _server_fields = {'state', 'move_id', 'line_ids'}

    @api.depends('charge_line_ids.balance')
    def _compute_amount(self):
        for row in self:
            row.amount = sum(row.sudo().charge_line_ids.mapped('balance'))

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, ROLES)
        if any(set(values) & self._server_fields for values in values_list):
            raise AccessError(_('Landed cost status and journals are assigned by its actions.'))
        for values in values_list:
            if values.get('name', _('New')) in (_('New'), 'New', False):
                values['name'] = self.env['ir.sequence'].next_by_code('jakh.landed.cost') or _('New')
        return super().create(values_list)

    def write(self, values):
        require_role(self.env, ROLES)
        if set(values) & self._server_fields:
            raise AccessError(_('Use the landed cost actions.'))
        if self.filtered(lambda row: row.state != 'draft') and set(values) - {'message_main_attachment_id'}:
            raise UserError(_('A posted landed cost cannot change.'))
        result = super().write(values)
        if set(values) & {'charge_line_ids', 'order_ids', 'split_method'}:
            self.sudo().line_ids.unlink()
        return result

    def unlink(self):
        if self.filtered(lambda row: row.state == 'done'):
            raise UserError(_('A posted landed cost cannot be deleted.'))
        return super().unlink()

    @api.model
    def _stock_treatment(self, purchase_line, moves):
        """True when the share can join the stock value: all received goods are still in stock at an average or FIFO cost."""
        product = purchase_line.product_id.with_company(purchase_line.company_id)
        return bool(moves) and product.is_storable and product.valuation == 'real_time' and product.cost_method in ('average', 'fifo') \
            and all(product.uom_id.compare(move.remaining_qty, move._get_valued_qty()) == 0 for move in moves)

    def action_compute(self):
        require_role(self.env, ROLES)
        for row in self:
            lock_records(row)
            if row.state != 'draft':
                raise UserError(_('Only a draft landed cost can be recalculated.'))
            data = row.sudo()
            company = data.company_id
            targets = data.order_ids.order_line.filtered(
                lambda line: not line.display_type and line.product_id.type != 'service' and line.qty_received > 0)
            if not targets:
                raise UserError(_('The selected purchase orders have no received goods.'))
            values = []
            for line in targets:
                moves = line.move_ids.filtered(lambda move: move.state == 'done' and move.is_in)
                base = line.currency_id._convert(line.price_unit * line.qty_received, company.currency_id, company,
                                                 fields.Date.to_date(line.order_id.date_order) or fields.Date.context_today(self))
                weight = {'by_value': base, 'by_quantity': line.qty_received, 'equal': 1.0}[data.split_method]
                values.append({'purchase_line_id': line.id, 'quantity': line.qty_received, 'base_value': base, 'weight': weight,
                               'move_ids': [(6, 0, moves.ids)],
                               'treatment': 'stock' if self._stock_treatment(line, moves) else 'cost'})
            total_weight = sum(value['weight'] for value in values)
            if not total_weight:
                raise UserError(_('The received goods have no value or quantity to split by.'))
            spent = 0.0
            for value in values[:-1]:
                value['amount'] = company.currency_id.round(data.amount * value['weight'] / total_weight)
                spent += value['amount']
            values[-1]['amount'] = company.currency_id.round(data.amount - spent)
            data.line_ids.unlink()
            self.env['jakh.landed.cost.line'].sudo().create([{**value, 'landed_cost_id': row.id} for value in values])
        return True

    def _check_ready(self):
        self.ensure_one()
        data = self.sudo()
        if not data.charge_line_ids or data.currency_id.is_zero(data.amount):
            raise UserError(_('Select the vendor bill lines of the charges.'))
        if not data.line_ids:
            raise UserError(_('Calculate the allocation before posting it.'))
        if data.currency_id.compare_amounts(sum(data.line_ids.mapped('amount')), data.amount):
            raise UserError(_('The charges changed after the allocation was calculated. Recalculate it.'))
        if not data.journal_id:
            raise UserError(_('Select the journal for the landed cost entry.'))
        used = self.search([('id', '!=', self.id), ('state', '=', 'done'), ('charge_line_ids', 'in', data.charge_line_ids.ids)])
        if used:
            raise UserError(_('Some charges are already allocated by %s.', ', '.join(used.mapped('name'))))
        Entry = self.env['jakh.project.control.entry'].sudo()
        for charge in data.charge_line_ids:
            if (charge.move_id.move_type not in ('in_invoice', 'in_refund') or charge.parent_state != 'posted'
                    or charge.display_type != 'product' or charge.company_id != data.company_id):
                raise UserError(_('%s is not a line of a posted vendor bill of this company.', charge.display_name))
            # A charge already on a project (ordered against a WBS line, or posted as its cost) would be counted twice.
            if charge.purchase_line_id.jakh_wbs_id or Entry.search_count([('source_model', '=', charge._name), ('source_id', '=', charge.id)]):
                raise UserError(_('%s is already project cost. Bill freight and customs without a WBS line to spread them as landed costs.',
                                  charge.display_name))
        for line in data.line_ids:
            if line.treatment == 'cost' and not line.wbs_id:
                raise UserError(_('%s has no WBS line. Set it on the purchase order line so the charge reaches a project.',
                                  line.purchase_line_id.display_name))
            if line.treatment == 'stock' and not self._stock_treatment(line.purchase_line_id, line.move_ids):
                raise UserError(_('Goods of %s left the store after the allocation was calculated. Recalculate it.',
                                  line.purchase_line_id.display_name))

    def action_post(self):
        require_role(self.env, ROLES)
        Entry = self.env['jakh.project.control.entry']
        for row in self:
            lock_records(row)
            if row.state != 'draft':
                continue
            row._check_ready()
            data = row.sudo()

            def item(name, account, balance, **extra):
                return (0, 0, {'name': name, 'account_id': account.id, 'debit': max(balance, 0.0), 'credit': max(-balance, 0.0), **extra})

            items = [item('%s · %s' % (data.description, charge.move_id.name), charge.account_id, -charge.balance) for charge in data.charge_line_ids]
            for line in data.line_ids.filtered(lambda line: not data.currency_id.is_zero(line.amount)):
                product = line.product_id.with_company(data.company_id)
                accounts = product._get_product_accounts()
                account = accounts['stock_valuation'] if line.treatment == 'stock' else accounts['expense']
                if not account:
                    raise UserError(_('Configure the stock valuation and expense accounts of %s.', product.display_name))
                # Project cost carries the project's analytic account, as the bills of project orders do
                # (_prepare_account_move_line), so the ledger-to-accounts reconciliation matches it.
                analytic = False
                if line.treatment == 'cost':
                    project_account = line.wbs_id.project_id.account_id
                    analytic = {str(project_account.id): 100} if project_account else line.purchase_line_id.analytic_distribution
                items.append(item('%s · %s' % (data.description, line.purchase_line_id.display_name), account, line.amount,
                                  product_id=product.id, jakh_landed_line_id=line.id, analytic_distribution=analytic))
            move = self.env['account.move'].sudo().create({'move_type': 'entry', 'journal_id': data.journal_id.id, 'date': data.date,
                                                           'ref': '%s %s' % (data.name, data.description), 'company_id': data.company_id.id,
                                                           'line_ids': items})
            move.action_post()
            super(LandedCost, row.sudo()).write({'state': 'done', 'move_id': move.id})
            stocked = data.line_ids.filtered(lambda line: line.treatment == 'stock')
            if stocked:
                reprice(stocked.move_ids.with_company(data.company_id), lambda moves: moves._set_value(), data, lambda: data.date)
            for line in data.line_ids.filtered(lambda line: line.treatment == 'cost' and not data.currency_id.is_zero(line.amount)):
                fact = Entry._record(name='%s %s' % (data.name, data.description), company=data.company_id, project=line.wbs_id.project_id,
                                     wbs=line.wbs_id, entry_type='actual_cost', amount=line.amount, source_model=line._name, source_id=line.id,
                                     source_key='%s:%s:actual_cost' % (line._name, line.id), entry_date=data.date,
                                     cost_type=line.purchase_line_id.jakh_cost_type or 'material', notes=_('Landed cost'))
                fact._attach_posting(move.line_ids.filtered(lambda entry: entry.jakh_landed_line_id == line))
            row.message_post(body=_('Posted as %s.', move.display_name))
        return True

    def action_cancel(self):
        require_role(self.env, ROLES)
        if self.filtered(lambda row: row.state == 'done'):
            raise UserError(_('A posted landed cost cannot be cancelled. Allocate a vendor credit note to correct it.'))
        return super(LandedCost, self.sudo()).write({'state': 'cancelled'})


class LandedCostLine(models.Model):
    _name = 'jakh.landed.cost.line'
    _description = 'Purchase line share of a landed cost'
    _order = 'landed_cost_id, id'

    landed_cost_id = fields.Many2one('jakh.landed.cost', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='landed_cost_id.company_id', store=True)
    currency_id = fields.Many2one(related='landed_cost_id.currency_id')
    purchase_line_id = fields.Many2one('purchase.order.line', string='Purchase line', required=True, readonly=True, index=True)
    order_id = fields.Many2one(related='purchase_line_id.order_id', string='Purchase order')
    product_id = fields.Many2one(related='purchase_line_id.product_id')
    wbs_id = fields.Many2one(related='purchase_line_id.jakh_wbs_id', string='WBS line')
    quantity = fields.Float(string='Received', readonly=True, digits=(16, 6), min_display_digits=2)
    base_value = fields.Monetary(string='Received value', readonly=True, groups=FINANCIAL)
    weight = fields.Float(readonly=True, digits=(16, 6), min_display_digits=2)
    amount = fields.Monetary(string='Share', readonly=True, groups=FINANCIAL)
    treatment = fields.Selection([('stock', 'Added to stock value'), ('cost', 'Charged to project cost')], required=True, readonly=True)
    move_ids = fields.Many2many('stock.move', 'jakh_landed_cost_line_move_rel', 'line_id', 'move_id', string='Receipts', readonly=True)

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su:
            raise AccessError(_('Landed cost shares are calculated, not entered.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su or self.landed_cost_id.filtered(lambda row: row.state == 'done'):
            raise AccessError(_('Landed cost shares are calculated, not entered.'))
        return super().write(values)

    def unlink(self):
        if not self.env.su or self.landed_cost_id.filtered(lambda row: row.state == 'done'):
            raise AccessError(_('The shares of a posted landed cost stay with its journal.'))
        return super().unlink()


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _get_value_from_extra(self, quantity):
        data = super()._get_value_from_extra(quantity)
        lines = self.env['jakh.landed.cost.line'].sudo().search([('move_ids', 'in', self.ids), ('treatment', '=', 'stock'),
                                                                  ('landed_cost_id.state', '=', 'done')])
        if not lines:
            return data
        extra = 0.0
        for line in lines:
            received = sum(move._get_valued_qty() for move in line.move_ids)
            extra += line.amount * self._get_valued_qty() / received if received else 0.0
        return {**data, 'value': data['value'] + extra,
                'description': '\n'.join(filter(None, [data.get('description'), self.env._('Landed costs %s', ', '.join(lines.landed_cost_id.mapped('name')))]))}


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _jakh_cost_distribution_moves(self):
        """Posted journals of overhead allocations and landed costs: changed only through their own documents."""
        posted = self.filtered(lambda move: move.state == 'posted')
        if not posted:
            return posted
        allocations = self.env['jakh.cost.allocation'].sudo().search(['|', ('move_id', 'in', posted.ids), ('reversal_move_id', 'in', posted.ids)])
        landed = self.env['jakh.landed.cost'].sudo().search([('move_id', 'in', posted.ids)])
        return posted & (allocations.move_id | allocations.reversal_move_id | landed.move_id).with_env(self.env)

    def _jakh_check_cost_distribution(self):
        if self._jakh_cost_distribution_moves():
            raise UserError(_('This journal belongs to an overhead allocation or a landed cost. Reverse the allocation, '
                              'or allocate a vendor credit note, instead.'))

    def button_draft(self):
        self._jakh_check_cost_distribution()
        return super().button_draft()

    def button_cancel(self):
        self._jakh_check_cost_distribution()
        return super().button_cancel()

    def unlink(self):
        self._jakh_check_cost_distribution()
        return super().unlink()

    def _reverse_moves(self, default_values_list=None, cancel=False):
        if not self.env.context.get('jakh_cost_distribution_reversal'):
            self._jakh_check_cost_distribution()
        return super()._reverse_moves(default_values_list=default_values_list, cancel=cancel)


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    jakh_landed_line_id = fields.Many2one('jakh.landed.cost.line', string='Landed cost line', readonly=True, copy=False, index='btree_not_null', groups=FINANCIAL)
