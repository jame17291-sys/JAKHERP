"""Named reports for run_report (tickets JA-08 and JA-86).

Every figure comes from JAKH's own report code, run with the asker's rights and roles:

- budget_vs_actual, cost_to_complete and boq_progress: the BOQ & building cost report's calculation
  (``jakh.construction.control``: ``_summary`` and ``_cost_rows``), the figures of the report screen;
- cash_forecast: the project cash flow report's calculation (``jakh.project.cashflow.report``);
- aged_receivables and aged_payables: open posted receivable or payable items, by partner, in the
  buckets current, 1-30, 31-60, 61-90 and over 90 days past due, from the accounting ledger.

The model never sums: the only arithmetic here is the report engines' own and, for cost to
complete, the forecast final cost less the actual cost of the same summary, and the ageing buckets.
"""
from datetime import timedelta
from decimal import Decimal

from odoo import api, fields, models

from ..lib import results as results_lib
from .gateway import ToolRefused

PROJECT_REPORTS = ('budget_vs_actual', 'cost_to_complete', 'boq_progress', 'cash_forecast')
SUMMARY_KEYS = {
    'budget_vs_actual': ('revised_budget', 'commitments', 'actual_cost', 'forecast_final_cost', 'forecast_margin'),
    'cost_to_complete': ('revised_budget', 'actual_cost', 'forecast_final_cost'),
    'boq_progress': ('physical_percent', 'financial_percent', 'billing_percent'),
}
LINE_KEYS = {
    'budget_vs_actual': ('original_budget', 'revised_budget', 'commitments', 'actual_cost'),
    'cost_to_complete': ('revised_budget', 'commitments', 'actual_cost'),
    'boq_progress': ('original_revenue', 'variation_revenue', 'certified_revenue', 'billed_revenue'),
}
BUCKETS = (('current', None, 0), ('1_30', 1, 30), ('31_60', 31, 60), ('61_90', 61, 90), ('over_90', 91, None))


def _money(value):
    return None if value is None else float(Decimal(str(value)).quantize(Decimal('0.01')))


class AssistantReports(models.AbstractModel):
    _name = 'jakh.assistant.reports'
    _description = 'Assistant named reports'

    @api.model
    def _run(self, tool_input, tool_use_id):
        report = tool_input['report']
        as_of = fields.Date.to_date(tool_input['date_to']) if tool_input['date_to'] else fields.Date.context_today(self)
        if report in PROJECT_REPORTS:
            if not tool_input['project_id']:
                raise ToolRefused(self.env._('This report needs a project. Ask which project first.'))
            project = self.env['project.project'].browse(tool_input['project_id']).exists()
            if not project:
                raise ToolRefused(self.env._('That project does not exist or you can\'t open it.'))
            if report == 'cash_forecast':
                return self._cash_forecast(project, tool_input, as_of, tool_use_id)
            return self._cost_report(report, project, as_of, tool_use_id)
        return self._ageing(report, tool_input, as_of, tool_use_id)

    def _link(self, model, record_id):
        return self.env['jakh.assistant.tools']._link(model, record_id)

    def _cost_report(self, report, project, as_of, tool_use_id):
        Control = self.env['jakh.construction.control']
        summary = Control._summary(project, as_of)
        rows = Control._cost_rows(project, as_of)
        head = {'id': 'project:%d' % project.id, 'project': project.display_name, 'as_of': str(as_of),
                'currency': project.company_id.currency_id.name}
        for key in SUMMARY_KEYS[report]:
            value = summary.get(key)
            head[key] = (None if value is None else round(float(value), 2)) if key.endswith('percent') else _money(value)
        if report == 'cost_to_complete':
            forecast, actual = summary.get('forecast_final_cost'), summary.get('actual_cost')
            head['cost_to_complete'] = (None if forecast is None or actual is None else
                                        _money(Decimal(str(forecast)) - Decimal(str(actual))))
        lines = []
        for row in rows:
            line = {'id': 'wbs:%s/boq:%s/location:%s' % (row.get('wbs_id') or 0, row.get('contract_line_id') or 0,
                                                       row.get('location_id') or 0),
                    'wbs': row.get('wbs'), 'boq_item': row.get('boq'), 'building': row.get('building'),
                    'location': row.get('location')}
            for key in LINE_KEYS[report]:
                line[key] = _money(row.get(key))
            lines.append(line)
        source = self._link('project.project', project.id)
        groups = [{'source': source, 'title': '%s · %s' % (report.replace('_', ' ').capitalize(), project.display_name),
                   'rows': [head]}]
        if lines:
            groups.append({'source': source, 'title': 'Lines by WBS', 'rows': lines})
        result, _ids = results_lib.search_results(tool_use_id, groups)
        return result, [{'model': 'project.project', 'id': project.id}]

    def _cash_forecast(self, project, tool_input, as_of, tool_use_id):
        date_from = fields.Date.to_date(tool_input['date_from']) if tool_input['date_from'] else \
            fields.Date.context_today(self)
        date_to = as_of if tool_input['date_to'] else date_from + timedelta(days=180)
        rows = self.env['jakh.project.cashflow.report']._calculation_rows(project, date_from, date_to, 0)
        lines = [{'id': 'period:%s' % row['period'], 'period': str(row['period']), 'cash_in': _money(row['cash_in']),
                  'cash_out': _money(row['cash_out']), 'net_cash': _money(row['net_cash']),
                  'closing_cash': _money(row['closing_cash'])} for row in rows]
        groups = [{'source': self._link('project.project', project.id),
                   'title': 'Cash forecast · %s (opening cash taken as 0)' % project.display_name, 'rows': lines}]
        result, _ids = results_lib.search_results(tool_use_id, groups)
        return result, [{'model': 'project.project', 'id': project.id}]

    def _ageing(self, report, tool_input, as_of, tool_use_id):
        account_type = 'asset_receivable' if report == 'aged_receivables' else 'liability_payable'
        Line = self.env['account.move.line']
        domain = [('parent_state', '=', 'posted'), ('account_id.account_type', '=', account_type),
                  ('reconciled', '=', False), ('amount_residual', '!=', 0), ('company_id', 'in', self.env.companies.ids)]
        if tool_input['project_id']:
            domain.append(('analytic_distribution', 'in', [self._project_account(tool_input['project_id'])]))
        totals = {}
        for line in Line.search_read(domain, ['partner_id', 'amount_residual', 'date_maturity', 'date']):
            due = line['date_maturity'] or line['date']
            days = (as_of - due).days if due else 0
            bucket = next(name for name, low, high in BUCKETS
                          if (low is None or days >= low) and (high is None or days <= high))
            partner = line['partner_id'] or (0, self.env._('No partner'))
            amount = Decimal(str(line['amount_residual'])) * (1 if report == 'aged_receivables' else -1)
            entry = totals.setdefault(partner[0], {'partner': partner[1], **{name: Decimal(0) for name, _l, _h in BUCKETS}})
            entry[bucket] += amount
        rows = []
        for partner_id, entry in sorted(totals.items(), key=lambda item: -sum(item[1][name] for name, _l, _h in BUCKETS)):
            row = {'id': 'partner:%d' % partner_id, 'partner': entry['partner']}
            row.update({name: _money(entry[name]) for name, _l, _h in BUCKETS})
            row['total'] = _money(sum(entry[name] for name, _l, _h in BUCKETS))
            rows.append(row)
        if len(rows) > results_lib.MAX_ROWS:
            return results_lib.over_cap(tool_use_id, len(rows)), []
        title = '%s as of %s (%s)' % (report.replace('_', ' ').capitalize(), as_of, self.env.company.currency_id.name)
        groups = [{'source': self._link('res.company', self.env.company.id), 'title': title, 'rows': rows}]
        result, _ids = results_lib.search_results(tool_use_id, groups)
        return result, [{'model': 'res.partner', 'id': int(row['id'].split(':')[1])} for row in rows]

    def _project_account(self, project_id):
        project = self.env['project.project'].browse(project_id).exists()
        if not project or not project.account_id:
            raise ToolRefused(self.env._('That project has no analytic account to filter by.'))
        return project.account_id.id
