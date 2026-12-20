"""HR-14 (HR Phase 2, December 2026): worker self-service on the phone, through the portal.

A synthetic worker without an ERP user gets a portal sign-in from HR. Signed in, they see their own posted payslips
and document dates and ask for time off, which waits for approval; another worker's payslip, an unposted payslip and
the pages for anyone without phone access answer 404. Giving and ending phone access are audit events.
"""
from datetime import date, timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user

from .test_payroll_inputs import YEAR, PayrollCase


def heading(html):
    """The page heading, to name what was there when a check fails."""
    return html[html.find('<h1'):][:300]


@tagged('post_install', '-at_install', 'jakh')
class TestWorkerSelfService(HttpCase, PayrollCase):

    def give_access(self, employee, login):
        action = employee.with_user(self.preparer).action_jakh_phone_access()
        wizard = self.env['jakh.worker.access'].with_user(self.preparer).with_context(action['context']).create({
            'login': login, 'lang': 'en_US', 'send_invitation': False})
        wizard.action_apply()
        user = employee.jakh_portal_user_id
        user.sudo().password = login
        return user

    def audits(self, kind, employee):
        return self.env['jakh.audit.event'].sudo().search([('operation', '=', kind), ('resource_model', '=', employee._name),
                                                           ('resource_id', '=', employee.id)])

    def test_a_worker_sees_their_own_pay_documents_and_time_off_on_the_phone(self):
        mason, other = self.employee('Phone mason'), self.employee('Phone carpenter')
        mason.visa_expire = fields.Date.today() + timedelta(days=20)
        mason.passport_expiration_date = fields.Date.today() - timedelta(days=3)

        # HR gives phone access: a portal sign-in only, linked to the employee and audited.
        user = self.give_access(mason, 'qa.hr14.mason@example.com')
        self.assertTrue(user.share)
        self.assertEqual(user.group_ids, self.env.ref('base.group_portal'))
        self.assertFalse(mason.user_id)
        self.assertEqual(len(self.audits('worker_access.granted', mason)), 1)
        # Never a second account, never someone else's sign-in, and only HR gives it.
        with self.assertRaises(UserError):
            self.give_access(other, 'qa.hr14.mason@example.com')
        clerk = new_test_user(self.env, login='qa.hr14.clerk', groups='base.group_user',
                              company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        with self.assertRaises(AccessError):
            mason.with_user(clerk).action_jakh_phone_access()
        staff = self.employee('Phone office')
        staff.user_id = clerk
        with self.assertRaises(UserError):
            self.give_access(staff, 'qa.hr14.office@example.com')

        payroll = self.payroll()
        payroll.action_prepare()
        slip, other_slip = self.slip(payroll, mason), self.slip(payroll, other)

        self.authenticate(user.login, user.login)
        home = self.url_open('/my/hr')
        self.assertEqual(home.status_code, 200)
        self.assertIn('<h1 class="h4 mb-0">QA HR-01 Phone mason</h1>', home.text, heading(home.text))
        self.assertIn('Visa', home.text)
        self.assertIn('Expired', home.text)
        self.assertNotIn('QA HR-01 Phone carpenter', home.text)
        # The payroll is not posted yet: its payslip is not there.
        self.assertNotIn('/my/hr/payslip/%d' % slip.id, home.text)
        self.assertEqual(self.url_open('/my/hr/payslip/%d' % slip.id).status_code, 404)
        self.assertIn('/my/hr', self.url_open('/my').text)

        payroll.with_user(self.approver).action_approve()
        payroll.with_user(self.finance).action_post()
        self.assertIn('/my/hr/payslip/%d' % slip.id, self.url_open('/my/hr').text)
        page = self.url_open('/my/hr/payslip/%d' % slip.id)
        self.assertEqual(page.status_code, 200)
        self.assertIn('<h1 class="h4 mb-0">November %d</h1>' % YEAR, page.text, heading(page.text))
        self.assertIn('Net pay', page.text)
        self.assertEqual(self.url_open('/my/hr/payslip/%d' % other_slip.id).status_code, 404)

        # Time off from the phone waits for approval; a wrong request says why and creates nothing.
        unpaid = self.types['unpaid']
        Leave = self.env['hr.leave'].sudo()
        wrong = self.url_open('/my/hr/leave', data={'type_id': unpaid.id, 'date_from': '%d-12-08' % YEAR,
                                                     'date_to': '%d-12-07' % YEAR, 'csrf_token': self.csrf_token()})
        self.assertEqual(wrong.status_code, 200)
        self.assertIn('The last day cannot be before the first.', wrong.text)
        self.assertFalse(Leave.search([('employee_id', '=', mason.id)]))
        sent = self.url_open('/my/hr/leave', data={'type_id': unpaid.id, 'date_from': '%d-12-07' % YEAR,
                                                    'date_to': '%d-12-08' % YEAR, 'reason': 'Family visit',
                                                    'csrf_token': self.csrf_token()}, allow_redirects=False)
        self.assertEqual(sent.status_code, 303)
        leave = Leave.search([('employee_id', '=', mason.id)])
        self.assertEqual(len(leave), 1)
        self.assertEqual((leave.work_entry_type_id, leave.request_date_from, leave.state),
                         (unpaid, date(YEAR, 12, 7), 'confirm'))
        self.assertEqual(leave.create_uid, user)
        self.assertIn('Waits for approval'.lower(), self.url_open('/my/hr/leave?sent=1').text.lower())

        # Anyone else, an ERP user included, finds nothing at /my/hr.
        self.authenticate(self.preparer.login, self.preparer.login)
        self.assertEqual(self.url_open('/my/hr').status_code, 404)

        # Ending phone access archives the sign-in, audited; giving it again brings back the same sign-in.
        mason.with_user(self.preparer).action_jakh_end_phone_access()
        self.assertFalse(user.active)
        self.assertEqual(len(self.audits('worker_access.ended', mason)), 1)
        self.give_access(mason, 'qa.hr14.mason@example.com')
        self.assertEqual(mason.jakh_portal_user_id, user)
        self.assertTrue(user.active)
