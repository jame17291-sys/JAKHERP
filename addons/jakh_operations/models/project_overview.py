"""Projects overview, project page data and red problem numbers (R44, 18 November 2026).

My Work > Projects keeps its menu and window action (the release compares every user's menu actions exactly);
its kanban shows one card per project with the figures the dashboard portfolio already calculates, and a summary
strip over the projects the search shows. The project page extends the existing project overview client action.

Every figure is read with the user's own access, for the selected companies, from the existing CVR and
construction-control calculations (no new basis, no invented figure). Which figures are problems comes from
project_health.py only.
"""
from collections import defaultdict
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.fields import Domain

from . import project_health
from .procurement import FINANCIAL, REPORT_READ_ROLES, require_role

OVERVIEW_LIMIT = 500
DEMO_MARKER = 'DEMO ONLY'
LINE_RULES = ('overrun', 'forecast_below_actual', 'cpi', 'spi')


def _act_window(name, model, domain, views=('list', 'form'), context=None):
    return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model, 'target': 'current',
            'views': [[False, view] for view in views], 'domain': domain,
            'context': {'create': False, 'search_disable_custom_filters': True, **(context or {})}}


def figures_allowed(env):
    """Money figures need Financial Data, a project report role and the project-control ledger (as the dashboard)."""
    user = env.user
    return (user.has_group(FINANCIAL) and any(user.has_group('jakh_core.' + role) for role in REPORT_READ_ROLES)
            and env['jakh.project.control.entry'].has_access('read'))


class ConstructionControlProblems(models.AbstractModel):
    _inherit = 'jakh.construction.control'

    @api.model
    def _jakh_cvr(self, project):
        """A CVR for ``project`` as of today, generated as the user would generate it (rows and audit event)."""
        report = self.env['jakh.project.control.report'].create({
            'project_id': project.id, 'as_of_date': fields.Date.context_today(self)})
        report.action_generate()
        return report

    @api.model
    def action_open_problem(self, project_id, rule):
        """Open what explains a red number: the CVR's WBS lines the rule flags, the CVR, or the certificates."""
        if type(project_id) is not int or project_id < 1 or (rule not in project_health.RULE_TARGET and rule != 'cvr'):
            raise ValidationError(self.env._('Choose a project and a problem to explore.'))
        project = self._scope(self.env['project.project'].browse(project_id))
        target = project_health.RULE_TARGET.get(rule, 'cvr')
        if target == 'certificates':
            self.env['jakh.payment.certificate'].check_access('read')
            return _act_window(self.env._('Measured payment certificates · %s', project.display_name), 'jakh.payment.certificate',
                               [('contract_id.project_id', '=', project.id), ('company_id', '=', project.company_id.id)])
        report = self._jakh_cvr(project)
        if target == 'cvr':
            return {'type': 'ir.actions.act_window', 'res_model': report._name, 'res_id': report.id, 'name': report.name,
                    'views': [[False, 'form']], 'target': 'current',
                    'context': {'allowed_company_ids': project.company_id.ids}}
        lines = report.line_ids.filtered(lambda line: rule in project_health.evaluate(project_health.cvr_row_figures(line)))
        titles = {'overrun': self.env._('WBS lines over budget'), 'forecast_below_actual': self.env._('WBS lines with posted cost above forecast'),
                  'cpi': self.env._('WBS lines with CPI below 1'), 'spi': self.env._('WBS lines with SPI below 1')}
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.project.control.report.line',
                'name': '%s · %s' % (report.name, titles[rule]), 'target': 'current',
                'views': [[self.env.ref('jakh_operations.control_report_line_list').id, 'list']],
                'domain': [('wizard_id', '=', report.id), ('id', 'in', lines.ids)],
                'context': {'create': False, 'allowed_company_ids': project.company_id.ids}}


class ProjectControlReportLineProblems(models.TransientModel):
    _inherit = 'jakh.project.control.report.line'

    jakh_problem_forecast = fields.Boolean(compute='_compute_jakh_problems', string='Forecast is a problem')
    jakh_problem_margin = fields.Boolean(compute='_compute_jakh_problems', string='Margin is a problem')
    jakh_problem_cpi = fields.Boolean(compute='_compute_jakh_problems', string='CPI is a problem')
    jakh_problem_spi = fields.Boolean(compute='_compute_jakh_problems', string='SPI is a problem')
    jakh_attention = fields.Char(compute='_compute_jakh_problems', string='Attention',
                                 help='Why a number in this row is red: the shared project problem rules.')

    @api.depends('revised_budget', 'forecast_final_cost', 'actual_cost', 'revised_revenue', 'forecast_margin',
                 'earned_value', 'planned_value')
    @api.depends_context('lang')
    def _compute_jakh_problems(self):
        for line in self:
            described = project_health.describe(self.env, project_health.cvr_row_figures(line), line.currency_id)
            problems = described['problems']
            line.jakh_problem_forecast = 'forecast_final_cost' in problems
            line.jakh_problem_margin = 'forecast_margin' in problems
            line.jakh_problem_cpi = 'cost_performance_index' in problems
            line.jakh_problem_spi = 'schedule_performance_index' in problems
            line.jakh_attention = '; '.join(problem['reason'] for problem in problems.values()) or False


class PortfolioSummaryProblems(models.Model):
    _inherit = 'jakh.project.portfolio.summary'

    jakh_problem_forecast = fields.Boolean(compute='_compute_jakh_problems', groups=FINANCIAL, string='Forecast is a problem')
    jakh_problem_margin = fields.Boolean(compute='_compute_jakh_problems', groups=FINANCIAL, string='Margin is a problem')
    jakh_problem_cpi = fields.Boolean(compute='_compute_jakh_problems', groups=FINANCIAL, string='CPI is a problem')
    jakh_problem_spi = fields.Boolean(compute='_compute_jakh_problems', groups=FINANCIAL, string='SPI is a problem')
    jakh_attention = fields.Char(compute='_compute_jakh_problems', groups=FINANCIAL, string='Attention',
                                 help='Why a number in this row is red: the shared project problem rules, on the refreshed figures.')

    def _jakh_figures(self):
        """This row's refreshed figures. Its stored indices are 0 without a basis: CPI has one when actual cost is
        positive; an SPI of 0 cannot be told from no planned value, so it counts as not enough data."""
        self.ensure_one()
        contract = self.contract_value
        return {'revised_budget': self.revised_budget, 'forecast_final_cost': self.forecast, 'actual_cost': self.actual,
                'revised_revenue': contract, 'forecast_margin': self.margin,
                'cost_performance_index': self.cpi if self.actual > 0 else None,
                'schedule_performance_index': self.spi or None,
                'physical_percent': self.physical_percent or None,
                'financial_percent': self.certified * 100 / contract if contract > 0 else None}

    @api.depends('revised_budget', 'forecast', 'actual', 'contract_value', 'margin', 'cpi', 'spi', 'physical_percent', 'certified')
    @api.depends_context('lang')
    def _compute_jakh_problems(self):
        for row in self:
            problems = project_health.describe(self.env, row._jakh_figures(), row.currency_id)['problems']
            row.jakh_problem_forecast = 'forecast_final_cost' in problems
            row.jakh_problem_margin = 'forecast_margin' in problems
            row.jakh_problem_cpi = 'cost_performance_index' in problems
            row.jakh_problem_spi = 'schedule_performance_index' in problems
            row.jakh_attention = '; '.join(problem['reason'] for problem in problems.values()) or False


class ProjectOverview(models.Model):
    _inherit = 'project.project'

    jakh_overview_card = fields.Json(compute='_compute_jakh_overview_card', string='Project overview card',
                                     exportable=False, help='What the Projects overview card shows, read with your own access.')
    jakh_overview_hidden = fields.Boolean(compute='_compute_jakh_overview_hidden', search='_search_jakh_overview_hidden',
                                          string='Template, internal or demonstration only',
                                          help='Hidden from the Projects overview by default: project templates, the internal '
                                               'project of each company and projects named "DEMO ONLY".')

    @api.model
    def _jakh_internal_project_ids(self):
        # The timesheets' "Internal" project of each of the user's own companies (a project in another company is
        # outside the user's project rules anyway). Read as the user: no elevated access.
        companies = self.env.user.company_ids
        if 'internal_project_id' not in companies._fields:
            return []
        return companies.internal_project_id.ids

    def _jakh_hidden_kind(self):
        """Templates, the companies' internal projects and demonstration-only projects are hidden by default."""
        self.ensure_one()
        if self.is_template:
            return 'template'
        if self.id in self._jakh_internal_project_ids():
            return 'internal'
        if (self.name or '').upper().startswith(DEMO_MARKER):
            return 'demo'
        return False

    def _compute_jakh_overview_hidden(self):
        internal = set(self._jakh_internal_project_ids())
        for project in self:
            project.jakh_overview_hidden = bool(project.is_template or project.id in internal
                                                or (project.name or '').upper().startswith(DEMO_MARKER))

    def _search_jakh_overview_hidden(self, operator, value):
        if operator not in ('in', 'not in'):
            return NotImplemented
        wanted = set(value) if operator == 'in' else {True, False} - set(value)
        hidden = (Domain('is_template', '=', True) | Domain('name', '=ilike', DEMO_MARKER + '%')
                  | Domain('id', 'in', self._jakh_internal_project_ids()))
        if wanted == {True}:
            return hidden
        if wanted == {False}:
            return ~hidden
        return Domain.TRUE if wanted else Domain.FALSE

    def _jakh_summaries(self, today):
        """{project id: construction-control summary} for the projects of the selected companies, or {} without the
        access the figures need. One query per fact type for all of them (the dashboard's own method)."""
        scoped = self.filtered(lambda project: isinstance(project.id, int) and project.company_id in self.env.companies)
        if not scoped or not figures_allowed(self.env):
            return {}
        Control = self.env['jakh.construction.control']
        try:
            return Control._summaries(Control._scope_many(scoped), today)
        except AccessError:
            return {}

    def _jakh_counts(self, model, domain):
        """{project id: count} of ``model`` records the user can read, else None (never a misleading 0)."""
        if model not in self.env or not self.env[model].has_access('read'):
            return None
        groups = self.env[model]._read_group(domain + [('project_id', 'in', self.ids)], ['project_id'], ['__count'])
        return {project.id: count for project, count in groups}

    def _compute_jakh_overview_card(self):
        today = fields.Date.context_today(self)
        summaries = self._jakh_summaries(today)
        real = self.filtered(lambda project: isinstance(project.id, int))
        alerts = real._jakh_counts('jakh.project.threshold.alert', [('state', 'in', ['open', 'escalated'])])
        cases = real._jakh_counts('jakh.assurance.case', [('state', 'not in', ['closed', 'cancelled'])])
        retention = defaultdict(float)
        if summaries and self.env['jakh.project.contract'].has_access('read'):
            for contract in self.env['jakh.project.contract'].search([('project_id', 'in', list(summaries)), ('state', 'in', ['active', 'closed'])]):
                retention[contract.project_id.id] += contract.retention_held
        for project in self:
            summary = summaries.get(project.id)
            card = {
                'client': project.partner_id.display_name or '', 'manager': project.user_id.name or '',
                'company': project.company_id.name or '', 'currency': project.company_id.currency_id.name or '',
                'hidden_kind': project._jakh_hidden_kind() if isinstance(project.id, int) else False,
                'exceptions': None if alerts is None else alerts.get(project.id, 0),
                'actions': None if cases is None else cases.get(project.id, 0),
                'figures': bool(summary),
            }
            if summary:
                card.update({
                    'contract_value': summary['revised_revenue'], 'forecast_margin': summary['forecast_margin'],
                    'revised_budget': summary['revised_budget'], 'forecast_final_cost': summary['forecast_final_cost'],
                    'physical_percent': summary['physical_percent'], 'financial_percent': summary['financial_percent'],
                    'billing_percent': summary['billing_percent'],
                    'cost_performance_index': summary['cost_performance_index'],
                    'schedule_performance_index': summary['schedule_performance_index'],
                    'retention_held': retention.get(project.id, 0.0),
                    'health': project_health.describe(self.env, summary, project.company_id.currency_id),
                })
            project.jakh_overview_card = card

    def action_jakh_open_overview_page(self):
        """A card opens the project page when the user may read its figures, else the project form."""
        self.ensure_one()
        self.check_access('read')
        if figures_allowed(self.env) and self.company_id in self.env.companies:
            return self.action_jakh_project_workspace()
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id,
                'views': [[False, 'form']], 'target': 'current'}

    def action_jakh_open_problem(self, rule):
        """A red number on a card: the project's own explanation (jakh.construction.control.action_open_problem)."""
        self.ensure_one()
        return self.env['jakh.construction.control'].action_open_problem(self.id, rule)

    @api.model
    def get_jakh_overview_summary(self, domain=None):
        """The strip above the cards: totals over the projects the current search shows (at most OVERVIEW_LIMIT),
        per company currency, each linking to its records; projects at risk come from the shared rules."""
        if domain is not None and not isinstance(domain, list):
            raise ValidationError(self.env._('The project search could not be read.'))
        projects = self.search(list(domain or []) + [('company_id', 'in', self.env.companies.ids)], limit=OVERVIEW_LIMIT)
        today = fields.Date.context_today(self)
        result = {'project_count': len(projects), 'limited': len(projects) == OVERVIEW_LIMIT,
                  'figures': figures_allowed(self.env), 'currencies': []}
        if not result['figures'] or not projects:
            return result
        summaries = projects._jakh_summaries(today)
        retention = defaultdict(float)
        Contract = self.env['jakh.project.contract']
        contracts = (Contract.search([('project_id', 'in', projects.ids), ('state', 'in', ['active', 'closed'])])
                     if Contract.has_access('read') else Contract)
        for contract in contracts:
            retention[contract.project_id.id] += contract.retention_held
        by_currency = defaultdict(lambda: self.browse())
        for project in projects.filtered(lambda row: row.id in summaries):
            by_currency[project.company_id.currency_id] |= project
        for currency, group in sorted(by_currency.items(), key=lambda item: item[0].name):
            ids = group.ids
            risky = group.filtered(lambda project: project_health.status_of(summaries[project.id]) in ('at_risk', 'over_budget'))
            total = lambda key: sum(summaries[project_id][key] for project_id in ids)
            entries = lambda kind: _act_window(self.env._('Project-control audit'), 'jakh.project.control.entry',
                                               [('project_id', 'in', ids), ('entry_type', '=', kind), ('date', '<=', fields.Date.to_string(today))])
            contract_action = _act_window(self.env._('Project contracts'), 'jakh.project.contract',
                                          [('id', 'in', contracts.filtered(lambda row: row.project_id.id in ids).ids)])
            result['currencies'].append({'currency': currency.name, 'projects': len(ids), 'tiles': [
                {'key': 'contract_value', 'label': self.env._('Revised contract value'), 'value': total('revised_revenue'), 'action': contract_action},
                {'key': 'committed', 'label': self.env._('Committed cost'), 'value': total('commitments'), 'action': entries('commitment')},
                {'key': 'billed', 'label': self.env._('Billed to date'), 'value': total('billed_revenue'), 'action': entries('billed_revenue')},
                {'key': 'retention', 'label': self.env._('Retention held'), 'value': sum(retention[project_id] for project_id in ids), 'action': contract_action},
                {'key': 'at_risk', 'label': self.env._('Projects at risk'), 'value': len(risky), 'unit': 'count', 'problem': bool(risky),
                 'action': _act_window(self.env._('Projects at risk'), 'project.project', [('id', 'in', risky.ids)], ('kanban', 'list', 'form'))},
            ]})
        return result

    # ------------------------------------------------------------------ project page (project overview)

    def _jakh_project_page(self, today):
        """The project page sections over the existing CVR, certificates and cost analysis. Requires the workspace
        scope (Financial Data, the project company selected) which the caller has checked."""
        self.ensure_one()
        Control = self.env['jakh.construction.control']
        summary = Control._summaries(Control._scope_many(self), today)[self.id]
        currency = self.company_id.currency_id
        health = project_health.describe(self.env, summary, currency)
        found = project_health.evaluate(summary)
        spi, cpi = summary['schedule_performance_index'], summary['cost_performance_index']
        headline = {
            'project': self.display_name,
            'cost': 'over' if 'overrun' in found else ('no_budget' if summary['revised_budget'] <= 0 else 'within'),
            'schedule': 'unknown' if spi is None else ('behind' if 'spi' in found else 'on_track'),
            'overrun': found.get('overrun', {}).get('amount'), 'spi': spi, 'cpi': cpi,
            'margin_loss': found.get('margin', {}).get('amount'),
            'lag_points': found.get('certification_lag', {}).get('points'),
            'cpi_problem': 'cpi' in found,
        }
        contracts = self.env['jakh.project.contract'].search([('project_id', '=', self.id), ('state', 'in', ['active', 'closed'])])
        retention = sum(contracts.mapped('retention_held'))
        revised = summary['revised_revenue']
        percent = lambda value: value * 100 / revised if revised > 0 and value is not None else None
        receipts = summary['matched_receipts']
        page = {
            'health': health, 'headline': headline,
            'status_tiles': [
                {'key': 'original_revenue', 'label': self.env._('Original contract value'), 'value': summary['original_revenue']},
                {'key': 'variation_revenue', 'label': self.env._('Approved variations'), 'value': summary['variation_revenue']},
                {'key': 'revised_revenue', 'label': self.env._('Revised contract value'), 'value': revised},
                {'key': 'commitments', 'label': self.env._('Committed cost'), 'value': summary['commitments']},
            ],
            'billing_tiles': [
                {'key': 'revised_revenue', 'label': self.env._('Revised contract value'), 'value': revised},
                {'key': 'certified_revenue', 'label': self.env._('Certified to date'), 'value': summary['certified_revenue']},
                {'key': 'billed_revenue', 'label': self.env._('Billed to date'), 'value': summary['billed_revenue']},
                {'key': 'remaining', 'label': self.env._('Remaining to bill'), 'value': revised - summary['billed_revenue'] if revised > 0 else None},
                {'key': 'retention', 'label': self.env._('Retention held'), 'value': retention},
            ],
            'bars': [
                {'key': 'physical', 'label': self.env._('Physical progress'), 'value': summary['physical_percent']},
                {'key': 'certified', 'label': self.env._('Certified'), 'value': summary['financial_percent'],
                 'problem': health['problems'].get('financial_percent')},
                {'key': 'billed', 'label': self.env._('Billed to client'), 'value': summary['billing_percent']},
                {'key': 'collected', 'label': self.env._('Cash collected (tax-inclusive receipts)'), 'value': percent(receipts)},
            ],
            'progress_billing': self._jakh_progress_billing(today),
            'cost_types': self._jakh_cost_types(today, summary['actual_cost']),
            'todo': self._jakh_project_todo(),
            'links': self._jakh_project_links(),
            'wip': self._jakh_wip_rows(today, currency),
        }
        return page

    def _jakh_progress_billing(self, today):
        """Certified to date against each BOQ line's contract value (active and closed contracts)."""
        Line = self.env['jakh.project.contract.line']
        lines = Line.search([('contract_id.project_id', '=', self.id), ('contract_id.state', 'in', ['active', 'closed'])])
        certified = dict(self.env['jakh.project.control.entry']._read_group(
            [('project_id', '=', self.id), ('entry_type', '=', 'certified_revenue'), ('date', '<=', today),
             ('contract_line_id', 'in', lines.ids)], ['contract_line_id'], ['amount:sum']))
        rows = []
        for line in lines:
            value = line.quantity * line.unit_price
            done = certified.get(line, 0.0)
            rows.append({'id': line.id, 'code': line.code, 'name': line.name, 'value': value, 'certified': done,
                         'percent': done * 100 / value if value > 0 else None})
        rows.sort(key=lambda row: (-row['value'], row['code'] or '', row['id']))
        return rows

    def _jakh_cost_types(self, today, actual_total):
        """Posted actual cost by cost type from the cost analysis, which adds up to the CVR's actual cost."""
        Analysis = self.env['jakh.project.cost.analysis']
        if not Analysis.has_access('read'):
            return None
        labels = dict(Analysis._fields['cost_type']._description_selection(self.env))
        groups = Analysis._read_group([('project_id', '=', self.id), ('date', '<=', today)], ['cost_type'], ['actual:sum'])
        rows = [{'key': key or 'unallocated', 'label': labels.get(key or 'unallocated', key), 'amount': amount or 0.0}
                for key, amount in groups if amount]
        rows.sort(key=lambda row: -abs(row['amount']))
        return {'rows': rows, 'total': sum(row['amount'] for row in rows), 'cvr_actual': actual_total}

    def _jakh_project_todo(self):
        """This project's open activities assigned to the viewer and the approvals waiting for the viewer."""
        items = []
        Activity = self.env['mail.activity']
        mine = Activity.search([('user_id', '=', self.env.uid)], limit=1000)
        found = self.env['mail.activity']
        by_model = defaultdict(list)
        for activity in mine:
            by_model[activity.res_model].append(activity)
        for model, activities in by_model.items():
            if model == self._name:
                found |= Activity.browse([a.id for a in activities if a.res_id == self.id])
                continue
            if model not in self.env or 'project_id' not in self.env[model]._fields or not self.env[model].has_access('read'):
                continue
            records = self.env[model].search([('id', 'in', [a.res_id for a in activities]), ('project_id', '=', self.id)])
            found |= Activity.browse([a.id for a in activities if a.res_id in records.ids])
        if found:
            overdue = found.filtered(lambda activity: activity.date_deadline and activity.date_deadline < fields.Date.context_today(self))
            items.append({'key': 'activities', 'label': self.env._('My open activities on this project'), 'count': len(found),
                          'overdue': len(overdue), 'action': _act_window(self.env._('My open activities on this project'),
                                                                         'mail.activity', [('id', 'in', found.ids)])})
        waiting = [row for row in self.env['jakh.approval.inbox'].get_inbox()['waiting']
                   if self.env[row['model']].browse(row['id'])._jakh_approval_project() == self]
        if waiting:
            items.append({'key': 'approvals', 'label': self.env._('Approvals waiting for me'), 'count': len(waiting),
                          'overdue': sum(1 for row in waiting if row['overdue']),
                          'action': {'type': 'ir.actions.client', 'tag': 'jakh_approvals', 'name': self.env._('My Approvals')}})
        return items

    def _jakh_project_links(self):
        """Quick links to this project's records, each only when the user may read them."""
        scope = [('company_id', '=', self.company_id.id)]
        specs = [
            ('estimate', 'jakh.estimate', self.env._('Estimate'), [('project_id', '=', self.id)]),
            ('boq', 'jakh.project.contract.line', self.env._('BOQ'), [('contract_id.project_id', '=', self.id)]),
            ('wbs', 'jakh.wbs', self.env._('WBS & Budgets'), [('project_id', '=', self.id)]),
            ('subcontracts', 'jakh.subcontract.service.entry', self.env._('Subcontracts'), [('project_id', '=', self.id)]),
            ('variations', 'jakh.project.variation', self.env._('Variations'), [('project_id', '=', self.id)]),
            ('cvr', 'jakh.project.control.report', self.env._('CVR'), None),
            ('certificates', 'jakh.payment.certificate', self.env._('Payment certificates'), [('contract_id.project_id', '=', self.id)]),
            ('invoices', 'account.move', self.env._('Invoices'), [('jakh_certificate_id.contract_id.project_id', '=', self.id)]),
        ]
        links = []
        for key, model, label, domain in specs:
            if model not in self.env or not self.env[model].has_access('read'):
                continue
            if domain is None:  # the CVR is generated for this project when opened (action_open_problem 'cvr')
                links.append({'key': key, 'label': label, 'rule': 'cvr'})
            else:
                links.append({'key': key, 'label': label, 'action': _act_window(label, model, domain + scope)})
        return links

    def _jakh_wip_rows(self, today, currency):
        """The CVR's WBS rows: original budget, approved changes, current budget, committed, actual and forecast."""
        rows = self.env['jakh.project.control.report']._calculation_rows(self, today)
        wbs = {row.id: row for row in self.env['jakh.wbs'].browse([row['wbs_id'] for row in rows])}
        result = []
        for row in rows:
            described = project_health.describe(self.env, project_health.cvr_row_figures(row), currency)
            result.append({'id': row['wbs_id'], 'name': wbs[row['wbs_id']].display_name,
                           'original_budget': row['original_budget'], 'approved_changes': row['revised_budget'] - row['original_budget'],
                           'revised_budget': row['revised_budget'], 'commitments': row['commitments'],
                           'actual_cost': row['actual_cost'], 'forecast_final_cost': row['forecast_final_cost'],
                           'problems': described['problems']})
        return result

