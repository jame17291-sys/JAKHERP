"""The demo data fixes of the 18 December 2026 demo test (scripts/demo_test_fixes_20261218.py) on synthetic records.

The phase's helpers run here on a synthetic database; the whole phase (require_demo, the seeded sales demo,
replay) runs in the release's demo phase on the copy of the live data.
"""
import datetime
import importlib
import os
from pathlib import Path
import sys

from odoo import Command, fields
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger

SCRIPTS = Path(os.environ.get('JAKH_SOURCE_SCRIPTS') or Path(__file__).resolve().parents[3] / 'scripts')


def fixes():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module('demo_test_fixes_20261218')


@tagged('post_install', '-at_install', 'jakh')
class TestDemoTestFixes20261218(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.F = fixes()
        cls.company = cls.env.company

    def test_approval_bands_follow_the_owner_limits(self):
        old = self.env['jakh.approval.rule'].create({
            'name': 'Delegation walkthrough review', 'document_model': 'jakh.project.variation', 'company_id': self.company.id,
            'step_ids': [Command.create({'name': 'Director', 'approver_kind': 'group', 'group_id': self.env.ref('jakh_core.group_manager').id})]})
        result = self.F.approval_rules(self.env, self.company)
        self.assertIn(old.id, result['archived'])
        self.assertFalse(old.active)
        rules = self.env['jakh.approval.rule'].browse(result['created'])
        self.assertEqual(len(rules), 3 * len(self.F.RULE_DOCUMENTS))
        self.assertFalse(any(rules.mapped('separate_submitter')), 'One presenter shows the whole route in the demo')
        for document in self.F.RULE_DOCUMENTS:
            bands = rules.filtered(lambda rule: rule.document_model == document).sorted('sequence')
            self.assertEqual([(band.amount_min, band.amount_max) for band in bands], [(0, 50000), (50000.01, 250000), (250000.01, 0)])
            first = bands[0].step_ids.sorted()[0]
            self.assertTrue(first.approver_kind == 'project_manager' or first.group_id == self.env.ref('jakh_core.group_project_manager'))
            self.assertEqual(bands[1].step_ids.sorted()[0].group_id, self.env.ref('jakh_core.group_commercial_reviewer'))
            self.assertEqual(bands[2].step_ids.sorted()[-1].group_id, self.env.ref('jakh_core.group_manager'))

    def test_company_gets_a_marked_sample_trn_and_the_demo_settings(self):
        self.company.write({'vat': False, 'report_footer': False})
        self.F.company_settings(self.env, self.company)
        self.assertEqual(self.company.vat, self.F.DEMO_TRN)
        self.assertEqual((len(self.company.vat), self.company.vat[:3]), (15, '100'))
        self.assertIn(self.F.TRN_NOTE, str(self.company.report_footer))
        self.assertFalse(self.company.jakh_certificate_independent_default)
        self.assertTrue(self.company.jakh_variation_cost_required)
        self.assertTrue(self.company.jakh_require_wbs_on_purchases)
        # A replay adds the note once.
        self.F.company_settings(self.env, self.company)
        self.assertEqual(str(self.company.report_footer).count(self.F.TRN_NOTE), 1)

    def test_leftovers_are_archived_and_the_admin_is_kept(self):
        trainee = new_test_user(self.env, login='sandstone.training.clerk', name='Sandstone Training clerk')
        jd2 = new_test_user(self.env, login='jd2.clerk@invalid.test', name='DEMO ONLY [JD2] clerk')
        colleague = new_test_user(self.env, login='staff.synthetic', name='Synthetic colleague')
        project = self.env['project.project'].create({'name': 'Sandstone Document Control Training, 2026-11-27'})
        archived = self.F.archive_leftovers(self.env)
        self.assertFalse(trainee.active or jd2.active or project.active)
        self.assertTrue(colleague.active and self.env.ref('base.user_admin').active)
        self.assertIn(project.id, archived['project.project'])

    def test_one_sample_step_that_cannot_run_leaves_the_others(self):
        """On 2 January 2027 one record of the live demonstration took all the steps of three sample scripts away."""
        fixes()
        steps = importlib.import_module('demo_steps')
        Partner, records, broken = self.env['res.partner'], {'earlier': 1}, [True]

        def first():
            records['first'] = Partner.create({'name': 'Sample step one'}).id

        def second():
            records['second'] = Partner.create({'name': 'Sample step two'}).id

        def third():
            if broken:
                self.env.cr.execute('SELECT missing_column FROM res_partner')
            records['third'] = Partner.create({'name': 'Sample step three'}).id
        groups = [(second, third), (first,)]
        with mute_logger('odoo.sql_db', 'jakh_erp.sql_db'):
            skipped = steps.run_steps(self.env, 'test', groups, records)
        self.assertEqual(list(skipped), ['second'], 'named after the first step of its group')
        self.assertIn('in third', skipped['second'])
        self.assertEqual(set(records), {'earlier', 'first'})
        self.assertEqual(Partner.search([('name', '=like', 'Sample step%')]).mapped('name'), ['Sample step one'])
        # The next release tries only what is missing.
        again = steps.to_do({'skipped': skipped}, groups)
        self.assertEqual(again, [(second, third)])
        self.assertEqual((steps.to_do({}, groups), steps.to_do({'skipped': {}}, groups)), (groups, []))
        broken.clear()
        self.assertFalse(steps.run_steps(self.env, 'test', again, records))
        self.assertEqual(set(records), {'earlier', 'first', 'second', 'third'})

        def refuse():
            raise ValueError('changed what it may not')
        self.assertEqual(list(steps.run_steps(self.env, 'test', [(first,)], records, refuse)), ['first'])
        self.assertEqual(Partner.search_count([('name', '=', 'Sample step one')]), 1)

    def test_fictional_journals_get_plain_names(self):
        journal = self.env['account.journal'].create({'name': 'Fictional WIP policy review', 'code': 'SHWIP', 'type': 'general',
                                                      'company_id': self.company.id})
        self.assertEqual(self.F.journals(self.env, self.company), journal.ids)
        self.assertEqual(journal.name, 'WIP adjustments')

    def test_only_due_dates_may_change(self):
        before = {'account_move': {1: {'invoice_date_due': '2026-10-01', 'amount_total': 10}},
                  'account_move_line': {2: {'date_maturity': '2026-10-01', 'balance': 10}}}
        moved = {'account_move': {1: {'invoice_date_due': '2026-11-26', 'amount_total': 10}},
                 'account_move_line': {2: {'date_maturity': '2026-11-26', 'balance': 10}}}
        self.assertIsNone(self.F.facts_changed(before, moved))
        moved['account_move'][1]['amount_total'] = 11
        self.assertIn('amount_total', self.F.facts_changed(before, moved))

    def test_open_invoices_fall_due_whole_weeks_later(self):
        journal = self.env['account.journal'].search([('company_id', '=', self.company.id), ('type', '=', 'sale')], limit=1)
        if not journal:
            self.skipTest('No sales journal in this database')
        today = fields.Date.context_today(self.env['account.move'])
        written = today - datetime.timedelta(days=45)
        partner = self.env['res.partner'].create({'name': 'Synthetic client'})
        invoice = self.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': partner.id, 'journal_id': journal.id, 'invoice_date': written,
            'invoice_date_due': written + datetime.timedelta(days=30),
            'invoice_line_ids': [Command.create({'name': 'Synthetic work', 'quantity': 1, 'price_unit': 1000, 'tax_ids': [Command.clear()]})]})
        invoice.action_post()
        due = invoice.invoice_date_due
        self.env.cr.execute("SELECT max(invoice_date) FROM account_move WHERE company_id = %s AND state = 'posted' "
                            "AND move_type = 'out_invoice'", [self.company.id])
        latest = self.env.cr.fetchone()[0]
        result = self.F.due_dates(self.env, self.company, today)
        weeks = max((today - latest).days, 0) // 7 * 7
        self.assertEqual(result['out_invoice']['days'], weeks)
        self.assertEqual(invoice.invoice_date_due, due + datetime.timedelta(days=weeks))
        self.assertEqual((invoice.invoice_date, invoice.state, invoice.amount_total), (written, 'posted', 1000))

    def test_old_services_come_back_to_these_weeks_and_people_get_contact_details(self):
        today = fields.Date.context_today(self.env['account.move'])
        old = datetime.datetime.combine(today - datetime.timedelta(days=80), datetime.time(6))
        request = self.env['maintenance.request'].create({'name': 'Synthetic 250-hour service', 'schedule_date': old,
                                                          'company_id': self.company.id})
        person = self.env['hr.employee'].create({'name': 'Synthetic O\'Neil Person', 'company_id': self.company.id,
                                                 'work_email': False, 'work_phone': False})
        self.assertIn(request.id, self.F.services(self.env, self.company, today))
        self.assertTrue(today <= request.schedule_date.date() <= today + datetime.timedelta(days=30))
        self.assertIn(request.id, self.env['jakh.demo.calendar']._registered()['maintenance.request']['ids'])
        self.assertNotIn(request.id, self.F.services(self.env, self.company, today), 'a current request stays')
        self.F.contact_details(self.env, self.company)
        self.assertEqual(person.work_email, 'synthetic.oneil.person@example.com')
        self.assertTrue(person.work_phone)
