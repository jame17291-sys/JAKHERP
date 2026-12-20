"""HR-13 (HR Phase 2, December 2026): the rest of a posted payroll's cost goes to the projects, so site hours, pay and
project labour cost agree.

Timesheet labour (attendance booked to timesheets, then charged) carries hours at each employee's hourly cost. Once
the month's payroll is posted, Finance runs "Spread payroll cost to projects": for each employee, what payroll cost
(gross pay with overtime premiums, and the month's posted end-of-service and leave salary provisions) and project
cost do not yet share is spread over the employee's work packages by hours (labour_trueup), as one verified labour
cost per work package. It is validated at once and posts when Finance or a Director accepts it, through the same
labour cost journal and payroll clearing account as the timesheet labour. Running it again adds only what is still
missing, for example once a provision is posted. Nothing is spread for an employee whose time on work packages is not
charged yet; the run says who.
"""
from calendar import monthrange
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.translate import LazyTranslate

from odoo.addons.jakh_operations.models.procurement import FINANCIAL

from . import labour_trueup
from .payroll_labour import month_costs
from .payroll_wps import require_payroll

_lt = LazyTranslate('jakh_resources')


class ActualFeedPayroll(models.Model):
    _inherit = 'jakh.project.actual.feed'

    source_system = fields.Selection(selection_add=[('payroll', 'Payroll cost spread to projects')],
                                     ondelete={'payroll': 'set verified'})


class LabourTrueUpLine(models.Model):
    _name = 'jakh.labour.trueup.line'
    _description = 'Payroll cost spread to a work package'
    _order = 'month desc, employee_id, id'

    company_id = fields.Many2one('res.company', string='Company', required=True, readonly=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    month = fields.Date(string='Month', required=True, readonly=True, index=True)
    payroll_id = fields.Many2one('jakh.payroll', string='Payroll', required=True, readonly=True, ondelete='restrict')
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, readonly=True, index=True)
    wbs_id = fields.Many2one('jakh.wbs', string='WBS', required=True, readonly=True)
    project_id = fields.Many2one(related='wbs_id.project_id', string='Project', store=True)
    hours = fields.Float(string='Hours', digits=(10, 2), readonly=True)
    amount = fields.Monetary(string='Amount', readonly=True)
    feed_id = fields.Many2one('jakh.project.actual.feed', string='Project cost', required=True, readonly=True,
                              ondelete='restrict', index=True)
    feed_state = fields.Selection(related='feed_id.state', string='Status')


class LabourTrueUp(models.TransientModel):
    _name = 'jakh.labour.trueup'
    _description = 'Spread payroll cost to projects'

    def _default_month(self):
        return (fields.Date.context_today(self).replace(day=1) - timedelta(days=1)).replace(day=1)

    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    month = fields.Date(string='Month', required=True, default=_default_month,
                        help='Any day of the month; its posted payroll is spread.')
    journal_id = fields.Many2one('account.journal', domain="[('type', '=', 'general'), ('company_id', '=', company_id)]",
                                 groups=FINANCIAL, default=lambda self: self.env.company.sudo().jakh_labour_journal_id)
    expense_account_id = fields.Many2one('account.account', string='Labour cost account', groups=FINANCIAL,
                                         default=lambda self: self.env.company.sudo().jakh_labour_expense_account_id)
    clearing_account_id = fields.Many2one('account.account', string='Payroll clearing account', groups=FINANCIAL,
                                          default=lambda self: self.env.company.sudo().jakh_labour_clearing_account_id)
    summary = fields.Text(string='Summary', compute='_compute_summary')

    @api.model_create_multi
    def create(self, vals_list):
        require_payroll(self)
        return super().create(vals_list)

    def _period(self):
        first = self.month.replace(day=1)
        return first, first.replace(day=monthrange(first.year, first.month)[1])

    def _plan(self):
        """(payroll, {employee: labour_trueup.TrueUp}, {employee: {wbs id: hours}}, held employees, provisions found).
        Read as superuser after the payroll reviewer check: the run shows totals and names only."""
        self.ensure_one()
        first, last = self._period()
        payroll, found, payslips, provisions = month_costs(self.env, self.company_id, first, ('posted',), ('posted',))
        results, hours, held = {}, {}, self.env['hr.employee']
        if not payroll:
            return payroll, results, hours, held, found
        lines = self.env['account.analytic.line'].sudo().search([
            ('company_id', '=', self.company_id.id), ('project_id', '!=', False), ('employee_id', 'in', [
                employee.id for employee in payslips]), ('date', '>=', first), ('date', '<=', last)])
        earlier = defaultdict(Decimal)
        for line in self.env['jakh.labour.trueup.line'].sudo().search([
                ('company_id', '=', self.company_id.id), ('month', '=', first), ('feed_id.state', '!=', 'rejected')]):
            earlier[line.employee_id] += Decimal(str(line.amount))
        by_employee = lines.grouped('employee_id')
        for employee, slip in payslips.items():
            mine = by_employee.get(employee, lines.browse())
            charged = mine._jakh_charged()
            if mine.filtered(lambda line: line.jakh_wbs_id and line.amount and line not in charged):
                held |= employee
                continue
            wbs_hours = defaultdict(float)
            for line in mine.filtered('jakh_wbs_id'):
                wbs_hours[line.jakh_wbs_id.id] += line.unit_amount
            provision = provisions.get(employee, {})
            cost = labour_trueup.money(slip['gross']) + labour_trueup.money(provision.get('end_of_service')) \
                + labour_trueup.money(provision.get('leave'))
            in_project = -labour_trueup.money(sum(charged.mapped('amount'))) + earlier[employee]
            results[employee] = labour_trueup.true_up(
                cost, dict(wbs_hours), sum(mine.filtered(lambda line: not line.jakh_wbs_id).mapped('unit_amount')),
                in_project)
            hours[employee] = dict(wbs_hours)
        return payroll, results, hours, held, found

    @api.depends('company_id', 'month')
    def _compute_summary(self):
        for run in self:
            if not run.month or not run.company_id:
                run.summary = False
                continue
            payroll, results, _hours, held, found = run.sudo()._plan()
            first = run._period()[0]
            if not payroll:
                run.summary = self.env._(_lt('The payroll of %s is not posted yet.', first.strftime('%m/%Y')))
                continue
            amount = sum((sum(result.amounts.values(), Decimal(0)) for result in results.values()), Decimal(0))
            text = [self.env._(_lt('%(amount)s of payroll cost is ready to spread over %(count)s employees.',
                                   amount='{:,.2f}'.format(amount),
                                   count=len([result for result in results.values() if result.amounts])))]
            if held:
                text.append(self.env._(_lt('Charge the timesheet labour of the month first for: %(names)s.',
                                           names=', '.join(sorted(held.mapped('name'))))))
            over = sorted(employee.name for employee, result in results.items() if result.note == 'over_charged')
            if over:
                text.append(self.env._(_lt('Timesheet labour costs more than payroll for: %(names)s. Check their '
                                           'hourly cost.', names=', '.join(over))))
            missing = [kind for kind in ('gratuity', 'leave') if not found[kind]]
            if missing:
                text.append(self.env._(_lt('A provision of the month is not posted yet; run this again once it is.')))
            run.summary = '\n'.join(text)

    def action_spread(self):
        self.ensure_one()
        require_payroll(self, finance=True)
        if self.company_id not in self.env.companies:
            raise UserError(self.env._(_lt('Choose one of your selected companies.')))
        config = self.sudo()
        if not (config.journal_id and config.expense_account_id and config.clearing_account_id):
            raise UserError(self.env._(_lt('Choose the labour cost journal, labour cost account and payroll clearing '
                                           'account first.')))
        payroll, results, hours, _held, _found = self._plan()
        if not payroll:
            raise UserError(self.env._(_lt('The payroll of %s is not posted yet.', self._period()[0].strftime('%m/%Y'))))
        per_wbs = defaultdict(list)
        for employee, result in results.items():
            for wbs_id, amount in result.amounts.items():
                per_wbs[wbs_id].append((employee, hours[employee][wbs_id], amount))
        if not per_wbs:
            raise UserError(self.env._(_lt('Nothing more of this payroll is waiting to be spread to projects.')))
        first, last = self._period()
        Feed, Wbs = self.env['jakh.project.actual.feed'], self.env['jakh.wbs'].sudo()
        held = []
        feeds = Feed.browse()
        for wbs_id in sorted(per_wbs):
            wbs = Wbs.browse(wbs_id)
            if wbs.state != 'released':
                held.append(self.env._(_lt('%s is not released.', wbs.display_name)))
                continue
            try:
                wbs.project_id._jakh_assert_open()
            except UserError as error:
                held.append(str(error))
                continue
            rows = per_wbs[wbs_id]
            prefix = 'payroll:%s:%s' % (payroll.id, wbs.id)
            earlier = Feed.sudo().search_count([('company_id', '=', self.company_id.id), ('source_system', '=', 'payroll'),
                                                 ('external_id', '=like', prefix + '%')])
            feed = Feed.create({
                'name': self.env._(_lt('Payroll cost %(month)s to %(wbs)s', month=first.strftime('%m/%Y'),
                                       wbs=wbs.display_name)),
                'source_system': 'payroll', 'actual_type': 'labour', 'cost_type': 'labour',
                'external_id': '%s:%s' % (prefix, earlier + 1), 'source_reference': payroll.display_name,
                'project_id': wbs.project_id.id, 'wbs_id': wbs.id, 'work_date': last,
                'resource_reference': ', '.join(sorted({employee.name for employee, _h, _a in rows}))[:200],
                'quantity': 1, 'unit_label': 'month',
                'amount': float(sum((amount for _e, _h, amount in rows), Decimal(0))),
                'journal_id': config.journal_id.id, 'expense_account_id': config.expense_account_id.id,
                'offset_account_id': config.clearing_account_id.id,
            })
            self.env['jakh.labour.trueup.line'].sudo().create([{
                'company_id': self.company_id.id, 'month': first, 'payroll_id': payroll.id, 'employee_id': employee.id,
                'wbs_id': wbs.id, 'hours': worked, 'amount': float(amount), 'feed_id': feed.id}
                for employee, worked, amount in rows])
            feed.action_submit()
            feeds |= feed
        if not feeds:
            raise UserError('\n'.join(held))
        self.env['jakh.audit.event']._append(self.company_id, 'payroll.spread_to_projects', payroll, {
            'month': fields.Date.to_string(first), 'feeds': feeds.ids,
            'amount': float(sum((Decimal(str(feed.amount)) for feed in feeds.sudo()), Decimal(0)))})
        action = {'type': 'ir.actions.act_window', 'res_model': Feed._name, 'view_mode': 'list,form',
                  'views': [(False, 'list'), (False, 'form')], 'name': self.env._(_lt('Payroll cost spread')),
                  'domain': [('id', 'in', feeds.ids)]}
        if not held:
            return action
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': self.env._(_lt('Some payroll cost was not spread')), 'message': '\n'.join(held),
                           'type': 'warning', 'sticky': True, 'next': action}}
