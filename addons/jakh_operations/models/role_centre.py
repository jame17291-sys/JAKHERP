"""Financial Controller role centre: contracting finance KPIs, reminders and reports.

Every figure is read with the user's own permissions (no sudo), for the active
company only and in its currency. Flow KPIs compare month to date with the same
days of the previous month; balance KPIs are as of today.
"""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

FINANCIAL = 'jakh_core.group_financial'
POSTED_OPEN = [('state', '=', 'posted'), ('payment_state', 'in', ['not_paid', 'partial'])]
CUSTOMER = ('out_invoice', 'out_refund')
SUPPLIER = ('in_invoice', 'in_refund')


class Dashboard(models.AbstractModel):
    _inherit = 'jakh.dashboard'

    @api.model
    def _jakh_periods(self):
        today = fields.Date.context_today(self)
        start = today.replace(day=1)
        previous_start = start - relativedelta(months=1)
        previous_end = min(previous_start + relativedelta(day=today.day), start - relativedelta(days=1))
        return today, (start, today), (previous_start, previous_end)

    @api.model
    def _jakh_readable(self, model, *field_names):
        if model not in self.env:
            return False
        Model = self.env[model]
        return Model.has_access('read') and all(Model._has_field_access(Model._fields[name], 'read') for name in field_names)

    @api.model
    def _jakh_total(self, model, domain, field, sign=1):
        [(total,)] = self.env[model]._read_group(domain, aggregates=['%s:sum' % field])
        return (sign * (total or 0.0)) or 0.0  # never a negative zero

    @api.model
    def _jakh_trend(self, model, domain, date_field, field, sign=1):
        """Six calendar months ending with the current one, oldest first."""
        today = fields.Date.context_today(self)
        first = today.replace(day=1) - relativedelta(months=5)
        rows = dict(self.env[model]._read_group(domain + [(date_field, '>=', fields.Date.to_string(first)), (date_field, '<=', fields.Date.to_string(today))],
                                                groupby=['%s:month' % date_field], aggregates=['%s:sum' % field]))
        months = [first + relativedelta(months=index) for index in range(6)]
        return [{'month': month.strftime('%Y-%m'), 'value': (sign * (rows.get(month) or 0.0)) or 0.0} for month in months]

    @api.model
    def _jakh_flow(self, key, label, model, domain, date_field, field, action, sign=1):
        day = fields.Date.to_string
        _today, (start, end), (previous_start, previous_end) = self._jakh_periods()
        period = [(date_field, '>=', day(start)), (date_field, '<=', day(end))]
        current = self._jakh_total(model, domain + period, field, sign)
        previous = self._jakh_total(model, domain + [(date_field, '>=', day(previous_start)), (date_field, '<=', day(previous_end))], field, sign)
        return {'key': key, 'label': label, 'kind': 'flow', 'value': current, 'previous': previous,
                'change_percent': round((current - previous) / abs(previous) * 100, 1) if previous else None,
                'trend': self._jakh_trend(model, domain, date_field, field, sign),
                'action': action, 'domain': domain + period}

    @api.model
    def _jakh_role_centre_finance(self):
        company = self.env.company
        if not self.env.user.has_group(FINANCIAL):
            return False
        today, (start, _end), (previous_start, previous_end) = self._jakh_periods()
        scope = [('company_id', '=', company.id)]
        overdue_before = fields.Date.to_string(today)
        kpis = []
        if self._jakh_readable('jakh.payment.certificate', 'period_gross'):
            kpis.append(self._jakh_flow(
                'certified', self.env._('Certified this month'), 'jakh.payment.certificate',
                scope + [('state', 'in', ['approved', 'invoiced'])], 'date', 'period_gross',
                'jakh_operations.action_payment_certificates'))
        if self._jakh_readable('account.move', 'amount_untaxed_signed'):
            moves = scope + [('state', '=', 'posted')]
            kpis.append(self._jakh_flow(
                'invoiced', self.env._('Invoiced revenue (before tax)'), 'account.move',
                moves + [('move_type', 'in', CUSTOMER)], 'invoice_date', 'amount_untaxed_signed',
                'account.action_move_out_invoice_type'))
            kpis.append(self._jakh_flow(
                'cost', self.env._('Supplier costs posted (before tax)'), 'account.move',
                moves + [('move_type', 'in', SUPPLIER)], 'invoice_date', 'amount_untaxed_signed',
                'account.action_move_in_invoice_type', sign=-1))
        if self._jakh_readable('account.move', 'amount_residual_signed'):
            for key, label, types, sign, action in (
                    ('receivable', self.env._('Customers owe'), CUSTOMER, 1, 'account.action_move_out_invoice_type'),
                    ('payable', self.env._('Owed to suppliers'), SUPPLIER, -1, 'account.action_move_in_invoice_type')):
                domain = scope + POSTED_OPEN + [('move_type', 'in', types)]
                overdue = domain + [('invoice_date_due', '<', overdue_before)]
                kpis.append({'key': key, 'label': label, 'kind': 'balance', 'action': action, 'domain': domain,
                             'value': self._jakh_total('account.move', domain, 'amount_residual_signed', sign),
                             'overdue': self._jakh_total('account.move', overdue, 'amount_residual_signed', sign),
                             'overdue_domain': overdue})
        if self._jakh_readable('jakh.project.contract', 'retention_held'):
            contracts = self.env['jakh.project.contract'].search(scope + [('state', '=', 'active')])
            kpis.append({'key': 'retention', 'label': self.env._('Retention held by clients'), 'kind': 'balance',
                         'value': sum(contracts.mapped('retention_held')), 'action': 'jakh_operations.action_project_contracts',
                         'domain': [('id', 'in', contracts.ids)]})
        if self._jakh_readable('account.move.line', 'balance'):
            cash = scope + [('account_id.account_type', '=', 'asset_cash'), ('parent_state', '=', 'posted')]
            kpis.append({'key': 'cash', 'label': self.env._('Cash and bank'), 'kind': 'balance',
                         'value': self._jakh_total('account.move.line', cash, 'balance'),
                         'action': 'account.action_account_moves_all', 'domain': cash})
        reminders = []
        for label, model, domain, action in (
                (self.env._('Certificates waiting for approval'), 'jakh.payment.certificate', [('state', '=', 'submitted')], 'jakh_operations.action_payment_certificates'),
                (self.env._('Approved certificates not yet invoiced'), 'jakh.payment.certificate', [('state', '=', 'approved')], 'jakh_operations.action_payment_certificates'),
                (self.env._('Draft customer invoices to post'), 'account.move', [('state', '=', 'draft'), ('move_type', 'in', CUSTOMER)], 'account.action_move_out_invoice_type'),
                (self.env._('Supplier bills to review'), 'account.move', [('state', '=', 'draft'), ('move_type', 'in', SUPPLIER)], 'account.action_move_in_invoice_type'),
                (self.env._('Unposted journal entries'), 'account.move', [('state', '=', 'draft'), ('move_type', '=', 'entry')], 'account.action_move_journal_line'),
                (self.env._('Overdue customer invoices'), 'account.move', POSTED_OPEN + [('move_type', '=', 'out_invoice'), ('invoice_date_due', '<', overdue_before)], 'account.action_move_out_invoice_type'),
                (self.env._('Overdue supplier bills'), 'account.move', POSTED_OPEN + [('move_type', '=', 'in_invoice'), ('invoice_date_due', '<', overdue_before)], 'account.action_move_in_invoice_type'),
                (self.env._('Retention releases waiting for approval'), 'jakh.contract.cash.document', [('kind', '=', 'retention'), ('state', '=', 'submitted')], 'jakh_operations.action_contract_cash_documents'),
                (self.env._('Open project cost alerts'), 'jakh.project.threshold.alert', [('state', 'in', ['open', 'escalated'])], 'jakh_operations.action_project_threshold_alerts')):
            if not self._jakh_readable(model) or not self.env.ref(action, raise_if_not_found=False):
                continue
            domain = scope + domain
            reminders.append({'label': label, 'count': self.env[model].search_count(domain), 'action': action, 'domain': domain})
        reports = [{'label': label, 'action': action} for label, action in (
            (self.env._('Cash flow forecast'), 'jakh_operations.action_cashflow_report'),
            (self.env._('Construction control report'), 'jakh_operations.action_construction_reports'),
            (self.env._('Unbilled work'), 'jakh_operations.action_unbilled_reports'),
            (self.env._('Final accounts'), 'jakh_operations.action_project_final_accounts'),
            (self.env._('Advances and retention releases'), 'jakh_operations.action_contract_cash_documents'),
            (self.env._('Journal entries'), 'account.action_move_journal_line'))
            if self.env.ref(action, raise_if_not_found=False)]
        return {
            'company': company.name, 'currency': company.currency_id.name,
            'period': {'start': fields.Date.to_string(start), 'end': fields.Date.to_string(today),
                       'previous_start': fields.Date.to_string(previous_start), 'previous_end': fields.Date.to_string(previous_end)},
            'kpis': kpis, 'reminders': reminders, 'reports': reports,
            'notice': self.env._('Active company only, in its currency. Month-to-date figures are compared with the same days of the previous month. Balances are as of today and include only posted documents.'),
        }
