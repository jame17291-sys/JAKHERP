"""HR-21 (HR Phase 3, December 2026): health insurance per worker, linked to the visa renewal checklist.

Activating a cover writes its end date onto the employee, where the document renewals alert; ending one early with
no other cover leaves the worker shown as uncovered; a visa renewal shows the cover in force or warns. Synthetic
company, insurer and workers only; nothing contacts an insurer, broker or authority.
"""
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestHealthInsurance(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({'name': 'QA HR-21 company', 'country_id': cls.env.ref('base.ae').id})
        cls.env = cls.env(context={**cls.env.context, 'allowed_company_ids': [cls.company.id]})
        user = dict(context={'no_reset_password': True}, company_id=cls.company.id,
                    company_ids=[Command.set(cls.company.ids)])
        cls.officer = new_test_user(cls.env, login='qa.hr21.officer', groups='base.group_user,hr.group_hr_user', **user)
        cls.staff = new_test_user(cls.env, login='qa.hr21.staff', groups='base.group_user', **user)
        cls.insurer = cls.env['res.partner'].create({'name': 'QA HR-21 Insurer', 'is_company': True})
        cls.other_insurer = cls.env['res.partner'].create({'name': 'QA HR-21 Other insurer', 'is_company': True})
        cls.today = fields.Date.context_today(cls.env['hr.employee'])

    def worker(self, name, **values):
        return self.env['hr.employee'].create({'name': 'QA HR-21 ' + name, 'company_id': self.company.id, **values})

    def cover(self, employee, start, end, insurer=None, **values):
        return self.env['jakh.health.insurance'].with_user(self.officer).create({
            'employee_id': employee.id, 'insurer_id': (insurer or self.insurer).id, 'date_start': start,
            'date_end': end, 'annual_premium': 1500.0, 'policy_number': 'QA-POL-1', **values})

    def audits(self, cover, operation):
        return self.env['jakh.audit.event'].sudo().search_count([
            ('resource_model', '=', 'jakh.health.insurance'), ('resource_id', '=', cover.id), ('operation', '=', operation)])

    def test_activating_a_cover_sets_the_employee_expiry_and_tells_the_open_renewal(self):
        worker = self.worker('Covered', jakh_health_insurance_expiry=self.today + timedelta(days=20))
        renewal = self.env['jakh.document.renewal'].create({
            'employee_id': worker.id, 'document': 'health_insurance', 'expiry_date': self.today + timedelta(days=20),
            'owner_id': self.officer.id})
        end = self.today + timedelta(days=385)
        cover = self.cover(worker, self.today + timedelta(days=21), end)
        self.assertEqual(cover.state, 'draft')
        self.assertEqual(worker.jakh_health_insurance_expiry, self.today + timedelta(days=20), 'a draft changes nothing')

        cover.with_user(self.officer).action_confirm()
        self.assertEqual(cover.state, 'active')
        self.assertEqual(worker.jakh_health_insurance_expiry, end)
        self.assertEqual(self.audits(cover, 'health_insurance.activated'), 1)
        self.assertEqual(renewal.new_expiry_date, end, 'the open renewal is given the new date')
        self.assertTrue(any((
            'سُجّلت تغطية جديدة'
            if self.env.lang == 'ar_001' else
            'New cover recorded') in body for body in renewal.message_ids.mapped('body')))
        self.assertEqual(worker.jakh_insurance_count, 1)

        # Kept as recorded once active.
        with self.assertRaises(UserError):
            cover.with_user(self.officer).date_end = end + timedelta(days=1)
        with self.assertRaises(UserError):
            cover.with_user(self.officer).unlink()
        cover.with_user(self.officer).broker_id = self.other_insurer    # recorded only, still editable
        with self.assertRaises(UserError):
            cover.with_user(self.officer).action_confirm()

    def test_covers_of_one_worker_do_not_overlap_and_an_ended_cover_leaves_the_worker_uncovered(self):
        worker = self.worker('Moving')
        first = self.cover(worker, self.today - timedelta(days=100), self.today + timedelta(days=265))
        first.with_user(self.officer).action_confirm()
        second = self.cover(worker, self.today + timedelta(days=10), self.today + timedelta(days=375),
                            insurer=self.other_insurer)
        with self.assertRaises(ValidationError):
            second.with_user(self.officer).action_confirm()

        # Ending needs a day within the cover and a reason.
        with self.assertRaises(UserError):
            first.with_user(self.officer).action_end()
        first.with_user(self.officer).ended_on = self.today + timedelta(days=9)
        with self.assertRaises(UserError):
            first.with_user(self.officer).action_end()
        first.with_user(self.officer).end_reason = 'QA: the worker moves to another insurer.'
        first.with_user(self.officer).action_end()
        self.assertEqual(first.state, 'ended')
        self.assertEqual(worker.jakh_health_insurance_expiry, self.today + timedelta(days=9), 'uncovered from then')
        self.assertEqual(self.audits(first, 'health_insurance.ended'), 1)
        with self.assertRaises(UserError):
            first.with_user(self.officer).ended_on = self.today

        second.with_user(self.officer).action_confirm()
        self.assertEqual(worker.jakh_health_insurance_expiry, self.today + timedelta(days=375))
        found = self.env['jakh.health.insurance']._jakh_in_force(worker, self.today + timedelta(days=20))
        self.assertEqual(found[worker.id], second)

    def test_a_visa_renewal_shows_the_cover_in_force_or_warns(self):
        covered = self.worker('Visa covered')
        uncovered = self.worker('Visa uncovered')
        cover = self.cover(covered, self.today - timedelta(days=30), self.today + timedelta(days=335))
        cover.with_user(self.officer).action_confirm()
        Renewal = self.env['jakh.document.renewal']
        visa = Renewal.create({'employee_id': covered.id, 'document': 'visa',
                               'expiry_date': self.today + timedelta(days=60), 'owner_id': self.officer.id})
        missing = Renewal.create({'employee_id': uncovered.id, 'document': 'visa',
                                  'expiry_date': self.today + timedelta(days=60), 'owner_id': self.officer.id})
        self.assertEqual(visa.insurance_id, cover)
        self.assertFalse(visa.insurance_missing)
        self.assertFalse(missing.insurance_id)
        self.assertTrue(missing.insurance_missing)
        self.assertIn((
            'تحقّق من أن التأمين الصحي للعامل ساري'
            if self.env.lang == 'ar_001' else
            "Check that the worker's health insurance is in force"), visa.step_ids.mapped('name'))

    def test_only_hr_records_health_insurance(self):
        worker = self.worker('Private')
        with self.assertRaises(AccessError):
            self.env['jakh.health.insurance'].with_user(self.staff).create({
                'employee_id': worker.id, 'insurer_id': self.insurer.id,
                'date_start': self.today, 'date_end': self.today + timedelta(days=365)})
        with self.assertRaises(ValidationError):
            self.cover(worker, self.today, self.today)
