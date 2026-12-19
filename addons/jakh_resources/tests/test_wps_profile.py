"""HR-07 (HR Phase 1, December 2026): WPS file profile 2, for variable pay and days paid in part.

Profile 1 is unchanged and still refuses them. A company that chooses profile 2 loses any earlier provider acceptance:
production stays refused until the provider accepts a profile-2 test file. Synthetic identifiers only; the acceptance
recorded here is rolled back with the test and nothing is sent anywhere.
"""
import csv
import io

from odoo.exceptions import UserError
from odoo.tests import tagged

from ..models import wps_export
from .test_payroll_inputs import PayrollCase, day


@tagged('post_install', '-at_install', 'jakh')
class TestWPSProfile(PayrollCase):
    def posted_payroll(self, employee):
        payroll = self.payroll()
        payroll.action_prepare()
        payroll.with_user(self.approver).action_approve()
        payroll.with_user(self.finance).action_post()
        self.assertEqual(payroll.state, 'posted')
        return payroll

    def test_profile_2_exports_a_half_pay_month_and_needs_its_own_acceptance(self):
        worker = self.employee('WPS half pay')
        worker.jakh_wps_account = 'QASYNTHETIC%08d' % worker.id   # the file allows letters and digits only
        self.types['sick_half'].request_unit = 'half_day'
        self.leave(worker, 'sick_half', day(11), request_duration='am', request_date_from_period='am',
                   request_date_to_period='am')
        payroll = self.posted_payroll(worker)
        settings = self.env['jakh.wps.company'].with_user(self.preparer).create({
            'company_id': self.company.id, 'provider': 'al_ansari', 'employer_id': '0000000000047',
            'employer_routing': '000000002', 'specification': 'QA synthetic specification'})
        self.assertEqual(settings.profile, wps_export.PROFILE)
        with self.assertRaises(UserError):                       # profile 1 refuses a day paid in part
            payroll.with_user(self.preparer)._wps_generate('test')

        settings.write({'profile': wps_export.PROFILE_2})
        export = self.env['jakh.wps.export'].browse(payroll.with_user(self.preparer)._wps_generate('test')['res_id'])
        self.assertEqual(export.profile, wps_export.PROFILE_2)
        self.assertTrue(export.filename.startswith('TEST_NOT_FOR_PAYMENT_'))
        rows = list(csv.reader(io.StringIO(export.data.content.decode('ascii'))))   # Odoo 20 keeps the raw file
        slip = self.slip(payroll, worker)
        self.assertEqual(rows[0][7:], ['%.2f' % slip.net, '0.00', '0'])
        self.assertEqual(rows[-1][0], 'SCR')
        with self.assertRaises(UserError):                       # no production file before acceptance
            payroll.with_user(self.finance)._wps_generate('production')

        settings.write({'test_export_id': export.id, 'acceptance_reference': 'QA-SYNTHETIC-ONLY',
                        'acceptance_evidence': 'Synthetic test acceptance, rolled back with the test.'})
        settings.with_user(self.finance).action_accept_test()
        self.assertEqual(settings.status, 'accepted')
        # Back to profile 1: the acceptance was for profile 2, so it no longer counts.
        settings.write({'profile': wps_export.PROFILE})
        self.assertEqual(settings.status, 'pending')
        self.assertFalse(settings.accepted_test_id)
