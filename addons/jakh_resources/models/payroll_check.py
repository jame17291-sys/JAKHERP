"""The payroll check HR runs on any day of the month (HR Phase 1, December 2026).

It lists every record that would stop the month's payroll, or that the payroll would note, each with the employee,
the problem, the fix and a button that opens the record, and previews the totals the payroll would pay. It changes
nothing: preparation runs the same review again (payroll_inputs.payroll_review).
"""
from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.translate import LazyTranslate

_lt = LazyTranslate('jakh_resources')

# The records a check line may open.
OPENABLE = ('hr.employee', 'hr.leave', 'hr.attendance', 'jakh.employee.recharge', 'res.company')


class PayrollCheck(models.TransientModel):
    _name = 'jakh.payroll.check'
    _description = 'Payroll check'

    payroll_id = fields.Many2one('jakh.payroll', string='Payroll', required=True, readonly=True, ondelete='cascade')
    company_id = fields.Many2one(related='payroll_id.company_id', string='Company')
    currency_id = fields.Many2one(related='payroll_id.currency_id', string='Currency')
    month = fields.Date(related='payroll_id.month', string='Month')
    stop_count = fields.Integer(string='Records that stop payroll', readonly=True)
    note_count = fields.Integer(string='Notes', readonly=True)
    employee_count = fields.Integer(string='Employees paid', readonly=True)
    gross = fields.Monetary(string='Gross pay', readonly=True)
    deductions = fields.Monetary(string='Deductions', readonly=True)
    net = fields.Monetary(string='Net pay', readonly=True)
    line_ids = fields.One2many('jakh.payroll.check.line', 'check_id', string='Records to review', readonly=True)

    @api.model
    def _open_for(self, payroll):
        review = payroll._review()
        lines = [{'sequence': index, 'kind': 'stop' if issue.stop else 'note',
                  'employee_id': issue.employee.id or False,
                  'res_model': issue.record._name, 'res_id': issue.record.id,
                  'record_name': issue.record.display_name, 'problem': issue.problem, 'fix': issue.fix}
                 for index, issue in enumerate(review.stops + review.notes)]
        check = self.create({
            'payroll_id': payroll.id, 'stop_count': len(review.stops), 'note_count': len(review.notes),
            'employee_count': len(review.pays),
            'gross': float(sum(line.pay.gross for line in review.pays)),
            'deductions': float(sum(line.pay.deducted for line in review.pays)),
            'net': float(sum(line.pay.net for line in review.pays)),
            'line_ids': [Command.create(values) for values in lines],
        })
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': check.id,
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current',
                'name': self.env._(_lt('Payroll check'))}


class PayrollCheckLine(models.TransientModel):
    _name = 'jakh.payroll.check.line'
    _description = 'Payroll check record'
    _order = 'sequence, id'

    check_id = fields.Many2one('jakh.payroll.check', string='Payroll check', required=True, ondelete='cascade')
    sequence = fields.Integer(string='Sequence')
    kind = fields.Selection([('stop', 'Stops payroll'), ('note', 'Note')], string='Effect', required=True)
    employee_id = fields.Many2one('hr.employee', string='Employee')
    res_model = fields.Char(string='Record type')
    res_id = fields.Integer(string='Record number')
    record_name = fields.Char(string='Record')
    problem = fields.Char(string='Problem')
    fix = fields.Char(string='How to fix it')

    def action_open_record(self):
        self.ensure_one()
        if self.res_model not in OPENABLE:
            raise AccessError(self.env._(_lt('This record cannot be opened from the payroll check.')))
        record = self.env[self.res_model].browse(self.res_id).exists()
        if not record:
            raise UserError(self.env._(_lt('This record no longer exists. Run the payroll check again.')))
        record.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': record._name, 'res_id': record.id,
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current'}
