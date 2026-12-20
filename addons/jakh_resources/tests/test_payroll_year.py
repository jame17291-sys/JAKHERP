"""HR Phase 1 (December 2026): a synthetic company runs payroll from July to December with no manual stop.

Each month one HR manager prepares, a second approves and Finance posts the payroll, then the gratuity and leave salary
provisions; each month produces a **test** WPS file (profile 2). Through the half year the company has unpaid leave
with documents at MOHRE (left out of WPS) and without, Hajj leave, half-pay sick leave, a consented traffic fine and
a road toll, overtime in every band, a shift worker, a leaver paid by final settlement, a mid-month joiner, a
savings-scheme member and a national on pension. At the end the posted provisions equal what is owed.

The months are July to December 2043, whose calendar is the same day for day as 2026 (approvals are stamped with
today's clock, and a deduction approved after its month waits for a later one). Ramadan falls outside July to December
2026, so ``test_overtime_pay`` covers it. Synthetic company, workers, identifiers and records only; nothing is sent
to a bank, an exchange house, MOHRE or a provider.
"""
from calendar import monthrange
from datetime import date, datetime, timedelta
import csv
import io

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import tagged

from ..models import wps_export
from .test_payroll_inputs import HOUSING, WAGE, YEAR, PayrollCase

HOURLY = WAGE / 30 / 8  # 25
START = date(YEAR - 2, 1, 1)
MONTHS = [date(YEAR, number, 1) for number in range(7, 13)]


def on(month, number):
    return date(YEAR, month, number)


def local(month, number, hour):
    """A Dubai time as the naive UTC datetime Odoo stores."""
    return datetime(YEAR, month, number, hour) - timedelta(hours=4)


@tagged('post_install', '-at_install', 'jakh')
class TestPayrollYear(PayrollCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Account = cls.env['account.account']
        companies = [Command.set(cls.company.ids)]
        cls.gratuity_account = Account.create({'name': 'QA year gratuity provision', 'code': 'QHY1',
                                               'account_type': 'liability_non_current', 'company_ids': companies})
        cls.leave_account = Account.create({'name': 'QA year leave salary provision', 'code': 'QHY2',
                                            'account_type': 'liability_current', 'company_ids': companies})
        cls.settlement_payable = Account.create({'name': 'QA year settlements payable', 'code': 'QHY3',
                                                 'account_type': 'liability_current', 'company_ids': companies})
        cls.env['jakh.payroll.settings'].with_user(cls.preparer).create({
            'company_id': cls.company.id, 'provision_journal_id': cls.journal.id,
            'gratuity_expense_account_id': cls.accounts[0].id, 'gratuity_provision_account_id': cls.gratuity_account.id,
            'leave_expense_account_id': cls.accounts[0].id, 'leave_provision_account_id': cls.leave_account.id,
            'settlement_expense_account_id': cls.accounts[0].id,
            'settlement_payable_account_id': cls.settlement_payable.id,
            'settlement_deduction_account_id': cls.accounts[2].id})
        cls.wps = cls.env['jakh.wps.company'].with_user(cls.preparer).create({
            'company_id': cls.company.id, 'provider': 'al_ansari', 'employer_id': '0000000000047',
            'employer_routing': '000000002', 'specification': 'QA synthetic specification',
            'profile': wps_export.PROFILE_2})
        WorkType = cls.env['hr.work.entry.type']
        cls.attendance_type = WorkType.create({'name': 'QA year attendance', 'code': 'QAHRYATT'})
        output = WorkType.create({'name': 'QA year overtime', 'code': 'QAHRYOT'})
        cls.overtime_rule = cls.env['hr.time.rule'].create({
            'name': 'QA year paid overtime', 'company_id': cls.company.id, 'work_entry_type_id': output.id,
            'condition_work_entry_type_ids': [Command.set(cls.attendance_type.ids)]})

    # The roster.
    def worker(self, name, start=START, end=None, basis='gratuity'):
        employee = self.employee('Year ' + name)
        employee.jakh_wps_account = 'QASYNTHETIC%08d' % employee.id   # the salary file allows letters and digits
        employee.version_id.write({'contract_date_start': start, 'date_version': start, 'contract_date_end': end,
                                   'jakh_end_of_service': basis})
        return employee

    def annual_leave(self, employee, days):
        allocation = self.env['hr.leave.allocation'].with_user(self.time_off).create({
            'name': 'QA year annual leave', 'employee_id': employee.id,
            'work_entry_type_id': self.env.ref('jakh_resources.uae_leave_annual').id,
            'number_of_days': days, 'date_from': date(YEAR, 1, 1)})
        if allocation.state != 'validate':
            allocation.action_approve()

    def worked(self, employee, month, number, start, end, overtime_from, **values):
        """A shift (Dubai hours) and, from ``overtime_from``, its approved excess as Odoo's time rules write it."""
        Attendance = self.env['hr.attendance'].with_context(skip_time_rules=True)
        span = dict(employee_id=employee.id, check_out=local(month, number, end), state='validated')
        source = Attendance.create(dict(span, check_in=local(month, number, start),
                                        work_entry_type_id=self.attendance_type.id))
        Attendance.create(dict(span, check_in=local(month, number, overtime_from), source_attendance_id=source.id,
                               work_entry_type_id=self.overtime_rule.work_entry_type_id.id,
                               time_rule_id=self.overtime_rule.id, **values))

    # The monthly cycle.
    def run_payroll(self, month):
        payroll = self.payroll(month)
        check = self.env['jakh.payroll.check'].browse(payroll.action_precheck()['res_id'])
        self.assertEqual(check.stop_count, 0, '%s: %s' % (month, check.line_ids.mapped('problem')))
        payroll.action_prepare()
        payroll.with_user(self.approver).action_approve()
        self.assertEqual(payroll.state, 'approved')
        payroll.with_user(self.finance).action_post()
        self.assertEqual(payroll.state, 'posted')
        export = self.env['jakh.wps.export'].browse(payroll.with_user(self.preparer)._wps_generate('test')['res_id'])
        paid = payroll.line_ids.filtered(lambda slip: not slip.wps_exclusion)
        rows = list(csv.reader(io.StringIO(export.data.content.decode('ascii'))))
        self.assertTrue(export.filename.startswith('TEST_NOT_FOR_PAYMENT_'))
        self.assertEqual((export.purpose, export.profile, export.employee_count), ('test', wps_export.PROFILE_2, len(paid)))
        self.assertEqual([row[0] for row in rows], ['EDR'] * len(paid) + ['SCR'])
        self.assertEqual(rows[-1][5:8], [month.strftime('%m%Y'), str(len(paid)), '%.2f' % sum(paid.mapped('net'))])
        self.assertAlmostEqual(export.total, sum(paid.mapped('net')), places=2)
        return payroll

    def run_provision(self, month, kind):
        provision = self.env['jakh.payroll.provision'].with_user(self.preparer).create({
            'company_id': self.company.id, 'month': month, 'kind': kind})
        provision.action_prepare()
        provision.with_user(self.finance).action_post()
        self.assertEqual(provision.state, 'posted')
        return provision

    def assertPaid(self, slip, month, days):
        """Basic and allowances for ``days`` paid days of the calendar month (each rounded on its own)."""
        share = days / monthrange(month.year, month.month)[1]
        self.assertAlmostEqual(slip.basic + slip.allowances, round(WAGE * share, 2) + round(HOUSING * share, 2),
                               places=2)

    def balance(self, account):
        return sum(self.env['account.move.line'].search([
            ('account_id', '=', account.id), ('parent_state', '=', 'posted')]).mapped('balance'))

    def test_july_to_december_runs_without_a_manual_stop(self):
        steady = self.worker('Steady')
        away = self.worker('Away')                      # unpaid all August, documents at MOHRE: left out of WPS
        short = self.worker('Short')                    # two days' unpaid leave in September, no documents
        pilgrim = self.worker('Pilgrim')                # Hajj leave in October
        sick = self.worker('Sick')                      # a half day of half-pay sick leave in November
        driver = self.worker('Driver')                  # a consented traffic fine and a toll in November
        foreman = self.worker('Foreman')                # overtime in every band in July
        shift = self.worker('Shift')                    # a shift worker's night overtime in September
        shift.version_id.jakh_shift_worker = True
        leaver = self.worker('Leaver', end=on(10, 31))
        saver = self.worker('Saver', basis='savings')
        national = self.worker('National', basis='pension')
        for employee in (steady, leaver):
            self.annual_leave(employee, 10)
        roster = steady | away | short | pilgrim | sick | driver | foreman | shift | leaver | saver | national

        # July: overtime in every band. A synthetic public holiday on Wednesday 8 July (no real holiday dates are
        # shipped); Saturday 11 July is a rest day under the company's Monday-to-Friday schedule.
        self.env['resource.calendar.leaves'].create({
            'name': 'QA year public holiday', 'company_id': self.company.id, 'resource_id': False,
            'date_from': local(7, 8, 0), 'date_to': datetime(YEAR, 7, 8, 23, 59) - timedelta(hours=4)})
        self.worked(foreman, 7, 6, 8, 19, overtime_from=17)      # Monday: 2 normal hours
        self.worked(foreman, 7, 7, 13, 23, overtime_from=21)     # Tuesday: 1 normal, 1 night hour
        self.worked(foreman, 7, 8, 9, 11, overtime_from=9)       # the public holiday: 2 hours
        self.worked(foreman, 7, 11, 8, 12, overtime_from=8)      # Saturday, a rest day: 4 hours
        july = self.run_payroll(MONTHS[0])
        self.assertEqual(july.line_ids.employee_id, roster)
        self.assertAlmostEqual(self.slip(july, foreman).overtime, 3 * HOURLY * 1.25 + HOURLY * 1.5
                               + 2 * HOURLY * 1.5 + 4 * HOURLY * 1.5, places=2)        # 356.25
        self.assertPaid(self.slip(july, steady), MONTHS[0], 31)

        # August: unpaid leave for the whole month, documents sent to MOHRE: left out of the salary file.
        documents = self.env['ir.attachment'].with_user(self.time_off).create({
            'name': 'QA MOHRE unpaid leave.pdf', 'raw': b'%PDF-1.4 synthetic MOHRE documents'})
        self.leave(away, 'unpaid', on(8, 1), on(8, 31), jakh_mohre_submitted_date=on(7, 28),
                   jakh_mohre_document_ids=[Command.link(documents.id)])
        august = self.run_payroll(MONTHS[1])
        self.assertEqual(self.slip(august, away).wps_exclusion, 'unpaid_leave')
        self.assertEqual(august.wps_excluded_count, 1)

        # September: two days' unpaid leave without documents (paid less, still in WPS), a joiner on the 16th and a
        # shift worker's evening overtime.
        self.leave(short, 'unpaid', on(9, 8), on(9, 9))
        joiner = self.worker('Joiner', start=on(9, 16))           # hired when they join
        self.worked(shift, 9, 7, 14, 23, overtime_from=21)
        september = self.run_payroll(MONTHS[2])
        self.assertEqual(september.line_ids.employee_id, roster | joiner)
        self.assertPaid(self.slip(september, short), MONTHS[2], 28)
        self.assertFalse(self.slip(september, short).wps_exclusion)
        self.assertPaid(self.slip(september, joiner), MONTHS[2], 15)
        self.assertPaid(self.slip(september, away), MONTHS[2], 30)
        self.assertAlmostEqual(self.slip(september, shift).overtime, HOURLY * 1.25 + HOURLY * 1.5, places=2)

        # October: Hajj leave Monday 12 to Friday 16; the leaver's last month.
        self.leave(pilgrim, 'hajj_umrah', on(10, 12), on(10, 16))
        october = self.run_payroll(MONTHS[3])
        self.assertPaid(self.slip(october, pilgrim), MONTHS[3], 31 - 5)
        self.assertPaid(self.slip(october, leaver), MONTHS[3], 31)

        # The provisions of July to October, each posted by Finance.
        for month in MONTHS[:4]:
            gratuity = self.run_provision(month, 'gratuity')
            leave = self.run_provision(month, 'leave')
        lines = {line.employee_id: line for line in gratuity.line_ids}
        self.assertNotIn(national, lines)                          # a national on pension: no gratuity
        self.assertEqual((lines[saver].owed, lines[saver].savings_rate), (0, 5.83))
        self.assertAlmostEqual(lines[saver].savings_contribution, WAGE * 0.0583, places=2)
        self.assertIn(joiner, lines)                               # provided for from the first day (D3)
        october_gratuity = lines[leaver].owed

        # The leaver's final settlement: the gratuity booked by October's provision, unused leave, nothing else.
        settlement = self.env['jakh.final.settlement'].with_user(self.preparer).create({
            'company_id': self.company.id, 'employee_id': leaver.id, 'end_date': on(10, 31)})
        settlement.action_prepare()
        self.assertAlmostEqual(settlement.gratuity, october_gratuity, places=2)
        self.assertAlmostEqual(settlement.leave_pay, 10 * WAGE / 30, places=2)
        self.assertEqual(settlement.due_date, on(11, 14))
        settlement.with_user(self.approver).action_approve()
        settlement.with_user(self.finance).action_post()
        self.env['jakh.final.settlement.payment'].with_user(self.finance).create({
            'settlement_id': settlement.id, 'reference': 'QA-YEAR-SETTLEMENT'}).action_confirm()
        self.assertEqual(settlement.state, 'paid')
        # HR archives a worker who has left; payroll stops on an active worker without a contract.
        leaver.active = False

        # November: a half day of half-pay sick leave, a consented paid traffic fine and a toll (noted, not deducted).
        self.types['sick_half'].request_unit = 'half_day'
        self.leave(sick, 'sick_half', on(11, 11), request_duration='am', request_date_from_period='am',
                   request_date_to_period='am')
        fined = self.fine(driver, 'traffic', 500)
        self.consent(fined)
        self.approve(fined)
        tolled = self.fine(driver, 'salik', 40)
        self.consent(tolled)
        self.approve(tolled)
        november = self.run_payroll(MONTHS[4])
        self.assertNotIn(leaver, november.line_ids.employee_id)
        self.assertPaid(self.slip(november, sick), MONTHS[4], 30 - 0.25)
        self.assertEqual((self.slip(november, driver).deductions, fined.state, tolled.state), (500, 'deducted', 'approved'))

        # December, then the provisions of November and December: the settlement released the leaver's.
        december = self.run_payroll(MONTHS[5])
        self.assertEqual(december.line_ids.employee_id, roster - leaver | joiner)
        for month in MONTHS[4:]:
            gratuity = self.run_provision(month, 'gratuity')
            leave = self.run_provision(month, 'leave')
            self.assertNotIn(leaver, gratuity.line_ids.employee_id | leave.line_ids.employee_id)
        # What is posted to each provision account is what December says is owed (liabilities are credits).
        self.assertAlmostEqual(-self.balance(self.gratuity_account), sum(gratuity.line_ids.mapped('owed')), places=2)
        self.assertAlmostEqual(-self.balance(self.leave_account), sum(leave.line_ids.mapped('owed')), places=2)
        self.assertAlmostEqual(-self.balance(self.leave_account), 10 * WAGE / 30, places=2)   # the stayer's 10 days

        # Six payrolls, six test files, no production file: production WPS stays locked until a provider accepts.
        self.assertEqual(self.env['jakh.wps.export'].search_count([('company_id', '=', self.company.id)]), 6)
        with self.assertRaises(UserError):
            december.with_user(self.finance)._wps_generate('production')
