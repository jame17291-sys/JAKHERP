"""Itemised payslip lines (HR Phase 1, HR-06).

Each payslip prepared from now on carries its lines: the basic wage and each allowance for the days employed, less
unpaid days and days paid in part, overtime by band, and each deduction with its legal basis. They are calculated with
the payslip, must add up to its totals or nothing is prepared, and are frozen. Payslips prepared before keep their
totals only and are never rewritten; their print shows the totals as before.
"""
import json

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.translate import LazyTranslate

from .fleet_history import LEGAL_BASES
from .payslip_lines import check_totals, deduction_lines, earning_lines

_lt = LazyTranslate('jakh_resources')
CODES = [('basic', 'Basic wage'), ('housing', 'Housing allowance'), ('transport', 'Transport allowance'),
         ('other_allowance', 'Other allowance'), ('unpaid_days', 'Unpaid days'),
         ('reduced_pay_days', 'Pay withheld for days paid in part'), ('overtime_normal', 'Overtime'),
         ('overtime_night', 'Night overtime'), ('overtime_rest_day', 'Rest day overtime'),
         ('overtime_public_holiday', 'Public holiday overtime'), ('overtime_ramadan', 'Ramadan overtime'),
         ('recovery', 'Recovery')]
# Federal Decree-Law No. 33 of 2021, Article 25(1), as the recharge records it (fleet_history.LEGAL_BASES).
ARTICLES = {'paid_for_employee': _lt('Federal Decree-Law No. 33 of 2021, Article 25(1)(a)'),
            'damage': _lt('Federal Decree-Law No. 33 of 2021, Article 25(1)(h)')}


class PayslipLine(models.Model):
    _name = 'jakh.payroll.slip.line'
    _description = 'Payslip line'
    _order = 'slip_id, sequence, id'

    slip_id = fields.Many2one('jakh.payroll.slip', string='Payslip', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='slip_id.company_id', store=True)
    currency_id = fields.Many2one(related='slip_id.currency_id')
    sequence = fields.Integer(string='Sequence')
    kind = fields.Selection([('earning', 'Earning'), ('deduction', 'Deduction')], string='Type', required=True)
    code = fields.Selection(CODES, string='Description', required=True)
    quantity = fields.Float(string='Quantity', digits=(8, 4))
    unit = fields.Selection([('days', 'days'), ('hours', 'hours')], string='Unit')
    amount = fields.Monetary(string='Amount')
    reference = fields.Char(string='Reference')
    legal_basis = fields.Selection(LEGAL_BASES, string='Legal basis')

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(self.env._(_lt('Payslip lines are calculated when payroll is prepared.')))

    def write(self, vals):
        raise AccessError(self.env._(_lt('Payslip lines are frozen.')))

    def unlink(self):
        raise AccessError(self.env._(_lt('Payslip lines are frozen.')))

    def _article(self):
        self.ensure_one()
        return self.env._(ARTICLES[self.legal_basis]) if self.legal_basis in ARTICLES else ''

    def _quantity_text(self):
        self.ensure_one()
        return ('%.4f' % self.quantity).rstrip('0').rstrip('.') if self.quantity else ''


class Payslip(models.Model):
    _inherit = 'jakh.payroll.slip'

    item_ids = fields.One2many('jakh.payroll.slip.line', 'slip_id', string='Lines', readonly=True)

    def _jakh_record_lines(self, pay_line):
        """The slip's lines from its payroll preparation (a payroll_inputs.EmployeePay); they add up to its totals."""
        self.ensure_one()
        pay = pay_line.pay
        snapshot = json.loads(self.sudo().overtime_snapshot or 'null')
        month = pay_line.start.replace(day=1)
        earnings = earning_lines(month, pay_line.start, pay_line.end, pay_line.segments, pay_line.paid_fractions,
                                 pay.basic, pay.allowances, snapshot)
        Recharge = self.env['jakh.employee.recharge'].sudo()
        deductions = deduction_lines([(Recharge.browse(int(item.reference)).name,
                                       Recharge.browse(int(item.reference)).legal_basis, item.applied)
                                      for item in pay.deductions])
        if not check_totals(earnings, deductions, pay.gross, pay.deducted):
            raise UserError(self.env._(_lt('The payslip lines of %(name)s do not add up to its totals; payroll was '
                                           'not prepared.', name=self.employee_name)))
        values = [{'slip_id': self.id, 'sequence': 10 + index, 'kind': 'earning', 'code': code,
                   'quantity': float(quantity), 'unit': unit, 'amount': float(amount)}
                  for index, (code, quantity, unit, amount) in enumerate(earnings)]
        values += [{'slip_id': self.id, 'sequence': 100 + index, 'kind': 'deduction', 'code': 'recovery',
                    'reference': reference, 'legal_basis': basis, 'amount': float(amount)}
                   for index, (reference, basis, amount) in enumerate(deductions)]
        if values:
            super(PayslipLine, self.env['jakh.payroll.slip.line'].sudo()).create(values)
