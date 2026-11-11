"""Labour cost from timesheets (30 October 2026).

Timesheet hours charged to a released WBS line carry their cost (hours x the employee's
hourly cost). "Charge timesheet labour" turns the uncharged time of a period into one
verified labour actual-cost feed per WBS line. The project manager's run validates it;
finance accepts it, which posts the cost journal (labour cost against payroll clearing)
and records the project-control fact. Charged time is locked until its feed is rejected;
corrections are new timesheet lines.
"""
import hashlib
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.jakh_operations.models.procurement import FINANCIAL, require_role

LOCKED = {'unit_amount', 'amount', 'project_id', 'task_id', 'jakh_wbs_id', 'employee_id', 'date', 'user_id', 'company_id'}
CHARGERS = ['group_manager', 'group_project_manager', 'group_finance']


class Company(models.Model):
    _inherit = 'res.company'

    jakh_labour_journal_id = fields.Many2one('account.journal', string='Labour cost journal', groups=FINANCIAL)
    jakh_labour_expense_account_id = fields.Many2one('account.account', string='Labour cost account', groups=FINANCIAL)
    jakh_labour_clearing_account_id = fields.Many2one('account.account', string='Payroll clearing account', groups=FINANCIAL)


class ActualFeed(models.Model):
    _inherit = 'jakh.project.actual.feed'

    source_system = fields.Selection(selection_add=[('timesheet', 'Project timesheets')], ondelete={'timesheet': 'set verified'})
    timesheet_ids = fields.One2many('account.analytic.line', 'jakh_actual_feed_id', string='Timesheet lines', readonly=True)


class AnalyticLine(models.Model):
    _inherit = 'account.analytic.line'

    jakh_actual_feed_id = fields.Many2one('jakh.project.actual.feed', string='Charged in', readonly=True, copy=False,
                                          index='btree_not_null', groups=FINANCIAL)

    def _jakh_charged(self):
        return self.sudo().filtered(lambda line: line.jakh_actual_feed_id and line.jakh_actual_feed_id.state != 'rejected')

    def write(self, values):
        if 'jakh_actual_feed_id' in values and not self.env.su:
            raise AccessError(self.env._('Time is linked to project cost by the labour charge.'))
        if set(values) & LOCKED and self._jakh_charged():
            raise UserError(self.env._('This time is already charged to project cost. Record a correcting timesheet line instead.'))
        return super().write(values)

    def unlink(self):
        if self._jakh_charged():
            raise UserError(self.env._('This time is already charged to project cost. Record a correcting timesheet line instead.'))
        return super().unlink()


def _hours(lines):
    return '{:,.1f}'.format(sum(lines.mapped('unit_amount')))


class LabourCharge(models.TransientModel):
    _name = 'jakh.labour.charge'
    _description = 'Charge timesheet labour to project cost'

    def _default_date_to(self):
        today = fields.Date.context_today(self)
        return today.replace(day=1) - timedelta(days=1)

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    project_ids = fields.Many2many('project.project', string='Projects', help='Empty: every project with uncharged time.')
    date_to = fields.Date(string='Time up to', required=True, default=_default_date_to)
    journal_id = fields.Many2one('account.journal', domain="[('type', '=', 'general'), ('company_id', '=', company_id)]", groups=FINANCIAL,
                                 default=lambda self: self.env.company.sudo().jakh_labour_journal_id)
    expense_account_id = fields.Many2one('account.account', string='Labour cost account', groups=FINANCIAL,
                                         default=lambda self: self.env.company.sudo().jakh_labour_expense_account_id)
    clearing_account_id = fields.Many2one('account.account', string='Payroll clearing account', groups=FINANCIAL,
                                          default=lambda self: self.env.company.sudo().jakh_labour_clearing_account_id)
    summary = fields.Text(compute='_compute_summary')

    def _held(self, wbs, group):
        """Why a WBS line's time cannot be charged now, or False."""
        _ = self.env._
        if wbs.state != 'released':
            return _('%s is not released.', wbs.display_name)
        if sum(group.mapped('unit_amount')) <= 0 or -sum(group.mapped('amount')) <= 0:
            return _('%s has no net time or cost to charge (corrections exceed the time).', wbs.display_name)
        try:
            wbs.project_id._jakh_assert_open()
        except UserError as error:
            return str(error)
        return False

    def _lines(self):
        domain = [('company_id', '=', self.company_id.id), ('project_id', '!=', False), ('date', '<=', self.date_to),
                  '|', ('jakh_actual_feed_id', '=', False), ('jakh_actual_feed_id.state', '=', 'rejected')]
        if self.project_ids:
            domain.append(('project_id', 'in', self.project_ids.ids))
        lines = self.env['account.analytic.line'].sudo().search(domain)
        readable = self.env['project.project'].search([('id', 'in', lines.project_id.ids)])
        return lines.filtered(lambda line: line.project_id in readable)

    @api.depends('project_ids', 'date_to', 'company_id')
    def _compute_summary(self):
        _ = self.env._
        for row in self:
            if not row.date_to:
                row.summary = False
                continue
            lines = row._lines()
            ready = lines.filtered(lambda line: line.jakh_wbs_id and line.amount)
            no_wbs = lines.filtered(lambda line: not line.jakh_wbs_id)
            no_cost = lines.filtered(lambda line: line.jakh_wbs_id and not line.amount)
            held = [reason for wbs, group in ready.grouped('jakh_wbs_id').items() for reason in [row._held(wbs, group)] if reason]
            text = [_('%(hours)s hours on %(lines)s WBS lines are ready to charge.', hours=_hours(ready),
                      lines=len(ready.jakh_wbs_id) - len(held))]
            text.extend(held)
            if no_wbs:
                text.append(_('%s hours have no WBS line and stay uncharged.', _hours(no_wbs)))
            if no_cost:
                names = sorted(set(no_cost.employee_id.mapped('name')))
                listed = ', '.join(names[:8]) + (_(' and %s more', len(names) - 8) if len(names) > 8 else '')
                text.append(_('%s hours have no cost: set the hourly cost of %s.', _hours(no_cost), listed))
            row.summary = '\n'.join(text)

    def action_charge(self):
        self.ensure_one()
        require_role(self.env, CHARGERS)
        _ = self.env._
        config = self.sudo()
        if not (config.journal_id and config.expense_account_id and config.clearing_account_id):
            raise UserError(_('Finance must choose the labour cost journal, labour cost account and payroll clearing account first.'))
        company = self.company_id.sudo()
        if not (company.jakh_labour_journal_id and company.jakh_labour_expense_account_id and company.jakh_labour_clearing_account_id):
            company.write({'jakh_labour_journal_id': config.journal_id.id, 'jakh_labour_expense_account_id': config.expense_account_id.id,
                           'jakh_labour_clearing_account_id': config.clearing_account_id.id})
        lines = self._lines().filtered(lambda line: line.jakh_wbs_id and line.amount)
        if not lines:
            raise UserError(_('There is no uncharged time with a WBS line and a cost up to %s.', self.date_to))
        Feed = self.env['jakh.project.actual.feed']
        feeds = Feed.browse()
        held = []
        for wbs, group in lines.grouped('jakh_wbs_id').items():
            reason = self._held(wbs, group)
            if reason:
                held.append(reason)
                continue
            digest = hashlib.sha256(','.join(str(line_id) for line_id in sorted(group.ids)).encode()).hexdigest()[:16]
            # The same time charged again after a rejection gets a new source identity.
            earlier = Feed.sudo().search_count([('company_id', '=', self.company_id.id), ('source_system', '=', 'timesheet'),
                                                 ('external_id', '=like', 'timesheet:%s:%s%%' % (wbs.id, digest))])
            feed = Feed.create({
                'name': _('Timesheet labour %(wbs)s to %(date)s', wbs=wbs.display_name, date=self.date_to),
                'source_system': 'timesheet', 'actual_type': 'labour', 'cost_type': 'labour', 'external_id': 'timesheet:%s:%s%s' % (wbs.id, digest, ':%s' % (earlier + 1) if earlier else ''),
                'source_reference': _('%s timesheet lines', len(group)), 'project_id': wbs.project_id.id, 'wbs_id': wbs.id,
                'work_date': max(group.mapped('date')), 'resource_reference': ', '.join(sorted(set(group.employee_id.mapped('name'))))[:200],
                'quantity': sum(group.mapped('unit_amount')), 'unit_label': 'hours',
                'amount': self.company_id.currency_id.round(-sum(group.mapped('amount'))),
                'journal_id': config.journal_id.id, 'expense_account_id': config.expense_account_id.id,
                'offset_account_id': config.clearing_account_id.id,
            })
            group.sudo().write({'jakh_actual_feed_id': feed.id})
            feed.action_submit()
            feeds |= feed
        if not feeds:
            raise UserError('\n'.join(held))
        action = {'type': 'ir.actions.act_window', 'res_model': Feed._name, 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'name': _('Labour charged'),
                  'domain': [('id', 'in', feeds.ids)]}
        if not held:
            return action
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': _('Some time was not charged'), 'message': '\n'.join(held), 'type': 'warning', 'sticky': True, 'next': action}}
