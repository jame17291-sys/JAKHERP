"""HR-10 (HR Phase 2, December 2026): document renewals and their alerts at 90, 60 and 30 days.

The daily job opens a renewal with an owner and a checklist when a document comes within the first alert day, gives
the owner one to-do per alert day and on expiry, and one digest a day. Marking it renewed writes the new expiry date to
the employee. Alert days are data. Synthetic company, workers and dates only; nothing contacts an authority or insurer.
"""
from datetime import date, timedelta

from freezegun import freeze_time

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

TODAY = date(2027, 1, 4)


@tagged('post_install', '-at_install', 'jakh')
class TestDocumentRenewal(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({'name': 'QA HR-10 company', 'country_id': cls.env.ref('base.ae').id})
        cls.env = cls.env(context={**cls.env.context, 'allowed_company_ids': [cls.company.id]})
        user = dict(context={'no_reset_password': True}, company_id=cls.company.id,
                    company_ids=[Command.set(cls.company.ids)])
        cls.officer = new_test_user(cls.env, login='qa.hr10.officer', groups='base.group_user,hr.group_hr_user', **user)
        cls.manager = new_test_user(cls.env, login='qa.hr10.manager', groups='base.group_user,hr.group_hr_manager', **user)

    def worker(self, name, **values):
        return self.env['hr.employee'].create({'name': 'QA HR-10 ' + name, 'company_id': self.company.id, **values})

    def run_alerts(self, on):
        with freeze_time(on):
            self.env['jakh.document.renewal']._cron_document_alerts()

    def renewals(self, employee):
        return self.env['jakh.document.renewal'].search([('employee_id', '=', employee.id)], order='id')

    def digests(self, user):
        return self.env['mail.message'].sudo().search_count([
            ('partner_ids', 'in', user.partner_id.ids), ('subject', '=', ('تجديد المستندات' if user.lang == 'ar_001' else 'Document renewals'))])

    def test_alerts_at_each_alert_day_and_on_expiry(self):
        worker = self.worker('Visa', visa_expire=TODAY + timedelta(days=80), hr_responsible_id=self.officer.id,
                             passport_expiration_date=TODAY + timedelta(days=200))
        self.run_alerts(TODAY)
        renewal = self.renewals(worker)
        self.assertEqual((renewal.document, renewal.expiry_date, renewal.owner_id, renewal.state),
                         ('visa', TODAY + timedelta(days=80), self.officer, 'open'))
        self.assertEqual((renewal.alert_days, len(renewal.activity_ids)), (90, 1))
        self.assertEqual(renewal.activity_ids.user_id, self.officer)
        self.assertEqual(len(renewal.step_ids), 4)                        # the visa checklist, with HR-21's insurance step
        self.assertEqual(self.digests(self.officer), 1)
        self.run_alerts(TODAY)                                            # the same day: nothing new
        self.run_alerts(TODAY + timedelta(days=5))                        # still inside 90 days: nothing new
        self.assertEqual((len(renewal.activity_ids), self.digests(self.officer)), (1, 1))
        self.run_alerts(TODAY + timedelta(days=25))                       # 55 days left: the 60-day alert
        self.assertEqual((renewal.alert_days, len(renewal.activity_ids)), (60, 2))
        self.run_alerts(TODAY + timedelta(days=81))                       # expired yesterday
        self.assertEqual((renewal.alert_days, len(renewal.activity_ids), self.digests(self.officer)), (0, 3, 3))
        self.assertEqual(len(self.renewals(worker)), 1)                   # the passport is not due yet

    def test_a_late_entry_gets_one_alert_and_alert_days_are_data(self):
        late = self.worker('Insurance', jakh_health_insurance_expiry=TODAY + timedelta(days=10))
        self.env.ref('jakh_resources.document_alert_day_90').active = False
        later = self.worker('Permit', work_permit_expiration_date=TODAY + timedelta(days=80))
        self.run_alerts(TODAY)
        renewal = self.renewals(late)
        self.assertEqual((renewal.document, renewal.alert_days, len(renewal.activity_ids)), ('health_insurance', 30, 1))
        # No HR responsible: an HR manager of the company owns it.
        self.assertEqual(renewal.owner_id.company_ids & self.company, self.company)
        self.assertTrue(renewal.owner_id.has_group('hr.group_hr_manager'))
        self.assertFalse(self.renewals(later))                            # 80 days left, first alert now at 60
        self.env['jakh.document.alert.day'].create({'days': 120})
        self.run_alerts(TODAY)
        self.assertEqual(self.renewals(later).alert_days, 120)

    def test_renewed_writes_the_new_date_and_closed_renewals_are_kept(self):
        worker = self.worker('Renewal', hr_responsible_id=self.officer.id,
                             jakh_emirates_id_expiry=TODAY + timedelta(days=20))
        self.run_alerts(TODAY)
        renewal = self.renewals(worker).with_user(self.officer)
        with self.assertRaises(UserError):                               # the checklist first
            renewal.action_done()
        renewal.step_ids.write({'done': True})
        self.assertEqual(set(renewal.step_ids.mapped('done_by_id')), {self.officer})
        with self.assertRaises(UserError):                               # then a later expiry date
            renewal.action_done()
        renewal.new_expiry_date = TODAY + timedelta(days=20 + 730)
        renewal.action_done()
        self.assertEqual((renewal.state, renewal.renewed_by_id, len(renewal.activity_ids)), ('done', self.officer, 0))
        self.assertEqual(worker.jakh_emirates_id_expiry, TODAY + timedelta(days=750))
        self.assertTrue(self.env['jakh.audit.event'].sudo().search_count([
            ('operation', '=', 'document.renewed'), ('resource_model', '=', renewal._name),
            ('resource_id', '=', renewal.id)]))
        with self.assertRaises(UserError):
            renewal.step_ids[0].done = False
        with self.assertRaises(AccessError):
            renewal.unlink()
        self.run_alerts(TODAY + timedelta(days=1))
        self.assertEqual(len(self.renewals(worker)), 1)                   # the new date is far off

        # Not renewed needs a reason, and the same expiry date is not opened again.
        leaving = self.worker('Leaving', hr_responsible_id=self.officer.id, visa_expire=TODAY + timedelta(days=15))
        self.run_alerts(TODAY)
        renewal = self.renewals(leaving).with_user(self.officer)
        with self.assertRaises(UserError):
            renewal.action_cancel()
        renewal.note = 'QA: the worker leaves before the visa expires.'
        renewal.action_cancel()
        self.assertEqual(renewal.state, 'cancelled')
        self.run_alerts(TODAY + timedelta(days=1))
        self.assertEqual(len(self.renewals(leaving)), 1)
        # Archived workers are not followed.
        gone = self.worker('Gone', visa_expire=TODAY + timedelta(days=15))
        gone.active = False
        self.run_alerts(TODAY + timedelta(days=1))
        self.assertFalse(self.renewals(gone))
