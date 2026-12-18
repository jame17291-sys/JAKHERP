"""Project manager and director dashboard sections (R44, 18 November 2026).

Needs attention today, contract health, contract outlook, open bids and the bid pipeline, beside the existing
key figures and reminders. Each section is read with the user's own access for the active company and appears
only when that access allows it. Projects at risk and contract health use the shared problem rules
(project_health.py); no section invents a figure or a forecast.
"""
from collections import defaultdict

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

from . import project_health
from .project_overview import figures_allowed, _act_window

OUTLOOK_MONTHS = 6
BIDS_SHOWN = 8


class Dashboard(models.AbstractModel):
    _inherit = 'jakh.dashboard'

    @api.model
    def _jakh_delivery_projects(self):
        """Active projects of the active company the user can read, without templates, the internal project or
        demonstration-only projects (as the Projects overview shows them by default)."""
        projects = self.env['project.project'].search(self._jakh_scope() + [('active', '=', True)])
        return projects.filtered(lambda project: not project._jakh_hidden_kind())

    @api.model
    def _jakh_project_statuses(self):
        """{project: (status, health)} for the delivery projects, or None without access to their figures."""
        if not figures_allowed(self.env):
            return None
        projects = self._jakh_delivery_projects()
        summaries = projects._jakh_summaries(fields.Date.context_today(self))
        currency = self.env.company.currency_id
        result = {}
        for project in projects.filtered(lambda row: row.id in summaries):
            result[project] = project_health.describe(self.env, summaries[project.id], currency)
        return result

    @api.model
    def _jakh_attention_today(self, statuses):
        """Rule-based items for today: projects at risk, approvals past their deadline, the user's overdue activities."""
        items, projects = [], []
        today = self._jakh_today()
        if statuses is not None:
            risky = [(project, health) for project, health in statuses.items() if health['status'] in ('at_risk', 'over_budget')]
            risky.sort(key=lambda row: (row[1]['status'] != 'over_budget', -len(row[1]['rules']), row[0].name))
            items.append({'key': 'projects_at_risk', 'label': self.env._('Projects at risk or over budget'), 'count': len(risky),
                          'action': _act_window(self.env._('Projects at risk'), 'project.project',
                                                [('id', 'in', [project.id for project, _health in risky])], ('kanban', 'list', 'form'))})
            projects = [{'id': project.id, 'name': project.display_name, 'status': health['status'],
                         'status_label': health['status_label'],
                         'reasons': [problem['reason'] for problem in health['problems'].values()][:2]}
                        for project, health in risky[:5]]
        late = [row for row in self.env['jakh.approval.inbox'].get_inbox()['waiting'] if row['overdue']]
        items.append({'key': 'late_approvals', 'label': self.env._('Approvals past their deadline'), 'count': len(late),
                      'action': {'type': 'ir.actions.client', 'tag': 'jakh_approvals', 'name': self.env._('My approvals')}})
        overdue = [('user_id', '=', self.env.uid), ('date_deadline', '<', today)]
        items.append({'key': 'overdue_activities', 'label': self.env._('My overdue activities'),
                      'count': self.env['mail.activity'].search_count(overdue),
                      'action': _act_window(self.env._('My overdue activities'), 'mail.activity', overdue)})
        return {'items': items, 'projects': projects}

    @api.model
    def _jakh_contract_health(self, statuses):
        """Delivery projects by status chip, each count opening its projects."""
        if not statuses:
            return False
        groups = defaultdict(list)
        for project, health in statuses.items():
            groups[health['status']].append(project.id)
        return {'rows': [{'key': status, 'label': project_health.status_label(self.env, status), 'count': len(groups[status]),
                          'action': _act_window(project_health.status_label(self.env, status), 'project.project',
                                                [('id', 'in', groups[status])], ('kanban', 'list', 'form'))}
                         for status in project_health.STATUSES],
                'total': len(statuses)}

    @api.model
    def _jakh_contract_outlook(self):
        """Certified revenue in the last six months and approved cash-in forecasts in the next six, by month."""
        if not (self._jakh_readable('jakh.project.control.entry', 'amount') and self._jakh_readable('jakh.project.cash.forecast', 'amount')):
            return False
        today = fields.Date.context_today(self)
        first = today.replace(day=1) - relativedelta(months=OUTLOOK_MONTHS - 1)
        last = today.replace(day=1) + relativedelta(months=OUTLOOK_MONTHS + 1, days=-1)
        scope = self._jakh_scope() + [('project_id.active', '=', True)]
        day = fields.Date.to_string
        certified_domain = scope + [('entry_type', '=', 'certified_revenue'), ('date', '>=', day(first)), ('date', '<=', day(today))]
        certified = dict(self.env['jakh.project.control.entry']._read_group(certified_domain, ['date:month'], ['amount:sum']))
        forecast_domain = scope + [('state', '=', 'approved'), ('cash_direction', '=', 'in'),
                                   ('expected_date', '>', day(today)), ('expected_date', '<=', day(last))]
        forecast = dict(self.env['jakh.project.cash.forecast']._read_group(forecast_domain, ['expected_date:month'], ['amount:sum']))
        months = []
        for index in range(OUTLOOK_MONTHS * 2):
            month = first + relativedelta(months=index)
            key = month.strftime('%Y-%m')
            pick = lambda rows: rows.get(month) or rows.get(fields.Datetime.to_datetime(month)) or 0.0
            months.append({'label': key, 'certified': pick(certified) if month <= today else None,
                           'forecast': pick(forecast) if month + relativedelta(months=1) > today else None})
        ahead = sum(row['forecast'] or 0.0 for row in months)
        return {'months': months, 'forecast_total': ahead, 'certified_total': sum(row['certified'] or 0.0 for row in months),
                'forecast_action': _act_window(self.env._('Approved cash-in forecasts'), 'jakh.project.cash.forecast', forecast_domain),
                'certified_action': _act_window(self.env._('Certified revenue'), 'jakh.project.control.entry', certified_domain)}

    @api.model
    def _jakh_open_bids(self):
        """Open tenders: total expected value, the 12-month win rate when tenders were decided, and the next to close.
        {'available': False} when the user may not read tenders (the project manager's designation does not)."""
        if not self._jakh_readable('crm.lead', 'expected_revenue'):
            return {'available': False}
        domain = self._jakh_scope() + [('type', '=', 'opportunity'), ('won_status', '=', 'pending')]
        Lead = self.env['crm.lead']
        leads = Lead.search(domain, order='date_deadline asc, expected_revenue desc, id')
        gauge = self._jakh_win_rate_gauge()
        rows = [{'id': lead.id, 'name': lead.name, 'client': lead.partner_id.display_name or lead.partner_name or '',
                 'value': lead.expected_revenue, 'deadline': fields.Date.to_string(lead.date_deadline) if lead.date_deadline else None,
                 'overdue': bool(lead.date_deadline and lead.date_deadline < fields.Date.context_today(self)),
                 'action': {'type': 'ir.actions.act_window', 'res_model': 'crm.lead', 'res_id': lead.id,
                            'views': [[False, 'form']], 'target': 'current'}}
                for lead in leads[:BIDS_SHOWN]]
        return {'available': True, 'count': len(leads), 'total': sum(leads.mapped('expected_revenue')),
                'win_rate': gauge['value'] if gauge else None, 'rows': rows,
                'action': _act_window(self.env._('Open tenders'), 'crm.lead', domain, ('list', 'kanban', 'form'))}

    @api.model
    def _jakh_bid_pipeline(self):
        """Open pipeline by stage: all open tenders, and those at 50% probability or more."""
        if not self._jakh_readable('crm.lead', 'expected_revenue'):
            return {'available': False, 'rows': []}
        domain = self._jakh_scope() + [('type', '=', 'opportunity'), ('won_status', '=', 'pending')]
        Lead = self.env['crm.lead']
        total = Lead._read_group(domain, ['stage_id'], ['expected_revenue:sum'], order='stage_id')
        likely = dict(Lead._read_group(domain + [('probability', '>=', 50)], ['stage_id'], ['expected_revenue:sum']))
        rows = [{'label': stage.display_name if stage else self.env._('No stage'), 'total': amount or 0.0,
                 'likely': likely.get(stage, 0.0) or 0.0,
                 'action': _act_window(stage.display_name if stage else self.env._('No stage'), 'crm.lead',
                                       domain + [('stage_id', '=', stage.id or False)], ('list', 'kanban', 'form'))}
                for stage, amount in total]
        return {'available': True, 'rows': rows}

    @api.model
    def _jakh_project_sections(self):
        """The R44 sections a project manager's or director's dashboard adds to its key figures and reminders."""
        statuses = self._jakh_project_statuses()
        return {'attention': self._jakh_attention_today(statuses), 'health': self._jakh_contract_health(statuses),
                'outlook': self._jakh_contract_outlook(), 'bids': self._jakh_open_bids(), 'pipeline': self._jakh_bid_pipeline()}
