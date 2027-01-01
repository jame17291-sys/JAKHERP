"""Fixed assets and straight-line depreciation. Plan: docs/PLANT.md, slice 4.

Community Odoo has no asset module, so JAKH keeps a register. Finance (Accountant,
Project Accountant, CFO; the Construction Director's role includes it) records an
asset, usually a machine bought on a supplier bill, and confirms it: JAKH builds the
monthly straight-line schedule to the salvage value, starting the month after
acquisition. Each month's entry is prepared as a draft journal entry, by hand or by
the monthly run, and finance posts it in Accounting, where lock dates and posting
controls apply; an entry changed after it was prepared will not post. A disposal is
one draft entry that removes the cost and the accumulated depreciation, records any
proceeds and puts the difference to gain or loss; posting it closes the asset and
marks its machine scrapped, so it can no longer be booked to projects.
"""
from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.jakh_operations.models.procurement import require_role

FINANCE = ['group_manager', 'group_finance']
_FINANCIAL_FIELDS = {'company_id', 'acquisition_date', 'acquisition_value', 'salvage_value', 'useful_life_months',
                     'asset_account_id', 'accumulated_account_id', 'expense_account_id', 'journal_id', 'bill_line_id'}
# Only this module's preparation actions link journal entries to assets.
_ASSET_FLOW = object()


class FixedAsset(models.Model):
    _name = 'jakh.fixed.asset'
    _description = 'Fixed asset'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'acquisition_date desc, id desc'
    _check_company_auto = True

    name = fields.Char(string='Name', required=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    equipment_id = fields.Many2one('maintenance.equipment', string='Machine', check_company=True, ondelete='restrict', tracking=True)
    bill_line_id = fields.Many2one('account.move.line', string='Bought on', check_company=True, ondelete='restrict',
                                   help='The posted supplier bill line the asset was bought on.')
    acquisition_date = fields.Date(string='Acquisition date', required=True, tracking=True)
    acquisition_value = fields.Monetary(string='Cost', required=True, tracking=True)
    salvage_value = fields.Monetary(string='Salvage value', tracking=True, help='What it is expected to be worth at the end of its life.')
    useful_life_months = fields.Integer(string='Useful life (months)', required=True, default=60, tracking=True)
    first_depreciation_date = fields.Date(string='First depreciation', compute='_compute_first_depreciation_date', store=True)
    asset_account_id = fields.Many2one('account.account', string='Asset account', required=True, check_company=True)
    accumulated_account_id = fields.Many2one('account.account', string='Accumulated depreciation account', required=True, check_company=True)
    expense_account_id = fields.Many2one('account.account', string='Depreciation expense account', required=True, check_company=True)
    journal_id = fields.Many2one('account.journal', string='Journal', required=True, check_company=True, domain=[('type', '=', 'general')])
    state = fields.Selection([('draft', 'Draft'), ('running', 'Depreciating'), ('disposed', 'Disposed')], string='Status',
                             default='draft', required=True, readonly=True, tracking=True)
    line_ids = fields.One2many('jakh.fixed.asset.line', 'asset_id', string='Depreciation schedule', readonly=True)
    move_ids = fields.One2many('account.move', 'jakh_asset_id', string='Journal entries', readonly=True)
    disposal_move_id = fields.Many2one('account.move', string='Disposal entry', readonly=True, copy=False, ondelete='set null')
    disposal_date = fields.Date(related='disposal_move_id.date', string='Disposal date')
    depreciated_value = fields.Monetary(string='Depreciation posted', compute='_compute_values')
    book_value = fields.Monetary(string='Net book value', compute='_compute_values')
    fully_depreciated = fields.Boolean(string='Fully depreciated', compute='_compute_values')

    _equipment_once = models.Constraint('UNIQUE(equipment_id)', 'A machine has one fixed asset.')

    @api.depends('acquisition_date')
    def _compute_first_depreciation_date(self):
        for asset in self:
            asset.first_depreciation_date = asset.acquisition_date and fields.Date.end_of(
                fields.Date.add(asset.acquisition_date, months=1), 'month')

    @api.depends('state', 'acquisition_value', 'line_ids.amount', 'line_ids.state', 'disposal_move_id.state')
    def _compute_values(self):
        for asset in self:
            posted = asset.line_ids.filtered(lambda line: line.state == 'posted')
            asset.depreciated_value = sum(posted.mapped('amount'))
            asset.book_value = 0 if asset.state == 'disposed' else asset.acquisition_value - asset.depreciated_value
            asset.fully_depreciated = bool(asset.line_ids) and posted == asset.line_ids

    @api.onchange('bill_line_id')
    def _onchange_bill_line_id(self):
        line = self.bill_line_id
        if line:
            self.acquisition_value = line.balance
            self.acquisition_date = line.move_id.invoice_date or line.date
            self.asset_account_id = line.account_id
            self.name = self.name or line.name

    @api.constrains('acquisition_value', 'salvage_value', 'useful_life_months', 'bill_line_id', 'asset_account_id')
    def _check_values(self):
        for asset in self:
            if asset.acquisition_value <= 0 or not 0 <= asset.salvage_value < asset.acquisition_value or asset.useful_life_months < 1:
                raise ValidationError(self.env._('Enter a cost above zero, a salvage value from zero to below the cost, and a life of at least one month.'))
            line = asset.bill_line_id
            if line and (line.parent_state != 'posted' or line.move_id.move_type != 'in_invoice' or line.account_id != asset.asset_account_id):
                raise ValidationError(self.env._('Link a posted supplier bill line booked to the asset account.'))

    def _check_setup(self):
        self.ensure_one()
        accounts = (self.asset_account_id, self.accumulated_account_id, self.expense_account_id)
        if any(self.company_id not in account.company_ids for account in accounts) or self.journal_id.company_id != self.company_id:
            raise UserError(self.env._("The asset's accounts and journal must belong to its company."))
        if self.journal_id.type != 'general':
            raise UserError(self.env._('Depreciation is entered in a general journal.'))
        if (self.asset_account_id.account_type not in ('asset_fixed', 'asset_non_current')
                or self.accumulated_account_id.account_type not in ('asset_fixed', 'asset_non_current')
                or self.accumulated_account_id == self.asset_account_id
                or self.expense_account_id.account_type not in ('expense_depreciation', 'expense')):
            raise UserError(self.env._('Choose a fixed asset account, a separate accumulated depreciation account and a depreciation expense account.'))

    def write(self, values):
        if _FINANCIAL_FIELDS & values.keys() and self.filtered(lambda asset: asset.state != 'draft'):
            raise UserError(self.env._('A confirmed asset keeps its cost, dates, life and accounts. Reset it to draft first, while no entry has been prepared.'))
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda asset: asset.state != 'draft' or asset.move_ids):
            raise UserError(self.env._('Only a draft asset with no journal entries can be deleted.'))
        return super().unlink()

    def action_confirm(self):
        require_role(self.env, FINANCE)
        for asset in self:
            if asset.state != 'draft':
                raise UserError(self.env._('Only a draft asset can be confirmed.'))
            asset._check_setup()
            currency = asset.currency_id
            depreciable = currency.round(asset.acquisition_value - asset.salvage_value)
            months = asset.useful_life_months
            monthly = currency.round(depreciable / months)
            lines, total = [], 0
            for index in range(months):
                amount = monthly if index < months - 1 else currency.round(depreciable - total)
                total = currency.round(total + amount)
                lines.append(Command.create({
                    'sequence': index + 1, 'amount': amount, 'cumulative': total,
                    'remaining_value': currency.round(asset.acquisition_value - total),
                    'date': fields.Date.end_of(fields.Date.add(asset.acquisition_date, months=index + 1), 'month')}))
            asset.with_context(_jakh_asset_flow=_ASSET_FLOW).write({'line_ids': lines})
            asset._jakh_set_state('running')
        return True

    def action_reset_draft(self):
        require_role(self.env, FINANCE)
        for asset in self:
            if asset.state != 'running' or asset.move_ids:
                raise UserError(self.env._('An asset with journal entries stays confirmed.'))
            asset.line_ids.unlink()
            asset._jakh_set_state('draft')
        return True

    def _jakh_set_state(self, state):
        super(FixedAsset, self).write({'state': state})

    def action_prepare_entries(self, until=None):
        """Draft entries for every planned month up to `until` (today by default); finance posts them."""
        if not self.env.su:
            require_role(self.env, FINANCE)
        until = until or fields.Date.context_today(self)
        Moves = self.env['account.move'].with_context(_jakh_asset_flow=_ASSET_FLOW)
        prepared = Moves.browse()
        for asset in self.filtered(lambda row: row.state == 'running'):
            pending = asset.disposal_move_id.filtered(lambda move: move.state != 'cancel')
            for line in asset.line_ids.sorted('sequence'):
                if line.state != 'planned' or line.date > until or (pending and line.date > pending.date):
                    continue
                label = self.env._('Depreciation %(asset)s, %(month)s of %(months)s',
                                   asset=asset.name, month=line.sequence, months=len(asset.line_ids))
                move = Moves.create({
                    'move_type': 'entry', 'journal_id': asset.journal_id.id, 'company_id': asset.company_id.id,
                    'date': line.date, 'ref': label, 'jakh_asset_id': asset.id,
                    'line_ids': [Command.create({'name': label, 'account_id': asset.expense_account_id.id, 'debit': line.amount}),
                                 Command.create({'name': label, 'account_id': asset.accumulated_account_id.id, 'credit': line.amount})]})
                line.with_context(_jakh_asset_flow=_ASSET_FLOW).write({'move_id': move.id})
                prepared |= move
        return prepared

    def action_prepare_entries_button(self):
        moves = self.action_prepare_entries()
        message = (self.env._('%(count)s draft depreciation entries prepared. Post them in Accounting.', count=len(moves))
                   if moves else self.env._('No depreciation is due yet.'))
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'type': 'success' if moves else 'info', 'message': message}}

    @api.model
    def _cron_jakh_prepare_depreciation(self):
        self.search([('state', '=', 'running')]).action_prepare_entries()

    def action_open_disposal(self):
        self.ensure_one()
        require_role(self.env, FINANCE)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Dispose of an asset'), 'res_model': 'jakh.fixed.asset.disposal',
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new', 'context': {'default_asset_id': self.id}}

    def _jakh_check_posting(self, move):
        """A depreciation entry posts only as it was prepared."""
        self.ensure_one()
        line = self.line_ids.filtered(lambda row: row.move_id == move)
        if not line:
            return
        expense = sum(move.line_ids.filtered(lambda item: item.account_id == self.expense_account_id).mapped('balance'))
        accumulated = sum(move.line_ids.filtered(lambda item: item.account_id == self.accumulated_account_id).mapped('balance'))
        if (self.currency_id.compare_amounts(expense, line.amount) or self.currency_id.compare_amounts(-accumulated, line.amount)
                or len(move.line_ids) != 2):
            raise UserError(self.env._('Depreciation entry %(entry)s was changed after it was prepared. Delete it and prepare it again.',
                                       entry=move.display_name))

    def _jakh_after_posting(self):
        for asset in self.filtered(lambda row: row.state == 'running' and row.disposal_move_id.state == 'posted'):
            date = asset.disposal_move_id.date
            later = asset.line_ids.filtered(lambda line: line.date > date)
            later.move_id.filtered(lambda move: move.state == 'draft').with_context(_jakh_asset_flow=_ASSET_FLOW).unlink()
            later.with_context(_jakh_asset_flow=_ASSET_FLOW).unlink()
            asset._jakh_set_state('disposed')
            if asset.equipment_id and not asset.equipment_id.scrap_date:
                asset.equipment_id.sudo().write({'scrap_date': date})
            asset.message_post(body=self.env._('Disposal entry %(entry)s posted; the asset is closed.', entry=asset.disposal_move_id.display_name))

    def _jakh_prepare_disposal(self, disposal):
        self.ensure_one()
        require_role(self.env, FINANCE)
        if self.state != 'running':
            raise UserError(self.env._('Only an asset being depreciated can be disposed of.'))
        if self.disposal_move_id.filtered(lambda move: move.state != 'cancel'):
            raise UserError(self.env._('A disposal entry is already prepared. Post it, or delete it to start again.'))
        date = disposal.date
        if date < self.acquisition_date or date > fields.Date.context_today(self):
            raise UserError(self.env._('Dispose of the asset between its acquisition date and today.'))
        due = self.line_ids.filtered(lambda line: line.date <= date)
        if due.filtered(lambda line: line.state != 'posted'):
            raise UserError(self.env._('Post the depreciation up to the disposal date first.'))
        later = self.line_ids.filtered(lambda line: line.date > date)
        later.move_id.filtered(lambda move: move.state == 'draft').with_context(_jakh_asset_flow=_ASSET_FLOW).unlink()
        currency = self.currency_id
        accumulated = currency.round(sum(due.mapped('amount')))
        proceeds = currency.round(disposal.proceeds)
        difference = currency.round(self.acquisition_value - accumulated - proceeds)
        if proceeds < 0:
            raise UserError(self.env._('Proceeds cannot be negative.'))
        if proceeds and (not disposal.proceeds_account_id
                         or disposal.proceeds_account_id.account_type in ('liability_payable', 'off_balance')):
            raise UserError(self.env._('Choose the account that receives the sale proceeds.'))
        if difference > 0 and disposal.loss_account_id.account_type not in ('expense', 'expense_depreciation', 'expense_other'):
            raise UserError(self.env._('Choose an expense account for the loss on disposal.'))
        if difference < 0 and disposal.gain_account_id.account_type not in ('income', 'income_other'):
            raise UserError(self.env._('Choose an income account for the gain on disposal.'))
        label = self.env._('Disposal of %(asset)s', asset=self.name)
        items = [(self.accumulated_account_id, accumulated), (disposal.proceeds_account_id, proceeds),
                 (self.asset_account_id, -self.acquisition_value),
                 (disposal.loss_account_id if difference > 0 else disposal.gain_account_id, difference)]
        move = self.env['account.move'].with_context(_jakh_asset_flow=_ASSET_FLOW).create({
            'move_type': 'entry', 'journal_id': self.journal_id.id, 'company_id': self.company_id.id, 'date': date,
            'ref': label, 'jakh_asset_id': self.id,
            'line_ids': [Command.create({'name': label, 'account_id': account.id, 'debit': max(amount, 0), 'credit': max(-amount, 0)})
                         for account, amount in items if account and not currency.is_zero(amount)]})
        super(FixedAsset, self).write({'disposal_move_id': move.id})
        self.message_post(body=self.env._('Disposal entry %(entry)s prepared: %(reason)s', entry=move.display_name, reason=disposal.reason))
        return move


class FixedAssetLine(models.Model):
    _name = 'jakh.fixed.asset.line'
    _description = 'Fixed asset depreciation month'
    _order = 'asset_id, sequence'

    asset_id = fields.Many2one('jakh.fixed.asset', string='Asset', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='asset_id.company_id', store=True)
    currency_id = fields.Many2one(related='asset_id.currency_id')
    sequence = fields.Integer(string='Month', readonly=True)
    date = fields.Date(string='Date', readonly=True)
    amount = fields.Monetary(string='Depreciation', readonly=True)
    cumulative = fields.Monetary(string='Accumulated', readonly=True)
    remaining_value = fields.Monetary(string='Book value after', readonly=True)
    move_id = fields.Many2one('account.move', string='Journal entry', readonly=True, copy=False, ondelete='set null')
    state = fields.Selection([('planned', 'Planned'), ('draft', 'Draft entry'), ('posted', 'Posted')],
                             string='Status', compute='_compute_state')

    @api.depends('move_id.state', 'move_id.reversal_move_ids.state')
    def _compute_state(self):
        for line in self:
            move = line.move_id
            reversed_ = move.reversal_move_ids.filtered(lambda reversal: reversal.state == 'posted')
            line.state = ('posted' if move.state == 'posted' and not reversed_
                          else 'draft' if move.state == 'draft' else 'planned')

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('_jakh_asset_flow') is not _ASSET_FLOW:
            raise AccessError(self.env._('Depreciation schedules are built when an asset is confirmed.'))
        return super().create(vals_list)

    def write(self, values):
        if self.env.context.get('_jakh_asset_flow') is not _ASSET_FLOW:
            raise AccessError(self.env._('Depreciation schedules are built when an asset is confirmed.'))
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda line: line.state == 'posted'):
            raise UserError(self.env._('A month whose depreciation is posted stays in the schedule.'))
        return super().unlink()


class FixedAssetDisposal(models.TransientModel):
    _name = 'jakh.fixed.asset.disposal'
    _description = 'Dispose of a fixed asset'

    asset_id = fields.Many2one('jakh.fixed.asset', string='Asset', required=True)
    company_id = fields.Many2one(related='asset_id.company_id')
    currency_id = fields.Many2one(related='asset_id.currency_id')
    date = fields.Date(string='Disposal date', required=True, default=fields.Date.context_today)
    proceeds = fields.Monetary(string='Sale proceeds')
    proceeds_account_id = fields.Many2one('account.account', string='Proceeds account', check_company=True)
    gain_account_id = fields.Many2one('account.account', string='Gain account', check_company=True)
    loss_account_id = fields.Many2one('account.account', string='Loss account', check_company=True)
    reason = fields.Text(string='Reason', required=True)

    @api.onchange('asset_id')
    def _onchange_asset_accounts(self):
        """Start from the accounts of the company's last disposal. The first one is chosen by Finance."""
        for disposal in self:
            past = self.env['jakh.fixed.asset'].search([
                ('company_id', '=', disposal.asset_id.company_id.id), ('state', '=', 'disposed'), ('disposal_move_id.state', '=', 'posted')],
                order='id desc', limit=50).disposal_move_id.sorted('id', reverse=True).line_ids.account_id
            for name, kinds in (('gain_account_id', ('income', 'income_other')),
                                ('loss_account_id', ('expense', 'expense_depreciation', 'expense_other'))):
                disposal[name] = disposal[name] or past.filtered(lambda account: account.account_type in kinds)[:1]

    def action_prepare(self):
        self.ensure_one()
        move = self.asset_id._jakh_prepare_disposal(self)
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': move.id, 'view_mode': 'form', 'views': [(False, 'form')]}


class AccountMove(models.Model):
    _inherit = 'account.move'

    jakh_asset_id = fields.Many2one('jakh.fixed.asset', string='Fixed asset', readonly=True, copy=False,
                                    index='btree_not_null', ondelete='restrict')

    @api.model_create_multi
    def create(self, vals_list):
        if any(vals.get('jakh_asset_id') for vals in vals_list) and self.env.context.get('_jakh_asset_flow') is not _ASSET_FLOW:
            raise AccessError(self.env._('Asset entries are prepared from the fixed asset register.'))
        return super().create(vals_list)

    def write(self, values):
        if 'jakh_asset_id' in values and self.env.context.get('_jakh_asset_flow') is not _ASSET_FLOW:
            raise AccessError(self.env._('A journal entry keeps the fixed asset it was prepared for.'))
        return super().write(values)

    def _post(self, soft=True):
        # Whoever posts may not read the register; the checks and the closing are the register's own.
        for move in self.filtered('jakh_asset_id'):
            move.jakh_asset_id.sudo()._jakh_check_posting(move)
        posted = super()._post(soft=soft)
        posted.filtered('jakh_asset_id').jakh_asset_id.sudo()._jakh_after_posting()
        return posted


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'

    jakh_asset_ids = fields.One2many('jakh.fixed.asset', 'equipment_id', string='Fixed assets',
                                     groups='maintenance.group_equipment_manager,jakh_core.group_financial')
    jakh_asset_id = fields.Many2one('jakh.fixed.asset', string='Fixed asset', compute='_compute_jakh_asset', compute_sudo=True,
                                    groups='maintenance.group_equipment_manager,jakh_core.group_financial')
    jakh_book_value = fields.Monetary(string='Net book value', compute='_compute_jakh_asset', compute_sudo=True,
                                      currency_field='jakh_currency_id',
                                      groups='maintenance.group_equipment_manager,jakh_core.group_financial')

    @api.depends('jakh_asset_ids.book_value')
    def _compute_jakh_asset(self):
        for equipment in self:
            asset = equipment.jakh_asset_ids[:1]
            equipment.jakh_asset_id = asset
            equipment.jakh_book_value = asset.book_value

    def action_jakh_asset(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.fixed.asset', 'res_id': self.jakh_asset_id.id, 'view_mode': 'form', 'views': [(False, 'form')]}
