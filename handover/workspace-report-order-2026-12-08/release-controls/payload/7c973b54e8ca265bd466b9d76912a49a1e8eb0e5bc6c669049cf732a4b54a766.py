"""A project brief and billing journey over the existing controlled sources.

No elevated reads, accounting postings, provider calls or alternate CVR engine.
Missing evidence stays explicit; source actions retain ordinary record rules.
"""
from datetime import timedelta

from jakh_erp import api, fields, models
from jakh_erp.exceptions import AccessError, UserError, ValidationError

from .procurement import FINANCIAL
from .procurement import form_action
from .reporting_workflow import _totals


# The reports a user can arrange on the project overview (static/src/project_workspace.js, WORKSPACE_REPORTS).
WORKSPACE_REPORTS = ('todo', 'status', 'costs', 'lines', 'billing', 'links', 'wip', 'attention', 'figures',
                     'questions', 'journey', 'forecast', 'sources')


class Users(models.Model):
    _inherit = 'res.users'

    # The user's own order of the project overview reports, the same on every device; empty means the standard order.
    jakh_workspace_order = fields.Json(string='Project overview report order', copy=False)


class ProjectWorkspace(models.Model):
    _inherit = 'project.project'

    @api.model
    def set_jakh_workspace_order(self, order):
        """Save the caller's own report order for the project overview (an empty list restores the standard)."""
        if (not isinstance(order, list) or len(order) > len(WORKSPACE_REPORTS)
                or any(not isinstance(key, str) or key not in WORKSPACE_REPORTS for key in order)
                or len(set(order)) != len(order)):
            raise ValidationError(self.env._('Unknown project overview report order.'))
        # Only the caller's own preference field is written.
        self.env.user.sudo().write({'jakh_workspace_order': order or False})
        return True

    def action_jakh_project_workspace(self):
        self.ensure_one()
        self._jakh_workspace_scope()
        return {'type': 'ir.actions.client', 'tag': 'jakh_project_workspace',
                'name': self.env._('Project overview'), 'params': {'project_id': self.id},
                'context': {'active_id': self.id, 'active_model': 'project.project'}}

    def _jakh_workspace_scope(self):
        self.ensure_one()
        self.check_access('read')
        if (self.company_id not in self.env.companies
                or not self.env.user.has_group(FINANCIAL)):
            raise AccessError(self.env._('Select the project company and use your Financial Data access to open this overview.'))

    def action_jakh_prepare_application(self, contract_id):
        """Open an existing draft or a scoped native form; never creates/approves."""
        self._jakh_workspace_scope()
        if type(contract_id) is not int:
            raise AccessError(self.env._('Choose an available contract in this project.'))
        contract = self.env['jakh.project.contract'].browse(contract_id).exists()
        if not contract:
            raise AccessError(self.env._('Choose an available contract in this project.'))
        contract.check_access('read')
        if contract.project_id != self or contract.company_id != self.company_id:
            raise AccessError(self.env._('Choose an available contract in this project.'))
        if contract.state != 'active':
            raise UserError(self.env._('Finance must activate the contract before preparing an application.'))
        certificates = self.env['jakh.payment.certificate']
        certificates.check_access('create')
        draft = certificates.search([('contract_id', '=', contract.id), ('company_id', '=', self.company_id.id),
                                      ('state', '=', 'draft')], order='id desc', limit=1)
        if draft:
            return form_action(draft)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Prepare payment application'),
                'res_model': 'jakh.payment.certificate', 'views': [(False, 'form')], 'target': 'current',
                'context': {'default_contract_id': contract.id, 'default_date': fields.Date.to_string(fields.Date.context_today(self))}}

    def get_jakh_project_workspace(self):
        self._jakh_workspace_scope()
        today = fields.Date.context_today(self)
        Report = self.env['jakh.project.control.report']
        rows = Report._calculation_rows(self, today)
        totals = _totals(rows)
        company_domain = [('company_id', '=', self.company_id.id)]

        def source(model, title, domain, configure=False):
            target = self.env[model]
            if not target.has_access('read'):
                return None
            # Never turn missing access into a zero count or a healthy status.
            scoped = company_domain + domain
            return {'label': title, 'count': target.search_count(scoped),
                    'action': {'type': 'ir.actions.act_window', 'name': title,
                               'res_model': model, 'views': [[False, 'list'], [False, 'form']],
                               'domain': scoped, 'target': 'current',
                               'context': {'create': bool(configure and target.has_access('create'))}}}

        scope = [('project_id', '=', self.id)]
        Contract = self.env['jakh.project.contract']
        contracts = Contract.search(company_domain + scope) if Contract.has_access('read') else Contract.browse()
        has_contract_basis = any(c.state in ('active', 'closed') for c in contracts)
        certificate_scope = [('contract_id.project_id', '=', self.id)]
        journey_specs = [
            ('progress', 'jakh.contract.line.milestone', self.env._('Verified milestones'),
             [('contract_line_id.contract_id.project_id', '=', self.id), ('state', 'in', ['achieved', 'certified'])]),
            ('applications', 'jakh.payment.certificate', self.env._('Applications to prepare'),
             certificate_scope + [('state', '=', 'draft')]),
            ('review', 'jakh.payment.certificate', self.env._('Applications awaiting approval'),
             certificate_scope + [('state', '=', 'submitted')]),
            ('certified', 'jakh.payment.certificate', self.env._('Approved certificates to invoice'),
             certificate_scope + [('state', '=', 'approved')]),
            ('draft_invoices', 'account.move', self.env._('Client invoices awaiting posting'),
             [('jakh_certificate_id.contract_id.project_id', '=', self.id), ('state', '=', 'draft')]),
            ('collection', 'account.move', self.env._('Client invoices awaiting collection'),
             [('jakh_certificate_id.contract_id.project_id', '=', self.id), ('state', '=', 'posted'),
              ('move_type', '=', 'out_invoice'), ('amount_residual', '>', 0)]),
        ]
        journey = []
        for key, model, title, domain in journey_specs:
            item = source(model, title, domain)
            journey.append({'key': key, 'label': title, 'available': item is not None,
                            **(item or {'count': None, 'action': None})})
        tasks = []
        for model, title, domain in [
            ('jakh.project.forecast', self.env._('Review submitted cost forecasts'), scope + [('state', '=', 'submitted')]),
            ('jakh.project.variation', self.env._('Resolve pending variations'), scope + [('state', 'in', ['submitted', 'priced'])]),
            ('jakh.claim', self.env._('Check approaching claim notice dates'),
             scope + [('state', 'not in', ['closed', 'rejected']), ('notice_date', '=', False),
                      ('notice_due', '<=', today + timedelta(days=7))]),
        ]:
            item = source(model, title, domain)
            if item and item['count']:
                tasks.append(item)
        for item in journey:
            if item['available'] and item['count'] and item['key'] not in ('progress',):
                tasks.append(item)

        Entry = self.env['jakh.project.control.entry']
        forecasts = Entry.search(company_domain + scope + [
            ('entry_type', '=', 'forecast_final_cost'), ('date', '<=', today)], order='date desc, id desc')
        latest = {}
        for item in forecasts:
            latest.setdefault(item.wbs_id.id, item)
        basis_rows = []
        for row in rows:
            forecast = latest.get(row['wbs_id'])
            wbs = self.env['jakh.wbs'].browse(row['wbs_id'])
            wbs.check_access('read')
            basis_rows.append({'id': wbs.id, 'name': wbs.display_name,
                'actual': row['actual_cost'], 'remaining': row['forecast_to_complete'],
                'forecast': row['forecast_final_cost'], 'budget': row['revised_budget'],
                'basis': self.env._('Approved forecast') if forecast else self.env._('Revised budget fallback'),
                'date': fields.Date.to_string(forecast.date) if forecast else None,
                'stale': bool(forecast and forecast.date < today - timedelta(days=30))})
        fallback = sum(1 for row in basis_rows if row['date'] is None)
        stale = sum(1 for row in basis_rows if row['stale'])
        if fallback:
            target = source('jakh.wbs', self.env._('WBS and forecasts'), scope)
            if target:
                tasks.insert(0, {'label': self.env._('%s WBS lines need an approved forecast', fallback),
                                'count': fallback, 'action': target['action']})

        page = self._jakh_project_page(today)
        snapshot = self.env['jakh.cost.snapshot']
        approved = (snapshot.search(company_domain + scope + [('state', '=', 'approved'), ('period', '<=', today)],
                                    order='period desc, id desc', limit=1)
                    if snapshot.has_access('read') else snapshot.browse())
        baseline_margin = totals['revised_revenue'] - totals['revised_budget'] if rows and has_contract_basis else None
        comparable = bool(approved and approved.history_detail and rows and has_contract_basis)
        cards = []
        for key, label in [
            ('revised_revenue', self.env._('Approved contract value')),
            ('forecast_final_cost', self.env._('Forecast final cost')),
            ('forecast_margin', self.env._('Forecast margin')),
            ('actual_cost', self.env._('Posted project cost')),
            ('certified_revenue', self.env._('Certified value')),
            ('billed_revenue', self.env._('Posted gross billing')),
        ]:
            value = totals[key] if rows and (has_contract_basis or key not in ('revised_revenue', 'forecast_margin')) else None
            if key == 'forecast_margin' and value is not None and value < 0:
                label = self.env._('Forecast loss')
            # R44: a card's number is red when the shared project problem rules say so (project_health.py).
            problem = page['health']['problems'].get(key) if value is not None else None
            cards.append({'key': key, 'label': label, 'value': value, 'problem': problem})
        return {'project_id': self.id, 'project': self.display_name, 'company': self.company_id.display_name, 'page': page,
                'currency': self.company_id.currency_id.name, 'currency_digits': self.company_id.currency_id.decimal_places,
                'as_of': fields.Date.to_string(today),
                'generated_at': fields.Datetime.to_string(fields.Datetime.now()),
                'cards': cards, 'has_basis': bool(rows), 'has_contract_basis': has_contract_basis, 'tasks': tasks, 'journey': journey,
                'contracts': [{'id': c.id, 'name': c.display_name, 'state': c.state,
                               'can_prepare': c.state == 'active' and self.env['jakh.payment.certificate'].has_access('create')}
                              for c in contracts],
                'forecasts': basis_rows, 'fallback_count': fallback, 'stale_count': stale,
                'baseline_margin': baseline_margin,
                'margin_movement': totals['forecast_margin'] - baseline_margin if baseline_margin is not None else None,
                'previous_margin': {
                    'available': comparable,
                    'period': fields.Date.to_string(approved.period) if approved else None,
                    'revenue_change': totals['revised_revenue'] - approved.contract_value if comparable else None,
                    'cost_change': totals['forecast_final_cost'] - approved.forecast_final_cost if comparable else None,
                    'margin_change': totals['forecast_margin'] - approved.estimated_margin if comparable else None},
                'certified_not_billed': totals['certified_revenue'] - totals['billed_revenue'] if rows else None,
                'basis_note': Report._basis_note(),
                'report_order': self.env.user.jakh_workspace_order or [],
                'wip': {'available': bool(approved and approved.history_detail),
                        'period': fields.Date.to_string(approved.period) if approved else None,
                        'earned': approved.earned_revenue if approved and approved.history_detail else None,
                        'billed': approved.billed if approved and approved.history_detail else None,
                        'under_billing': approved.under_billing if approved and approved.history_detail else None,
                        'over_billing': approved.over_billing if approved and approved.history_detail else None},
                'sources': [item for item in [
                    source('jakh.project.contract', self.env._('Contracts and retention'), scope),
                    source('jakh.project.forecast', self.env._('Cost forecasts'), scope),
                    source('jakh.project.variation', self.env._('Variations and changes'), scope),
                    source('jakh.cost.snapshot', self.env._('WIP and month-end evidence'), scope),
                    source('jakh.wip.policy', self.env._('Finance WIP policy'), [], configure=True),
                ] if item]}


class ProjectSalesOrderItem(models.Model):
    _inherit = 'project.project'

    @api.onchange('sale_line_id')
    def _onchange_sale_line_id(self):
        # R44 fix (18 November 2026): a project manager without sales rights could not open a new project or project
        # template ("You do not have enough rights to access the field reinvoiced_sale_order_id"). The engine fills
        # "Sales Order" (reinvoiced_sale_order_id, salespeople only) from the chosen sales order item, and reads it to
        # do so whenever the form opens. That field is not on the form of someone who may not read it, so there is
        # nothing to fill for them; their access stays as it is.
        if not self.has_field_access(self._fields['reinvoiced_sale_order_id'], 'read'):
            return None
        return super()._onchange_sale_line_id()
