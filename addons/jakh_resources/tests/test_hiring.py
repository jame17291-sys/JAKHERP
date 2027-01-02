"""HR-23 (HR Phase 3, December 2026): hiring through Odoo's recruitment app, onboarding plans started on hire,
and the light employee review. Synthetic company, applicant, plans and employees only."""
from datetime import timedelta

from dateutil.relativedelta import relativedelta
from lxml import etree

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from .test_payroll_inputs import PayrollCase


@tagged('post_install', '-at_install', 'jakh')
class TestHiring(PayrollCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        user = dict(context={'no_reset_password': True}, company_id=cls.company.id,
                    company_ids=[Command.set(cls.company.ids)])
        cls.recruiter = new_test_user(cls.env, login='qa.hr23.recruiter', **user,
                                      groups='base.group_user,hr.group_hr_user,hr_recruitment.group_hr_recruitment_user')
        cls.officer = new_test_user(cls.env, login='qa.hr23.officer', groups='base.group_user,hr.group_hr_user', **user)
        cls.site = cls.env['hr.department'].create({'name': 'QA HR-23 Site', 'company_id': cls.company.id})
        cls.office = cls.env['hr.department'].create({'name': 'QA HR-23 Office', 'company_id': cls.company.id})
        cls.job = cls.env['hr.job'].create({'name': 'QA HR-23 Foreman', 'company_id': cls.company.id,
                                            'department_id': cls.site.id})

    def plan(self, name, steps, **values):
        return self.env['mail.activity.plan'].create({
            'name': name, 'res_model': 'hr.employee', 'company_id': self.company.id, 'jakh_on_hire': True,
            'template_ids': [Command.create({'summary': summary, 'responsible_type': kind, 'delay_count': days,
                                             'delay_from': 'after_plan_date'}) for summary, kind, days in steps],
            **values})

    def worker(self, name, start, months=6):
        employee = self.employee('HR-23 ' + name, wps=False)
        employee.version_id.write({'contract_date_start': start, 'date_version': start, 'jakh_probation_months': months})
        return employee

    def test_list_of_applications_shows_position_and_stage(self):
        arch = etree.fromstring(self.env['hr.applicant'].with_user(self.recruiter).get_view(view_type='list')['arch'])
        shown = {node.get('name'): node.get('optional') for node in arch.findall('field')}
        self.assertEqual((shown['job_id'], shown['stage_id']), ('show', 'show'))
        self.assertNotIn('show', [shown.get(name, 'hide') for name in ('matching_score', 'matching_skill_ids', 'missing_skill_ids')])

    def test_company_holidays_open_without_a_year(self):
        self.assertNotIn('search_default', self.env.ref('hr_holidays.open_view_public_holiday').context)

    def test_hiring_an_applicant_starts_the_onboarding_plans_of_its_company_and_department(self):
        today = fields.Date.context_today(self.env['hr.employee'])
        onboarding = self.plan('QA HR-23 onboarding', [('QA permit applied for', 'on_demand', 2),
                                                       ('QA safety induction', 'manager', 1)])
        site_only = self.plan('QA HR-23 site kit', [('QA site kit issued', 'on_demand', 0)],
                              department_id=self.site.id)
        office_only = self.plan('QA HR-23 office desk', [('QA desk ready', 'on_demand', 0)],
                                department_id=self.office.id)
        manual = self.plan('QA HR-23 by hand', [('QA by hand', 'on_demand', 0)], jakh_on_hire=False)
        applicant = self.env['hr.applicant'].with_user(self.recruiter).create({
            'partner_name': 'QA HR-23 Applicant', 'job_id': self.job.id, 'department_id': self.site.id,
            'company_id': self.company.id})

        applicant.with_user(self.recruiter).create_employee_from_applicant()

        employee = applicant.employee_id
        self.assertTrue(employee)
        self.assertEqual(employee.department_id, self.site)
        self.assertFalse(employee.parent_id, 'Odoo does not take the manager from the department')
        activities = employee.activity_ids
        self.assertEqual(set(activities.mapped('summary')),
                         {'QA permit applied for', 'QA safety induction', 'QA site kit issued'})
        self.assertEqual(activities.activity_plan_id, onboarding | site_only)
        self.assertFalse(activities.activity_plan_id & (office_only | manual))
        permit = activities.filtered(lambda activity: activity.summary == 'QA permit applied for')
        self.assertEqual(permit.user_id, self.recruiter, '"Ask at launch" steps go to the person hiring')
        self.assertEqual(permit.date_deadline, today + timedelta(days=2))
        # With no manager yet, Odoo leaves the manager's step unassigned: it goes to the person hiring.
        self.assertEqual(activities.filtered(lambda activity: activity.summary == 'QA safety induction').user_id,
                         self.recruiter)
        self.assertTrue(all(activities.mapped('user_id')))

    def test_only_an_employee_plan_starts_on_hire(self):
        with self.assertRaises(ValidationError):
            self.env['mail.activity.plan'].create({'name': 'QA HR-23 applicant plan', 'res_model': 'hr.applicant',
                                                   'jakh_on_hire': True})

    def test_the_shipped_checklist_and_recruitment_are_in_place(self):
        shipped = self.env.ref('jakh_resources.onboarding_plan_uae')
        self.assertTrue(shipped.jakh_on_hire)
        self.assertEqual(shipped.res_model, 'hr.employee')
        self.assertEqual(len(shipped.template_ids), 11)
        recruitment = self.env.ref('hr_recruitment.menu_hr_recruitment_root')
        self.assertEqual(recruitment.parent_id, self.env.ref('jakh_core.menu_area_people'))
        self.assertIn(self.env.ref('hr_recruitment.group_hr_recruitment_user'),
                      self.env.ref('jakh_core.access_preset_hr_manager').group_ids)

    def test_a_review_is_completed_once_and_reopened_only_by_an_hr_manager(self):
        employee = self.worker('Reviewed', fields.Date.context_today(self.env['hr.employee']) - relativedelta(months=5))
        Review = self.env['jakh.employee.review']
        review = Review.with_user(self.officer).create({'employee_id': employee.id, 'kind': 'probation'})
        self.assertEqual(review.reviewer_id, self.officer)
        self.assertEqual(review.company_id, self.company)
        self.assertEqual(review.probation_end, employee.version_id.jakh_probation_end)
        with self.assertRaises(UserError):
            review.action_complete()
        review.write({'rating': 'meets', 'strengths': 'QA synthetic: safe work'})
        with self.assertRaises(UserError):
            review.action_complete()
        review.write({'outcome': 'confirm'})
        review.action_complete()
        self.assertEqual(review.state, 'done')
        self.assertEqual(review.completed_by, self.officer)
        events = self.env['jakh.audit.event'].sudo().search([('resource_model', '=', 'jakh.employee.review'),
                                                             ('resource_id', '=', review.id)])
        self.assertEqual(events.mapped('operation'), ['employee_review.completed'])
        with self.assertRaises(UserError):
            review.write({'rating': 'exceeds'})
        with self.assertRaises(AccessError):
            review.action_reopen()
        review.with_user(self.preparer).action_reopen()
        self.assertEqual(review.state, 'draft')
        self.assertEqual(len(events.search([('resource_model', '=', 'jakh.employee.review'),
                                            ('resource_id', '=', review.id),
                                            ('operation', '=', 'employee_review.reopened')])), 1)
        with self.assertRaises(AccessError):
            review.with_user(self.preparer).unlink()
        with self.assertRaises(ValidationError):
            Review.with_user(self.officer).create({'employee_id': employee.id, 'kind': 'yearly', 'outcome': 'end'})
        Review.with_user(self.officer).create({'employee_id': employee.id, 'kind': 'yearly'})
        self.assertEqual(employee.jakh_review_count, 2)
        with self.assertRaises(AccessError):
            Review.with_user(self.finance).create({'employee_id': employee.id, 'kind': 'yearly'})

    def test_probation_reviews_due_are_the_probations_ending_near_today_without_a_completed_review(self):
        today = fields.Date.context_today(self.env['hr.employee'])
        # Probation ends the day before the same date six months on: these end 10 days ahead, 60 days ago, 5 days ago.
        due = self.worker('Ends soon', today + timedelta(days=11) - relativedelta(months=6))
        long_ago = self.worker('Ended long ago', today - timedelta(days=59) - relativedelta(months=6))
        reviewed = self.worker('Already reviewed', today - timedelta(days=4) - relativedelta(months=6))
        # Month ends can move a date by up to three days; every case stays well inside or outside the 30 days.
        self.assertLessEqual(abs((due.version_id.jakh_probation_end - today).days - 10), 3)
        Review = self.env['jakh.employee.review'].with_user(self.officer)
        review = Review.create({'employee_id': reviewed.id, 'kind': 'probation', 'rating': 'exceeds',
                                'outcome': 'confirm'})
        review.action_complete()
        listed = Review._jakh_probation_due()
        self.assertIn(due, listed)
        self.assertNotIn(long_ago, listed)
        self.assertNotIn(reviewed, listed)
        action = Review.action_probation_due()
        self.assertIn(due.id, action['domain'][0][2])
        with self.assertRaises(AccessError):
            self.env['jakh.employee.review'].with_user(self.finance).action_probation_due()
