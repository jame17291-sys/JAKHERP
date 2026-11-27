"""HR, expense, timesheet, maintenance and attendance screens without the vendor's name (R40)."""
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'jakh')
class VendorNameResourceTests(TransactionCase):
    def combined(self, xmlid):
        return self.env.ref(xmlid).with_context(lang='en_US').get_combined_arch()

    def test_expense_emails(self):
        for xmlid in ('hr_expense.hr_expense_template_submitted_expenses', 'hr_expense.hr_expense_template_register_no_user'):
            with self.subTest(xmlid=xmlid):
                arch = self.combined(xmlid)
                self.assertNotIn('odoo.com', arch)
                self.assertNotIn('Powered by', arch)
        self.assertIn('waiting for your approval in JAKH ERP', self.combined('hr_expense.hr_expense_template_submitted_expenses'))

    def test_settings_and_forms(self):
        expense = self.combined('hr_expense.res_config_settings_view_form')
        for field in ('module_hr_payroll_expense', 'module_hr_expense_extract', 'module_hr_expense_stripe'):
            self.assertIn('invisible="not %s"' % field, expense)
        timesheet = self.combined('hr_timesheet.res_config_settings_view_form')
        self.assertIn('invisible="not reminder_allow"', timesheet)
        self.assertIn('invisible="not module_maintenance_worksheet"', self.combined('maintenance.res_config_settings_view_form'))
        attendance = self.combined('hr_attendance.res_config_settings_view_form')
        # The combined form holds every app's settings; these are the attendance texts.
        self.assertNotIn('Check in/out from Odoo', attendance)
        self.assertNotIn('attendances/hardware.html', attendance)
        self.assertIn('check in and out from JAKH ERP', attendance)
        self.assertNotIn('Odoo Inc.', self.combined('hr_skills.resume_line_view_form'))

    def test_kiosk_page_has_no_vendor_logo(self):
        js = self.env['ir.qweb']._get_asset_bundle('hr_attendance.assets_public_attendance', css=False).js().raw.decode()
        self.assertIn('o_hr_kiosk_mode_bottom mx-auto fw-bold', js, 'the JAKH kiosk footer template is in the kiosk bundle')
