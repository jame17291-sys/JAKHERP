"""Native employee claims feed construction actuals only through posted journals."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_operations.models.procurement import require_role, lock_records


class Expense(models.Model):
    _inherit = 'hr.expense'

    jakh_wbs_id = fields.Many2one('jakh.wbs', string='Project WBS', check_company=True, tracking=True, copy=False,
                                  domain="[('company_id', '=', company_id), ('state', '=', 'released')]")
    jakh_project_id = fields.Many2one(related='jakh_wbs_id.project_id', string='Project', store=True)

    def _jakh_check_project_claim(self):
        for claim in self.filtered('jakh_wbs_id'):
            wbs = claim.jakh_wbs_id
            wbs.check_access('read'); wbs.project_id.check_access('read')
            if claim.company_id not in self.env.companies or wbs.company_id != claim.company_id:
                raise AccessError(self.env._('The expense and its WBS must belong to the selected company.'))
            wbs.project_id._jakh_assert_open()
            if wbs.state != 'released' or wbs.jakh_is_summary:
                raise ValidationError(self.env._('Charge expenses to a released, non-summary WBS line.'))
            if claim.existing_bill_id or claim.has_existing_bill:
                raise ValidationError(self.env._('Project expenses cannot reuse an existing bill. Use its original project-cost workflow.'))

    @api.constrains('jakh_wbs_id', 'company_id', 'existing_bill_id', 'has_existing_bill')
    def _check_jakh_project_claim(self):
        self._jakh_check_project_claim()

    def write(self, values):
        target_fields = {'jakh_wbs_id', 'company_id', 'employee_id', 'date', 'product_id', 'quantity',
                         'price_unit', 'total_amount_currency', 'currency_id', 'tax_ids', 'account_id', 'analytic_distribution'}
        if set(values) & target_fields:
            for claim in self.filtered(lambda row: row.jakh_wbs_id or values.get('jakh_wbs_id')):
                posted = self.env['account.move.line'].sudo().search_count([
                    ('expense_id', '=', claim.id), ('move_id.state', '=', 'posted'),
                    ('account_id.account_type', 'in', ['expense', 'expense_direct_cost', 'expense_depreciation'])])
                if claim.approval_state == 'approved' or posted:
                    raise UserError(self.env._('An approved expense keeps its cost details. Use the native correction and review workflow.'))
        return super().write(values)

    def unlink(self):
        for claim in self.filtered('jakh_wbs_id'):
            if self.env['account.move.line'].sudo().search_count([('expense_id', '=', claim.id), ('move_id.state', '=', 'posted')]):
                raise UserError(self.env._('Posted project expense evidence is retained, including after a credit.'))
        return super().unlink()

    def action_submit(self):
        self._jakh_check_project_claim()
        for claim in self.filtered('jakh_wbs_id'):
            if claim.total_amount_currency <= 0:
                raise UserError(self.env._('Submit a positive project expense. Correct an earlier posted claim with a native credit.'))
            if not claim.attachment_ids:
                raise UserError(self.env._('Attach the receipt before submitting a project expense.'))
        return super().action_submit()

    def _can_be_autovalidated(self):
        """Nobody approves their own claim (29 December 2026). Without an approver the claim used to approve itself, and stopped
        with an access error when no expense journal was set. It now waits for the people who review all expenses."""
        self.ensure_one()
        return False

    def _do_approve(self):
        self._jakh_check_project_claim()
        for claim in self.filtered('jakh_wbs_id'):
            if claim.employee_id.user_id == self.env.user:
                raise AccessError(self.env._('Another approver must review your project expense.'))
            if claim.total_amount_currency <= 0:
                raise UserError(self.env._('Submit a positive project expense. Correct an earlier posted claim with a native credit.'))
            if not claim.attachment_ids:
                raise UserError(self.env._('A project expense needs its supporting receipt.'))
        return super()._do_approve()

    def _prepare_move_lines_vals(self):
        self._jakh_check_project_claim()
        values = super()._prepare_move_lines_vals()
        if self.jakh_wbs_id:
            account = self.jakh_project_id.account_id
            if not account:
                raise UserError(self.env._('Set the project analytic account before approving its expense.'))
            values['analytic_distribution'] = {str(account.id): 100}
        return values


class ExpenseCostMove(models.Model):
    _inherit = 'account.move'

    def _jakh_project_expense_lines(self):
        return self.line_ids.filtered(lambda line: line.expense_id.jakh_wbs_id and
            line.account_id.account_type in ('expense', 'expense_direct_cost', 'expense_depreciation') and not line.tax_line_id)

    def _post(self, soft=True):
        lines = self._jakh_project_expense_lines()
        if lines:
            require_role(self.env, ['group_manager', 'group_finance'])
            lines.expense_id._jakh_check_project_claim()
            for move in self:
                for claim in move._jakh_project_expense_lines().expense_id:
                    if not move.reversed_entry_id:
                        if claim.approval_state != 'approved' or claim.account_move_id != move:
                            raise UserError(self.env._('Post project expenses from their approved native claim.'))
                        amount = sum(move._jakh_project_expense_lines().filtered(lambda line: line.expense_id == claim).mapped('balance'))
                        if not move.company_id.currency_id.is_zero(amount - claim.untaxed_amount):
                            raise ValidationError(self.env._('The posted project expense must match the approved untaxed claim amount.'))
        if lines and self.reversed_entry_id:
            lock_records(self.reversed_entry_id, touch=True)
        result = super()._post(soft=soft)
        Entry = self.env['jakh.project.control.entry']
        for line in self._jakh_project_expense_lines().filtered(lambda item: item.move_id.state == 'posted'):
            claim = line.expense_id
            if line.company_id != claim.company_id:
                raise ValidationError(self.env._('The expense journal must match the claim company.'))
            original = Entry.search([('account_move_line_id.move_id', '=', line.move_id.reversed_entry_id.id),
                                     ('source_model', '=', 'account.move.line'),
                                     ('account_move_line_id.expense_id', '=', claim.id),
                                     ('entry_type', '=', 'actual_cost')]) if line.move_id.reversed_entry_id else Entry.browse()
            if line.move_id.reversed_entry_id and len(original) != 1:
                raise UserError(self.env._('Reverse the original posted expense cost with a traceable native credit.'))
            if original:
                credits = Entry.search([('account_move_line_id.move_id.reversed_entry_id', '=', line.move_id.reversed_entry_id.id),
                    ('account_move_line_id.expense_id', '=', claim.id), ('entry_type', '=', 'actual_cost'),
                    ('account_move_line_id', '!=', line.id)])
                remaining = original.amount + sum(credits.mapped('amount'))
                if original.amount <= 0 or line.balance >= 0 or line.company_id.currency_id.compare_amounts(-line.balance, remaining) > 0:
                    raise UserError(self.env._('Credit no more than the remaining posted cost of the original project expense.'))
            fact = Entry._record(name=line.move_id.name, company=line.company_id, project=claim.jakh_project_id,
                wbs=claim.jakh_wbs_id, entry_type='actual_cost', amount=line.balance,
                source_model=line._name, source_id=line.id, source_key='account.move.line:%s:employee_expense' % line.id,
                entry_date=line.date, quantity=-line.quantity if line.balance < 0 else line.quantity,
                cost_type=None if original else 'preliminaries' if claim.jakh_wbs_id.jakh_is_prelims else 'other', notes=claim.name,
                reverses=original.source_key if original else None)
            fact._attach_posting(line)
        return result

    def write(self, values):
        if set(values) & {'company_id', 'journal_id', 'date', 'currency_id', 'move_type', 'partner_id', 'line_ids', 'state'}:
            if self.filtered(lambda move: move.state == 'posted')._jakh_project_expense_lines():
                raise UserError(self.env._('Use a native credit to correct a posted project expense.'))
        return super().write(values)

    def button_draft(self):
        if self.filtered(lambda move: move.state == 'posted')._jakh_project_expense_lines():
            raise UserError(self.env._('Use a native credit to correct a posted project expense.'))
        return super().button_draft()

    def button_cancel(self):
        if self.filtered(lambda move: move.state == 'posted')._jakh_project_expense_lines():
            raise UserError(self.env._('Use a native credit to correct a posted project expense.'))
        return super().button_cancel()


class ExpenseCostLine(models.Model):
    _inherit = 'account.move.line'

    @api.model_create_multi
    def create(self, vals_list):
        for values in vals_list:
            move = self.env['account.move'].browse(values.get('move_id') or self.env.context.get('default_move_id')).exists()
            if move.state == 'posted' and (values.get('expense_id') or move._jakh_project_expense_lines()):
                raise AccessError(self.env._('Use a native credit to correct a posted project expense.'))
        return super().create(vals_list)

    def write(self, values):
        protected = {'expense_id', 'move_id', 'account_id', 'debit', 'credit', 'balance', 'amount_currency',
                     'currency_id', 'tax_ids', 'quantity', 'price_unit', 'discount', 'analytic_distribution', 'date'}
        if set(values) & protected:
            moves = self.move_id
            if values.get('move_id'): moves |= self.env['account.move'].browse(values['move_id'])
            if moves.filtered(lambda move: move.state == 'posted')._jakh_project_expense_lines():
                raise AccessError(self.env._('Use a native credit to correct a posted project expense.'))
            if values.get('expense_id') and moves.filtered(lambda move: move.state == 'posted'):
                raise AccessError(self.env._('Use a native credit to correct a posted project expense.'))
        return super().write(values)

    def unlink(self):
        if self.move_id.filtered(lambda move: move.state == 'posted')._jakh_project_expense_lines():
            raise AccessError(self.env._('Use a native credit to correct a posted project expense.'))
        return super().unlink()
