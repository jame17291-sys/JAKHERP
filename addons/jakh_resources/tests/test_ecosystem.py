"""Native claims and internal learning retain construction and permission boundaries."""
from urllib.parse import urlsplit

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.addons.hr_expense.tests.common import TestExpenseCommon


@tagged('post_install', '-at_install', 'jakh')
class TestProjectExpenses(TestExpenseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.sudo().group_ids |= cls.env.ref('jakh_core.group_finance')
        cls.project_manager = new_test_user(cls.env(su=True), login='qa.ecosystem.expense.pm', groups='jakh_core.group_manager', company_ids=[Command.set((cls.company_data['company'] | cls.company_data_2['company']).ids)])
        cls.expense_user_employee.group_ids |= cls.env.ref('jakh_core.group_technical')
        cls.expense_user_manager.group_ids |= cls.env.ref('jakh_core.group_finance')
        cls.project = cls.env['project.project'].with_user(cls.project_manager).create({'name': 'QA expense site', 'company_id': cls.env.company.id, 'privacy_visibility': 'employees'})
        cls.project._jakh_prepare_cost_centre()
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.project_manager).create({'name': 'QA expense works', 'code': 'ECO-EXP', 'project_id': cls.project.id, 'budget_amount': 1000})
        cls.wbs.with_user(cls.project_manager).action_release()

    def claim(self):
        row = self.create_expenses({'jakh_wbs_id': self.wbs.id, 'total_amount_currency': 100,
                                   'tax_ids': [Command.clear()], 'payment_mode': 'own_account'})
        self.env['ir.attachment'].create({'name': 'QA receipt.pdf', 'raw': b'Synthetic receipt',
                                         'res_model': row._name, 'res_id': row.id, 'mimetype': 'application/pdf'})
        return row

    def facts(self):
        return self.env['jakh.project.control.entry'].search([('project_id', '=', self.project.id), ('entry_type', '=', 'actual_cost')])

    def test_claim_approval_does_not_post_cost_and_native_post_and_credit_reconcile(self):
        row = self.claim()
        row.with_user(self.expense_user_employee).action_submit()
        self.assertEqual(row.state, 'submitted')
        self.assertFalse(self.facts())
        row.with_user(self.expense_user_manager).action_approve()
        self.assertEqual(row.account_move_id.state, 'draft')
        self.assertFalse(self.facts())
        row.account_move_id.with_user(self.expense_user_manager).action_post()
        fact = self.facts()
        self.assertEqual(len(fact), 1)
        self.assertEqual(fact.amount, 100)
        self.assertEqual(fact.account_move_line_id.balance, fact.amount)
        self.assertEqual(fact.wbs_id, self.wbs)
        self.assertEqual(self.env['jakh.project.cost.analysis']._read_group([('project_id', '=', self.project.id)], [], ['actual:sum'])[0][0], 100)
        self.assertEqual(fact.account_move_line_id.analytic_distribution, {str(self.project.account_id.id): 100})
        move = row.account_move_id
        with self.assertRaises(UserError), self.cr.savepoint(): move.button_draft()
        with self.assertRaises((AccessError, UserError)), self.cr.savepoint(): fact.account_move_line_id.write({'price_unit': 120})
        with self.assertRaises(UserError), self.cr.savepoint(): row.write({'jakh_wbs_id': False})
        credit = move.with_user(self.expense_user_manager)._reverse_moves([{'date': fields.Date.today(), 'invoice_date': fields.Date.today()}], cancel=False)
        if credit.state != 'posted': credit.action_post()
        facts = self.facts()
        self.assertEqual(len(facts), 2)
        self.assertEqual(sum(facts.mapped('amount')), 0)
        self.assertTrue(all(item.account_move_line_id for item in facts))

    def test_project_expense_credit_cannot_exceed_its_original_posted_cost(self):
        row = self.claim()
        row.with_user(self.expense_user_employee).action_submit()
        row.with_user(self.expense_user_manager).action_approve()
        move = row.account_move_id.with_user(self.expense_user_manager)
        move.action_post()
        credit = move._reverse_moves([{'date': fields.Date.today(), 'invoice_date': fields.Date.today()}], cancel=False)
        cost = credit.invoice_line_ids.filtered('expense_id')
        cost.write({'price_unit': 120})
        with self.assertRaisesRegex(UserError, 'التكلفة المرحلة المتبقية' if self.env.lang == 'ar_001' else 'remaining posted cost'), self.cr.savepoint(): credit.action_post()
        self.assertEqual(len(self.facts()), 1)
        cost.write({'price_unit': 100})
        credit.action_post()
        self.assertEqual(sum(self.facts().mapped('amount')), 0)

    def test_company_paid_claim_records_one_cost_without_a_second_cost_on_payment(self):
        row = self.claim()
        row.write({'payment_mode': 'company_account',
                   'payment_method_line_id': self.company_data['default_journal_bank'].outbound_payment_method_line_ids[:1].id})
        row.with_user(self.expense_user_employee).action_submit()
        row.with_user(self.expense_user_manager).action_approve()
        self.assertFalse(self.facts())
        self.post_expenses(row.with_user(self.expense_user_manager))
        facts = self.facts()
        self.assertEqual(len(facts), 1)
        self.assertEqual(facts.amount, 100)
        self.assertEqual(facts.account_move_line_id.balance, 100)

    def test_receipt_independent_review_and_company_are_required(self):
        row = self.claim()
        row.attachment_ids.unlink()
        with self.assertRaises(UserError), self.cr.savepoint(): row.with_user(self.expense_user_employee).action_submit()
        self.assertFalse(row.with_user(self.expense_user_employee)._can_be_autovalidated())
        with self.assertRaises(AccessError), self.cr.savepoint(): row.with_user(self.expense_user_employee)._do_approve()
        other = self.env['project.project'].with_user(self.project_manager).with_company(self.company_data_2['company']).create({'name': 'QA other company expense', 'company_id': self.company_data_2['company'].id})
        foreign = self.env['jakh.wbs'].with_user(self.project_manager).with_company(other.company_id).create({'name': 'Foreign expense WBS', 'code': 'ECO-X', 'project_id': other.id})
        foreign.action_release()
        with self.assertRaises((ValidationError, AccessError)), self.cr.savepoint(): row.write({'jakh_wbs_id': foreign.id})

    def test_a_claim_without_an_approver_waits_for_a_reviewer(self):
        employee = self.expense_user_employee.employee_id.sudo()
        employee.write({'expense_manager_id': False, 'parent_id': False})
        claim = self.env['hr.expense'].with_user(self.expense_user_employee).create({
            'name': 'Taxi', 'employee_id': employee.id, 'product_id': self.product_c.id, 'total_amount_currency': 40, 'company_id': self.env.company.id})
        claim.sudo().manager_id = False
        claim.action_submit()
        self.assertEqual(claim.state, 'submitted')
        self.assertFalse(claim.sudo().account_move_id)


@tagged('post_install', '-at_install', 'jakh')
class TestInternalTraining(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.trainer = new_test_user(cls.env, login='qa.ecosystem.trainer', groups='jakh_resources.group_training_manager,jakh_core.group_quality')
        cls.learner = new_test_user(cls.env, login='qa.ecosystem.learner', groups='base.group_user')
        cls.outsider = new_test_user(cls.env, login='qa.ecosystem.outsider', groups='base.group_user')
        cls.employee = cls.env['hr.employee'].create({'name': 'QA induction learner', 'user_id': cls.learner.id, 'company_id': cls.env.company.id})
        cls.course = cls.env['jakh.training.course'].with_user(cls.trainer).create({'name': 'QA site induction', 'content': '<p>Review site access and safety rules.</p>', 'published': True})

    def assignment(self, **values):
        return self.env['jakh.training.assignment'].with_user(self.trainer).create({'course_id': self.course.id, 'employee_id': self.employee.id, **values})

    def evidence(self, row):
        file = self.env['ir.attachment'].with_user(self.trainer).create({'name': 'QA attendance.pdf', 'raw': b'Synthetic attendance evidence', 'res_model': row._name, 'res_id': row.id})
        row.write({'note': 'QA attendance checked', 'attachment_ids': [Command.link(file.id)]})
        return file

    def test_own_learning_evidence_review_and_immutable_history(self):
        row = self.assignment()
        self.assertEqual(row.with_user(self.learner).read(['state'])[0]['state'], 'assigned')
        with self.assertRaises(AccessError): row.with_user(self.outsider).read(['state'])
        with self.assertRaises(AccessError): row.with_user(self.learner).write({'completed_at': fields.Datetime.now()})
        with self.assertRaises(UserError): row.action_complete()
        evidence = self.evidence(row)
        row.action_complete(); row.action_complete()
        self.assertEqual(row.state, 'completed')
        self.assertEqual(row.completed_by_id, self.trainer)
        self.assertTrue(row.valid_until >= fields.Date.today())
        with self.assertRaises(UserError): row.write({'employee_id': False})
        with self.assertRaises(ValidationError), self.cr.savepoint(): evidence.write({'raw': b'replaced'})
        with self.assertRaises(UserError): self.course.write({'content': '<p>Changed material</p>'})
        self.course.write({'published': False})
        self.assertTrue(row.with_user(self.learner).content, 'Past assigned material remains readable')

    def test_training_validity_rejects_zero_and_date_overflow_values(self):
        for days in [0, -1, 36501, 2147483647]:
            with self.subTest(days=days), self.assertRaises(ValidationError), self.cr.savepoint():
                self.course.write({'validity_days': days})

    def test_company_self_review_and_forged_completion_are_rejected(self):
        with self.assertRaises(AccessError): self.env['jakh.training.assignment'].with_user(self.learner).create({'course_id': self.course.id, 'employee_id': self.employee.id})
        with self.assertRaises(AccessError): self.assignment(completed_at=fields.Datetime.now())
        own = self.env['hr.employee'].create({'name': 'QA trainer employee', 'user_id': self.trainer.id, 'company_id': self.env.company.id})
        row = self.assignment(employee_id=own.id); self.evidence(row)
        with self.assertRaises(AccessError): row.action_complete()
        other = self.env['res.company'].create({'name': 'QA training company B'})
        employee = self.env['hr.employee'].create({'name': 'QA outside employee', 'company_id': other.id})
        with self.assertRaises((AccessError, ValidationError)), self.cr.savepoint(): self.assignment(employee_id=employee.id)

    def test_native_assessment_launch_is_learner_scoped_and_questions_freeze(self):
        survey = self.env['survey.survey'].with_user(self.trainer).create({'title': 'QA induction assessment',
            'access_mode': 'token', 'users_login_required': True, 'scoring_type': 'scoring_with_answers'})
        question = self.env['survey.question'].with_user(self.trainer).create({'survey_id': survey.id, 'title': 'QA safe access?', 'question_type': 'simple_choice',
            'suggested_answer_ids': [Command.create({'value': 'Use the controlled entrance', 'is_correct': True, 'answer_score': 1}), Command.create({'value': 'Any entrance'})]})
        course = self.env['jakh.training.course'].with_user(self.trainer).create({'name': 'QA assessed induction', 'content': '<p>Safe access</p>', 'assessment_id': survey.id, 'published': True})
        row = self.assignment(course_id=course.id)
        with self.assertRaises(AccessError): row.with_user(self.outsider).action_start_assessment()
        action = row.with_user(self.learner).action_start_assessment()
        self.assertEqual(action['type'], 'ir.actions.act_url')
        self.assertEqual(row.sudo().answer_id.partner_id, self.learner.partner_id)
        response = row.sudo().answer_id
        row.with_user(self.learner).action_start_assessment()
        self.assertEqual(row.sudo().answer_id, response, 'Pending attempt is reused')
        with self.assertRaises(UserError): question.write({'title': 'Changed after assignment'})
        with self.assertRaises(UserError): survey.write({'scoring_success_min': 0})
        with self.assertRaises(UserError): question.suggested_answer_ids[:1].write({'answer_score': 99})
        self.evidence(row)
        with self.assertRaises(UserError): row.action_complete()
        response._save_lines(question, question.suggested_answer_ids.filtered('is_correct').id)
        response._mark_done()
        row.invalidate_recordset(['assessment_passed'])
        self.assertTrue(row.assessment_passed)
        row.action_complete()
        self.assertEqual(row.state, 'completed')


from odoo.tests import HttpCase


@tagged('post_install', '-at_install', 'jakh')
class TestTrainingAssessmentAccess(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.trainer = new_test_user(cls.env, login='qa.training.web.trainer', groups='jakh_resources.group_training_manager')
        cls.learner = new_test_user(cls.env, login='qa.training.web.learner', password='qa', groups='base.group_user')
        cls.outsider = new_test_user(cls.env, login='qa.training.web.outsider', password='qa', groups='base.group_user')
        employee = cls.env['hr.employee'].create({'name': 'QA assessed learner', 'user_id': cls.learner.id, 'company_id': cls.env.company.id})
        survey = cls.env['survey.survey'].with_user(cls.trainer).create({'title': 'QA private induction quiz', 'access_mode': 'token',
            'users_login_required': True, 'scoring_type': 'scoring_with_answers'})
        cls.env['survey.question'].with_user(cls.trainer).create({'survey_id': survey.id, 'title': 'QA private access question', 'question_type': 'char_box'})
        course = cls.env['jakh.training.course'].with_user(cls.trainer).create({'name': 'QA private induction', 'content': '<p>QA induction</p>', 'assessment_id': survey.id, 'published': True})
        cls.assignment = cls.env['jakh.training.assignment'].with_user(cls.trainer).create({'course_id': course.id, 'employee_id': employee.id})
        cls.assessment_action = cls.assignment.with_user(cls.learner).action_start_assessment()

    def test_shared_answer_link_does_not_let_another_employee_take_the_assessment(self):
        self.authenticate(self.outsider.login, 'qa')
        response = self.url_open(self.assessment_action['url'])
        self.assertEqual(response.status_code, 200)
        self.assertIn(('خطأ في الوصول إلى الاستطلاع' if self.outsider.lang == 'ar_001' else 'Survey Access Error'), response.text)
        self.assertNotIn('QA private access question', response.text)
        self.authenticate(self.learner.login, 'qa')
        response = self.url_open(self.assessment_action['url'])
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('Survey Access Error', response.text)
        self.assertIn('QA private induction quiz', response.text)

    def test_the_assessment_opens_in_the_learners_language(self):
        """Whatever language the browser kept from an earlier page (fault found while filming, January 2027)."""
        self.env['res.lang']._activate_lang('ar_001')
        self.env['res.lang']._activate_lang('en_US')
        # A test offers the language of whoever wrote it, unless it names none: then all.
        self.assignment.course_id.sudo().assessment_id.lang_ids = False
        for lang, kept, expected in (('en_US', 'ar_001', 'en-US'), ('ar_001', 'en_US', 'ar-001')):
            with self.subTest(lang=lang):
                self.learner.lang = lang
                action = self.assignment.with_user(self.learner).action_start_assessment()
                self.opener.cookies.clear()
                self.authenticate(self.learner.login, 'qa')
                self.opener.cookies.set('frontend_lang', kept, domain=urlsplit(self.base_url()).hostname)
                response = self.url_open(action['url'])
                self.assertEqual(response.status_code, 200)
                self.assertIn('lang="%s"' % expected, response.text[:3000])
