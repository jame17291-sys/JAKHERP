"""HR-23 (HR Phase 3, December 2026): hiring, onboarding and a light review.

Hiring uses Odoo Community's own recruitment app: job positions, applications, stages, interviews and
creating the employee from the applicant. JAKH adds three things around it:

- an onboarding checklist that starts by itself when an applicant is hired. It is an ordinary Odoo
  activity plan for employees, ticked "Start when an applicant is hired"; HR edits its steps, its
  company and its department like any other plan. Steps no one is assigned to (a step for the manager
  of a new employee who has no manager yet) go to the person hiring. JAKH ships one starting checklist
  for the main company, which HR changes to its own process;
- a light employee review: a probation review (with its outcome) or a yearly review, written by HR,
  kept as written once completed, with every completion and reopening in the audit log;
- the list of employees whose probation ends within 30 days either side of today without a completed
  probation review.

Nothing here contacts a ministry, sends a message by itself or decides an employment outcome.
"""

from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.translate import LazyTranslate

_lt = LazyTranslate('jakh_resources')

HR = 'hr.group_hr_user'
KINDS = [('probation', 'Probation review'), ('yearly', 'Yearly review')]
RATINGS = [('below', 'Below expectations'), ('meets', 'Meets expectations'), ('exceeds', 'Exceeds expectations')]
OUTCOMES = [('confirm', 'Confirm employment'), ('end', 'End employment')]
# Probation reviews are listed as due this many days before and after the probation ends.
DUE_WINDOW = 30
LOCKED = ('employee_id', 'kind', 'date', 'reviewer_id', 'rating', 'strengths', 'improve', 'objectives', 'outcome')


class ActivityPlan(models.Model):
    _inherit = 'mail.activity.plan'

    jakh_on_hire = fields.Boolean(
        string='Start when an applicant is hired',
        help='Starts this plan on the new employee when HR creates the employee from an application. '
             'Only plans for employees of the same company (or of every company) and the same department '
             '(or of every department) start.')

    @api.constrains('jakh_on_hire', 'res_model')
    def _check_jakh_on_hire(self):
        if any(plan.jakh_on_hire and plan.res_model != 'hr.employee' for plan in self):
            raise ValidationError(self.env._(_lt('Only a plan for employees can start when an applicant is hired.')))


class Applicant(models.Model):
    _inherit = 'hr.applicant'

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        """The list of applications says for which position and how far each one is. The comparison with the skills of a
        position stays one click away: the skills app comes with its own columns, which this app does not require."""
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type == 'list':
            for name, shown in (('job_id', 'show'), ('stage_id', 'show'), ('matching_score', 'hide'), ('matching_skill_ids', 'hide'),
                                ('missing_skill_ids', 'hide')):
                for node in arch.xpath("/list/field[@name='%s']" % name):
                    node.set('optional', shown)
        return arch, view

    def create_employee_from_applicant(self):
        action = super().create_employee_from_applicant()
        self.employee_id._jakh_start_onboarding()
        return action


class Employee(models.Model):
    _inherit = 'hr.employee'

    jakh_review_count = fields.Integer(string='Reviews', compute='_compute_jakh_review_count', groups=HR)

    def _compute_jakh_review_count(self):
        counts = dict(self.env['jakh.employee.review']._read_group(
            [('employee_id', 'in', self.ids)], ['employee_id'], ['__count']))
        for employee in self:
            employee.jakh_review_count = counts.get(employee, 0)

    def action_jakh_reviews(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'res_model': 'jakh.employee.review',
            'name': self.env._(_lt('Reviews of %(name)s', name=self.name)),
            'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')],
            'domain': [('employee_id', '=', self.id)],
            'context': {'default_employee_id': self.id},
        }

    def _jakh_onboarding_plans(self):
        self.ensure_one()
        return self.env['mail.activity.plan'].search([
            ('jakh_on_hire', '=', True), ('res_model', '=', 'hr.employee'), ('template_ids', '!=', False),
            ('company_id', 'in', (False, self.company_id.id)),
            ('department_id', 'in', (False, self.department_id.id)),
        ], order='id')

    def _jakh_start_onboarding(self):
        """Start each onboarding plan marked to start on hire, from today, with Odoo's own plan launcher.

        Steps assigned "Ask at launch" go to the person hiring. Odoo leaves a step for the manager unassigned when
        the employee has no manager, as one hired from an application has not yet; its own launcher says such steps
        go to the person launching, so they go to the person hiring. A plan that cannot start (for example a
        reporting loop with no user in it) is named on the employee instead, so HR can launch it by hand.
        """
        for employee in self:
            for plan in employee._jakh_onboarding_plans():
                launcher = self.env['mail.activity.schedule'].with_context(
                    active_model='hr.employee', active_ids=employee.ids).create({
                        'res_model': 'hr.employee', 'res_ids': str(employee.ids), 'plan_id': plan.id,
                        'plan_date': fields.Date.context_today(self), 'plan_on_demand_user_id': self.env.user.id})
                if launcher.has_error:
                    employee.message_post(body=self.env._(_lt(
                        'The onboarding plan "%(plan)s" did not start. Launch it from the employee with Launch plan.',
                        plan=plan.name)))
                    continue
                launcher.action_schedule_plan()
                employee.activity_ids.filtered(
                    lambda activity: activity.activity_plan_id == plan and not activity.user_id and not activity.role_id
                ).write({'user_id': self.env.user.id})
        return True


class EmployeeReview(models.Model):
    _name = 'jakh.employee.review'
    _description = 'Employee review'
    _inherit = ['mail.thread']
    _order = 'date desc, id desc'
    _check_company_auto = True

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, index=True, check_company=True,
                                  tracking=True)
    company_id = fields.Many2one(related='employee_id.company_id', store=True, index=True)
    kind = fields.Selection(KINDS, string='Review', required=True, default='probation', tracking=True)
    date = fields.Date(string='Review date', required=True, default=fields.Date.context_today, tracking=True)
    reviewer_id = fields.Many2one('res.users', string='Reviewed by', required=True, default=lambda self: self.env.user,
                                  tracking=True)
    probation_end = fields.Date(string='Probation ends', compute='_compute_probation_end',
                                help="From the employee's contract on the review date.")
    rating = fields.Selection(RATINGS, string='Overall', tracking=True)
    strengths = fields.Text(string='What went well')
    improve = fields.Text(string='To improve')
    objectives = fields.Text(string='Objectives until the next review')
    outcome = fields.Selection(OUTCOMES, string='Probation outcome', tracking=True,
                               help='Recorded here only. Ending employment follows the contract and the departure '
                                    'and final settlement steps; nothing happens by itself.')
    state = fields.Selection([('draft', 'Draft'), ('done', 'Completed')], string='Status', default='draft',
                             required=True, readonly=True, copy=False, tracking=True)
    completed_by = fields.Many2one('res.users', string='Completed by', readonly=True, copy=False)
    completed_on = fields.Datetime(string='Completed on', readonly=True, copy=False)

    @api.depends('employee_id', 'date')
    def _compute_probation_end(self):
        for review in self:
            version = review.employee_id.sudo()._get_version(review.date) if review.employee_id and review.date else False
            review.probation_end = version.jakh_probation_end if version else False

    @api.depends('employee_id', 'kind', 'date')
    def _compute_display_name(self):
        kinds = dict(self._fields['kind']._description_selection(self.env))
        for review in self:
            review.display_name = ' · '.join(filter(None, (review.employee_id.name, kinds.get(review.kind),
                                                          review.date and fields.Date.to_string(review.date))))

    @api.constrains('kind', 'outcome')
    def _check_outcome(self):
        if any(review.outcome and review.kind != 'probation' for review in self):
            raise ValidationError(self.env._(_lt('Only a probation review has an outcome.')))

    def write(self, values):
        if set(values) & set(LOCKED) and any(review.state == 'done' for review in self):
            raise UserError(self.env._(_lt('A completed review is kept as written. An HR manager can reopen it.')))
        return super().write(values)

    def _audit(self, operation):
        for review in self:
            self.env['jakh.audit.event']._append(review.company_id, operation, review, {
                'employee': review.employee_id.id, 'kind': review.kind, 'date': fields.Date.to_string(review.date),
                'rating': review.rating, 'outcome': review.outcome})

    def action_complete(self):
        for review in self:
            if review.state != 'draft':
                raise UserError(self.env._(_lt('This review is already completed.')))
            if not review.rating:
                raise UserError(self.env._(_lt('Choose the overall rating before completing the review.')))
            if review.kind == 'probation' and not review.outcome:
                raise UserError(self.env._(_lt('Choose the probation outcome before completing the review.')))
        self.sudo().write({'state': 'done', 'completed_by': self.env.uid, 'completed_on': fields.Datetime.now()})
        self._audit('employee_review.completed')
        return True

    def action_reopen(self):
        if not self.env.user.has_group('hr.group_hr_manager'):
            raise AccessError(self.env._(_lt('An HR manager reopens a completed review.')))
        if any(review.state != 'done' for review in self):
            raise UserError(self.env._(_lt('Only a completed review can be reopened.')))
        self.sudo().write({'state': 'draft', 'completed_by': False, 'completed_on': False})
        self._audit('employee_review.reopened')
        return True

    @api.model
    def _jakh_probation_due(self, today=None):
        """Employees of the allowed companies whose probation ends within DUE_WINDOW days of today, either side,
        on their contract in effect today, and who have no completed probation review."""
        today = today or fields.Date.context_today(self)
        start, end = today - timedelta(days=DUE_WINDOW), today + timedelta(days=DUE_WINDOW)
        reviewed = self.search([('kind', '=', 'probation'), ('state', '=', 'done')]).employee_id
        employees = self.env['hr.employee'].search([('company_id', 'in', self.env.companies.ids)])
        due = self.env['hr.employee']
        for employee in employees - reviewed:
            version = employee.sudo()._get_version(today)
            if version and version.jakh_probation_end and start <= version.jakh_probation_end <= end:
                due |= employee
        return due

    @api.model
    def action_probation_due(self):
        if not self.env.user.has_group(HR):
            raise AccessError(self.env._(_lt('HR officers see the probation reviews due.')))
        return {
            'type': 'ir.actions.act_window', 'res_model': 'hr.employee',
            'name': self.env._(_lt('Probation reviews due')),
            'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')],
            'domain': [('id', 'in', self._jakh_probation_due().ids)],
        }
