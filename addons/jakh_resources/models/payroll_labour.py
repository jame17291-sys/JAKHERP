"""HR-08 (HR Phase 1, December 2026): payroll cost against the labour charged to projects, per employee and month.

A report for payroll reviewers (HR managers and Finance): it reads the month's payroll (once prepared), its monthly
provisions (once prepared) and the project timesheets, and posts nothing. The arithmetic is in labour_gap.
"""
from calendar import monthrange

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.translate import LazyTranslate

from . import labour_gap
from .payroll_wps import require_payroll

_lt = LazyTranslate('jakh_resources')

NOTES = [('no_payslip', 'Project time but no payslip this month'),
         ('no_hourly_cost', 'Project time without an hourly cost'),
         ('no_project_time', 'Paid, but no project time')]
COUNTED = ('review', 'approved', 'posted')


def month_costs(env, company, first, payroll_states, provision_states):
    """The company's payroll of the month in ``payroll_states``, its gratuity and leave salary provisions in
    ``provision_states``, and per employee: {'gross', 'overtime'} from the payslip and {'end_of_service', 'leave'}
    from the provisions (end-of-service: the gratuity movement and any savings-scheme contribution). Read as
    superuser: callers check payroll reviewer access and show only these totals."""
    payroll = env['jakh.payroll'].sudo().search(
        [('company_id', '=', company.id), ('month', '=', first), ('state', 'in', payroll_states)], limit=1)
    payslips = {slip.employee_id: {'gross': slip.gross, 'overtime': slip.overtime} for slip in payroll.line_ids}
    provisions, found = {}, {}
    for kind, key in (('gratuity', 'end_of_service'), ('leave', 'leave')):
        provision = env['jakh.payroll.provision'].sudo().search(
            [('company_id', '=', company.id), ('month', '=', first), ('kind', '=', kind),
             ('state', 'in', provision_states)], limit=1)
        found[kind] = provision
        for line in provision.line_ids:
            cost = line.movement + (line.savings_contribution if kind == 'gratuity' else 0)
            provisions.setdefault(line.employee_id, {'end_of_service': 0, 'leave': 0})[key] += cost
    return payroll, found, payslips, provisions


class PayrollLabourReport(models.TransientModel):
    _name = 'jakh.payroll.labour.report'
    _description = 'Payroll against project labour'

    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    month = fields.Date(string='Month', required=True,
                        default=lambda self: fields.Date.context_today(self).replace(day=1),
                        help='Any day of the month to compare; the whole month is read.')
    payroll_id = fields.Many2one('jakh.payroll', string='Payroll', readonly=True)
    payroll_state = fields.Selection(related='payroll_id.state', string='Payroll status')
    gratuity_provision_id = fields.Many2one('jakh.payroll.provision', string='Gratuity provision', readonly=True)
    leave_provision_id = fields.Many2one('jakh.payroll.provision', string='Leave salary provision', readonly=True)
    line_ids = fields.One2many('jakh.payroll.labour.report.line', 'report_id', string='Employees', readonly=True)
    payroll_cost = fields.Monetary(string='Payroll cost', readonly=True)
    project_cost = fields.Monetary(string='Charged to projects', readonly=True)
    gap = fields.Monetary(string='Not carried by projects', readonly=True)
    covered = fields.Float(string='Carried by projects (%)', digits=(5, 1), readonly=True)
    shown = fields.Boolean(readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        require_payroll(self)
        return super().create(vals_list)

    def action_show(self):
        self.ensure_one()
        require_payroll(self)
        if self.company_id not in self.env.companies:
            raise UserError(self.env._(_lt('Choose one of your selected companies.')))
        first = self.month.replace(day=1)
        last = first.replace(day=monthrange(first.year, first.month)[1])
        company = self.company_id
        payroll, found, payslips, provisions = month_costs(self.env, company, first, COUNTED, ('review', 'posted'))
        time = {}
        for line in self.env['account.analytic.line'].sudo().search(
                [('company_id', '=', company.id), ('project_id', '!=', False), ('employee_id', '!=', False),
                 ('date', '>=', first), ('date', '<=', last)]):
            booked = time.setdefault(line.employee_id, {'hours': 0, 'cost': 0, 'charged': 0})
            booked['hours'] += line.unit_amount
            booked['cost'] -= line.amount            # timesheet cost is booked as a negative analytic amount
            if line.jakh_actual_feed_id and line.jakh_actual_feed_id.state != 'rejected':
                booked['charged'] -= line.amount
        # HR-13: the rest of payroll cost spread to the work packages is project labour too.
        for line in self.env['jakh.labour.trueup.line'].sudo().search(
                [('company_id', '=', company.id), ('month', '=', first), ('feed_id.state', '!=', 'rejected')]):
            booked = time.setdefault(line.employee_id, {'hours': 0, 'cost': 0, 'charged': 0})
            booked['cost'] += line.amount
            booked['charged'] += line.amount
        rows = sorted(labour_gap.gap_rows(payslips, provisions, time), key=lambda row: (row.employee.name or '', row.employee.id))
        total = labour_gap.totals(rows)
        self.line_ids.unlink()
        self.write({
            'month': first, 'payroll_id': payroll.id, 'gratuity_provision_id': found['gratuity'].id,
            'leave_provision_id': found['leave'].id, 'shown': True,
            'payroll_cost': float(total['payroll_cost']), 'project_cost': float(total['project_cost']),
            'gap': float(total['gap']), 'covered': float(total['covered'] or 0),
            'line_ids': [Command.create({
                'employee_id': row.employee.id, 'gross': float(row.gross), 'overtime': float(row.overtime),
                'end_of_service': float(row.end_of_service), 'leave': float(row.leave),
                'payroll_cost': float(row.payroll_cost), 'hours': float(row.hours),
                'project_cost': float(row.project_cost), 'charged_cost': float(row.charged_cost),
                'gap': float(row.gap), 'covered': float(row.covered or 0), 'note': row.note or False})
                for row in rows]})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'current'}


class PayrollLabourReportLine(models.TransientModel):
    _name = 'jakh.payroll.labour.report.line'
    _description = 'Payroll against project labour of an employee'
    _order = 'report_id, id'

    report_id = fields.Many2one('jakh.payroll.labour.report', required=True, ondelete='cascade')
    currency_id = fields.Many2one(related='report_id.currency_id')
    employee_id = fields.Many2one('hr.employee', string='Employee', readonly=True)
    gross = fields.Monetary(string='Gross pay', readonly=True)
    overtime = fields.Monetary(string='of which overtime', readonly=True)
    end_of_service = fields.Monetary(string='End-of-service cost', readonly=True,
                                     help='Gratuity provision movement and any savings-scheme contribution.')
    leave = fields.Monetary(string='Leave salary provision', readonly=True)
    payroll_cost = fields.Monetary(string='Payroll cost', readonly=True)
    hours = fields.Float(string='Project hours', digits=(10, 2), readonly=True)
    project_cost = fields.Monetary(string='Charged to projects', readonly=True,
                                   help="Project timesheet hours times the employee's hourly cost, and the payroll cost "
                                        "spread to projects once payroll is posted.")
    charged_cost = fields.Monetary(string='In project cost', readonly=True,
                                   help='Of the project labour, what the labour charge has already put into project cost.')
    gap = fields.Monetary(string='Not carried by projects', readonly=True)
    covered = fields.Float(string='Carried by projects (%)', digits=(5, 1), readonly=True)
    note = fields.Selection(NOTES, string='Check', readonly=True)
