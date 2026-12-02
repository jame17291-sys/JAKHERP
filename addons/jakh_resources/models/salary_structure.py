"""UAE salary structure on the contract (R45; the owner chose "Build payroll" on 18 November 2026).

A UAE private-sector wage is the basic wage plus allowances (Federal Decree-Law No. 33 of 2021, Article 1: "wage"
is the basic wage with the cash allowances; the end-of-service gratuity is computed on the basic wage, Article 51).
The engine's contract keeps one monthly figure, ``wage``: JAKH uses it as the basic wage and adds the housing,
transport and other allowances beside it, on each contract version, so history keeps what was paid when. Like the
engine's wage, they are for HR managers only.

The employee's person ID at the labour ministry (the 14-digit number on the work permit) identifies them in the
salary information file of the Wage Protection System.
"""
from odoo import api, fields, models
from odoo.exceptions import ValidationError

PAY = 'hr.group_hr_manager'
PERSON_ID_DIGITS = 14


class Version(models.Model):
    _inherit = 'hr.version'

    jakh_housing_allowance = fields.Monetary(string='Housing allowance', groups=PAY, tracking=1,
                                             help='Monthly housing allowance paid in cash with the salary.')
    jakh_transport_allowance = fields.Monetary(string='Transport allowance', groups=PAY, tracking=1,
                                               help='Monthly transport allowance paid in cash with the salary.')
    jakh_other_allowance = fields.Monetary(string='Other allowances', groups=PAY, tracking=1,
                                           help='Other fixed monthly cash allowances (for example telephone or site allowance).')
    jakh_total_wage = fields.Monetary(string='Total monthly wage', groups=PAY, compute='_compute_jakh_total_wage',
                                      help='Basic wage plus the allowances: the wage the legal limits on deductions are measured on.')

    _jakh_allowances_positive = models.Constraint(
        'CHECK(jakh_housing_allowance >= 0 AND jakh_transport_allowance >= 0 AND jakh_other_allowance >= 0)',
        'Allowances cannot be negative.')

    @api.depends('wage', 'jakh_housing_allowance', 'jakh_transport_allowance', 'jakh_other_allowance')
    def _compute_jakh_total_wage(self):
        for version in self:
            version.jakh_total_wage = (version.wage + version.jakh_housing_allowance + version.jakh_transport_allowance
                                       + version.jakh_other_allowance)


class Employee(models.Model):
    _inherit = 'hr.employee'

    jakh_wps_person_id = fields.Char(
        string='Labour ministry person ID', groups='hr.group_hr_user', tracking=True, copy=False,
        help='The 14-digit personal number on the employee\'s work permit (labour card). It identifies the employee in '
             'the salary information file of the Wage Protection System.')

    @api.constrains('jakh_wps_person_id')
    def _check_jakh_wps_person_id(self):
        for employee in self:
            value = employee.jakh_wps_person_id
            if value and (not value.isdigit() or len(value) != PERSON_ID_DIGITS):
                raise ValidationError(self.env._('The labour ministry person ID has %(digits)s digits.', digits=PERSON_ID_DIGITS))


class Employee360(models.AbstractModel):
    _inherit = 'jakh.employee.360'

    def _jakh_pay_summary(self, version):
        money = self.env['jakh.my.team']._jakh_money
        _ = self.env._
        parts = [_('Basic: %(amount)s', amount=money(version.wage))]
        for label, amount in ((_('Housing'), version.jakh_housing_allowance), (_('Transport'), version.jakh_transport_allowance),
                              (_('Other'), version.jakh_other_allowance)):
            if amount:
                parts.append('%s: %s' % (label, money(amount)))
        parts.append(_('Total monthly wage: %(amount)s', amount=money(version.jakh_total_wage)))
        return ' · '.join(parts)
