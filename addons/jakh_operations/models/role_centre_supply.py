"""Role centres for supply and controls: procurement, stores, site, quality/documents and audit."""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

from .role_centre import CONTROL


class Dashboard(models.AbstractModel):
    _inherit = 'jakh.dashboard'

    @api.model
    def _jakh_supply_rows(self):
        now = fields.Datetime.to_string(fields.Datetime.now())
        end_of_day = fields.Datetime.to_string(fields.Datetime.now().replace(hour=23, minute=59, second=59))
        rows = self._jakh_delivery_rows()
        rows.update({
            'requisitions_approved': (self.env._('Approved requisitions to release as orders'), 'jakh.purchase.request', [('state', '=', 'approved')], 'jakh_operations.action_purchase_requests'),
            'rfqs': (self.env._('Requests for quotation open'), 'purchase.order', [('state', 'in', ['draft', 'sent'])], 'purchase.purchase_rfq'),
            'po_late': (self.env._('Late purchase order deliveries'), 'purchase.order', [('state', '=', 'purchase'), ('receipt_status', '!=', 'full'), ('date_planned', '<', now)], 'purchase.purchase_form_action'),
            'service_entries': (self.env._('Subcontract service entries to approve'), 'jakh.subcontract.service.entry', [('state', '=', 'submitted')], 'jakh_operations.action_ses'),
            'receipts_today': (self.env._('Receipts expected by end of today'), 'stock.picking', [('picking_type_code', '=', 'incoming'), ('state', 'in', ['assigned', 'confirmed', 'waiting']), ('scheduled_date', '<=', end_of_day)], 'stock.action_picking_tree_incoming'),
            'transfers_late': (self.env._('Late transfers'), 'stock.picking', [('state', 'in', ['assigned', 'confirmed', 'waiting']), ('scheduled_date', '<', now)], 'stock.action_picking_tree_late'),
            'material_requests_submitted': (self.env._('Material requests waiting for approval'), 'jakh.material.request', [('state', '=', 'submitted')], 'jakh_operations.action_material_requests'),
            'material_requests_approved': (self.env._('Approved material requests to issue'), 'jakh.material.request', [('state', '=', 'approved')], 'jakh_operations.action_material_requests'),
            'material_requests_draft': (self.env._('Material requests in preparation'), 'jakh.material.request', [('state', '=', 'draft')], 'jakh_operations.action_material_requests'),
            'material_returns': (self.env._('Material returns to process'), 'jakh.material.return', [('state', 'in', ['submitted', 'approved'])], 'jakh_operations.action_material_returns'),
            'cases_open': (self.env._('Open quality and HSE cases'), 'jakh.assurance.case', [('state', 'not in', ['closed', 'cancelled', 'resolved'])], 'jakh_assurance.action_cases'),
            'cases_resolved': (self.env._('Resolved cases to verify and close'), 'jakh.assurance.case', [('state', '=', 'resolved')], 'jakh_assurance.action_cases'),
            'cases_critical': (self.env._('Open high and critical cases'), 'jakh.assurance.case', [('state', 'not in', ['closed', 'cancelled']), ('severity', 'in', ['high', 'critical'])], 'jakh_assurance.action_cases'),
            'revisions_overdue': (self.env._('Document reviews past their due date'), 'jakh.document.revision', [('state', '=', 'submitted'), ('due_date', '<', self._jakh_today())], 'jakh_assurance.action_revisions'),
            'revisions_draft': (self.env._('Document revisions in preparation'), 'jakh.document.revision', [('state', '=', 'draft')], 'jakh_assurance.action_revisions'),
            'diaries_draft': (self.env._('Site diaries in preparation'), 'jakh.site.diary', [('state', '=', 'draft')], 'jakh_operations.action_site_diaries'),
            'site_receipts_waiting': (self.env._('Site receipts waiting for stores'), 'jakh.site.receipt', [('state', '=', 'submitted')], 'jakh_operations.action_site_receipts'),
            'site_receipts_draft': (self.env._('Site receipts not yet sent to stores'), 'jakh.site.receipt', [('state', '=', 'draft')], 'jakh_operations.action_site_receipts'),
            'quality_checks': (self.env._('Goods waiting for a quality check'), 'jakh.quality.check', [('state', '=', 'waiting')], 'jakh_operations.action_quality_checks'),
            'quality_checks_late': (self.env._('Quality checks that are late'), 'jakh.quality.check', [('state', '=', 'waiting'), ('due_at', '<', now)], 'jakh_operations.action_quality_checks'),
            'rejections_open': (self.env._('Rejected goods to decide'), 'jakh.quality.rejection', [('state', '=', 'open')], 'jakh_operations.action_quality_rejections'),
            'rejections_proposed': (self.env._('Decisions on rejected goods to approve'), 'jakh.quality.rejection', [('state', '=', 'proposed')], 'jakh_operations.action_quality_rejections'),
            'rejections_return': (self.env._('Rejected goods to send back'), 'jakh.quality.rejection', [('state', '=', 'return')], 'jakh_operations.action_quality_rejections'),
            'recoveries_open': (self.env._('Recovered material to record'), 'jakh.quality.recovery', [('state', '=', 'draft')], 'jakh_operations.action_quality_recoveries'),
            'rejections_supplier': (self.env._('Rejected goods to settle with suppliers'), 'jakh.quality.rejection', [('state', '=', 'settling')], 'jakh_operations.action_quality_rejections'),
            'rejections_repeated': (self.env._('Repeated rejections without a corrective action'), 'jakh.quality.rejection', [('repeated', '=', True), ('case_id', '=', False)], 'jakh_operations.action_quality_rejections'),
            'gauges_expired': (self.env._('Measuring tools with an expired calibration'), 'jakh.quality.gauge', [('expired', 'in', [True])], 'jakh_operations.action_quality_gauges'),
            'snags_open': (self.env._('Open snags and defects'), 'jakh.assurance.case', [('kind', '=', 'snag'), ('state', 'not in', ['closed', 'cancelled'])], 'jakh_assurance.action_snags'),
        })
        return rows

    @api.model
    def _jakh_supply_pick(self, keys):
        rows = self._jakh_supply_rows()
        return [rows[key] for key in keys]

    @api.model
    def _jakh_on_time_gauge(self, key, label, model, domain, done_field, due_field, action):
        """Share of documents completed on or before their due date over the last 90 days."""
        if not self._jakh_readable(model, done_field, due_field):
            return None
        since = fields.Datetime.to_string(fields.Datetime.now() - relativedelta(days=90))
        Model = self.env[model]
        done = list(domain) + [(done_field, '>=', since)] + (self._jakh_scope() if 'company_id' in Model._fields else [])
        records = Model.search(done)
        day = lambda value: value.date() if hasattr(value, 'date') and callable(value.date) else value  # datetime or date
        on_time = len(records.filtered(lambda record: record[done_field] and record[due_field] and day(record[done_field]) <= day(record[due_field])))
        return self._jakh_gauge(key, label, self._jakh_ratio(on_time * 100, len(records)), 90, 100, 'percent', 'high', action, done)

    @api.model
    def _jakh_monthly_count_chart(self, key, label, rows, period):
        series = self._jakh_monthly_series([(name, model, domain, date_field, None, 1)
                                            for name, model, domain, date_field in rows if self._jakh_readable(model)], period)
        return {'key': key, 'label': label, 'kind': 'bars', 'unit': 'count', 'series': series} if series else False

    # ------------------------------------------------------------ families

    @api.model
    def _jakh_role_centre_procurement(self, period):
        scope = self._jakh_scope()
        kpis = []
        if self._jakh_readable('purchase.order', 'amount_untaxed'):
            kpis.append(self._jakh_flow('ordered', self.env._('Purchase orders placed (before tax)'), 'purchase.order',
                                        scope + [('state', 'in', ['purchase', 'done'])], 'date_approve', 'amount_untaxed',
                                        'purchase.purchase_form_action', period))
        kpis += [self._jakh_control_flow('commitments', self.env._('New project commitments'), 'commitment', period),
                 self._jakh_flow('requisitions', self.env._('Requisitions approved'), 'jakh.purchase.request', scope, 'approved_at', None,
                                 'jakh_operations.action_purchase_requests', period) if self._jakh_readable('jakh.purchase.request') else None,
                 self._jakh_count_balance('open_orders', self.env._('Orders not fully received'), 'purchase.order',
                                          [('state', '=', 'purchase'), ('receipt_status', '!=', 'full')], 'purchase.purchase_form_action')]
        if self._jakh_readable('jakh.subcontract.payment.certificate', 'gross_amount'):
            kpis.append(self._jakh_flow('subcontract_certified', self.env._('Subcontract work certified'), 'jakh.subcontract.payment.certificate',
                                        scope + [('state', 'in', ['approved', 'billed'])], 'date', 'gross_amount',
                                        'jakh_operations.action_subcontract_payment_certificates', period))
            kpis.append(self._jakh_balance('subcontract_retention', self.env._('Retention held from subcontractors'),
                                           'jakh.subcontract.payment.certificate', scope + [('state', 'in', ['approved', 'billed'])],
                                           'retention_amount', 'jakh_operations.action_subcontract_payment_certificates'))
        gauges = [self._jakh_on_time_gauge('on_time_delivery', self.env._('Orders received on time (90 days)'), 'purchase.order',
                                           [('state', 'in', ['purchase', 'done']), ('receipt_status', '=', 'full')],
                                           'effective_date', 'date_planned', 'purchase.purchase_form_action'),
                  self._jakh_budget_gauge()]
        chart = False
        if self._jakh_readable('purchase.order', 'amount_untaxed'):
            chart = {'key': 'spend', 'label': self.env._('Purchase spend by month'), 'kind': 'bars', 'unit': 'currency',
                     'series': self._jakh_monthly_series([(self.env._('Orders placed'), 'purchase.order',
                                                           scope + [('state', 'in', ['purchase', 'done'])], 'date_approve', 'amount_untaxed', 1)], period)}
        reminder_keys = ['requisitions_submitted', 'requisitions_approved', 'rfqs', 'po_late', 'service_entries', 'subcontract_certificates',
                         'material_requests_submitted', 'rejections_proposed', 'rejections_supplier']
        return {
            'kpis': [kpi for kpi in kpis if kpi], 'gauges': [gauge for gauge in gauges if gauge], 'chart': chart,
            'reminders': self._jakh_reminders(self._jakh_supply_pick(reminder_keys), scope),
            'reports': self._jakh_reports([
                (self.env._('Project requisitions'), 'jakh_operations.action_purchase_requests'),
                (self.env._('Purchase orders'), 'purchase.purchase_form_action'),
                (self.env._('Subcontract finance'), 'jakh_operations.action_subcontract_finance_agreements'),
                (self.env._('Supplier certificates'), 'jakh_operations.action_subcontract_payment_certificates'),
                (self.env._('Subcontract service entries'), 'jakh_operations.action_ses'),
                (self.env._('Purchase agreements'), 'purchase_requisition.action_purchase_requisition')]),
            'notice': self.env._('Active company only, in its currency. Order values are before tax in the order currency.'),
        }

    @api.model
    def _jakh_role_centre_stores(self, period):
        scope = self._jakh_scope()
        kpis = []
        if self._jakh_readable('stock.picking'):
            done = [('state', '=', 'done')]
            kpis += [self._jakh_flow('receipts', self.env._('Receipts completed'), 'stock.picking',
                                     scope + done + [('picking_type_code', '=', 'incoming')], 'date_done', None,
                                     'stock.action_picking_tree_incoming', period),
                     self._jakh_flow('issues', self.env._('Issues and transfers completed'), 'stock.picking',
                                     scope + done + [('picking_type_code', 'in', ['internal', 'outgoing'])], 'date_done', None,
                                     'stock.action_picking_tree_all', period),
                     self._jakh_count_balance('late_transfers', self.env._('Late transfers'), 'stock.picking',
                                              [('state', 'in', ['assigned', 'confirmed', 'waiting']),
                                               ('scheduled_date', '<', fields.Datetime.to_string(fields.Datetime.now()))],
                                              'stock.action_picking_tree_late')]
        kpis.append(self._jakh_count_balance('requests_to_issue', self.env._('Material requests to issue'), 'jakh.material.request',
                                             [('state', '=', 'approved')], 'jakh_operations.action_material_requests'))
        if self.env.user.has_group('stock.group_stock_manager') and 'product.product' in self.env:
            products = self.env['product.product'].search([('is_storable', '=', True), ('qty_available', '>', 0)])
            kpis.append({'key': 'stock_value', 'label': self.env._('Stock value'), 'kind': 'balance', 'unit': 'currency',
                         'value': sum(products.mapped('total_value')), 'action': 'jakh_core.action_stock', 'domain': False})
        gauges = [self._jakh_on_time_gauge('on_time_receipts', self.env._('Receipts on schedule (90 days)'), 'stock.picking',
                                           [('state', '=', 'done'), ('picking_type_code', '=', 'incoming')],
                                           'date_done', 'scheduled_date', 'stock.action_picking_tree_incoming')]
        chart = self._jakh_monthly_count_chart('movements', self.env._('Receipts and issues by month'), [
            (self.env._('Receipts'), 'stock.picking', scope + [('state', '=', 'done'), ('picking_type_code', '=', 'incoming')], 'date_done'),
            (self.env._('Issues and transfers'), 'stock.picking', scope + [('state', '=', 'done'), ('picking_type_code', 'in', ['internal', 'outgoing'])], 'date_done')],
            period)
        return {
            'kpis': [kpi for kpi in kpis if kpi], 'gauges': [gauge for gauge in gauges if gauge], 'chart': chart,
            'reminders': self._jakh_reminders(self._jakh_supply_pick([
                'site_receipts_waiting', 'receipts_today', 'quality_checks', 'rejections_return', 'recoveries_open', 'transfers_late', 'material_requests_approved',
                'material_returns', 'po_late']), scope),
            'reports': self._jakh_reports([
                (self.env._('Receipts'), 'stock.action_picking_tree_incoming'),
                (self.env._('All transfers'), 'stock.action_picking_tree_all'),
                (self.env._('Stock moves'), 'stock.stock_move_action'),
                (self.env._('Site materials & issues'), 'jakh_operations.action_material_requests'),
                (self.env._('Material returns'), 'jakh_operations.action_material_returns'),
                (self.env._('Stores & receipts'), 'jakh_core.action_stock')]),
            'notice': self.env._('Warehouses and site stores of the active company. Stock value follows native inventory valuation.'),
        }

    @api.model
    def _jakh_role_centre_site(self, period):
        scope = self._jakh_scope()
        # A material request keeps who approved it but not when, so an approved one counts on the day the site needs it.
        requests = scope + [('state', 'in', ['approved', 'done'])]
        kpis = [self._jakh_flow('material_requests', self.env._('Material requests approved'), 'jakh.material.request', requests,
                                'required_date', None, 'jakh_operations.action_material_requests', period)
                if self._jakh_readable('jakh.material.request') else None,
                self._jakh_flow('deliveries', self.env._('Deliveries received'), 'stock.picking',
                                scope + [('state', '=', 'done'), ('picking_type_code', '=', 'incoming')], 'date_done', None,
                                'stock.action_picking_tree_incoming', period)
                if self._jakh_readable('stock.picking') else None,
                self._jakh_flow('cases', self.env._('Quality and HSE cases raised'), 'jakh.assurance.case', scope,
                                'submitted_at', None, 'jakh_assurance.action_cases', period)
                if self._jakh_readable('jakh.assurance.case') else None,
                self._jakh_flow('diaries', self.env._('Site diaries recorded'), 'jakh.site.diary', scope, 'date', None,
                                'jakh_operations.action_site_diaries', period)
                if self._jakh_readable('jakh.site.diary') else None,
                self._jakh_flow('lost_hours', self.env._('Hours lost to delays'), 'jakh.site.diary', scope, 'date', 'lost_hours',
                                'jakh_operations.action_site_diaries', period, unit='count')
                if self._jakh_readable('jakh.site.diary', 'lost_hours') else None]
        if self._jakh_readable('jakh.site.diary', 'manpower_total'):
            latest = self.env['jakh.site.diary'].search(scope, order='date desc', limit=1)
            if latest:
                domain = scope + [('date', '=', fields.Date.to_string(latest.date))]
                kpis.insert(0, self._jakh_balance('workers', self.env._('Workers on site (latest diary day)'), 'jakh.site.diary', domain,
                                                  'manpower_total', 'jakh_operations.action_site_diaries', unit='count'))
        gauges = []
        if self._jakh_readable('jakh.assurance.case'):
            open_cases = scope + [('state', 'not in', ['closed', 'cancelled'])]
            total = self._jakh_total('jakh.assurance.case', open_cases)
            overdue = self._jakh_total('jakh.assurance.case', open_cases + [('due_date', '<', self._jakh_today())])
            gauges.append(self._jakh_gauge('cases_overdue', self.env._('Open actions overdue'), self._jakh_ratio(overdue * 100, total),
                                           10, 100, 'percent', 'low', 'jakh_assurance.action_cases', open_cases))
        if self._jakh_readable('jakh.material.request'):
            raised = self._jakh_period_sum('jakh.material.request', requests, 'required_date', None, period)
            issued = self._jakh_period_sum('jakh.material.request', scope + [('state', '=', 'done')], 'required_date', None, period)
            gauges.append(self._jakh_gauge('requests_issued', self.env._('Material requests fully issued'), self._jakh_ratio(issued * 100, raised),
                                           80, 100, 'percent', 'high', 'jakh_operations.action_material_requests', scope))
        chart = self._jakh_monthly_count_chart('site_activity', self.env._('Site activity by month'), [
            (self.env._('Site diaries'), 'jakh.site.diary', scope, 'date'),
            (self.env._('Material requests'), 'jakh.material.request', requests, 'required_date'),
            (self.env._('Deliveries'), 'stock.picking', scope + [('state', '=', 'done'), ('picking_type_code', '=', 'incoming')], 'date_done'),
            (self.env._('Quality and HSE cases'), 'jakh.assurance.case', scope, 'submitted_at')], period)
        return {
            'kpis': [kpi for kpi in kpis if kpi], 'gauges': gauges, 'chart': chart,
            'reminders': self._jakh_reminders(self._jakh_supply_pick([
                'diaries_draft', 'site_receipts_draft', 'material_requests_draft', 'material_requests_approved', 'receipts_today',
                'snags_open', 'cases_overdue', 'cases_resolved', 'revisions_review']), scope),
            'reports': self._jakh_reports([
                (self.env._('Site diaries'), 'jakh_operations.action_site_diaries'),
                (self.env._('Site materials & issues'), 'jakh_operations.action_material_requests'),
                (self.env._('Stores & receipts'), 'jakh_core.action_stock'),
                (self.env._('All quality & HSE actions'), 'jakh_assurance.action_cases'),
                (self.env._('Document control'), 'jakh_assurance.action_documents'),
                (self.env._('Schedule progress'), 'jakh_operations.action_schedule_progress')]),
            'notice': self.env._('Projects you can access in the active company.'),
        }

    @api.model
    def _jakh_role_centre_quality_docs(self, period):
        scope = self._jakh_scope()
        documents = self.env.user.jakh_access_preset_id.code == 'document_controller'
        if documents:
            model = 'jakh.document.revision'
            kpis = [self._jakh_flow('submitted', self.env._('Revisions submitted'), model, scope, 'submitted_at', None,
                                    'jakh_assurance.action_revisions', period),
                    self._jakh_flow('approved', self.env._('Revisions approved'), model, scope + [('state', '=', 'approved')],
                                    'completed_at', None, 'jakh_assurance.action_revisions', period),
                    self._jakh_count_balance('awaiting', self.env._('Waiting for review'), model, [('state', '=', 'submitted')],
                                             'jakh_assurance.action_revisions'),
                    self._jakh_count_balance('overdue', self.env._('Reviews past due'), model,
                                             [('state', '=', 'submitted'), ('due_date', '<', self._jakh_today())], 'jakh_assurance.action_revisions')]
            gauges = [self._jakh_on_time_gauge('on_time_reviews', self.env._('Reviews completed on time (90 days)'), model,
                                               [('state', 'in', ['approved', 'rejected'])], 'completed_at', 'due_date',
                                               'jakh_assurance.action_revisions')]
            chart = self._jakh_monthly_count_chart('revisions', self.env._('Document revisions by month'), [
                (self.env._('Submitted'), model, scope, 'submitted_at'),
                (self.env._('Approved'), model, scope + [('state', '=', 'approved')], 'completed_at')], period)
            reminder_keys = ['revisions_review', 'revisions_overdue', 'revisions_draft']
        else:
            model = 'jakh.assurance.case'
            kpis = [self._jakh_flow('raised', self.env._('Cases raised'), model, scope, 'submitted_at', None, 'jakh_assurance.action_cases', period),
                    self._jakh_flow('ncrs', self.env._('Non-conformances raised'), model, scope + [('kind', '=', 'ncr')], 'submitted_at', None,
                                    'jakh_assurance.action_cases', period),
                    self._jakh_flow('incidents', self.env._('Incidents reported'), model, scope + [('kind', '=', 'incident')], 'submitted_at', None,
                                    'jakh_assurance.action_cases', period),
                    self._jakh_count_balance('open', self.env._('Open cases'), model, [('state', 'not in', ['closed', 'cancelled'])],
                                             'jakh_assurance.action_cases'),
                    self._jakh_count_balance('overdue', self.env._('Overdue actions'), model,
                                             [('state', 'not in', ['closed', 'cancelled']), ('due_date', '<', self._jakh_today())],
                                             'jakh_assurance.action_cases')] if self._jakh_readable(model) else []
            gauges = []
            if self._jakh_readable(model):
                raised = self._jakh_period_sum(model, scope, 'submitted_at', None, period)
                closed = self._jakh_period_sum(model, scope + [('state', '=', 'closed')], 'submitted_at', None, period)
                open_cases = scope + [('state', 'not in', ['closed', 'cancelled'])]
                gauges = [self._jakh_gauge('closure', self.env._('Cases raised this period now closed'), self._jakh_ratio(closed * 100, raised),
                                           80, 100, 'percent', 'high', 'jakh_assurance.action_cases', scope),
                          self._jakh_gauge('overdue_share', self.env._('Open actions overdue'),
                                           self._jakh_ratio(self._jakh_total(model, open_cases + [('due_date', '<', self._jakh_today())]) * 100,
                                                            self._jakh_total(model, open_cases)),
                                           10, 100, 'percent', 'low', 'jakh_assurance.action_cases', open_cases)]
            chart = False
            if self._jakh_readable(model):
                groups = dict(self.env[model]._read_group(scope + [('state', 'not in', ['closed', 'cancelled'])], ['severity'], ['__count']))
                labels = dict(self.env[model]._fields['severity']._description_selection(self.env))
                chart = {'key': 'severity', 'label': self.env._('Open cases by severity'), 'kind': 'bars', 'unit': 'count',
                         'series': [{'label': self.env._('Open cases'),
                                     'points': [{'label': labels[key], 'value': groups.get(key, 0)} for key in ('low', 'medium', 'high', 'critical')]}]}
            reminder_keys = ['quality_checks_late', 'quality_checks', 'rejections_open', 'rejections_repeated', 'gauges_expired', 'cases_critical', 'cases_overdue', 'cases_resolved', 'cases_open', 'diaries_submitted']
        return {
            'kpis': [kpi for kpi in kpis if kpi], 'gauges': [gauge for gauge in gauges if gauge], 'chart': chart,
            'reminders': self._jakh_reminders(self._jakh_supply_pick(reminder_keys), scope),
            'reports': self._jakh_reports([
                (self.env._('All quality & HSE actions'), 'jakh_assurance.action_cases'),
                (self.env._('Document control'), 'jakh_assurance.action_documents'),
                (self.env._('Document revisions'), 'jakh_assurance.action_revisions'),
                (self.env._('Review turnaround'), 'jakh_assurance.action_document_turnaround')]),
            'notice': self.env._('Projects you can access in the active company.'),
        }

    @api.model
    def _jakh_role_centre_audit(self, period):
        scope = self._jakh_scope()
        audit = 'jakh.audit.event'
        kpis = []
        if self._jakh_readable(audit):
            kpis += [self._jakh_flow('events', self.env._('Audit events'), audit, scope, 'create_date', None, 'jakh_core.action_audit', period),
                     self._jakh_flow('access', self.env._('Access changes'), audit, scope + [('operation', '=', 'access.applied')], 'create_date',
                                     None, 'jakh_core.action_audit', period),
                     self._jakh_flow('view_as', self.env._('View as switches'), audit, scope + [('operation', '=', 'view_as.start')], 'create_date',
                                     None, 'jakh_core.action_audit', period)]
        if self._jakh_readable('account.move'):
            kpis.append(self._jakh_flow('posted', self.env._('Journal entries posted'), 'account.move', scope + [('state', '=', 'posted')],
                                        'date', None, 'account.action_move_journal_line', period))
        old = fields.Date.to_string(fields.Date.context_today(self) - relativedelta(days=30))
        chart = self._jakh_monthly_count_chart('audit', self.env._('Audit events by month'), [
            (self.env._('Audit events'), audit, scope, 'create_date')], period)
        return {
            'kpis': [kpi for kpi in kpis if kpi], 'gauges': [], 'chart': chart,
            'reminders': self._jakh_reminders([
                (self.env._('Draft journal entries older than 30 days'), 'account.move', [('state', '=', 'draft'), ('date', '<', old)], 'account.action_move_journal_line'),
                (self.env._('Bank lines to reconcile'), 'account.bank.statement.line', [('is_reconciled', '=', False)], 'account.action_bank_statement_tree'),
                (self.env._('Escalated project cost alerts'), 'jakh.project.threshold.alert', [('state', '=', 'escalated')], 'jakh_operations.action_project_threshold_alerts')],
                scope),
            'reports': self._jakh_reports([
                (self.env._('Business audit'), 'jakh_core.action_audit'),
                (self.env._('Journal entries'), 'account.action_move_journal_line'),
                (self.env._('Financial statements'), 'jakh_operations.action_financial_report'),
                (self.env._('BOQ & building cost report'), 'jakh_operations.action_construction_reports')]),
            'notice': self.env._('Read-only overview of the active company.'),
        }
