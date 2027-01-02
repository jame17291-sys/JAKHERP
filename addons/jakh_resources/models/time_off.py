"""UAE private-sector leave (R44, 18 November 2026): sick-leave pay stages and translatable accrual plan names.

The leave types themselves are product data (data/uae_leave_types.xml). Sick leave is recorded with one type per pay
stage of Federal Decree-Law No. 33 of 2021, Article 31(3): up to 90 days a year after probation, the first 15 with full
pay, the next 30 with half pay, the rest unpaid. The time off form shows how a sick-leave request falls into those
stages, counting the employee's earlier sick leave of the same service year; it guides, it never changes a request.
"""
from datetime import date

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.tools import format_date

SICK_TYPES = {'jakh_resources.uae_leave_sick_full': 'full', 'jakh_resources.uae_leave_sick_half': 'half',
              'jakh_resources.uae_leave_sick_unpaid': 'unpaid'}
# Article 31(3): (stage, days) in order; 90 days a year in all.
SICK_STAGES = (('full', 15), ('half', 30), ('unpaid', 45))
# The engine's general kinds for the same absences, in the Emirates; the law's own kinds replace them.
REPLACED_TYPES = ('hr_work_entry.uae_work_entry_type_legal_leave', 'hr_work_entry.uae_work_entry_type_sick_leave',
                  'hr_work_entry.uae_work_entry_type_unpaid_leave')
COUNTED = ('confirm', 'validate1', 'validate')


def sick_leave_stages(used, requested):
    """Split `requested` sick days, after `used` days already taken in the service year, into the Article 31 stages:
    {'full': days, 'half': days, 'unpaid': days, 'beyond': days past the 90 days a year}."""
    used, end = max(used, 0), max(used, 0) + max(requested, 0)
    split, low = {}, 0
    for stage, length in SICK_STAGES:
        high = low + length
        split[stage] = max(0, min(end, high) - max(used, low))
        low = high
    split['beyond'] = max(0, end - max(used, low))
    return split


def service_year_start(first_day, on):
    """First day of the service year holding `on`: the last anniversary of `first_day` on or before it; without a
    start of service (or one after `on`), 1 January of that year."""
    if not first_day or first_day > on:
        return date(on.year, 1, 1)
    return first_day + relativedelta(years=relativedelta(on, first_day).years)


class LeaveKind(models.Model):
    _inherit = 'hr.work.entry.type'

    @api.model
    def _jakh_hide_replaced_kinds(self):
        """Two kinds for one absence confuse everybody who asks for leave. A general kind that nobody has used yet
        leaves the choices; one with records stays, and the administrator decides."""
        kinds = self.browse([kind.id for name in REPLACED_TYPES if (kind := self.env.ref(name, raise_if_not_found=False))])
        for kind in kinds.filtered('time_off_selectable'):
            if not any(self.env[model].with_context(active_test=False).search_count([('work_entry_type_id', '=', kind.id)], limit=1)
                       for model in ('hr.leave', 'hr.leave.allocation', 'hr.leave.accrual.plan')):
                kind.time_off_selectable = False


class HrLeave(models.Model):
    _inherit = 'hr.leave'

    jakh_sick_pay_stages = fields.Text(string='Sick leave pay stages', compute='_compute_jakh_sick_pay_stages')
    # HR Phase 1: the Wage Protection System leaves out a worker on unpaid leave whose documents went to MOHRE
    # (u.ae, payment of wages). Recorded here on the unpaid leave; the payroll checks read it.
    jakh_unpaid = fields.Boolean(related='work_entry_type_id.unpaid', string='Unpaid leave type')
    jakh_mohre_submitted_date = fields.Date(
        string='Documents sent to MOHRE on', tracking=True, copy=False, groups='hr_holidays.group_hr_holidays_user,hr.group_hr_manager',
        help='For unpaid leave: when the leave documents were submitted to the Ministry of Human Resources and '
             'Emiratisation. A worker on unpaid leave with documents at MOHRE is left out of the WPS salary checks.')
    jakh_mohre_document_ids = fields.Many2many(
        'ir.attachment', 'jakh_hr_leave_mohre_document_rel', 'leave_id', 'attachment_id',
        string='MOHRE documents', copy=False, groups='hr_holidays.group_hr_holidays_user,hr.group_hr_manager',
        help='The unpaid leave documents as submitted to MOHRE, or its acknowledgement.')

    def _jakh_sick_types(self):
        """{UAE sick leave type: its pay stage}."""
        stages = {}
        for xmlid, stage in SICK_TYPES.items():
            kind = self.env.ref(xmlid, raise_if_not_found=False)
            if kind:
                stages[kind] = stage
        return stages

    @api.depends('work_entry_type_id', 'employee_id', 'request_date_from', 'number_of_days')
    def _compute_jakh_sick_pay_stages(self):
        stages = self._jakh_sick_types()
        sick = self.env['hr.work.entry.type'].union(stages)
        for leave in self:
            if leave.work_entry_type_id not in stages or not leave.employee_id or not leave.request_date_from:
                leave.jakh_sick_pay_stages = False
                continue
            # sudo: only the start of service of the employee whose request the user is already reading, to find the
            # service year; the counted sick leave below is read with the user's own access.
            start = service_year_start(leave.employee_id.sudo().first_contract_date, leave.request_date_from)
            earlier = self.env['hr.leave'].search([
                ('employee_id', '=', leave.employee_id.id), ('work_entry_type_id', 'in', sick.ids),
                ('state', 'in', COUNTED), ('request_date_from', '>=', start),
                ('request_date_from', '<', leave.request_date_from), ('id', '!=', leave._origin.id or 0)])
            used = sum(earlier.mapped('number_of_days'))
            split = sick_leave_stages(used, leave.number_of_days)
            lines = [
                self.env._('Days of sick leave in this service year (from %(start)s) before this request: %(used)g.',
                           start=format_date(self.env, start), used=used),
                self.env._('Days of this request: %(full)g with full pay, %(half)g with half pay, %(unpaid)g without pay.',
                           full=split['full'], half=split['half'], unpaid=split['unpaid']),
            ]
            if split['beyond']:
                lines.append(self.env._('Days beyond the 90 days of sick leave a year: %(days)g.', days=split['beyond']))
            if split[stages[leave.work_entry_type_id]] != leave.number_of_days:
                lines.append(self.env._('Record each pay stage with its own sick leave type.'))
            lines.append(self.env._('Article 31 of Federal Decree-Law No. 33 of 2021: up to 90 days a year after '
                                    'probation; the first 15 with full pay, the next 30 with half pay, the rest unpaid.'))
            leave.jakh_sick_pay_stages = '\n'.join(lines)


class HrLeaveAccrualPlan(models.Model):
    _inherit = 'hr.leave.accrual.plan'

    # The UAE annual leave plans this addon ships are named in English and Arabic.
    name = fields.Char(translate=True)
