"""HR-20 (HR Phase 3, December 2026): Emiratisation counted from live records against the year's figures.

A synthetic UAE company with ten workers in skilled jobs, two of them UAE nationals, three in other jobs and one
without a skill level; one worker starts after the check date and another left before it. The figures are synthetic,
chosen to make the arithmetic plain, and are not the ministry's. Counts are compared with what the company had
before the test, so employees made for the test users do not change them.
"""
from datetime import date

from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from .test_payroll_inputs import YEAR, PayrollCase, day


@tagged('post_install', '-at_install', 'jakh')
class TestEmiratisation(PayrollCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.officer = new_test_user(cls.env, login='qa.hr20.officer', groups='base.group_user,hr.group_hr_user',
                                    context={'no_reset_password': True}, company_id=cls.company.id,
                                    company_ids=[Command.set(cls.company.ids)])

    def worker(self, name, skill, uae=False, pension=False, start=date(2040, 1, 1), end=False):
        employee = self.employee('HR-20 ' + name, wps=False)
        employee.version_id.write({'contract_date_start': start, 'date_version': start, 'contract_date_end': end,
                                   'jakh_end_of_service': 'pension' if pension else 'gratuity'})
        employee.write({'jakh_emiratisation_skill': skill,
                        'country_id': self.env.ref('base.ae' if uae else 'base.in').id})
        return employee

    def check(self, user=None):
        return self.env['jakh.emiratisation.check'].with_user(user or self.preparer).create({'date': day(15)})

    def figures(self, **values):
        return self.env['jakh.emiratisation.year'].with_user(self.preparer).create({
            'year': YEAR, 'rounding': 'down', 'source': 'QA synthetic notice HR-20', **values})

    def test_the_check_counts_live_records_against_the_figures(self):
        before = self.check()
        self.assertFalse(before.year_id)
        self.assertIn((
            'لم تُدخل أرقام التوطين لسنة %s'
            if self.env.lang == 'ar_001' else
            'No Emiratisation figures are entered for %s') % YEAR, before.summary)

        nationals = self.worker('national on pension', 'skilled', uae=True, pension=True) \
            | self.worker('national on gratuity', 'skilled', uae=True)
        for number in range(8):
            self.worker('skilled %d' % number, 'skilled')
        self.worker('national in another job', 'not_skilled', uae=True, pension=True)
        for number in range(2):
            self.worker('other job %d' % number, 'not_skilled')
        self.worker('skill not set', False)
        self.worker('starts later', 'skilled', uae=True, start=day(20))
        self.worker('left earlier', 'skilled', uae=True, start=date(2040, 1, 1), end=day(10))

        figures = self.figures(large_from=1, target_percent=35, monthly_contribution=8000)
        event = self.env['jakh.audit.event'].sudo().search([('operation', '=', 'emiratisation.figures_set'),
                                                            ('resource_model', '=', 'jakh.emiratisation.year'),
                                                            ('resource_id', '=', figures.id)])
        self.assertEqual(len(event), 1)

        check = self.check()
        self.assertEqual(check.year_id, figures)
        self.assertEqual((check.headcount - before.headcount, check.skilled - before.skilled,
                          check.nationals - before.nationals), (14, 10, 2))
        # 35% of 10 skilled workers is 3.5: three positions rounded down, one short of the two nationals.
        self.assertEqual((check.rule, check.required, check.gap), ('percent', 3, 1))
        self.assertEqual((check.monthly, check.yearly), (8000, 96000))
        self.assertIn((
            'المواطنون الإماراتيون المطلوبون في الوظائف الماهرة: 3، أي 35% من 10 من العمال المهرة'
            if self.env.lang == 'ar_001' else
            'UAE nationals required in skilled jobs: 3, that is 35% of 10 skilled workers'), check.summary)
        self.assertIn((
            'النقص: 1. وبالمساهمة المُدخلة يبلغ ذلك 8,000.00 AED شهرياً، و96,000.00 AED'
            if self.env.lang == 'ar_001' else
            'Short by 1. At the contribution entered, that is 8,000.00 AED a month, 96,000.00 AED'),
                      check.summary)
        self.assertIn((
            'مواطنون إماراتيون محتسبون وعقودهم ليست على نظام المعاش التقاعدي: 1.'
            if self.env.lang == 'ar_001' else
            'UAE nationals counted whose contract is not on pension: 1.'), check.summary)
        self.assertEqual(set(check.action_open_nationals()['domain'][0][2]), set(nationals.ids))
        self.assertIn(self.env['hr.employee'].search([('name', '=', 'QA HR-01 HR-20 skill not set')]).id,
                      check.action_open_unknown()['domain'][0][2])

        figures.write({'rounding': 'up'})
        self.assertEqual((self.check().required, self.check().gap), (4, 2))
        self.assertEqual(self.env['jakh.audit.event'].sudo().search_count([
            ('operation', '=', 'emiratisation.figures_set'), ('resource_id', '=', figures.id),
            ('resource_model', '=', 'jakh.emiratisation.year')]), 2)

        # A smaller establishment: the minimum applies only when the activity is listed.
        figures.write({'large_from': 100000, 'small_from': 1, 'small_minimum': 3, 'listed': True})
        check = self.check()
        self.assertEqual((check.rule, check.required, check.gap), ('minimum', 3, 1))
        figures.write({'listed': False})
        check = self.check()
        self.assertEqual((check.rule, check.gap, check.monthly), (False, 0, 0))
        self.assertIn((
            'لا ينطبق على هذا الحجم أي رقم مُدخل لسنة %s.'
            if self.env.lang == 'ar_001' else
            'No figure entered for %s applies at this size.') % YEAR, check.summary)

        figures.write({'large_from': 1, 'target_percent': 10, 'small_from': 0, 'small_minimum': 0})
        self.assertIn((
            'يبلغ العدد الأرقام المُدخلة. طابِقه مع تقييم الوزارة نفسها.'
            if self.env.lang == 'ar_001' else
            "The count reaches the figures entered. Check it against the ministry's own assessment."),
                      self.check().summary)

        self.env['jakh.workforce.localization'].create({
            'company_id': self.company.id, 'establishment_reference': 'QA-EST-20', 'assessment_scope': 'QA scope',
            'review_date': day(1), 'authority_reference': 'QA-SYNTHETIC-HR20'})
        self.assertIn((
            'آخر تقييم مسجّل من الوزارة: %s، QA-SYNTHETIC-HR20.'
            if self.env.lang == 'ar_001' else
            "The ministry's last assessment recorded: %s, QA-SYNTHETIC-HR20.") % day(1).strftime('%d/%m/%Y'),
                      self.check().summary)

        with self.assertRaises(AccessError):     # kept as history: only the administrator removes figures
            figures.with_user(self.preparer).unlink()
        figures.sudo().unlink()
        self.assertTrue(self.env['jakh.audit.event'].sudo().search_count([
            ('operation', '=', 'emiratisation.figures_removed'), ('resource_model', '=', 'jakh.emiratisation.year')]))

    def test_only_hr_managers_enter_figures_and_run_the_check(self):
        figures = self.figures(large_from=50, target_percent=2)
        self.assertEqual(figures.with_user(self.officer).target_percent, 2)
        with self.assertRaises(AccessError):
            figures.with_user(self.officer).write({'target_percent': 0})
        with self.assertRaises(AccessError):
            self.check(self.officer)
        with self.assertRaises(AccessError):
            self.check(self.finance)

    def test_the_figures_are_checked(self):
        for values in ({'year': 43}, {'target_percent': 120}, {'monthly_contribution': -1},
                       {'large_from': 50, 'small_from': 50}):
            with self.subTest(values=values), self.assertRaises(ValidationError):
                self.figures(**values)
