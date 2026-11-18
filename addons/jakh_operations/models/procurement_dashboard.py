"""The Procurement dashboard (D7, release R45, 18 November 2026).

The owner, 18 November 2026: "procurement has no dashboards". D7 shows, for the selected company and optionally one
project, from the records the reader may open (their own rights and record rules, never more):

Companies: those the reader has switched on that have purchase orders (an administrator works with every demonstration
company active, and the current one may have none). Figures are never converted between currencies (a database may
hold no exchange rates): when those companies use different currencies, only the ones in the current company's
currency are shown.

- cards: ordered in the last 12 months, open requests for quotation, open purchase orders, late deliveries (red
  when any), requisitions waiting for an order, requisition to order (average days), on-time deliveries (red
  below the target), projects whose purchases are committed above their budget (red when any); each opens the
  records behind it;
- a headline sentence built from those figures by fixed rules (not presented as AI);
- suppliers: ordered, still open, orders and on-time deliveries, with the comparison chart;
- spend by month over the last 12 months, and committed against budget by project (material, subcontract and
  plant cost types), a project over its budget in red.

It is shown to managers and procurement only: both may read purchase amounts and budgets (financial roles).
Storekeepers keep "Procurement & stores" (D4), which shows quantities, not money.
"""
import datetime

from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools.misc import format_amount, format_date

RFQ_STATES = ['draft', 'sent', 'to approve']
ORDER_STATES = ['purchase', 'done']
WAITING_REQUESTS = ['submitted', 'approved']
# The project cost types bought through purchasing and subcontracts.
PROCUREMENT_COST_TYPES = ['material', 'subcontract', 'equipment']
ON_TIME_TARGET = 90.0
MONTHS = 12


def month_start(day):
    return day.replace(day=1)


def next_month(day):
    return (day.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)


class ProcurementDashboard(models.Model):
    _inherit = 'spreadsheet.dashboard'

    @api.model
    def _jakh_procurement_companies(self):
        """The active companies with purchase orders, in one currency (the current company's when they differ);
        the current company when none has any."""
        active, current = self.env.companies, self.env.company
        with_orders = self.env['res.company'].union(*(row for row, in self.env['purchase.order']._read_group(
            [('company_id', 'in', active.ids)], ['company_id'], [])))
        if len(with_orders.currency_id) > 1:
            with_orders = with_orders.filtered(lambda row: row.currency_id == current.currency_id)
        if not with_orders:
            return current
        return (with_orders & current) | (with_orders - current)  # the current company first when it has orders

    @api.model
    def _jakh_procurement_overview(self, dashboard, project_id=False):
        _ = self.env._
        Order = self.env['purchase.order']
        Order.check_access('read')
        companies = self._jakh_procurement_companies()
        company = companies[:1]
        currency = company.currency_id
        base = [('company_id', 'in', companies.ids)]
        projects = sorted(({'id': project.id, 'name': project.display_name}
                           for project, in Order._read_group(base + [('project_id', '!=', False)], ['project_id'], [])),
                          key=lambda row: row['name'])
        if project_id:
            if type(project_id) is not int or project_id not in {row['id'] for row in projects}:
                raise AccessError(_('This project is not available in this dashboard.'))
            base = base + [('project_id', '=', project_id)]
        now = fields.Datetime.now()
        today = fields.Date.context_today(self)
        year, month = (today.year, today.month - MONTHS + 1) if today.month >= MONTHS else (today.year - 1, today.month + 1)
        first_month = datetime.date(year, month, 1)  # the 12 months up to and including this one
        since = datetime.datetime.combine(first_month, datetime.time())
        ordered = base + [('state', 'in', ORDER_STATES)]
        recent = ordered + [('date_approve', '>=', since)]
        rfqs = base + [('state', 'in', RFQ_STATES)]
        open_orders = base + [('state', '=', 'purchase'), '|', ('receipt_status', 'in', ['pending', 'partial']),
                              '&', ('receipt_status', '=', False), ('invoice_status', '!=', 'invoiced')]
        late = ordered + [('is_late', '=', True)]

        def company_amount(order):
            # The order's amount in its company's currency (all companies shown share one currency).
            return order.amount_untaxed / (order.currency_rate or 1.0)

        # Suppliers: ordered in the last 12 months, still open, number of orders, on-time deliveries.
        suppliers = {}

        def supplier(partner):
            return suppliers.setdefault(partner.id, {'partner': partner, 'ordered': 0.0, 'open_value': 0.0, 'orders': 0,
                                                     'received': 0, 'on_time': 0})
        recent_orders = Order.search(recent)
        for order in recent_orders:
            row = supplier(order.partner_id)
            row['ordered'] += company_amount(order)
            row['orders'] += 1
        for order in Order.search(open_orders):
            supplier(order.partner_id)['open_value'] += company_amount(order)
        Picking = self.env['stock.picking']
        receipts_domain = [('company_id', 'in', companies.ids), ('picking_type_code', '=', 'incoming'), ('state', '=', 'done'),
                           ('purchase_id', '!=', False), ('date_done', '>=', since)]
        if project_id:
            receipts_domain.append(('purchase_id.project_id', '=', project_id))
        received = on_time = 0
        for picking in Picking.search(receipts_domain):
            row = supplier(picking.purchase_id.partner_id)
            punctual = bool(picking.date_done and picking.scheduled_date and picking.date_done <= picking.scheduled_date)
            row['received'] += 1
            row['on_time'] += punctual
            received += 1
            on_time += punctual
        rows = []
        for ident, row in suppliers.items():
            rate = round(100.0 * row['on_time'] / row['received'], 1) if row['received'] else None
            rows.append({'key': str(ident), 'name': row['partner'].display_name or _('Unassigned'),
                         'values': {'ordered': round(row['ordered'], 2), 'open_value': round(row['open_value'], 2),
                                    'orders': row['orders'], 'on_time': rate},
                         'danger_key': 'on_time' if rate is not None and rate < ON_TIME_TARGET else False,
                         'domain': ordered + [('partner_id', '=', ident)]})
        rows.sort(key=lambda row: (-row['values']['ordered'], -row['values']['open_value'], row['name']))
        totals = {'ordered': round(sum(row['values']['ordered'] for row in rows), 2),
                  'open_value': round(sum(row['values']['open_value'] for row in rows), 2),
                  'orders': sum(row['values']['orders'] for row in rows),
                  'on_time': round(100.0 * on_time / received, 1) if received else None}

        # Requisitions: waiting for an order, and the average days from approval to the confirmed order.
        Request = self.env['jakh.purchase.request']
        request_base = [('company_id', 'in', companies.ids)] + ([('project_id', '=', project_id)] if project_id else [])
        waiting_domain = request_base + [('state', 'in', WAITING_REQUESTS)]
        released_domain = request_base + [('state', '=', 'released'), ('approved_at', '!=', False),
                                          ('purchase_order_id.date_approve', '>=', since)]
        cycle = [max((request.purchase_order_id.date_approve - request.approved_at).total_seconds(), 0) / 86400.0
                 for request in Request.search(released_domain) if request.purchase_order_id.date_approve]
        cycle_days = round(sum(cycle) / len(cycle), 1) if cycle else None

        # Committed against budget by project, for the cost types bought through procurement.
        Analysis = self.env['jakh.project.cost.analysis']
        analysis_domain = [('company_id', 'in', companies.ids), ('cost_type', 'in', PROCUREMENT_COST_TYPES)] + (
            [('project_id', '=', project_id)] if project_id else [])
        budget_rows = []
        for project, _project_company, committed, budget in Analysis._read_group(
                analysis_domain, ['project_id', 'company_id'], ['commitment:sum', 'budget:sum']):
            if not project or not (committed or budget):
                continue
            budget_rows.append({'key': str(project.id), 'name': project.display_name, 'value': round(committed or 0.0, 2),
                                'secondary': round(budget or 0.0, 2), 'danger': (committed or 0.0) > (budget or 0.0),
                                'model': 'purchase.order', 'domain': ordered + [('project_id', '=', project.id)]})
        budget_rows.sort(key=lambda row: (-row['value'], row['name']))
        over_budget = [row for row in budget_rows if row['danger']]

        # Spend by month, the last 12 months, oldest first.
        months, start = [], first_month
        for _index in range(MONTHS):
            end = next_month(start)
            months.append((start, end))
            start = end
        spend = {start: 0.0 for start, _end in months}
        for order in recent_orders:
            day = fields.Datetime.context_timestamp(self, order.date_approve).date()
            if month_start(day) in spend:
                spend[month_start(day)] += company_amount(order)
        month_rows = [{'key': start.isoformat(), 'name': format_date(self.env, start, date_format='MMM yyyy'),
                       'value': round(spend[start], 2), 'secondary': None, 'danger': False, 'model': 'purchase.order',
                       'domain': ordered + [('date_approve', '>=', datetime.datetime.combine(start, datetime.time())),
                                            ('date_approve', '<', datetime.datetime.combine(end, datetime.time()))]}
                      for start, end in months]

        counts = {'rfqs': Order.search_count(rfqs), 'open': Order.search_count(open_orders), 'late': Order.search_count(late),
                  'waiting': Request.search_count(waiting_domain)}
        on_time_rate = totals['on_time']
        Receipt = 'stock.picking'
        kpis = [
            {'key': 'ordered', 'label': _('Ordered, last 12 months'), 'value': totals['ordered'], 'unit': currency.name,
             'domain': recent},
            {'key': 'rfqs', 'label': _('Open requests for quotation'), 'value': counts['rfqs'], 'unit': '', 'domain': rfqs},
            {'key': 'open', 'label': _('Open purchase orders'), 'value': counts['open'], 'unit': '', 'domain': open_orders},
            {'key': 'late', 'label': _('Late deliveries'), 'value': counts['late'], 'unit': '', 'domain': late,
             'danger': counts['late'] > 0},
            {'key': 'waiting', 'label': _('Requisitions waiting for an order'), 'value': counts['waiting'], 'unit': '',
             'model': 'jakh.purchase.request', 'domain': waiting_domain},
            {'key': 'cycle', 'label': _('Requisition to order, average days'), 'value': cycle_days, 'unit': '',
             'model': 'jakh.purchase.request', 'domain': released_domain},
            {'key': 'on_time', 'label': _('Delivered on time, last 12 months'), 'value': on_time_rate, 'unit': '%',
             'model': Receipt, 'domain': receipts_domain, 'danger': on_time_rate is not None and on_time_rate < ON_TIME_TARGET},
            {'key': 'over_budget', 'label': _('Projects committed above budget'), 'value': len(over_budget), 'unit': '',
             'model': 'project.project', 'domain': [('id', 'in', [int(row['key']) for row in over_budget])],
             'danger': bool(over_budget)},
        ]
        headline = _('%(amount)s ordered in the last 12 months · Suppliers: %(suppliers)s · Open orders: %(open)s · '
                     'Late deliveries: %(late)s · Projects committed above budget: %(over)s',
                     amount=format_amount(self.env, totals['ordered'], currency),
                     suppliers=sum(1 for row in rows if row['values']['ordered']), open=counts['open'],
                     late=counts['late'], over=len(over_budget))
        accessible = self.search([('jakh_construction_code', '!=', False)])
        return {
            'id': dashboard.id, 'code': 'D7', 'name': dashboard.name,
            'description': _('What you buy, from whom and for which project; what is still open, late or above budget.'),
            'headline': headline,
            'company': ', '.join(companies.mapped('display_name')), 'company_id': company.id, 'currency': currency.name, 'monetary': False,
            'generated_at': fields.Datetime.to_string(now),
            'navigation': [{'id': d.id, 'code': d.jakh_construction_code, 'name': d.name}
                           for d in accessible.sorted('jakh_construction_code')],
            'projects': projects, 'project_id': project_id or False,
            'columns': [{'key': 'ordered', 'label': _('Ordered, last 12 months'), 'unit': currency.name},
                        {'key': 'open_value', 'label': _('Still open'), 'unit': currency.name},
                        {'key': 'orders', 'label': _('Orders'), 'unit': ''},
                        {'key': 'on_time', 'label': _('On time'), 'unit': '%'}],
            'rows': rows, 'totals': totals, 'kpis': kpis,
            'sections': [
                {'key': 'months', 'eyebrow': _('Last 12 months'), 'title': _('Spend by month'),
                 'labels': [_('Ordered (%s)', currency.name)], 'rows': month_rows},
                {'key': 'budget', 'eyebrow': _('Material, subcontract and plant'), 'title': _('Committed against budget by project'),
                 'labels': [_('Committed (%s)', currency.name), _('Budget (%s)', currency.name)], 'rows': budget_rows},
            ],
            'model': 'purchase.order', 'domain': ordered,
            'empty_note': _('Purchase figures appear here once your first purchase order is confirmed.'),
            'group_label': _('Supplier'), 'chart_label': _('Suppliers: ordered and still open'),
            'source_note': _('Purchase orders, receipts and requisitions you can open in the selected company. Late: the '
                             'planned date has passed and not everything is received. On time: received by the planned '
                             'date (target %s%%).', int(ON_TIME_TARGET)),
        }
