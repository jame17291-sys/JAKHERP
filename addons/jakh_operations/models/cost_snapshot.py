"""Month-end cost snapshots (30 October 2026): the cost report frozen per project and period,
so each month shows its movement against the previous approved month and the forecast history.

A snapshot reads the project-control ledger as at the period end. Finance approves one
snapshot per project and period; approved snapshots are locked.

From November 2026 (plan R3, critique 60 of the plant and reports plan) a snapshot also records,
when it is drafted or refreshed, and locks with its approval:
- its cost by cost type, in a child table of its own (``jakh.cost.snapshot.type``), so the WBS
  lines keep their grain and earlier approved months compare as before;
- its WIP schedule (K10): contract value, cost-to-cost percent complete on the CVR's forecast final
  cost, revenue earned against billing, over- and under-billing;
- its earned value (C06): planned value, earned value, CPI and SPI;
- the CVR rows and the ledger by supplier that its month-end pack reports, so a pack shows the month
  as approved even when facts dated in it are recorded later.
Snapshots approved before have none of these and are never rebuilt: the trend by cost type and the
revenue earned in the month start from the first month after them (``trend_start``).
"""
from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL

from odoo.addons.jakh_core.models.budget_lines import COST_TYPES
from .procurement import FINANCIAL, require_role
from .report_datasets import NOT_BY_TYPE, RELEASED_COMMITMENT
from .reporting_workflow import _totals

AMOUNTS = ('revised', 'committed', 'actual', 'forecast', 'certified')
# The amounts recorded by cost type, and the ledger facts each one sums (the cost analysis, C02, reads the same).
TYPE_AMOUNTS = ('revised', 'committed', 'received', 'actual', 'certified', 'billed')
TYPE_FACTS = {'budget_revision': 'revised', 'commitment': 'committed', 'receipt': 'received', 'actual_cost': 'actual',
              'certified_revenue': 'certified', 'billed_revenue': 'billed'}
TYPE_PREVIOUS = ('revised', 'committed', 'actual', 'certified')
# Who reads a month-end pack and what it was built from: the roles that prepare it, and auditors. Each of them may
# open every section a pack holds; the snapshot's other readers never read its files (plan R3 review, 1 November 2026).
PACK_READERS = 'jakh_core.group_manager,jakh_core.group_finance,jakh_core.group_project_manager,jakh_core.group_auditor'


def month_end(day):
    return date(day.year, day.month, monthrange(day.year, day.month)[1])


class CostSnapshot(models.Model):
    _name = 'jakh.cost.snapshot'
    _description = 'Month-end cost snapshot'
    _inherit = ['mail.thread']
    _check_company_auto = True
    _order = 'period desc, project_id'

    name = fields.Char(compute='_compute_name', store=True)
    project_id = fields.Many2one('project.project', required=True, index=True, readonly=True)
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    period = fields.Date(string='Period end', required=True, readonly=True, index=True)
    state = fields.Selection([('draft', 'Draft'), ('approved', 'Approved')], default='draft', required=True, readonly=True, tracking=True, string='Status')
    approved_by = fields.Many2one('res.users', readonly=True)
    previous_id = fields.Many2one('jakh.cost.snapshot', string='Compared with', readonly=True)
    line_ids = fields.One2many('jakh.cost.snapshot.line', 'snapshot_id', readonly=True)
    type_line_ids = fields.One2many('jakh.cost.snapshot.type', 'snapshot_id', string='By cost type', readonly=True)
    # Stored (1 November 2026) so the month-end history lists, pivots and charts them; derived from the lines only.
    revised = fields.Monetary(string='Revised budget', compute='_compute_totals', store=True, groups=FINANCIAL)
    committed = fields.Monetary(string='Committed', compute='_compute_totals', store=True, groups=FINANCIAL)
    actual = fields.Monetary(string='Actual cost', compute='_compute_totals', store=True, groups=FINANCIAL)
    forecast = fields.Monetary(string='Forecast at completion', compute='_compute_totals', store=True, groups=FINANCIAL)
    certified = fields.Monetary(string='Certified value', compute='_compute_totals', store=True, groups=FINANCIAL)
    actual_movement = fields.Monetary(string='Cost this period', compute='_compute_totals', store=True, groups=FINANCIAL)
    forecast_movement = fields.Monetary(string='Forecast change', compute='_compute_totals', store=True, groups=FINANCIAL)
    # Recorded when drafted or refreshed from November 2026, and locked with the approval (plan R3).
    history_detail = fields.Boolean(string='Cost type, WIP and earned value', readonly=True,
                                    help='Recorded with its cost by cost type, WIP schedule and earned value. Snapshots drafted '
                                         'before November 2026 have none.')
    trend_start = fields.Boolean(string='Trend starts here', readonly=True,
                                 help='The month before was approved before cost types, WIP and earned value were recorded: '
                                      'the movement by cost type and the revenue earned this period start from this month.')
    contract_value = fields.Monetary(string='Contract value', readonly=True, groups=FINANCIAL,
                                     help='Original contract value plus approved owner variations to the period end, as the CVR shows it.')
    # The CVR's forecast, which the WIP schedule uses so that it reconciles to the CVR. The WBS lines keep their own
    # forecast at completion (with no approved forecast, the largest of budget, commitments and cost).
    forecast_final_cost = fields.Monetary(string='Forecast final cost', readonly=True, groups=FINANCIAL,
                                          help='As the CVR shows it at the period end: the latest approved forecast of each WBS line, '
                                               'or its revised budget.')
    percent_complete = fields.Float(string='Complete (cost to cost, %)', readonly=True, digits=(16, 2), aggregator=None,
                                    help='Actual cost to date divided by the forecast final cost, at most 100%.')
    earned_revenue = fields.Monetary(string='Revenue earned', readonly=True, groups=FINANCIAL,
                                     help='Contract value times the percent complete.')
    billed = fields.Monetary(string='Billed to date', readonly=True, groups=FINANCIAL,
                             help='Posted billing of the project to the period end, as the CVR shows it.')
    over_billing = fields.Monetary(string='Over-billing', readonly=True, groups=FINANCIAL,
                                   help='Billed beyond the revenue earned: billings in excess of cost and estimated earnings.')
    under_billing = fields.Monetary(string='Under-billing', readonly=True, groups=FINANCIAL,
                                    help='Revenue earned and not yet billed: cost and estimated earnings in excess of billings.')
    estimated_margin = fields.Monetary(string='Estimated margin', readonly=True, groups=FINANCIAL,
                                       help='Contract value minus the forecast final cost: the CVR forecast margin.')
    earned_margin = fields.Monetary(string='Earned margin to date', readonly=True, groups=FINANCIAL,
                                    help='Revenue earned minus actual cost.')
    revenue_this_period = fields.Monetary(string='Revenue earned this period', readonly=True, groups=FINANCIAL,
                                          help='Revenue earned less what the month before had earned. Not counted in the month '
                                               'where the trend starts.')
    planned_value = fields.Monetary(string='Planned value', readonly=True, groups=FINANCIAL)
    earned_value = fields.Monetary(string='Earned value', readonly=True, groups=FINANCIAL)
    cost_performance_index = fields.Float(string='CPI', readonly=True, digits=(16, 4), aggregator=None,
                                          help='Earned value divided by actual cost; 0 while there is no actual cost.')
    schedule_performance_index = fields.Float(string='SPI', readonly=True, digits=(16, 4), aggregator=None,
                                              help='Earned value divided by planned value; 0 while there is no planned value.')
    # The CVR rows and the ledger by supplier at the period end, recorded with the rest and locked by the approval, so the
    # month-end pack reports the month as approved, never a later recalculation (plan R3 review). Not shown on screens.
    pack_basis = fields.Json(string='CVR and suppliers as recorded', readonly=True, copy=False, prefetch=False, groups=PACK_READERS)

    _one_per_period = models.UniqueIndex('(project_id, period)', 'A project has one snapshot per period.')

    @api.depends('project_id', 'period')
    def _compute_name(self):
        for row in self:
            row.name = '%s · %s' % (row.project_id.display_name or '', row.period.strftime('%Y-%m') if row.period else '')

    @api.depends('line_ids.revised', 'line_ids.committed', 'line_ids.actual', 'line_ids.forecast', 'line_ids.certified',
                 'line_ids.actual_movement', 'line_ids.forecast_movement')
    def _compute_totals(self):
        for row in self:
            lines = row.line_ids.sudo()
            row.revised = sum(lines.mapped('revised'))
            row.committed = sum(lines.mapped('committed'))
            row.actual = sum(lines.mapped('actual'))
            row.forecast = sum(lines.mapped('forecast'))
            row.certified = sum(lines.mapped('certified'))
            row.actual_movement = sum(lines.mapped('actual_movement'))
            row.forecast_movement = sum(lines.mapped('forecast_movement'))

    @api.model
    def _take(self, projects, period):
        """Draft snapshots of ``projects`` at ``period`` (month end); existing ones are refreshed while draft."""
        require_role(self.env, ['group_manager', 'group_finance', 'group_project_manager'])
        return self._build(projects, period)

    @api.model
    def _build(self, projects, period):
        period = month_end(fields.Date.to_date(period))
        Entry = self.env['jakh.project.control.entry'].sudo()
        snapshots = self.browse()
        for project in projects:
            snapshot = self.sudo().search([('project_id', '=', project.id), ('period', '=', period)], limit=1)
            if snapshot.state == 'approved':
                snapshots |= snapshot
                continue
            previous = self.sudo().search([('project_id', '=', project.id), ('period', '<', period), ('state', '=', 'approved')],
                                          order='period desc', limit=1)
            before = {line.wbs_id.id: line for line in previous.line_ids}
            lines = []
            for wbs in self.env['jakh.wbs'].sudo().search([('project_id', '=', project.id)]):
                revised = float(Entry._effective_budget(wbs, period))
                committed = float(Entry._sum(wbs, ['commitment'], period))
                actual = float(Entry._sum(wbs, ['actual_cost'], period))
                certified = float(Entry._sum(wbs, ['certified_revenue'], period))
                latest = Entry._latest_forecast(wbs, period)
                forecast = latest.amount if latest else max(revised, committed, actual)
                last = before.get(wbs.id)
                values = {'wbs_id': wbs.id, 'cost_code_id': wbs.cost_code_id.id, 'original': wbs.budget_amount, 'revised': revised,
                          'committed': committed, 'actual': actual, 'forecast': forecast, 'certified': certified}
                for key in AMOUNTS:
                    values['previous_' + key] = last[key] if last else 0.0
                lines.append(values)
            data = {'previous_id': previous.id, 'line_ids': [(5, 0, 0)] + [(0, 0, values) for values in lines],
                    **self._history_detail(project, period, previous)}
            if snapshot:
                snapshot.sudo().write(data)
            else:
                snapshot = self.sudo().create({'project_id': project.id, 'period': period, **data})
            snapshots |= snapshot
        return snapshots

    @api.model
    def _history_detail(self, project, period, previous):
        """What a snapshot records beside its WBS lines (plan R3): its cost by cost type, WIP schedule and
        earned value, from the same ledger at the period end, and the CVR rows and supplier totals its month-end
        pack reports. The WIP schedule takes the CVR's actual cost and forecast final cost, so it reconciles to the
        CVR."""
        currency = project.company_id.currency_id
        trend_start = bool(previous) and not previous.history_detail
        before = {} if trend_start else {line.cost_type: line for line in previous.type_line_ids}
        types = []
        for cost_type, amounts in self._type_breakdown(project, period).items():
            last = before.pop(cost_type, None)
            if not any(amounts.values()) and not last:
                continue
            values = {'cost_type': cost_type, **{key: float(amount) for key, amount in amounts.items()}}
            for key in TYPE_PREVIOUS:
                values['previous_' + key] = last[key] if last else 0.0
            types.append(values)
        for cost_type, last in before.items():
            # A cost type the month before had and this month nets to nothing: its movement still shows.
            types.append({'cost_type': cost_type, **dict.fromkeys(TYPE_AMOUNTS, 0.0),
                          **{'previous_' + key: last[key] for key in TYPE_PREVIOUS}})
        rows = self.env['jakh.project.control.report'].sudo()._calculation_rows_many(project, period)[project.id]
        cvr = _totals(rows)
        actual = Decimal(str(cvr['actual_cost']))
        forecast = Decimal(str(cvr['forecast_final_cost']))
        contract_value = Decimal(str(cvr['revised_revenue']))
        # Cost to cost: the share of the forecast final cost spent, never more than all of it.
        percent = min(Decimal(100), max(Decimal(0), actual * 100 / forecast)) if forecast > 0 else Decimal(0)
        earned = Decimal(str(currency.round(float(contract_value * percent / 100))))
        billed = Decimal(str(cvr['billed_revenue']))
        if trend_start:
            this_period = Decimal(0)
        else:
            this_period = earned - (Decimal(str(previous.earned_revenue)) if previous else Decimal(0))
        return {
            'type_line_ids': [(5, 0, 0)] + [(0, 0, values) for values in types],
            'history_detail': True, 'trend_start': trend_start, 'forecast_final_cost': float(forecast),
            'pack_basis': {'cvr': rows, 'suppliers': self._supplier_totals(project, period)},
            'contract_value': float(contract_value), 'percent_complete': float(round(percent, 2)), 'earned_revenue': float(earned),
            'billed': float(billed), 'over_billing': float(max(Decimal(0), billed - earned)),
            'under_billing': float(max(Decimal(0), earned - billed)), 'estimated_margin': float(contract_value - forecast),
            'earned_margin': float(earned - actual), 'revenue_this_period': float(this_period),
            'planned_value': cvr['planned_value'], 'earned_value': cvr['earned_value'],
            'cost_performance_index': cvr['cost_performance_index'] or 0.0,
            'schedule_performance_index': cvr['schedule_performance_index'] or 0.0,
        }

    @api.model
    def _supplier_totals(self, project, period):
        """[[supplier id or False, committed, received, actual cost]] of ``project`` to ``period``, from the ledger."""
        index = {'commitment': 1, 'receipt': 2, 'actual_cost': 3}
        found = {}
        for partner, entry_type, amount in self.env['jakh.project.control.entry'].sudo()._read_group(
                [('project_id', '=', project.id), ('date', '<=', period), ('entry_type', 'in', tuple(index))],
                ['partner_id', 'entry_type'], ['amount:sum']):
            found.setdefault(partner.id, [partner.id, 0.0, 0.0, 0.0])[index[entry_type]] += amount
        return list(found.values())

    @api.model
    def _type_breakdown(self, project, period):
        """{cost type: {amount: Decimal}} of ``project`` at ``period`` on the CVR's basis: each WBS budget split by
        its budget lines (the rest is "Not by cost type"), and the approved revisions, commitments, receipts, actual
        cost, certified and billed revenue recorded to the period end, by the cost type each carries. A requisition
        cancelled before 31 October 2026 released its commitment without one: it takes its commitment's, as in the
        cost analysis (C02), so the two net to nothing."""
        for model in ('jakh.project.control.entry', 'jakh.wbs', 'jakh.wbs.budget.line'):
            self.env[model].flush_model()
        totals = defaultdict(lambda: dict.fromkeys(TYPE_AMOUNTS, Decimal(0)))
        self.env.cr.execute(SQL("""
            SELECT bl.cost_type, SUM(COALESCE(bl.amount, 0))
              FROM jakh_wbs_budget_line bl JOIN jakh_wbs w ON w.id = bl.wbs_id
             WHERE w.project_id = %(project)s
             GROUP BY bl.cost_type
             UNION ALL
            SELECT NULL, SUM(COALESCE(w.budget_amount, 0)
                             - COALESCE((SELECT SUM(COALESCE(bl.amount, 0)) FROM jakh_wbs_budget_line bl WHERE bl.wbs_id = w.id), 0))
              FROM jakh_wbs w
             WHERE w.project_id = %(project)s""", project=project.id))
        for cost_type, amount in self.env.cr.fetchall():
            totals[cost_type or NOT_BY_TYPE[0]]['revised'] += Decimal(str(amount or 0))
        self.env.cr.execute(SQL("""
            SELECT COALESCE(e.cost_type, orig.cost_type), e.entry_type, SUM(e.amount)
              FROM jakh_project_control_entry e
              %(released)s
             WHERE e.project_id = %(project)s AND e.date <= %(period)s AND e.entry_type IN %(kinds)s
             GROUP BY 1, 2""", released=RELEASED_COMMITMENT, project=project.id, period=period, kinds=tuple(TYPE_FACTS)))
        for cost_type, entry_type, amount in self.env.cr.fetchall():
            totals[cost_type or NOT_BY_TYPE[0]][TYPE_FACTS[entry_type]] += Decimal(str(amount or 0))
        order = [key for key, _label in COST_TYPES] + [NOT_BY_TYPE[0]]
        return {key: totals[key] for key in sorted(totals, key=order.index)}

    def action_refresh(self):
        for row in self:
            if row.state != 'draft':
                raise UserError(_('An approved snapshot is locked.'))
            self._take(row.project_id, row.period)
        return True


    def action_approve(self):
        require_role(self.env, ['group_manager', 'group_finance'])
        for row in self.filtered(lambda snapshot: snapshot.state == 'draft'):
            row._take(row.project_id, row.period)
            row.sudo().write({'state': 'approved', 'approved_by': self.env.user.id})
        return True

    def unlink(self):
        if self.filtered(lambda row: row.state == 'approved'):
            raise AccessError(_('Approved snapshots cannot be deleted.'))
        return super().unlink()

    @api.model
    def _cron_month_end(self):
        """On the first days of a month, draft last month's snapshot for every project with WBS lines."""
        today = fields.Date.context_today(self)
        last_month_end = date(today.year, today.month, 1) - timedelta(days=1)
        projects = self.env['jakh.wbs'].sudo().search([]).mapped('project_id')
        for company in projects.mapped('company_id'):
            self.sudo().with_company(company)._build(projects.filtered(lambda project: project.company_id == company), last_month_end)
        return True

    def action_take_for_projects(self, project_ids, period=False):
        """From the projects list: snapshot the selected projects at the end of the last month."""
        today = fields.Date.context_today(self)
        period = period or (date(today.year, today.month, 1) - timedelta(days=1))
        snapshots = self._take(self.env['project.project'].browse(project_ids), period)
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'name': _('Month-end cost history'),
                'domain': [('id', 'in', snapshots.ids)]}

    def _movement_action(self, xmlid):
        self.ensure_one(); self.check_access('read')
        action = self.env['ir.actions.act_window']._for_xml_id(xmlid)
        action['domain'] = [('project_id', '=', self.project_id.id)]
        return action

    def action_open_wbs_movement(self):
        """The month-end history of this project's WBS lines, month by month (formerly Monthly cost movement)."""
        return self._movement_action('jakh_operations.action_cost_movement')

    def action_open_type_movement(self):
        """The month-end history of this project's cost by cost type, from the month it was first recorded."""
        return self._movement_action('jakh_operations.action_cost_type_movement')


class CostSnapshotLine(models.Model):
    _name = 'jakh.cost.snapshot.line'
    _description = 'Month-end cost snapshot line'
    _order = 'snapshot_id, wbs_id'

    snapshot_id = fields.Many2one('jakh.cost.snapshot', required=True, ondelete='cascade', index=True)
    project_id = fields.Many2one(related='snapshot_id.project_id', store=True)
    company_id = fields.Many2one(related='snapshot_id.company_id', store=True)
    currency_id = fields.Many2one(related='snapshot_id.currency_id')
    period = fields.Date(related='snapshot_id.period', store=True)
    state = fields.Selection(related='snapshot_id.state', store=True, string='Status')
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', required=True)
    cost_code_id = fields.Many2one('jakh.cost.code')
    original = fields.Monetary(string='Original budget', groups=FINANCIAL)
    revised = fields.Monetary(string='Revised budget', groups=FINANCIAL)
    committed = fields.Monetary(groups=FINANCIAL)
    actual = fields.Monetary(string='Actual cost', groups=FINANCIAL)
    forecast = fields.Monetary(string='Forecast at completion', groups=FINANCIAL)
    certified = fields.Monetary(string='Certified value', groups=FINANCIAL)
    previous_revised = fields.Monetary(groups=FINANCIAL)
    previous_committed = fields.Monetary(groups=FINANCIAL)
    previous_actual = fields.Monetary(groups=FINANCIAL)
    previous_forecast = fields.Monetary(string='Previous forecast', groups=FINANCIAL)
    previous_certified = fields.Monetary(groups=FINANCIAL)
    actual_movement = fields.Monetary(string='Cost this period', compute='_compute_movement', store=True, groups=FINANCIAL)
    committed_movement = fields.Monetary(string='Committed this period', compute='_compute_movement', store=True, groups=FINANCIAL)
    certified_movement = fields.Monetary(string='Certified this period', compute='_compute_movement', store=True, groups=FINANCIAL)
    forecast_movement = fields.Monetary(string='Forecast change', compute='_compute_movement', store=True, groups=FINANCIAL)
    margin = fields.Monetary(string='Margin to date', compute='_compute_movement', store=True, groups=FINANCIAL,
                             help='Certified value minus actual cost.')
    variance = fields.Monetary(string='Variance at completion', compute='_compute_movement', store=True, groups=FINANCIAL,
                               help='Revised budget minus forecast at completion.')

    @api.depends('actual', 'previous_actual', 'committed', 'previous_committed', 'certified', 'previous_certified',
                 'forecast', 'previous_forecast', 'revised')
    def _compute_movement(self):
        for line in self:
            line.actual_movement = line.actual - line.previous_actual
            line.committed_movement = line.committed - line.previous_committed
            line.certified_movement = line.certified - line.previous_certified
            line.forecast_movement = line.forecast - line.previous_forecast if line.previous_forecast else 0.0
            line.margin = line.certified - line.actual
            line.variance = line.revised - line.forecast


class CostSnapshotType(models.Model):
    """A snapshot's cost by cost type (critique 60): its own table, one row per cost type, so the WBS lines
    keep their grain. Written only when the snapshot is drafted or refreshed; locked with its approval."""
    _name = 'jakh.cost.snapshot.type'
    _description = 'Month-end cost by cost type'
    _order = 'snapshot_id, id'

    snapshot_id = fields.Many2one('jakh.cost.snapshot', string='Snapshot', required=True, ondelete='cascade', index=True, readonly=True)
    project_id = fields.Many2one(related='snapshot_id.project_id', store=True, index=True)
    company_id = fields.Many2one(related='snapshot_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='snapshot_id.currency_id')
    period = fields.Date(related='snapshot_id.period', store=True)
    state = fields.Selection(related='snapshot_id.state', store=True, string='Status')
    trend_start = fields.Boolean(related='snapshot_id.trend_start', store=True)
    cost_type = fields.Selection(COST_TYPES + [NOT_BY_TYPE], string='Cost type', required=True, readonly=True,
                                 help='Not by cost type: budget its budget lines do not break down, revisions and costs without '
                                      'a cost type, and revenue.')
    revised = fields.Monetary(string='Revised budget', readonly=True, groups=FINANCIAL)
    committed = fields.Monetary(string='Committed', readonly=True, groups=FINANCIAL)
    received = fields.Monetary(string='Received', readonly=True, groups=FINANCIAL)
    actual = fields.Monetary(string='Actual cost', readonly=True, groups=FINANCIAL)
    certified = fields.Monetary(string='Certified revenue', readonly=True, groups=FINANCIAL)
    billed = fields.Monetary(string='Billed revenue', readonly=True, groups=FINANCIAL)
    previous_revised = fields.Monetary(readonly=True, groups=FINANCIAL)
    previous_committed = fields.Monetary(readonly=True, groups=FINANCIAL)
    previous_actual = fields.Monetary(readonly=True, groups=FINANCIAL)
    previous_certified = fields.Monetary(readonly=True, groups=FINANCIAL)
    revised_movement = fields.Monetary(string='Budget change', compute='_compute_movement', store=True, groups=FINANCIAL)
    committed_movement = fields.Monetary(string='Committed this period', compute='_compute_movement', store=True, groups=FINANCIAL)
    actual_movement = fields.Monetary(string='Cost this period', compute='_compute_movement', store=True, groups=FINANCIAL)
    certified_movement = fields.Monetary(string='Certified this period', compute='_compute_movement', store=True, groups=FINANCIAL)

    @api.depends('revised', 'committed', 'actual', 'certified', 'previous_revised', 'previous_committed', 'previous_actual',
                 'previous_certified', 'trend_start')
    def _compute_movement(self):
        for line in self:
            # The first month recorded after months approved without cost types has no movement of its own.
            for key in TYPE_PREVIOUS:
                line[key + '_movement'] = 0.0 if line.trend_start else line[key] - line['previous_' + key]

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su:
            raise AccessError(_('Month-end cost by cost type is recorded with its snapshot.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su or self.filtered(lambda line: line.state == 'approved'):
            raise AccessError(_('Month-end cost by cost type is recorded with its snapshot and locked with its approval.'))
        return super().write(values)

    def unlink(self):
        if not self.env.su or self.filtered(lambda line: line.state == 'approved'):
            raise AccessError(_('Month-end cost by cost type is recorded with its snapshot and locked with its approval.'))
        return super().unlink()
