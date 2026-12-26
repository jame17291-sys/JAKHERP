from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestCompanyLocalization(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Company = cls.env['res.company']
        cls.uae = Company.create({'name': 'QA UAE legal entity', 'country_id': cls.env.ref('base.ae').id})
        cls.saudi = Company.create({'name': 'QA Saudi legal entity', 'country_id': cls.env.ref('base.sa').id})
        quiet = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.hr = new_test_user(cls.env, login='qa.localization.saudi.hr', groups='hr.group_hr_manager',
                               company_id=cls.saudi.id, company_ids=[Command.set(cls.saudi.ids)], context=quiet)
        cls.general = new_test_user(cls.env, login='qa.localization.staff', groups='base.group_user',
                                    company_id=cls.saudi.id, company_ids=[Command.set(cls.saudi.ids)], context=quiet)

    def test_country_applies_company_currency_and_correct_chart(self):
        for company, expected in ((self.uae, ('AE', 'AED', 'ae', 5)), (self.saudi, ('SA', 'SAR', 'sa', 15))):
            programme, currency, chart, vat = expected
            self.assertEqual((company.jakh_workforce_program, company.currency_id.name), (programme, currency))
            self.env['account.chart.template'].try_loading(chart, company, install_demo=False)
            self.assertEqual((company.chart_template, company.account_fiscal_country_id.code), (chart, programme))
            self.assertEqual((company.account_sale_tax_id.amount, company.account_purchase_tax_id.amount), (vat, vat))
        with self.assertRaisesRegex(ValidationError, (
            'لا يمكن تغيير البلد الضريبي'
            if self.env.lang == 'ar_001' else
            'fiscal country cannot change')):
            self.saudi.country_id = self.env.ref('base.ae')
        self.assertEqual((self.saudi.country_id.code, self.saudi.currency_id.name), ('SA', 'SAR'))
        fresh = self.env['res.company'].create({'name': 'QA Company without country'})
        fresh.country_id = self.env.ref('base.sa')
        self.assertEqual((fresh.jakh_workforce_program, fresh.currency_id.name), ('SA', 'SAR'))

    def test_assessments_follow_the_employer_and_company_permissions(self):
        values = {'establishment_reference': 'QA-EST-001', 'assessment_scope': 'QA construction',
                  'authority_reference': 'QA-PORTAL-2026-11', 'rate_reported': True, 'reported_rate': 20,
                  'reported_target': '25%'}
        Reports = self.env['jakh.workforce.localization']
        saudi = Reports.with_user(self.hr).with_company(self.saudi).create(values)
        uae = Reports.create({**values, 'company_id': self.uae.id})
        self.assertEqual((uae.programme, saudi.programme), ('AE', 'SA'))
        self.assertEqual(Reports.with_user(self.hr).search([('id', 'in', (uae | saudi).ids)]).ids, saudi.ids)
        with self.assertRaises(AccessError):
            saudi.with_user(self.general).read(['reported_rate'])
        with self.assertRaises(ValidationError):
            saudi.reported_rate = 110

    def test_saudi_contract_defaults_and_print_respect_employer(self):
        defaults = self.env['hr.version'].with_company(self.saudi).default_get(
            ['jakh_annual_leave_days', 'jakh_leave_plan_id', 'jakh_notice_days'])
        self.assertEqual(defaults, {'jakh_annual_leave_days': 21, 'jakh_leave_plan_id': False, 'jakh_notice_days': 0})
        employee = self.env['hr.employee'].with_company(self.saudi).create(
            {'name': 'QA Saudi Employee', 'company_id': self.saudi.id})
        version = employee.version_id
        self.assertEqual((version.jakh_contract_country, version.jakh_annual_leave_days), ('SA', 21))
        self.assertFalse(version.jakh_leave_plan_id)
        self.assertEqual(self.env.ref('jakh_resources.saudi_leave_annual').country_id.code, 'SA')
        with self.assertRaisesRegex(ValidationError, ('خطة إجازات سعودية' if self.env.lang == 'ar_001' else 'Saudi time-off plan')), self.env.cr.savepoint():
            version.jakh_leave_plan_id = self.env.ref('jakh_resources.uae_annual_leave_plan')
        with self.assertRaisesRegex(ValidationError, ('مرجع العقد في قوى' if self.env.lang == 'ar_001' else 'Qiwa contract reference')), self.env.cr.savepoint():
            version.jakh_qiwa_documented_on = fields.Date.today()
        # Earlier Saudi records could carry the UAE plan. Recording Qiwa evidence must preserve that history.
        old_plan = self.env.ref('jakh_resources.uae_annual_leave_plan')
        version.flush_recordset(['jakh_leave_plan_id'])
        self.env.cr.execute('UPDATE hr_version SET jakh_leave_plan_id = %s WHERE id = %s', [old_plan.id, version.id])
        version.invalidate_recordset(['jakh_leave_plan_id'])
        version.write({'jakh_qiwa_reference': 'QA-QIWA-TEST', 'jakh_qiwa_documented_on': fields.Date.today()})
        self.assertEqual(version.jakh_leave_plan_id, old_plan)
        report = self.env['ir.actions.report'].with_user(self.hr).with_company(self.saudi)
        content = report._render_qweb_html('jakh_resources.employment_contract_document', version.ids)[0].decode()
        self.assertIn((
            'ملخّص سجل العمل السعودي'
            if self.env.lang == 'ar_001' else
            'Saudi employment record summary'), content)
        self.assertIn('QA-QIWA-TEST', content)
        self.assertNotIn('Ministry of Human Resources and Emiratisation', content)
        self.assertNotIn('UAE annual leave', content)
