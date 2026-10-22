"""Role centres, finance families: Financial Controller, CFO and accounting staff.

Shared contracting helpers live here too. Every figure is read with the user's
own permissions (no sudo), for the active company only and in its currency.
Flow KPIs compare the period to date with the same span of the previous
period; balance KPIs are as of today. Generic helpers (periods, totals, trends,
gauges, reminders) are in jakh_core/models/dashboard.py.
"""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

FINANCIAL = 'jakh_core.group_financial'
POSTED_OPEN = [('state', '=', 'posted'), ('payment_state', 'in', ['not_paid', 'partial'])]
CUSTOMER = ('out_invoice', 'out_refund')
SUPPLIER = ('in_invoice', 'in_refund')
PAID = ['paid', 'reconciled']
CONTROL = 'jakh.project.control.entry'
PROGRESS = 'jakh.project.schedule.progress'


class Dashboard(models.AbstractModel):
    _inherit = 'jakh.dashboard'

    # ------------------------------------------------------------ shared helpers

    @api.model
    def _jakh_scope(self):
        return [('company_id', '=', self.env.company.id)]

    @api.model
    def _jakh_today(self):
        return fields.Date.to_string(fields.Date.context_today(self))

    @api.model
    def _jakh_control_flow(self, key, label, entry_type, period, sign=1):
        """Project control facts (certified, billed, cost, EV...) for active projects."""
        if not self._jakh_readable(CONTROL, 'amount'):
            return None
        domain = self._jakh_scope() + [('entry_type', '=', entry_type), ('project_id.active', '=', True)]
        return self._jakh_flow(key, label, CONTROL, domain, 'date', 'amount',
                               'jakh_operations.action_control_entries', period, sign)

    @api.model
    def _jakh_control_total(self, entry_type):
        if not self._jakh_readable(CONTROL, 'amount'):
            return None
        return self._jakh_total(CONTROL, self._jakh_scope() + [
            ('entry_type', '=', entry_type), ('project_id.active', '=', True), ('date', '<=', self._jakh_today())], 'amount')

    @api.model
    def _jakh_progress_at(self):
        """A function day -> (planned value, earned value) for active projects.

        Accepted schedule progress values are cumulative status observations (as P6
        reports them): on any day each WBS counts with its latest observation, as the
        project control report reads them, never a sum of observations. None without
        read access to the values.
        """
        if not self._jakh_readable(PROGRESS, 'planned_value', 'earned_value'):
            return None
        rows = self.env[PROGRESS].search_fetch(
            self._jakh_scope() + [('state', '=', 'accepted'), ('project_id.active', '=', True),
                                  ('as_of_date', '<=', self._jakh_today())],
            ['wbs_id', 'as_of_date', 'planned_value', 'earned_value'], order='as_of_date, id')
        facts = [(row.as_of_date, row.wbs_id.id, row.planned_value, row.earned_value) for row in rows]

        def at(day):
            latest = {}
            for as_of, wbs, planned, earned in facts:
                if as_of > day:
                    break
                latest[wbs] = (planned, earned)
            return sum(value[0] for value in latest.values()), sum(value[1] for value in latest.values())
        return at

    @api.model
    def _jakh_progress_flow(self, key, label, index, period):
        """Planned (index 0) or earned (index 1) value gained in the period: the change in the cumulative value."""
        at = self._jakh_progress_at()
        if at is None:
            return None
        today, (start, end), (previous_start, previous_end) = self._jakh_periods(period)

        def gain(first, last):
            return at(last)[index] - at(first - relativedelta(days=1))[index]
        current, previous = gain(start, end), gain(previous_start, previous_end)
        months = 6 if period == 'month' else 12
        first = today.replace(day=1) - relativedelta(months=months - 1)
        trend = []
        for offset in range(months):
            month = first + relativedelta(months=offset)
            trend.append({'month': month.strftime('%Y-%m'), 'value': gain(month, min(month + relativedelta(months=1, days=-1), today))})
        return {'key': key, 'label': label, 'kind': 'flow', 'unit': 'currency', 'value': current, 'previous': previous,
                'change_percent': round((current - previous) / abs(previous) * 100, 1) if previous else None, 'trend': trend,
                'action': 'jakh_operations.action_schedule_progress',
                'domain': self._jakh_scope() + [('state', '=', 'accepted'), ('as_of_date', '>=', fields.Date.to_string(start)),
                                                ('as_of_date', '<=', fields.Date.to_string(end))]}

    @api.model
    def _jakh_performance_gauges(self):
        """Portfolio cost and schedule performance: cumulative earned value against posted cost and planned value."""
        actual, at = self._jakh_control_total('actual_cost'), self._jakh_progress_at()
        if actual is None or at is None:
            return []
        planned, earned = at(fields.Date.context_today(self))
        action, domain = 'jakh_operations.action_control_entries', self._jakh_scope() + [('entry_type', 'in', ['earned_value', 'actual_cost', 'planned_value'])]
        return [self._jakh_gauge('cpi', self.env._('Cost performance (CPI)'), earned / actual if actual else None, 1.0, 2.0, 'index', 'high', action, domain),
                self._jakh_gauge('spi', self.env._('Schedule performance (SPI)'), earned / planned if planned else None, 1.0, 2.0, 'index', 'high', action, domain)]

    @api.model
    def _jakh_monthly_series(self, rows, period, cumulative=False):
        """rows: [(label, model, domain, date_field, field, sign)] -> chart series by month."""
        months = 6 if period == 'month' else 12
        series = []
        for label, model, domain, date_field, field, sign in rows:
            points = self._jakh_trend(model, domain, date_field, field, sign, months)
            if cumulative:
                first = points[0]['month'] + '-01'
                running = self._jakh_total(model, domain + [(date_field, '<', first)], field, sign)
                for point in points:
                    running += point['value']
                    point['value'] = running
            series.append({'label': label, 'points': [{'label': point['month'], 'value': point['value']} for point in points]})
        return series

    @api.model
    def _jakh_open_moves(self, types, sign):
        domain = self._jakh_scope() + POSTED_OPEN + [('move_type', 'in', types)]
        return domain, self._jakh_total('account.move', domain, 'amount_residual_signed', sign)

    @api.model
    def _jakh_open_balance_kpi(self, key, label, types, sign, action):
        domain, value = self._jakh_open_moves(types, sign)
        overdue = domain + [('invoice_date_due', '<', self._jakh_today())]
        return {'key': key, 'label': label, 'kind': 'balance', 'unit': 'currency', 'action': action, 'domain': domain,
                'value': value, 'overdue': self._jakh_total('account.move', overdue, 'amount_residual_signed', sign),
                'overdue_domain': overdue}

    @api.model
    def _jakh_aging_chart(self, label, types, sign):
        """Open documents by days past due: not due, 1-30, 31-60, 61-90, over 90."""
        today = fields.Date.context_today(self)
        domain, _total = self._jakh_open_moves(types, sign)
        day = lambda days: fields.Date.to_string(today - relativedelta(days=days))
        buckets = [(self.env._('Not due'), [('invoice_date_due', '>=', day(0))]),
                   (self.env._('1–30 days'), [('invoice_date_due', '<', day(0)), ('invoice_date_due', '>=', day(30))]),
                   (self.env._('31–60 days'), [('invoice_date_due', '<', day(30)), ('invoice_date_due', '>=', day(60))]),
                   (self.env._('61–90 days'), [('invoice_date_due', '<', day(60)), ('invoice_date_due', '>=', day(90))]),
                   (self.env._('Over 90 days'), [('invoice_date_due', '<', day(90))])]
        points = [{'label': name, 'value': self._jakh_total('account.move', domain + extra, 'amount_residual_signed', sign)}
                  for name, extra in buckets]
        return {'key': 'aging', 'label': label, 'kind': 'bars', 'unit': 'currency', 'series': [{'label': label, 'points': points}]}

    @api.model
    def _jakh_cash_projection(self, weeks=13):
        """Cash today plus open customer receipts less open supplier payments, by due week."""
        if not (self._jakh_readable('account.move.line', 'balance') and self._jakh_readable('account.move', 'amount_residual_signed')):
            return False
        scope = self._jakh_scope()
        balance = self._jakh_total('account.move.line', scope + [('account_id.account_type', '=', 'asset_cash'),
                                                                ('parent_state', '=', 'posted')], 'balance')
        today = fields.Date.context_today(self)
        receipts, _total = self._jakh_open_moves(CUSTOMER, 1)
        payments, _total = self._jakh_open_moves(SUPPLIER, -1)
        points = []
        for week in range(weeks):
            end = fields.Date.to_string(today + relativedelta(days=7 * (week + 1)))
            # Overdue items count in the first week; nothing is assumed beyond the documents.
            window = [('invoice_date_due', '<', end)] if week == 0 else [
                ('invoice_date_due', '>=', fields.Date.to_string(today + relativedelta(days=7 * week))), ('invoice_date_due', '<', end)]
            balance += (self._jakh_total('account.move', receipts + window, 'amount_residual_signed')
                        - self._jakh_total('account.move', payments + window, 'amount_residual_signed', -1))
            points.append({'label': fields.Date.to_string(today + relativedelta(days=7 * week)), 'value': balance or 0.0})
        return {'key': 'cash_projection', 'label': self.env._('13-week cash projection'), 'kind': 'line', 'unit': 'currency',
                'series': [{'label': self.env._('Projected cash balance'), 'points': points}],
                'note': self.env._('Cash and bank today plus open customer invoices less open supplier bills by due date. Overdue items fall in the first week.')}

    @api.model
    def _jakh_cash_kpi(self):
        cash = self._jakh_scope() + [('account_id.account_type', '=', 'asset_cash'), ('parent_state', '=', 'posted')]
        return self._jakh_balance('cash', self.env._('Cash and bank'), 'account.move.line', cash, 'balance',
                                  'account.action_account_moves_all')

    @api.model
    def _jakh_retention_kpi(self):
        if not self._jakh_readable('jakh.project.contract', 'retention_held'):
            return None
        contracts = self.env['jakh.project.contract'].search(self._jakh_scope() + [('state', '=', 'active')])
        return {'key': 'retention', 'label': self.env._('Retention held by clients'), 'kind': 'balance', 'unit': 'currency',
                'value': sum(contracts.mapped('retention_held')), 'action': 'jakh_operations.action_project_contracts',
                'domain': [('id', 'in', contracts.ids)]}

    @api.model
    def _jakh_guarantee_kpi(self):
        """Live bank guarantees and bonds issued for the company (when the register is installed)."""
        if not self._jakh_readable('jakh.bank.guarantee', 'amount'):
            return None
        domain = self._jakh_scope() + [('state', '=', 'active')]
        return self._jakh_balance('guarantees', self.env._('Live guarantees and bonds'), 'jakh.bank.guarantee', domain,
                                  'amount', 'jakh_operations.action_bank_guarantees')

    @api.model
    def _jakh_ratio(self, numerator, denominator):
        return numerator / denominator if denominator else None

    @api.model
    def _jakh_period_sum(self, model, domain, date_field, field, period, sign=1):
        day = fields.Date.to_string
        _today, (start, end), _previous = self._jakh_periods(period)
        return self._jakh_total(model, domain + [(date_field, '>=', day(start)), (date_field, '<=', day(end))], field, sign)

    # Common reminder rows, reused by several families.
    @api.model
    def _jakh_finance_rows(self):
        today = self._jakh_today()
        in_week = fields.Date.to_string(fields.Date.context_today(self) + relativedelta(days=7))
        in_month = fields.Date.to_string(fields.Date.context_today(self) + relativedelta(days=30))
        return {
            'certificates_submitted': (self.env._('Certificates waiting for approval'), 'jakh.payment.certificate', [('state', '=', 'submitted')], 'jakh_operations.action_payment_certificates'),
            'certificates_approved': (self.env._('Approved certificates not yet invoiced'), 'jakh.payment.certificate', [('state', '=', 'approved')], 'jakh_operations.action_payment_certificates'),
            'invoices_draft': (self.env._('Draft customer invoices to post'), 'account.move', [('state', '=', 'draft'), ('move_type', 'in', CUSTOMER)], 'account.action_move_out_invoice_type'),
            'bills_draft': (self.env._('Supplier bills to review'), 'account.move', [('state', '=', 'draft'), ('move_type', 'in', SUPPLIER)], 'account.action_move_in_invoice_type'),
            'entries_draft': (self.env._('Unposted journal entries'), 'account.move', [('state', '=', 'draft'), ('move_type', '=', 'entry')], 'account.action_move_journal_line'),
            'invoices_overdue': (self.env._('Overdue customer invoices'), 'account.move', POSTED_OPEN + [('move_type', '=', 'out_invoice'), ('invoice_date_due', '<', today)], 'account.action_move_out_invoice_type'),
            'bills_overdue': (self.env._('Overdue supplier bills'), 'account.move', POSTED_OPEN + [('move_type', '=', 'in_invoice'), ('invoice_date_due', '<', today)], 'account.action_move_in_invoice_type'),
            'bills_due_week': (self.env._('Supplier bills due within 7 days'), 'account.move', POSTED_OPEN + [('move_type', '=', 'in_invoice'), ('invoice_date_due', '>=', today), ('invoice_date_due', '<=', in_week)], 'account.action_move_in_invoice_type'),
            'bank_unreconciled': (self.env._('Bank lines to reconcile'), 'account.bank.statement.line', [('is_reconciled', '=', False)], 'account.action_bank_statement_tree'),
            'retention_releases': (self.env._('Retention releases waiting for approval'), 'jakh.contract.cash.document', [('kind', '=', 'retention'), ('state', '=', 'submitted')], 'jakh_operations.action_contract_cash_documents'),
            'cost_alerts': (self.env._('Open project cost alerts'), 'jakh.project.threshold.alert', [('state', 'in', ['open', 'escalated'])], 'jakh_operations.action_project_threshold_alerts'),
            'subcontract_unbilled': (self.env._('Approved subcontract certificates to bill'), 'jakh.subcontract.payment.certificate', [('state', '=', 'approved')], 'jakh_operations.action_subcontract_payment_certificates'),
            'budget_revisions': (self.env._('Budget revisions waiting for approval'), 'jakh.project.budget.revision', [('state', '=', 'submitted')], 'jakh_operations.action_budget_revisions'),
            'forecasts': (self.env._('Cost forecasts waiting for approval'), 'jakh.project.forecast', [('state', '=', 'submitted')], 'jakh_operations.action_forecasts'),
            'final_accounts': (self.env._('Final accounts waiting for approval'), 'jakh.project.final.account', [('state', '=', 'submitted')], 'jakh_operations.action_project_final_accounts'),
            'actual_feeds': (self.env._('Labour and plant actuals to accept'), 'jakh.project.actual.feed', [('state', '=', 'submitted')], 'jakh_operations.action_actual_feeds'),
            'guarantees_expiring': (self.env._('Guarantees expiring within 30 days'), 'jakh.bank.guarantee', [('state', '=', 'active'), ('expiry_date', '<=', in_month)], 'jakh_operations.action_bank_guarantees'),
        }

    @api.model
    def _jakh_pick(self, keys):
        rows = self._jakh_finance_rows()
        return [rows[key] for key in keys]

    # ------------------------------------------------------------ finance families

    @api.model
    def _jakh_invoicing_kpis(self, period):
        if not self._jakh_readable('account.move', 'amount_untaxed_signed'):
            return []
        moves = self._jakh_scope() + [('state', '=', 'posted')]
        return [self._jakh_flow('invoiced', self.env._('Invoiced revenue (before tax)'), 'account.move',
                                moves + [('move_type', 'in', CUSTOMER)], 'invoice_date', 'amount_untaxed_signed',
                                'account.action_move_out_invoice_type', period),
                self._jakh_flow('cost', self.env._('Supplier costs posted (before tax)'), 'account.move',
                                moves + [('move_type', 'in', SUPPLIER)], 'invoice_date', 'amount_untaxed_signed',
                                'account.action_move_in_invoice_type', period, sign=-1)]

    @api.model
    def _jakh_collections_kpi(self, key, label, payment_type, period):
        if not self._jakh_readable('account.payment', 'amount_company_currency_signed'):
            return None
        domain = self._jakh_scope() + [('payment_type', '=', payment_type), ('state', 'in', PAID)]
        return self._jakh_flow(key, label, 'account.payment', domain, 'date', 'amount_company_currency_signed',
                               'account.action_account_payments' if payment_type == 'inbound' else 'account.action_account_payments_payable',
                               period, sign=1 if payment_type == 'inbound' else -1)

    @api.model
    def _jakh_certified_kpi(self, period):
        if not self._jakh_readable('jakh.payment.certificate', 'period_gross'):
            return None
        return self._jakh_flow('certified', self.env._('Certified to clients'), 'jakh.payment.certificate',
                               self._jakh_scope() + [('state', 'in', ['approved', 'invoiced'])], 'date', 'period_gross',
                               'jakh_operations.action_payment_certificates', period)

    @api.model
    def _jakh_overdue_gauge(self, key, label, types, sign, action):
        if not self._jakh_readable('account.move', 'amount_residual_signed'):
            return None
        domain, total = self._jakh_open_moves(types, sign)
        overdue = self._jakh_total('account.move', domain + [('invoice_date_due', '<', self._jakh_today())], 'amount_residual_signed', sign)
        return self._jakh_gauge(key, label, self._jakh_ratio(overdue * 100, total), 20, 100, 'percent', 'low', action, domain)

    @api.model
    def _jakh_role_centre_finance_ops(self, period):
        if not self.env.user.has_group(FINANCIAL):
            return False
        kpis = [self._jakh_certified_kpi(period), *self._jakh_invoicing_kpis(period)]
        if self._jakh_readable('account.move', 'amount_residual_signed'):
            kpis += [self._jakh_open_balance_kpi('receivable', self.env._('Customers owe'), CUSTOMER, 1, 'account.action_move_out_invoice_type'),
                     self._jakh_open_balance_kpi('payable', self.env._('Owed to suppliers'), SUPPLIER, -1, 'account.action_move_in_invoice_type')]
        kpis += [self._jakh_retention_kpi(), self._jakh_guarantee_kpi()]
        if self._jakh_readable('account.move.line', 'balance'):
            kpis.append(self._jakh_cash_kpi())
        kpis = [kpi for kpi in kpis if kpi]
        values = {kpi['key']: kpi['value'] for kpi in kpis}
        gauges = [self._jakh_overdue_gauge('overdue_receivables', self.env._('Overdue share of receivables'), CUSTOMER, 1,
                                           'account.action_move_out_invoice_type')]
        if 'certified' in values and 'invoiced' in values:
            gauges.append(self._jakh_gauge('certified_invoiced', self.env._('Certified work invoiced'),
                                           self._jakh_ratio(values['invoiced'] * 100, values['certified']), 95, 120, 'percent', 'high',
                                           'jakh_operations.action_payment_certificates', self._jakh_scope() + [('state', '=', 'approved')]))
        return {
            'kpis': kpis, 'gauges': [gauge for gauge in gauges if gauge], 'chart': self._jakh_cash_projection(),
            'reminders': self._jakh_reminders(self._jakh_pick([
                'certificates_submitted', 'certificates_approved', 'invoices_draft', 'bills_draft', 'entries_draft',
                'invoices_overdue', 'bills_overdue', 'retention_releases', 'guarantees_expiring', 'cost_alerts']), self._jakh_scope()),
            'reports': self._jakh_reports([
                (self.env._('Cash flow forecast'), 'jakh_operations.action_cashflow_report'),
                (self.env._('Company cash flow'), 'jakh_operations.action_company_cashflow'),
                (self.env._('Construction control report'), 'jakh_operations.action_construction_reports'),
                (self.env._('Unbilled work'), 'jakh_operations.action_unbilled_reports'),
                (self.env._('Final accounts'), 'jakh_operations.action_project_final_accounts'),
                (self.env._('Journal entries'), 'account.action_move_journal_line')]),
            'notice': self.env._('Active company only, in its currency. Period-to-date figures are compared with the same span of the previous period. Balances are as of today and include only posted documents.'),
        }

    @api.model
    def _jakh_role_centre_finance_exec(self, period):
        if not self.env.user.has_group(FINANCIAL):
            return False
        kpis = []
        if self._jakh_readable('account.move.line', 'balance'):
            cash = self._jakh_scope() + [('account_id.account_type', '=', 'asset_cash'), ('parent_state', '=', 'posted')]
            kpis += [self._jakh_cash_kpi(),
                     self._jakh_flow('net_cash', self.env._('Net cash movement'), 'account.move.line', cash, 'date', 'balance',
                                     'account.action_account_moves_all', period)]
        kpis += self._jakh_invoicing_kpis(period)
        if self._jakh_readable('account.move', 'amount_residual_signed'):
            kpis += [self._jakh_open_balance_kpi('receivable', self.env._('Customers owe'), CUSTOMER, 1, 'account.action_move_out_invoice_type'),
                     self._jakh_open_balance_kpi('payable', self.env._('Owed to suppliers'), SUPPLIER, -1, 'account.action_move_in_invoice_type')]
        kpis += [self._jakh_certified_kpi(period), self._jakh_retention_kpi(), self._jakh_guarantee_kpi()]
        kpis = [kpi for kpi in kpis if kpi]
        gauges = []
        if self._jakh_readable('account.move', 'amount_residual_signed'):
            # Days of sales and purchases outstanding over the last 90 days.
            since = fields.Date.to_string(fields.Date.context_today(self) - relativedelta(days=90))
            posted = self._jakh_scope() + [('state', '=', 'posted'), ('invoice_date', '>=', since)]
            sales = self._jakh_total('account.move', posted + [('move_type', 'in', CUSTOMER)], 'amount_total_signed')
            purchases = self._jakh_total('account.move', posted + [('move_type', 'in', SUPPLIER)], 'amount_total_signed', -1)
            receivable = self._jakh_open_moves(CUSTOMER, 1)[1]
            payable = self._jakh_open_moves(SUPPLIER, -1)[1]
            gauges += [self._jakh_gauge('dso', self.env._('Days sales outstanding'), self._jakh_ratio(receivable * 90, sales), 60, 180, 'days', 'low',
                                        'account.action_move_out_invoice_type', self._jakh_open_moves(CUSTOMER, 1)[0]),
                       self._jakh_gauge('dpo', self.env._('Days payables outstanding'), self._jakh_ratio(payable * 90, purchases), 60, 180, 'days', 'high',
                                        'account.action_move_in_invoice_type', self._jakh_open_moves(SUPPLIER, -1)[0]),
                       self._jakh_overdue_gauge('overdue_receivables', self.env._('Overdue share of receivables'), CUSTOMER, 1,
                                                'account.action_move_out_invoice_type')]
        return {
            'kpis': kpis, 'gauges': [gauge for gauge in gauges if gauge], 'chart': self._jakh_cash_projection(),
            'reminders': self._jakh_reminders(self._jakh_pick([
                'invoices_overdue', 'bills_overdue', 'certificates_approved', 'guarantees_expiring', 'retention_releases',
                'budget_revisions', 'final_accounts', 'cost_alerts']), self._jakh_scope()),
            'reports': self._jakh_reports([
                (self.env._('Company cash flow'), 'jakh_operations.action_company_cashflow'),
                (self.env._('Financial statements'), 'jakh_operations.action_financial_report'),
                (self.env._('Cash flow forecast'), 'jakh_operations.action_cashflow_report'),
                (self.env._('Construction control report'), 'jakh_operations.action_construction_reports'),
                (self.env._('Final accounts'), 'jakh_operations.action_project_final_accounts')]),
            'notice': self.env._('Active company only, in its currency. DSO and DPO use open balances against the last 90 days of posted invoices and bills.'),
        }

    @api.model
    def _jakh_role_centre_accounting(self, period):
        code = self.env.user.jakh_access_preset_id.code
        if not self._jakh_readable('account.move', 'amount_residual_signed'):
            return False
        receivables = code != 'ap_clerk'
        payables = code != 'ar_clerk'
        kpis, gauges, chart = [], [], False
        if code == 'project_accountant':
            kpis = [self._jakh_control_flow('actual_cost', self.env._('Project costs posted'), 'actual_cost', period),
                    self._jakh_control_flow('certified', self.env._('Certified revenue'), 'certified_revenue', period),
                    self._jakh_control_flow('billed', self.env._('Billed revenue'), 'billed_revenue', period),
                    self._jakh_control_flow('commitments', self.env._('New commitments'), 'commitment', period)]
            if self._jakh_readable(CONTROL, 'amount'):
                scope = self._jakh_scope() + [('project_id.active', '=', True)]
                chart = {'key': 'cost_billing', 'label': self.env._('Monthly cost and billing'), 'kind': 'bars', 'unit': 'currency',
                         'series': self._jakh_monthly_series([
                             (self.env._('Posted cost'), CONTROL, scope + [('entry_type', '=', 'actual_cost')], 'date', 'amount', 1),
                             (self.env._('Billed revenue'), CONTROL, scope + [('entry_type', '=', 'billed_revenue')], 'date', 'amount', 1)], period)}
            reminder_keys = ['actual_feeds', 'budget_revisions', 'forecasts', 'certificates_approved', 'subcontract_unbilled', 'cost_alerts']
        else:
            kpis = []
            invoicing = self._jakh_invoicing_kpis(period) or [None, None]
            if receivables:
                kpis += [invoicing[0],
                         self._jakh_collections_kpi('collected', self.env._('Collected from customers'), 'inbound', period),
                         self._jakh_open_balance_kpi('receivable', self.env._('Customers owe'), CUSTOMER, 1, 'account.action_move_out_invoice_type')]
                gauges.append(self._jakh_overdue_gauge('overdue_receivables', self.env._('Overdue share of receivables'), CUSTOMER, 1,
                                                       'account.action_move_out_invoice_type'))
            if payables:
                kpis += [invoicing[1],
                         self._jakh_collections_kpi('paid', self.env._('Paid to suppliers'), 'outbound', period),
                         self._jakh_open_balance_kpi('payable', self.env._('Owed to suppliers'), SUPPLIER, -1, 'account.action_move_in_invoice_type')]
                gauges.append(self._jakh_overdue_gauge('overdue_payables', self.env._('Overdue share of payables'), SUPPLIER, -1,
                                                       'account.action_move_in_invoice_type'))
            chart = (self._jakh_aging_chart(self.env._('Receivables by age'), CUSTOMER, 1) if code == 'ar_clerk'
                     else self._jakh_aging_chart(self.env._('Payables by age'), SUPPLIER, -1) if code == 'ap_clerk'
                     else self._jakh_cash_projection())
            reminder_keys = {'ar_clerk': ['certificates_approved', 'invoices_draft', 'invoices_overdue', 'bank_unreconciled'],
                             'ap_clerk': ['bills_draft', 'bills_due_week', 'bills_overdue', 'subcontract_unbilled'],
                             }.get(code, ['entries_draft', 'invoices_draft', 'bills_draft', 'bank_unreconciled', 'invoices_overdue',
                                          'bills_overdue', 'subcontract_unbilled'])
        return {
            'kpis': [kpi for kpi in kpis if kpi], 'gauges': [gauge for gauge in gauges if gauge], 'chart': chart,
            'reminders': self._jakh_reminders(self._jakh_pick(reminder_keys), self._jakh_scope()),
            'reports': self._jakh_reports([
                (self.env._('Journal entries'), 'account.action_move_journal_line'),
                (self.env._('Customer payments'), 'account.action_account_payments'),
                (self.env._('Supplier payments'), 'account.action_account_payments_payable'),
                (self.env._('Bank statements'), 'account.action_bank_statement_tree'),
                (self.env._('Financial statements'), 'jakh_operations.action_financial_report'),
                (self.env._('Construction control report'), 'jakh_operations.action_construction_reports')]),
            'notice': self.env._('Active company only, in its currency. Customer and supplier figures follow your finance document scope.'),
        }
