"""HR-14 (HR Phase 2, December 2026): worker self-service on the phone, through the portal.

A synthetic worker without an ERP user gets a portal sign-in from HR, by email or by mobile number (HR-14b). Signed in, they see their own posted payslips
and document dates and ask for time off, which waits for approval; another worker's payslip, an unposted payslip and
the pages for anyone without phone access answer 404. Giving and ending phone access are audit events.
"""
from datetime import date, timedelta
import json
from urllib.parse import parse_qs, urlsplit

from freezegun import freeze_time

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

    def give_access(self, employee, login, lang='en_US'):
        action = employee.with_user(self.preparer).action_jakh_phone_access()
        wizard = self.env['jakh.worker.access'].with_user(self.preparer).with_context(action['context']).create({
            'sign_in': 'email', 'login': login, 'lang': lang, 'send_invitation': False})
        wizard.action_apply()
        user = employee.jakh_portal_user_id
        user.sudo().password = login
        return user

    def audits(self, kind, employee):
        return self.env['jakh.audit.event'].sudo().search([('operation', '=', kind), ('resource_model', '=', employee._name),
                                                           ('resource_id', '=', employee.id)])

    def test_a_worker_sees_their_own_pay_documents_and_time_off_on_the_phone(self):
        self.check_worker_portal('en_US')

    def test_worker_portal_in_arabic(self):
        if not self.env['res.lang']._lang_get('ar_001'):
            self.skipTest('Arabic is not installed')
        self.check_worker_portal('ar_001')

    def check_worker_portal(self, lang):
        arabic = lang == 'ar_001'
        mason, other = self.employee('Phone mason'), self.employee('Phone carpenter')
        mason.visa_expire = fields.Date.today() + timedelta(days=20)
        mason.passport_expiration_date = fields.Date.today() - timedelta(days=3)

        # HR gives phone access: a portal sign-in only, linked to the employee and audited.
        user = self.give_access(mason, 'qa.hr14.mason@example.com', lang)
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
        self.assertIn(('التأشيرة' if arabic else 'Visa'), home.text)
        self.assertIn(('منتهٍ' if arabic else 'Expired'), home.text)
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
        self.assertIn('<h1 class="h4 mb-0">%s %d</h1>' % (
            'نوفمبر'
            if arabic else
            'November', YEAR), page.text, heading(page.text))
        self.assertIn(('صافي الراتب' if arabic else 'Net pay'), page.text)
        self.assertEqual(self.url_open('/my/hr/payslip/%d' % other_slip.id).status_code, 404)

        # Time off from the phone waits for approval; a wrong request says why and creates nothing.
        unpaid = self.types['unpaid']
        Leave = self.env['hr.leave'].sudo()
        wrong = self.url_open('/my/hr/leave', data={'type_id': unpaid.id, 'date_from': '%d-12-08' % YEAR,
                                                     'date_to': '%d-12-07' % YEAR, 'csrf_token': self.csrf_token()})
        self.assertEqual(wrong.status_code, 200)
        self.assertIn((
            'لا يمكن أن يسبق اليوم الأخير اليوم الأول.'
            if arabic else
            'The last day cannot be before the first.'), wrong.text)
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
        self.assertIn((
            'بانتظار الموافقة'
            if arabic else
            'Waits for approval').lower(), self.url_open('/my/hr/leave?sent=1').text.lower())

        # Anyone else, an ERP user included, finds nothing at /my/hr.
        self.authenticate(self.preparer.login, self.preparer.login)
        self.assertEqual(self.url_open('/my/hr').status_code, 404)

        # Ending phone access archives the sign-in, audited; giving it again brings back the same sign-in.
        mason.with_user(self.preparer).action_jakh_end_phone_access()
        self.assertFalse(user.active)
        self.assertEqual(len(self.audits('worker_access.ended', mason)), 1)
        self.give_access(mason, 'qa.hr14.mason@example.com', lang)
        self.assertEqual(mason.jakh_portal_user_id, user)
        self.assertTrue(user.active)

    def test_a_worker_signs_in_with_a_mobile_number_set_up_in_person(self):
        """HR-14b: the sign-in is the mobile number; HR shows a one-time code to scan; no message is sent."""
        mason = self.employee('Mobile mason')
        mason.mobile_phone = '050 123 4567'
        Access = self.env['jakh.worker.access'].with_user(self.preparer)
        context = mason.with_user(self.preparer).action_jakh_phone_access()['context']
        wizard = Access.with_context(context).create({'lang': 'en_US'})
        self.assertEqual((wizard.sign_in, wizard.mobile), ('mobile', '050 123 4567'))
        action = wizard.action_apply()
        user = mason.jakh_portal_user_id
        self.assertEqual(user.login, '+971501234567')
        self.assertFalse(user.partner_id.email)
        self.assertTrue(user.share)
        # The window turns into the setup code; the audit names the number masked.
        self.assertEqual((action['res_model'], action['res_id']), (wizard._name, wizard.id))
        self.assertEqual(wizard.state, 'code')
        self.assertTrue(wizard.qr_code.content.startswith(b'\x89PNG'))
        self.assertTrue(wizard.setup_expiry)
        self.assertEqual(wizard.existing_login, '+971501234567')
        for kind in ('worker_access.granted', 'worker_access.setup_code'):
            details = json.loads(self.audits(kind, mason).details)
            self.assertEqual(details['login'], '+97150•••••67')
            self.assertNotIn('501234567', self.audits(kind, mason).details)

        # The same number typed another way, or something that is not a number, is refused.
        other = self.employee('Mobile carpenter')
        for typed in ('+971 50 123 4567', 'not a number'):
            with self.subTest(typed=typed), self.assertRaises(UserError):
                Access.with_context(default_employee_id=other.id).create({
                    'sign_in': 'mobile', 'mobile': typed, 'lang': 'en_US'}).action_apply()

        # Each new code cancels the earlier ones; a code expires after the set hours.
        Partner = self.env['res.partner'].sudo()

        def token(link):
            return parse_qs(urlsplit(link).query)['token'][0]

        first, second = Access._jakh_setup_link(user, 24), Access._jakh_setup_link(user, 24)
        self.assertFalse(Partner._get_partner_from_token(token(first)))
        self.assertEqual(Partner._get_partner_from_token(token(second)), user.partner_id)
        with freeze_time(fields.Datetime.now() + timedelta(hours=25)):
            self.assertFalse(Partner._get_partner_from_token(token(second)))

        # The worker scans the code and chooses a password; the code then stops working.
        self.authenticate(None, None)
        self.assertIn('Email or mobile number', self.url_open('/web/login').text)
        self.assertEqual(self.url_open('/web/reset_password?' + urlsplit(second).query).status_code, 200)
        done = self.url_open('/web/reset_password', data={
            'token': token(second), 'password': 'Synthetic-phone-14b', 'confirm_password': 'Synthetic-phone-14b',
            'csrf_token': self.csrf_token()})
        self.assertIn('Your password has been reset successfully.', done.text)
        self.assertFalse(Partner._get_partner_from_token(token(second)))
        user.invalidate_recordset()
        user.with_user(user)._check_credentials(
            {'login': user.login, 'password': 'Synthetic-phone-14b', 'type': 'password'}, {'interactive': False})

        # They sign in typing the number the local way, and every page offers Sign out.
        self.authenticate('050 123 4567', 'Synthetic-phone-14b')
        home = self.url_open('/my/hr')
        self.assertEqual(home.status_code, 200)
        self.assertIn('/web/session/logout', home.text)

        # Ending phone access cancels any code still out.
        third = Access._jakh_setup_link(user, 24)
        mason.with_user(self.preparer).action_jakh_end_phone_access()
        self.assertFalse(Partner._get_partner_from_token(token(third)))
