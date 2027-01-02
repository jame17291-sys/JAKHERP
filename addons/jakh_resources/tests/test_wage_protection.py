"""HR-02 (HR Phase 1, December 2026): wages have a due date, a share transferred through WPS and a recorded payment.

The month's wages are due on the 1st of the following month; the payroll shows the agent's cut-off, how late the
wages are and the step after late wages reached. Approval checks the share transferred through WPS: below the minimum
it asks the approving HR manager for a reason and records it, never blocks. Workers left out of WPS are left out of
the check. Finance, not whoever prepared or approved the payroll, records payment with a reference or evidence.
Synthetic company, workers and records only; nothing contacts a bank, an agent or MOHRE.
"""
from datetime import date
import json

from freezegun import freeze_time
from psycopg2 import IntegrityError

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .test_payroll_inputs import YEAR, PayrollCase


def december(number):
    return date(YEAR, 12, number)


@tagged('post_install', '-at_install', 'jakh')
class TestWageProtection(PayrollCase):
    def evidence(self, user, name='QA evidence.pdf'):
        return self.env['ir.attachment'].with_user(user).create({'name': name, 'raw': b'%PDF-1.4 synthetic evidence'})

    def prepared(self, count):
        payroll = self.payroll()
        payroll.action_prepare()
        self.assertEqual(payroll.state, 'review')
        self.assertEqual(len(payroll.line_ids), count)
        return payroll

    def events(self, payroll, operation):
        return self.env['jakh.audit.event'].sudo().search([
            ('operation', '=', operation), ('resource_model', '=', payroll._name), ('resource_id', '=', payroll.id)])

    def state_on(self, payroll, on):
        with freeze_time(on):
            payroll.invalidate_recordset()
            return (payroll.wage_due_state, payroll.days_late, payroll.late_step_id.day,
                    payroll.next_late_step_id.day, payroll.next_late_step_date)

    def test_due_date_cut_off_and_steps_after_late_wages(self):
        self.employee('On time')
        payroll = self.prepared(1)
        # Defaults: due on the 1st of the following month, the agent needs 2 days, warnings 5 days before that.
        self.assertEqual((payroll.wage_due_date, payroll.agent_cutoff_date), (december(1), date(YEAR, 11, 29)))
        self.assertEqual(self.state_on(payroll, date(YEAR, 11, 20))[0], 'scheduled')
        self.assertEqual(self.state_on(payroll, date(YEAR, 11, 24))[0], 'due_soon')
        self.assertEqual(self.state_on(payroll, date(YEAR, 11, 30))[0], 'cutoff_passed')
        self.assertEqual(self.state_on(payroll, december(1))[0], 'cutoff_passed')
        # Day 8 of the following month: 7 days late; the day 5 step is reached and the day 11 step comes next.
        self.assertEqual(self.state_on(payroll, december(8)), ('late', 7, 5, 11, december(11)))
        self.assertEqual(self.state_on(payroll, december(25))[:4], ('late', 24, 21, 0))
        # The due day is a setting: on the 10th, the cut-off follows it.
        settings = self.env['jakh.payroll.settings'].with_user(self.preparer).create({
            'company_id': self.company.id, 'wage_due_day': 10})
        payroll.invalidate_recordset()
        self.assertEqual((payroll.wage_due_date, payroll.agent_cutoff_date), (december(10), december(8)))
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.cr.savepoint():
            settings.wage_due_day = 31

    def test_a_shortfall_needs_the_approvers_reason_and_never_blocks(self):
        self.employee('Paid through WPS')
        missing = self.employee('No salary account', wps=False)
        payroll = self.prepared(2)
        # One worker of two can be paid through WPS: half the wages due, below the 85% share.
        self.assertEqual((payroll.wps_transfer_percent, payroll.wps_short, payroll.wps_short_worker_count),
                         (50.0, True, 1))
        action = payroll.with_user(self.approver).action_approve()
        self.assertEqual((action['res_model'], payroll.state), ('jakh.payroll.shortfall', 'review'))
        wizard = self.env['jakh.payroll.shortfall'].with_user(self.approver).browse(action['res_id'])
        self.assertEqual((wizard.percent, wizard.minimum), (50.0, 85.0))
        with self.assertRaises(UserError):
            wizard.action_approve()
        wizard.reason = 'QA: the salary account of one worker is being opened; paid next week through WPS.'
        wizard.action_approve()
        self.assertEqual(payroll.state, 'approved')
        self.assertIn('salary account', payroll.shortfall_reason)
        event = self.events(payroll, 'payroll.wps_share_checked')
        self.assertEqual(len(event), 1)
        details = json.loads(event.details)
        self.assertEqual((details['percent'], details['minimum'], details['workers_below']), ('50.00', '85', 1))
        self.assertIn('salary account', details['reason'])
        self.assertTrue(any(missing.name in (message.body or '') for message in payroll.message_ids))

    def test_the_share_is_met_without_a_question(self):
        self.employee('First')
        self.employee('Second')
        payroll = self.prepared(2)
        self.assertEqual((payroll.wps_transfer_percent, payroll.wps_short), (100.0, False))
        self.assertFalse(payroll.with_user(self.approver).action_approve())
        self.assertEqual(payroll.state, 'approved')
        self.assertFalse(payroll.shortfall_reason)
        self.assertEqual(json.loads(self.events(payroll, 'payroll.wps_share_checked').details)['percent'], '100.00')

    def test_a_registered_wage_above_the_transfer_is_a_warning(self):
        worker = self.employee('Registered higher')
        self.employee('Registered as paid')
        worker.version_id.jakh_mohre_registered_wage = 12000
        payroll = self.prepared(2)
        # The company total is met; the worker paid less than 85% of the registered wage is listed, not blocked.
        self.assertEqual((payroll.wps_short, payroll.wps_short_worker_count), (False, 1))
        payroll.with_user(self.approver).action_approve()
        self.assertEqual(payroll.state, 'approved')
        self.assertTrue(any(worker.name in (message.body or '') for message in payroll.message_ids))

    def test_workers_left_out_of_wps_are_left_out_of_the_check(self):
        paid = self.employee('Paid through WPS')
        court = self.employee('Court case', wps=False)
        away = self.employee('Unpaid leave', wps=False)
        exclusions = self.env['jakh.wps.exclusion'].with_user(self.preparer)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            exclusions.create({'employee_id': court.id, 'reason': 'court_complaint', 'date_from': date(YEAR, 10, 20)})
        exclusion = exclusions.create({
            'employee_id': court.id, 'reason': 'court_complaint', 'date_from': date(YEAR, 10, 20),
            'document_ids': [Command.link(self.evidence(self.preparer, 'QA court referral.pdf').id)]})
        self.assertEqual(len(self.events(exclusion, 'payroll.wps_exclusion_changed')), 1)
        self.leave(away, 'unpaid', date(YEAR, 11, 1), date(YEAR, 11, 30), jakh_mohre_submitted_date=date(YEAR, 10, 28),
                   jakh_mohre_document_ids=[Command.link(self.evidence(self.time_off, 'QA MOHRE leave.pdf').id)])
        payroll = self.prepared(3)
        self.assertEqual((payroll.state, payroll.wps_excluded_count, payroll.wps_short), ('review', 2, False), 'the reviewer sees who will be left out')
        # Without the two workers left out, everything due is transferred: no question at approval.
        self.assertFalse(payroll.with_user(self.approver).action_approve())
        self.assertEqual(payroll.state, 'approved')
        self.assertEqual([self.slip(payroll, worker).wps_exclusion for worker in (paid, court, away)],
                         [False, 'court_complaint', 'unpaid_leave'])
        self.assertEqual((payroll.wps_excluded_count, payroll.wps_short), (2, False))
        with self.assertRaises(AccessError):
            exclusion.unlink()

    def test_finance_records_payment_with_evidence_and_the_lateness_follows_it(self):
        paid = self.employee('Paid')
        held = self.employee('Held')
        payroll = self.prepared(2)
        payroll.with_user(self.approver).action_approve()
        for user in (self.preparer, self.approver):
            with self.assertRaises(AccessError):
                payroll.with_user(user).action_record_payment()
        action = payroll.with_user(self.finance).action_record_payment()
        wizard = self.env['jakh.payroll.payment'].with_user(self.finance).browse(action['res_id'])
        wizard.paid_date = december(3)
        with self.assertRaises(UserError):
            wizard.action_confirm()
        wizard.reference = 'QA-SYNTHETIC-REF-1'
        held_line = wizard.line_ids.filtered(lambda line: line.slip_id.employee_id == held)
        held_line.state = 'held'
        with self.assertRaises(UserError):
            wizard.action_confirm()
        held_line.note = 'QA: bank details under review'
        wizard.action_confirm()
        self.assertEqual((self.slip(payroll, paid).payment_state, self.slip(payroll, paid).paid_date),
                         ('paid', december(3)))
        self.assertEqual(self.slip(payroll, held).payment_state, 'held')
        self.assertEqual(payroll.payment_reference, 'QA-SYNTHETIC-REF-1')
        self.assertEqual(len(self.events(payroll, 'payroll.payment_recorded')), 1)
        # One worker is held: the wages are still late; paid in full later, they were paid late.
        self.assertEqual(self.state_on(payroll, december(8))[:2], ('late', 7))
        action = payroll.with_user(self.finance).action_record_payment()
        wizard = self.env['jakh.payroll.payment'].with_user(self.finance).browse(action['res_id'])
        self.assertEqual(wizard.line_ids.slip_id.employee_id, held)
        wizard.write({'paid_date': december(9), 'evidence_ids': [Command.link(self.evidence(self.finance).id)]})
        wizard.action_confirm()
        self.assertEqual(self.state_on(payroll, december(20))[:2], ('paid_late', 8))
        self.assertTrue(payroll.payment_evidence_ids)
        self.assertEqual(payroll.payment_evidence_ids.res_model, payroll._name)
        with self.assertRaises(UserError):
            payroll.with_user(self.finance).action_record_payment()

    def test_alerts_reach_the_preparer_once_per_stage(self):
        self.employee('Alerted')
        payroll = self.prepared(1)

        def todos():
            return payroll.activity_ids.filtered(lambda activity: activity.user_id == self.preparer)

        with freeze_time(date(YEAR, 11, 25)):
            self.env['jakh.payroll']._cron_wage_due_alerts()
            self.env['jakh.payroll']._cron_wage_due_alerts()
        self.assertEqual(len(todos()), 1)
        with freeze_time(december(8)):
            payroll.invalidate_recordset()
            self.env['jakh.payroll']._cron_wage_due_alerts()
        self.assertEqual(len(todos()), 2)
        self.assertEqual(payroll.wage_alert_stage, 'late')

    def test_paid_on_time_and_the_steps_are_settings_data(self):
        self.employee('Prompt')
        payroll = self.prepared(1)
        payroll.with_user(self.approver).action_approve()
        wizard = self.env['jakh.payroll.payment'].with_user(self.finance).browse(
            payroll.with_user(self.finance).action_record_payment()['res_id'])
        wizard.write({'paid_date': date(YEAR, 11, 28), 'reference': 'QA-SYNTHETIC-REF-2'})
        wizard.action_confirm()
        self.assertEqual(self.state_on(payroll, december(15))[:3], ('paid', 0, 0))
        steps = self.env['jakh.wage.late.step'].search([])
        self.assertEqual(steps.mapped('day'), [2, 5, 11, 16, 21])
        with self.assertRaises(AccessError):
            steps[:1].with_user(self.preparer).unlink()
