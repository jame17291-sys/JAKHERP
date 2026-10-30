"""Month-end cost snapshots (30 October 2026): the cost report frozen per project and period,
so each month shows its movement against the previous approved month and the forecast history.

A snapshot reads the project-control ledger as at the period end. Finance approves one
snapshot per project and period; approved snapshots are locked.
"""
from calendar import monthrange
from datetime import date, timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

from .procurement import FINANCIAL, require_role

AMOUNTS = ('revised', 'committed', 'actual', 'forecast', 'certified')


def month_end(day):
    return date(day.year, day.month, monthrange(day.year, day.month)[1])


class CostSnapshot(models.Model):
    _name = 'jakh.cost.snapshot'
    _description = 'Month-end cost snapshot'
    _inherit = ['mail.thread']
    _check_company_auto = True
    _order = 'period desc, project_id'

    name = fields.Char(compute='_compute_name', store=True)
    project_id = fields.Many2one('project.project', required=True, check_company=True, index=True, readonly=True)
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    period = fields.Date(string='Period end', required=True, readonly=True, index=True)
    state = fields.Selection([('draft', 'Draft'), ('approved', 'Approved')], default='draft', required=True, readonly=True, tracking=True)
    approved_by = fields.Many2one('res.users', readonly=True)
    previous_id = fields.Many2one('jakh.cost.snapshot', string='Compared with', readonly=True)
    line_ids = fields.One2many('jakh.cost.snapshot.line', 'snapshot_id', readonly=True)
    revised = fields.Monetary(string='Revised budget', compute='_compute_totals', groups=FINANCIAL)
    actual = fields.Monetary(string='Actual cost', compute='_compute_totals', groups=FINANCIAL)
    forecast = fields.Monetary(string='Forecast at completion', compute='_compute_totals', groups=FINANCIAL)
    actual_movement = fields.Monetary(string='Cost this period', compute='_compute_totals', groups=FINANCIAL)
    forecast_movement = fields.Monetary(string='Forecast change', compute='_compute_totals', groups=FINANCIAL)

    _one_per_period = models.UniqueIndex('(project_id, period)', 'A project has one snapshot per period.')

    @api.depends('project_id', 'period')
    def _compute_name(self):
        for row in self:
            row.name = '%s · %s' % (row.project_id.display_name or '', row.period.strftime('%Y-%m') if row.period else '')

    @api.depends('line_ids')
    def _compute_totals(self):
        for row in self:
            lines = row.line_ids.sudo()
            row.revised = sum(lines.mapped('revised'))
            row.actual = sum(lines.mapped('actual'))
            row.forecast = sum(lines.mapped('forecast'))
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
            data = {'previous_id': previous.id, 'line_ids': [(5, 0, 0)] + [(0, 0, values) for values in lines]}
            if snapshot:
                snapshot.sudo().write(data)
            else:
                snapshot = self.sudo().create({'project_id': project.id, 'period': period, **data})
            snapshots |= snapshot
        return snapshots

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
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'view_mode': 'list,form', 'name': _('Cost snapshots'),
                'domain': [('id', 'in', snapshots.ids)]}


class CostSnapshotLine(models.Model):
    _name = 'jakh.cost.snapshot.line'
    _description = 'Month-end cost snapshot line'
    _order = 'snapshot_id, wbs_id'

    snapshot_id = fields.Many2one('jakh.cost.snapshot', required=True, ondelete='cascade', index=True)
    project_id = fields.Many2one(related='snapshot_id.project_id', store=True)
    company_id = fields.Many2one(related='snapshot_id.company_id', store=True)
    currency_id = fields.Many2one(related='snapshot_id.currency_id')
    period = fields.Date(related='snapshot_id.period', store=True)
    state = fields.Selection(related='snapshot_id.state', store=True)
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
