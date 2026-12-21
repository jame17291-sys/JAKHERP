"""HR-21 (HR Phase 3, December 2026): health insurance per worker, linked to the visa renewal checklist.

HR records each worker's cover: the insurer, the policy and card numbers, the plan, the dates and the yearly premium.
Activating a cover writes its end date onto the employee, where the document renewals (HR-10) already alert at 90, 60
and 30 days, and tells the open health-insurance renewal that a new cover is recorded. Ending a cover early (the
worker leaves, or moves to another insurer) needs a date and a reason; if no other cover is in force, the employee's
insurance expiry becomes that date, so the alerts show the worker as uncovered. A visa renewal shows the worker's
cover in force today, or warns that none is recorded. The broker and the insurer stay outside: JAKH records what HR
enters and contacts no insurer, broker or authority.
"""
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.misc import format_date
from odoo.tools.translate import LazyTranslate

_lt = LazyTranslate('jakh_resources')

HR = 'hr.group_hr_user'
STATES = [('draft', 'Draft'), ('active', 'Active'), ('ended', 'Ended')]
LOCKED = {'employee_id', 'insurer_id', 'policy_number', 'member_number', 'plan', 'date_start', 'date_end',
          'annual_premium'}


class HealthInsurance(models.Model):
    _name = 'jakh.health.insurance'
    _description = 'Health insurance cover'
    _inherit = ['mail.thread']
    _order = 'date_start desc, id desc'
    _check_company_auto = True

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, index=True, ondelete='restrict',
                                  check_company=True, tracking=True)
    company_id = fields.Many2one(related='employee_id.company_id', store=True, string='Company', index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    insurer_id = fields.Many2one('res.partner', string='Insurer', required=True, tracking=True)
    broker_id = fields.Many2one('res.partner', string='Broker', tracking=True,
                                help='Recorded only: JAKH contacts no broker or insurer.')
    policy_number = fields.Char(string='Policy number', tracking=True)
    member_number = fields.Char(string='Card number', tracking=True, help="The worker's card or member number.")
    plan = fields.Char(string='Plan', tracking=True, help='The plan or category as the insurer names it.')
    date_start = fields.Date(string='Cover from', required=True, tracking=True)
    date_end = fields.Date(string='Cover until', required=True, tracking=True)
    annual_premium = fields.Monetary(string='Yearly premium', tracking=True,
                                     help='What the company pays the insurer for this worker each year.')
    state = fields.Selection(STATES, string='Status', default='draft', required=True, readonly=True, tracking=True)
    ended_on = fields.Date(string='Ended on', tracking=True,
                           help='Fill in to end an active cover before its end date, then press End cover.')
    end_reason = fields.Text(string='Why it ended early')
    note = fields.Text(string='Notes')

    @api.constrains('date_start', 'date_end', 'annual_premium')
    def _check_values(self):
        for cover in self:
            if cover.date_end <= cover.date_start:
                raise ValidationError(self.env._(_lt('The cover ends after it starts.')))
            if cover.annual_premium < 0:
                raise ValidationError(self.env._(_lt('The premium cannot be negative.')))

    @api.depends('employee_id', 'insurer_id')
    def _compute_display_name(self):
        for cover in self:
            cover.display_name = '%s: %s' % (cover.employee_id.name or '', cover.insurer_id.name or '')

    def _jakh_last_day(self):
        """The last day the cover runs: its end date, or the day it was ended early."""
        self.ensure_one()
        return self.ended_on if self.state == 'ended' and self.ended_on else self.date_end

    def write(self, vals):
        if (LOCKED & set(vals) and any(cover.state != 'draft' for cover in self)) or (
                {'ended_on', 'end_reason'} & set(vals) and any(cover.state == 'ended' for cover in self)):
            raise UserError(self.env._(_lt('An active or ended cover is kept as recorded. Record a new cover instead.')))
        return super().write(vals)

    def unlink(self):
        if any(cover.state != 'draft' for cover in self):
            raise UserError(self.env._(_lt('Covers are kept once active. End the cover instead.')))
        return super().unlink()

    def action_confirm(self):
        """Activate the cover: its end date goes onto the employee, where the renewal alerts read it."""
        for cover in self:
            if cover.state != 'draft':
                raise UserError(self.env._(_lt('Only a draft cover can be activated.')))
            overlap = self.search([('employee_id', '=', cover.employee_id.id), ('state', '=', 'active'),
                                   ('id', '!=', cover.id), ('date_start', '<=', cover.date_end),
                                   ('date_end', '>=', cover.date_start)], limit=1)
            if overlap:
                raise ValidationError(self.env._(_lt(
                    '%(employee)s already has a cover from %(insurer)s for these dates. End it first, or start this '
                    'cover after it.', employee=cover.employee_id.name, insurer=overlap.insurer_id.name)))
            cover.sudo().write({'state': 'active'})
            cover._jakh_update_employee()
            cover._jakh_tell_renewal()
            self.env['jakh.audit.event']._append(cover.company_id, 'health_insurance.activated', cover, {
                'employee_id': cover.employee_id.id, 'insurer_id': cover.insurer_id.id,
                'date_start': fields.Date.to_string(cover.date_start),
                'date_end': fields.Date.to_string(cover.date_end), 'annual_premium': cover.annual_premium})
        return True

    def action_end(self):
        """End an active cover before its end date: the worker leaves, or moves to another insurer."""
        for cover in self:
            if cover.state != 'active':
                raise UserError(self.env._(_lt('Only an active cover can be ended.')))
            if not cover.ended_on or not cover.date_start <= cover.ended_on < cover.date_end:
                raise UserError(self.env._(_lt('Enter the day the cover ended, between its start and its end date.')))
            if not (cover.end_reason or '').strip():
                raise UserError(self.env._(_lt('Say why the cover ended early.')))
            cover.sudo().write({'state': 'ended'})
            cover._jakh_update_employee()
            self.env['jakh.audit.event']._append(cover.company_id, 'health_insurance.ended', cover, {
                'employee_id': cover.employee_id.id, 'insurer_id': cover.insurer_id.id,
                'date_end': fields.Date.to_string(cover.date_end),
                'ended_on': fields.Date.to_string(cover.ended_on)})
        return True

    def _jakh_update_employee(self):
        """The employee's insurance expiry is the last day of their latest cover still active, or, with none, the
        last day of the cover just ended, so the renewal alerts show the worker as uncovered."""
        self.ensure_one()
        employee = self.employee_id.sudo()
        active = self.sudo().search([('employee_id', '=', employee.id), ('state', '=', 'active')])
        employee.jakh_health_insurance_expiry = max(active.mapped('date_end')) if active else self._jakh_last_day()

    def _jakh_tell_renewal(self):
        """An open health-insurance renewal is told the new cover, to close it once its checklist is done."""
        self.ensure_one()
        renewals = self.env['jakh.document.renewal'].sudo().search([
            ('employee_id', '=', self.employee_id.id), ('document', '=', 'health_insurance'), ('state', '=', 'open'),
            ('expiry_date', '<', self.date_end)])
        for renewal in renewals:
            if not renewal.new_expiry_date:
                renewal.new_expiry_date = self.date_end
            renewal.message_post(body=Markup('<p>%s</p>') % self.env._(_lt(
                'New cover recorded: %(insurer)s until %(date)s. Tick the checklist, then mark the renewal as renewed.',
                insurer=self.insurer_id.name, date=format_date(self.env, self.date_end))))

    @api.model
    def _jakh_in_force(self, employees, day):
        """{employee id: cover} of the active covers running on ``day``."""
        covers = self.sudo().search([('employee_id', 'in', employees.ids), ('state', '=', 'active'),
                                     ('date_start', '<=', day), ('date_end', '>=', day)], order='date_end desc')
        found = {}
        for cover in covers:
            found.setdefault(cover.employee_id.id, cover)
        return found


class Employee(models.Model):
    _inherit = 'hr.employee'

    jakh_insurance_ids = fields.One2many('jakh.health.insurance', 'employee_id', string='Health insurance', groups=HR)
    jakh_insurance_count = fields.Integer(string='Health insurance', compute='_compute_jakh_insurance_count',
                                          groups=HR)

    def _compute_jakh_insurance_count(self):
        counts = dict(self.env['jakh.health.insurance']._read_group(
            [('employee_id', 'in', self.ids)], ['employee_id'], ['__count']))
        for employee in self:
            employee.jakh_insurance_count = counts.get(employee, 0)

    def action_jakh_insurance(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': self.env._(_lt('Health insurance of %(name)s', name=self.name)),
            'res_model': 'jakh.health.insurance', 'views': [(False, 'list'), (False, 'form')],
            'domain': [('employee_id', '=', self.id)], 'context': {'default_employee_id': self.id},
        }


class DocumentRenewal(models.Model):
    _inherit = 'jakh.document.renewal'

    insurance_id = fields.Many2one('jakh.health.insurance', string='Health insurance in force',
                                   compute='_compute_insurance', help="The worker's active cover running today.")
    insurance_missing = fields.Boolean(string='No health insurance in force', compute='_compute_insurance')

    @api.depends('employee_id', 'document')
    def _compute_insurance(self):
        today = fields.Date.context_today(self)
        visas = self.filtered(lambda renewal: renewal.document == 'visa')
        found = self.env['jakh.health.insurance']._jakh_in_force(visas.employee_id, today)
        for renewal in self:
            cover = found.get(renewal.employee_id.id) if renewal.document == 'visa' else False
            renewal.insurance_id = cover or False
            renewal.insurance_missing = renewal.document == 'visa' and not cover
