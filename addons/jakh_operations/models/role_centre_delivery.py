"""Role centres for delivery: leadership, projects/planning, commercial and tendering."""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

from .role_centre import CONTROL


class Dashboard(models.AbstractModel):
    _inherit = 'jakh.dashboard'

    @api.model
    def _jakh_delivery_rows(self):
        today = self._jakh_today()
        fortnight = fields.Date.to_string(fields.Date.context_today(self) + relativedelta(days=14))
        rows = self._jakh_finance_rows()
        rows.update({
            'estimates_review': (self.env._('Estimates waiting for approval'), 'jakh.estimate', [('state', '=', 'review')], 'jakh_estimate.action_estimate'),
            'estimates_draft': (self.env._('Estimates in preparation'), 'jakh.estimate', [('state', '=', 'draft')], 'jakh_estimate.action_estimate'),
            'boq_imports': (self.env._('BOQ imports not yet committed'), 'jakh.boq.import.batch', [('state', '!=', 'committed')], 'jakh_estimate.action_boq_intake'),
            'tenders_due': (self.env._('Tenders closing within 14 days'), 'crm.lead', [('type', '=', 'opportunity'), ('won_status', '=', 'pending'), ('date_deadline', '>=', today), ('date_deadline', '<=', fortnight)], 'jakh_core.action_crm'),
            'tenders_overdue': (self.env._('Open tenders past their closing date'), 'crm.lead', [('type', '=', 'opportunity'), ('won_status', '=', 'pending'), ('date_deadline', '<', today)], 'jakh_core.action_crm'),
            'variations_draft': (self.env._('Variations in preparation'), 'jakh.project.variation', [('state', '=', 'draft')], 'jakh_operations.action_variations'),
            'variations_submitted': (self.env._('Variations to price'), 'jakh.project.variation', [('state', '=', 'submitted')], 'jakh_operations.action_variations'),
            'variations_priced': (self.env._('Priced variations waiting for approval'), 'jakh.project.variation', [('state', '=', 'priced')], 'jakh_operations.action_variations'),
            'certificates_draft': (self.env._('Client certificates in preparation'), 'jakh.payment.certificate', [('state', '=', 'draft')], 'jakh_operations.action_payment_certificates'),
            'subcontract_certificates': (self.env._('Subcontract certificates to verify'), 'jakh.subcontract.payment.certificate', [('state', '=', 'submitted')], 'jakh_operations.action_subcontract_payment_certificates'),
            'final_accounts_draft': (self.env._('Final accounts in preparation'), 'jakh.project.final.account', [('state', '=', 'draft')], 'jakh_operations.action_project_final_accounts'),
            'requisitions_submitted': (self.env._('Requisitions waiting for approval'), 'jakh.purchase.request', [('state', '=', 'submitted')], 'jakh_operations.action_purchase_requests'),
            'requisitions_draft': (self.env._('Requisitions in preparation'), 'jakh.purchase.request', [('state', '=', 'draft')], 'jakh_operations.action_purchase_requests'),
            'progress_submitted': (self.env._('Progress updates to accept'), 'jakh.project.schedule.progress', [('state', '=', 'submitted')], 'jakh_operations.action_schedule_progress'),
            'progress_draft': (self.env._('Progress updates in preparation'), 'jakh.project.schedule.progress', [('state', '=', 'draft')], 'jakh_operations.action_schedule_progress'),
            'forecasts_draft': (self.env._('Cost forecasts in preparation'), 'jakh.project.forecast', [('state', '=', 'draft')], 'jakh_operations.action_forecasts'),
            'escalated_alerts': (self.env._('Escalated project cost alerts'), 'jakh.project.threshold.alert', [('state', '=', 'escalated')], 'jakh_operations.action_project_threshold_alerts'),
            'cases_overdue': (self.env._('Overdue quality and HSE actions'), 'jakh.assurance.case', [('state', 'not in', ['closed', 'cancelled']), ('due_date', '<', today)], 'jakh_assurance.action_cases'),
            'revisions_review': (self.env._('Documents waiting for review'), 'jakh.document.revision', [('state', '=', 'submitted')], 'jakh_assurance.action_revisions'),
            'diaries_submitted': (self.env._('Site diaries waiting for approval'), 'jakh.site.diary', [('state', '=', 'submitted')], 'jakh_operations.action_site_diaries'),
        })
        return rows

    @api.model
    def _jakh_delivery_pick(self, keys):
        rows = self._jakh_delivery_rows()
        return [rows[key] for key in keys]

    @api.model
    def _jakh_contract_value(self):
        """Original contract value (BOQ quantity x rate) plus approved owner variations, active contracts."""
        if not self._jakh_readable('jakh.project.contract.line', 'unit_price'):
            return None
        lines = self.env['jakh.project.contract.line'].search(self._jakh_scope() + [('contract_id.state', '=', 'active')])
        original = sum(line.quantity * line.unit_price for line in lines)
        variations = self._jakh_control_total('variation_revenue') or 0.0
        return original + variations

    @api.model
    def _jakh_win_rate_gauge(self):
        if not self._jakh_readable('crm.lead', 'won_status'):
            return None
        since = fields.Datetime.to_string(fields.Datetime.now() - relativedelta(months=12))
        closed = self._jakh_scope() + [('type', '=', 'opportunity'), ('date_closed', '>=', since)]
        Lead = self.env['crm.lead'].with_context(active_test=False)
        won = Lead.search_count(closed + [('won_status', '=', 'won')])
        lost = Lead.search_count(closed + [('won_status', '=', 'lost')])
        return self._jakh_gauge('win_rate', self.env._('Tender win rate (12 months)'), self._jakh_ratio(won * 100, won + lost),
                                30, 100, 'percent', 'high', 'jakh_core.action_crm', closed)

    @api.model
    def _jakh_awards_kpi(self, period):
        if not self._jakh_readable('crm.lead', 'expected_revenue'):
            return None
        return self._jakh_flow('awarded', self.env._('Contracts won'), 'crm.lead',
                               self._jakh_scope() + [('type', '=', 'opportunity'), ('won_status', '=', 'won')],
                               'date_closed', 'expected_revenue', 'jakh_core.action_crm', period)

    @api.model
    def _jakh_cost_billing_chart(self, period, label=None):
        if not self._jakh_readable(CONTROL, 'amount'):
            return False
        scope = self._jakh_scope() + [('project_id.active', '=', True)]
        return {'key': 'certified_cost', 'label': label or self.env._('Certified revenue and posted cost by month'), 'kind': 'bars',
                'unit': 'currency', 'series': self._jakh_monthly_series([
                    (self.env._('Certified revenue'), CONTROL, scope + [('entry_type', '=', 'certified_revenue')], 'date', 'amount', 1),
                    (self.env._('Posted cost'), CONTROL, scope + [('entry_type', '=', 'actual_cost')], 'date', 'amount', 1)], period)}

    @api.model
    def _jakh_earned_value_chart(self, period):
        if not self._jakh_readable(CONTROL, 'amount'):
            return False
        scope = self._jakh_scope() + [('project_id.active', '=', True)]
        actual = self._jakh_monthly_series([(self.env._('Actual cost'), CONTROL, scope + [('entry_type', '=', 'actual_cost')],
                                             'date', 'amount', 1)], period, cumulative=True)
        series, at = [], self._jakh_progress_at()
        if at:
            # Planned and earned value at each month end (today for this month): latest observation per WBS.
            today = fields.Date.context_today(self)
            labels = [point['label'] for point in actual[0]['points']]
            values = [at(min(fields.Date.to_date(label + '-01') + relativedelta(months=1, days=-1), today)) for label in labels]
            series = [{'label': self.env._('Planned value'), 'points': [{'label': label, 'value': value[0]} for label, value in zip(labels, values)]},
                      {'label': self.env._('Earned value'), 'points': [{'label': label, 'value': value[1]} for label, value in zip(labels, values)]}]
        return {'key': 'earned_value', 'label': self.env._('Planned value, earned value and actual cost (cumulative)'),
                'kind': 'line', 'unit': 'currency', 'series': series + actual}

    @api.model
    def _jakh_budget_gauge(self):
        """Commitments against the revised budget of active projects (original WBS budget plus approved revisions)."""
        if not (self._jakh_readable('jakh.wbs', 'budget_amount') and self._jakh_readable(CONTROL, 'amount')):
            return None
        budget = self._jakh_total('jakh.wbs', self._jakh_scope() + [('project_id.active', '=', True)], 'budget_amount')
        budget += self._jakh_control_total('budget_revision') or 0.0
        committed = self._jakh_control_total('commitment') or 0.0
        return self._jakh_gauge('committed_budget', self.env._('Budget committed'), self._jakh_ratio(committed * 100, budget),
                                85, 120, 'percent', 'low', 'jakh_operations.action_control_entries',
                                self._jakh_scope() + [('entry_type', '=', 'commitment')])

    @api.model
    def _jakh_count_balance(self, key, label, model, domain, action):
        if not self._jakh_readable(model):
            return None
        Model = self.env[model]
        full = list(domain) + (self._jakh_scope() if 'company_id' in Model._fields else [])
        return self._jakh_balance(key, label, model, full, None, action, unit='count')

    # ------------------------------------------------------------ families

    @api.model
    def _jakh_role_centre_leadership(self, period):
        value = self._jakh_contract_value()
        kpis = [{'key': 'contract_value', 'label': self.env._('Live contract value'), 'kind': 'balance', 'unit': 'currency',
                 'value': value, 'action': 'jakh_operations.action_project_contracts',
                 'domain': self._jakh_scope() + [('state', '=', 'active')]} if value is not None else None,
                self._jakh_awards_kpi(period),
                self._jakh_control_flow('certified', self.env._('Certified revenue'), 'certified_revenue', period),
                self._jakh_control_flow('actual_cost', self.env._('Project costs posted'), 'actual_cost', period),
                self._jakh_cash_kpi() if self._jakh_readable('account.move.line', 'balance') else None,
                self._jakh_open_balance_kpi('receivable', self.env._('Customers owe'), ('out_invoice', 'out_refund'), 1,
                                            'account.action_move_out_invoice_type')
                if self._jakh_readable('account.move', 'amount_residual_signed') else None,
                self._jakh_guarantee_kpi()]
        gauges = [*self._jakh_performance_gauges(), self._jakh_win_rate_gauge()]
        return {
            'kpis': [kpi for kpi in kpis if kpi], 'gauges': [gauge for gauge in gauges if gauge],
            'chart': self._jakh_cost_billing_chart(period),
            'reminders': self._jakh_reminders(self._jakh_delivery_pick([
                'estimates_review', 'variations_priced', 'budget_revisions', 'forecasts', 'final_accounts',
                'requisitions_submitted', 'certificates_submitted', 'escalated_alerts', 'guarantees_expiring', 'cases_overdue']),
                self._jakh_scope()),
            'reports': self._jakh_reports([
                (self.env._('BOQ & building cost report'), 'jakh_operations.action_construction_reports'),
                (self.env._('Project cost & forecast (CVR)'), 'jakh_operations.action_project_control_report'),
                (self.env._('Company cash flow'), 'jakh_operations.action_company_cashflow'),
                (self.env._('Estimate analysis'), 'jakh_estimate.action_estimate_analysis'),
                (self.env._('Tender pipeline'), 'jakh_core.action_crm'),
                (self.env._('Final accounts & closeout'), 'jakh_operations.action_project_final_accounts')]),
            'notice': self.env._('Active company only, in its currency. CPI and SPI use accepted earned value, planned value and posted actual cost to date.'),
            **self._jakh_project_sections(),
        }

    @api.model
    def _jakh_role_centre_projects(self, period):
        planner = self.env.user.jakh_access_preset_id.code == 'planner'
        if planner:
            kpis = [self._jakh_progress_flow('earned', self.env._('Earned value'), 1, period),
                    self._jakh_progress_flow('planned', self.env._('Planned value'), 0, period),
                    self._jakh_count_balance('progress_due', self.env._('Progress updates to accept'), 'jakh.project.schedule.progress',
                                             [('state', '=', 'submitted')], 'jakh_operations.action_schedule_progress')]
            reminder_keys = ['progress_draft', 'progress_submitted', 'forecasts_draft', 'escalated_alerts', 'diaries_submitted']
        else:
            kpis = [self._jakh_control_flow('actual_cost', self.env._('Project costs posted'), 'actual_cost', period),
                    self._jakh_control_flow('commitments', self.env._('New commitments'), 'commitment', period),
                    self._jakh_control_flow('certified', self.env._('Certified revenue'), 'certified_revenue', period),
                    self._jakh_count_balance('alerts', self.env._('Open cost alerts'), 'jakh.project.threshold.alert',
                                             [('state', 'in', ['open', 'escalated'])], 'jakh_operations.action_project_threshold_alerts'),
                    self._jakh_count_balance('variations_open', self.env._('Variations not yet approved'), 'jakh.project.variation',
                                             [('state', 'in', ['draft', 'submitted', 'priced'])], 'jakh_operations.action_variations')]
            reminder_keys = ['requisitions_draft', 'requisitions_submitted', 'variations_draft', 'progress_draft', 'forecasts_draft',
                             'cost_alerts', 'diaries_submitted', 'cases_overdue', 'revisions_review']
        gauges = [*self._jakh_performance_gauges(), self._jakh_budget_gauge()]
        return {
            'kpis': [kpi for kpi in kpis if kpi], 'gauges': [gauge for gauge in gauges if gauge],
            'chart': self._jakh_earned_value_chart(period),
            'reminders': self._jakh_reminders(self._jakh_delivery_pick(reminder_keys), self._jakh_scope()),
            'reports': self._jakh_reports([
                (self.env._('BOQ & building cost report'), 'jakh_operations.action_construction_reports'),
                (self.env._('Project cost & forecast (CVR)'), 'jakh_operations.action_project_control_report'),
                (self.env._('Schedule progress'), 'jakh_operations.action_schedule_progress'),
                (self.env._('Site diaries'), 'jakh_operations.action_site_diaries'),
                (self.env._('Project exceptions'), 'jakh_operations.action_project_threshold_alerts'),
                (self.env._('WBS & Budgets'), 'jakh_core.action_wbs')]),
            'notice': self.env._('Projects you can access in the active company. Earned value and progress come from accepted progress updates only.'),
            **self._jakh_project_sections(),
        }

    @api.model
    def _jakh_role_centre_commercial(self, period):
        scope = self._jakh_scope()
        kpis = [self._jakh_control_flow('certified', self.env._('Certified revenue'), 'certified_revenue', period),
                self._jakh_control_flow('billed', self.env._('Billed revenue'), 'billed_revenue', period),
                self._jakh_control_flow('variations', self.env._('Approved owner variations'), 'variation_revenue', period)]
        if self._jakh_readable('jakh.payment.certificate', 'net_before_tax'):
            kpis.append(self._jakh_balance('unbilled', self.env._('Approved, not yet invoiced'), 'jakh.payment.certificate',
                                           scope + [('state', '=', 'approved')], 'net_before_tax', 'jakh_operations.action_payment_certificates'))
        if self._jakh_readable('jakh.project.variation', 'amount'):
            kpis.append(self._jakh_balance('variations_pending', self.env._('Variations pending approval'), 'jakh.project.variation',
                                           scope + [('state', 'in', ['submitted', 'priced'])], 'amount', 'jakh_operations.action_variations'))
        kpis.append(self._jakh_retention_kpi())
        gauges = []
        contract_value = self._jakh_contract_value()
        certified_total = self._jakh_control_total('certified_revenue')
        billed_total = self._jakh_control_total('billed_revenue')
        if contract_value is not None and certified_total is not None:
            gauges.append(self._jakh_gauge('certified_progress', self.env._('Contract value certified'),
                                           self._jakh_ratio(certified_total * 100, contract_value), 50, 100, 'percent', 'high',
                                           'jakh_operations.action_payment_certificates', scope))
        if certified_total is not None:
            gauges.append(self._jakh_gauge('billed_certified', self.env._('Certified work billed'),
                                           self._jakh_ratio((billed_total or 0.0) * 100, certified_total), 95, 120, 'percent', 'high',
                                           'jakh_operations.action_unbilled_reports', None))
        return {
            'kpis': [kpi for kpi in kpis if kpi], 'gauges': gauges,
            'chart': self._jakh_cost_billing_chart(period),
            'reminders': self._jakh_reminders(self._jakh_delivery_pick([
                'certificates_draft', 'certificates_submitted', 'certificates_approved', 'variations_draft', 'variations_submitted',
                'variations_priced', 'subcontract_certificates', 'final_accounts_draft', 'final_accounts', 'advance_guarantees']), scope),
            'reports': self._jakh_reports([
                (self.env._('Payment certificates'), 'jakh_operations.action_payment_certificates'),
                (self.env._('Variations'), 'jakh_operations.action_variations'),
                (self.env._('Unbilled certificates'), 'jakh_operations.action_unbilled_reports'),
                (self.env._('Advance recovery and guarantee balance'), 'jakh_operations.action_advance_recovery'),
                (self.env._('BOQ revisions'), 'jakh_operations.action_boq_revisions'),
                (self.env._('Final accounts & closeout'), 'jakh_operations.action_project_final_accounts'),
                (self.env._('BOQ & building cost report'), 'jakh_operations.action_construction_reports')]),
            'notice': self.env._('Active contracts in the active company. Contract value is the approved BOQ value plus approved owner variations.'),
        }

    @api.model
    def _jakh_role_centre_tendering(self, period):
        scope = self._jakh_scope()
        estimator = self.env.user.jakh_access_preset_id.code == 'estimator'
        kpis = []
        if estimator and self._jakh_readable('jakh.estimate', 'sell_amount'):
            # Estimators work on estimates; tenders are assigned to the tendering team.
            kpis += [self._jakh_count_balance('estimates_draft', self.env._('Estimates in preparation'), 'jakh.estimate',
                                              [('state', '=', 'draft')], 'jakh_estimate.action_estimate'),
                     self._jakh_flow('estimates_approved', self.env._('Estimates approved'), 'jakh.estimate',
                                     scope + [('state', 'in', ['approved', 'handed_over'])], 'approved_at', None,
                                     'jakh_estimate.action_estimate', period),
                     self._jakh_count_balance('boq_imports', self.env._('BOQ imports not yet committed'), 'jakh.boq.import.batch',
                                              [('state', '!=', 'committed')], 'jakh_estimate.action_boq_intake')]
        elif self._jakh_readable('crm.lead', 'expected_revenue'):
            pipeline = scope + [('type', '=', 'opportunity'), ('won_status', '=', 'pending')]
            kpis += [self._jakh_balance('pipeline', self.env._('Open tender pipeline'), 'crm.lead', pipeline, 'expected_revenue', 'jakh_core.action_crm'),
                     self._jakh_flow('new_tenders', self.env._('New tender opportunities'), 'crm.lead', scope + [('type', '=', 'opportunity')],
                                     'jakh_received_on', None, 'jakh_core.action_crm', period),
                     self._jakh_awards_kpi(period)]
        if self._jakh_readable('jakh.estimate', 'sell_amount'):
            kpis.append(self._jakh_balance('estimates_review', self.env._('Estimates in review (sell value)'), 'jakh.estimate',
                                           scope + [('state', '=', 'review')], 'sell_amount', 'jakh_estimate.action_estimate'))
        gauges = [] if estimator else [self._jakh_win_rate_gauge()]
        if self._jakh_readable('jakh.estimate', 'margin_amount', 'sell_amount'):
            since = fields.Datetime.to_string(fields.Datetime.now() - relativedelta(months=12))
            decided = scope + [('state', 'in', ['approved', 'handed_over']), ('approved_at', '>=', since)]
            gauges.append(self._jakh_gauge('estimate_margin', self.env._('Approved estimate margin (12 months)'),
                                           self._jakh_ratio(self._jakh_total('jakh.estimate', decided, 'margin_amount') * 100,
                                                            self._jakh_total('jakh.estimate', decided, 'sell_amount')),
                                           15, 40, 'percent', 'high', 'jakh_estimate.action_estimate', decided))
        chart = False
        if estimator and self._jakh_readable('jakh.estimate', 'sell_amount'):
            groups = self.env['jakh.estimate']._read_group(scope + [('state', '!=', 'cancel')], ['state'], ['sell_amount:sum'])
            labels = dict(self.env['jakh.estimate']._fields['state']._description_selection(self.env))
            chart = {'key': 'estimates_by_state', 'label': self.env._('Estimate sell value by status'), 'kind': 'bars', 'unit': 'currency',
                     'series': [{'label': self.env._('Sell value'), 'points': [{'label': labels.get(state, state), 'value': total or 0.0}
                                                                             for state, total in groups]}]}
        elif self._jakh_readable('crm.lead', 'expected_revenue'):
            groups = self.env['crm.lead']._read_group(scope + [('type', '=', 'opportunity'), ('won_status', '=', 'pending')],
                                                      ['stage_id'], ['expected_revenue:sum'], order='stage_id')
            chart = {'key': 'pipeline_stages', 'label': self.env._('Open pipeline by stage'), 'kind': 'bars', 'unit': 'currency',
                     'series': [{'label': self.env._('Expected value'),
                                 'points': [{'label': stage.display_name if stage else self.env._('No stage'), 'value': total or 0.0}
                                            for stage, total in groups]}]}
        reminder_keys = (['estimates_draft', 'estimates_review', 'boq_imports', 'tenders_due'] if estimator
                         else ['tenders_due', 'tenders_overdue', 'estimates_draft', 'estimates_review', 'boq_imports'])
        return {
            'kpis': [kpi for kpi in kpis if kpi], 'gauges': [gauge for gauge in gauges if gauge], 'chart': chart,
            'reminders': self._jakh_reminders(self._jakh_delivery_pick(reminder_keys), scope),
            'reports': self._jakh_reports([
                (self.env._('Tender pipeline'), 'jakh_core.action_crm'),
                (self.env._('BOQ estimates'), 'jakh_estimate.action_estimate'),
                (self.env._('Estimate analysis'), 'jakh_estimate.action_estimate_analysis'),
                (self.env._('Study versions'), 'jakh_estimate.action_estimate_versions'),
                (self.env._('BOQ workbook intake'), 'jakh_estimate.action_boq_intake')]),
            'notice': self.env._('Opportunities and estimates in the active company. Win rate counts tenders won or lost in the last 12 months.'),
        }
