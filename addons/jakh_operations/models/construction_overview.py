"""Readable construction overviews over the existing permission-filtered datasets.

No parallel cost calculation or privileged business-data read: the same report
models and aggregate fields used by the spreadsheets remain the source.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError


SOURCES = {
    'D1': ('jakh.project.portfolio.summary', 'project_id', ('revised_budget', 'actual', 'forecast', 'margin')),
    'D2': ('jakh.project.cost.analysis', 'project_id', ('budget', 'commitment', 'actual', 'certified')),
    'D3': ('jakh.plant.utilisation', 'equipment_id', ('worked_hours', 'idle_hours', 'recorded_hours')),
    'D4': ('stock.quant', 'location_id', ('quantity', 'reserved_quantity')),
    'D5': ('jakh.project.cost.analysis', 'project_id', ('certified', 'billed', 'actual')),
    'D6': ('jakh.assurance.case', 'kind', ('__count',)),
    # Procurement (R45): its own overview, procurement_dashboard.py.
    'D7': ('purchase.order', 'partner_id', ('amount_untaxed',)),
}


class ConstructionOverview(models.Model):
    _inherit = 'spreadsheet.dashboard'

    @api.model
    def _jakh_reporting_companies(self, model_name):
        """The companies a construction dashboard reports on (R45, 19 November 2026): those the reader has switched on
        that hold records of ``model_name``, in one currency (the current company's when they differ), the current
        company first when it holds any; the current company alone when none does. Figures are never converted
        between currencies (a database may hold no exchange rates). An administrator works with every demonstration
        company active, and the current one may hold none of the data (the demo walkthrough: every dashboard empty)."""
        active, current = self.env.companies, self.env.company
        holding = self.env['res.company'].union(*(company for company, in self.env[model_name]._read_group(
            [('company_id', 'in', active.ids)], ['company_id'], [])))
        if len(holding.currency_id) > 1:
            holding = holding.filtered(lambda company: company.currency_id == current.currency_id)
        if not holding:
            return current
        return (holding & current) | (holding - current)

    @api.model
    def get_jakh_construction_overview(self, dashboard_id, project_id=False):
        """Read-only presentation of the user's accessible facts, over the companies _jakh_reporting_companies chooses."""
        if type(dashboard_id) is not int:
            raise AccessError(self.env._('This dashboard is not available.'))
        dashboard = self.browse(dashboard_id).exists()
        if len(dashboard) != 1:
            raise AccessError(self.env._('This dashboard is not available.'))
        dashboard.check_access('read')
        code = dashboard.jakh_construction_code
        if code not in SOURCES:
            raise AccessError(self.env._('This dashboard is not available.'))
        model_name, group_field, measures = SOURCES[code]
        Model = self.env[model_name]
        Model.check_access('read')
        if code == 'D7':
            return self._jakh_procurement_overview(dashboard, project_id)
        companies = self._jakh_reporting_companies(model_name)
        company = companies[:1]
        domain = [('company_id', 'in', companies.ids)]
        projects = []
        if 'project_id' in Model._fields:
            projects = [{'id': p.id, 'name': p.display_name} for p, in Model._read_group(domain, ['project_id'], []) if p]
            projects.sort(key=lambda p: p['name'])
            if project_id:
                if type(project_id) is not int or project_id not in {p['id'] for p in projects}:
                    raise AccessError(self.env._('This project is not available in this dashboard.'))
                domain.append(('project_id', '=', project_id))
        elif project_id:
            raise AccessError(self.env._('This dashboard is organised by stock location.'))

        descriptions = {
            'D1': self.env._('A clear view of budgets, cost and forecast across your projects.'),
            'D2': self.env._('Keep each project budget, commitment and actual cost in view.'),
            'D3': self.env._('See recorded machine hours and where time is being used.'),
            'D4': self.env._('See what is on hand, where it is stored and what is reserved.'),
            'D5': self.env._('Follow certified work, billing and project cost together.'),
            'D6': self.env._('Keep inspections, actions and follow-up work in view.'),
        }
        empty_notes = {
            'D3': self.env._('Machine hours appear here when your site team links equipment to approved site diaries.'),
            'D4': self.env._('Stock appears here after receipts and inventory movements are recorded.'),
            'D6': self.env._('Inspections and site actions appear here as your team records them.'),
        }
        columns = [{'key': m, 'label': self.env._('Records') if m == '__count' else Model._fields[m].get_description(self.env)['string']}
                   for m in measures]
        aggregates = [m + ':sum' if m != '__count' else '__count' for m in measures]
        monetary = code in ('D1', 'D2', 'D5')
        groupby = [group_field]
        if code == 'D4':
            # Different products can use different units. Show their quantities
            # separately instead of presenting a misleading grand quantity.
            groupby.append('product_id')
        grouped = Model._read_group(domain, groupby, aggregates)
        rows = []
        selections = dict(Model._fields[group_field]._description_selection(self.env)) if code == 'D6' else {}
        for group in grouped:
            entity = group[0]
            values = dict(zip(measures, group[len(groupby):]))
            name = (selections.get(entity, entity) or self.env._('Unassigned')) if code == 'D6' else entity.display_name if entity else self.env._('Unassigned')
            row = {'key': str(entity if code == 'D6' else entity.id or 0), 'name': name,
                   'values': {m: float(v or 0) for m, v in values.items()},
                   'domain': domain + [(group_field, '=', entity if code == 'D6' else entity.id or False)]}
            if code == 'D4':
                product = group[1]
                row.update(key=row['key'] + '-' + str(product.id or 0), name=product.display_name if product else self.env._('Unassigned'),
                           detail=name, detail_key=entity.id or 0, unit=product.uom_id.display_name if product else '')
                row['domain'].append(('product_id', '=', product.id or False))
            rows.append(row)
        totals = {m: sum(r['values'][m] for r in rows) for m in measures}
        rows.sort(key=lambda r: (-abs(r['values'][measures[0]]), r['name']))
        kpis = [{'label': c['label'], 'value': totals[c['key']], 'unit': company.currency_id.name if monetary else self.env._('hours') if code == 'D3' else '',
                 'key': c['key']} for c in columns]
        if code == 'D4':
            kpis = [
                {'label': self.env._('Stock lines'), 'value': len(rows), 'unit': '', 'key': 'lines'},
                {'label': self.env._('Locations'), 'value': len({str(g[0].id) for g in grouped}), 'unit': '', 'key': 'locations'},
                {'label': self.env._('Products'), 'value': len({str(g[1].id) for g in grouped}), 'unit': '', 'key': 'products'},
            ]
            totals = {}  # No sum across incompatible product units.
        if code == 'D6':
            overdue_domain = domain + [('state', 'not in', ['closed', 'cancelled']),
                                       ('due_date', '<', fields.Date.context_today(Model))]
            kpis += [
                {'label': self.env._('Open actions'), 'value': Model.search_count(domain + [('state', 'not in', ['closed', 'cancelled'])]), 'unit': '', 'key': 'open', 'domain': domain + [('state', 'not in', ['closed', 'cancelled'])]},
                {'label': self.env._('Overdue actions'), 'value': Model.search_count(overdue_domain), 'unit': '', 'key': 'overdue', 'domain': overdue_domain},
            ]
        accessible = self.search([('jakh_construction_code', 'in', list(SOURCES))])
        return {
            'id': dashboard.id, 'code': code, 'name': dashboard.name, 'description': descriptions[code],
            'company': ', '.join(companies.mapped('display_name')), 'company_id': company.id, 'currency': company.currency_id.name,
            'monetary': monetary, 'generated_at': fields.Datetime.to_string(fields.Datetime.now()),
            'navigation': [{'id': d.id, 'code': d.jakh_construction_code, 'name': d.name} for d in accessible.sorted('jakh_construction_code')],
            'projects': projects, 'project_id': project_id or False,
            'columns': columns, 'rows': rows, 'totals': totals, 'kpis': kpis,
            'model': model_name, 'domain': domain,
            'empty_note': empty_notes.get(code, self.env._('Your figures will appear as approved project records are added.')),
            'group_label': self.env._('Product and location') if code == 'D4' else self.env._('Action type') if code == 'D6' else self.env._('Equipment') if code == 'D3' else self.env._('Project'),
            'chart_label': self.env._('Actions by type') if code == 'D6' else self.env._('Recorded hours by equipment') if code == 'D3' else self.env._('Stock lines by location') if code == 'D4' else self.env._('Project comparison'),
            'source_note': self.env._('Portfolio figures follow the hourly refresh.') if code == 'D1' else self.env._('Based on the records you can access in the selected company.'),
        }
