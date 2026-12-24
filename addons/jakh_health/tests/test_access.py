"""HC-01: the four tables, who reads them, and that nobody but the server writes them."""
from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged

from ..lib import registry as R
from .common import HealthCase, flags, passes

TABLES = ('jakh.health.run', 'jakh.health.result', 'jakh.health.item', 'jakh.health.acceptance')


@tagged('post_install', '-at_install', 'jakh')
class TestHealthAccess(HealthCase):
    def rows(self, company, user):
        """One row in every table; the result and what hangs from it are in the accounting area."""
        env = self.env(su=True)
        partner = env['res.partner'].create({'name': 'QA Health Supplier'})
        run = env['jakh.health.run'].create({'company_id': company.id, 'requested_by_id': user.id, 'plan': [], 'state': 'done'})
        result = env['jakh.health.result'].create({
            'run_id': run.id, 'check_code': 'C4', 'area': 'accounting', 'result': 'problems', 'severity': 'high', 'total': 1})
        item = env['jakh.health.item'].create({
            'result_id': result.id, 'severity': 'high', 'stable_key': 'k', 'facts_key': 'f', 'facts': {'reference': 'INV 7'},
            'amount': 1250.5, 'res_model': 'res.partner', 'res_id': partner.id})
        acceptance = env['jakh.health.acceptance'].create({
            'company_id': company.id, 'check_code': 'C4', 'area': 'accounting', 'stable_key': 'k', 'facts_key': 'f',
            'reason': 'Known', 'date_until': fields.Date.today(), 'accepted_by_id': user.id})
        return dict(zip(TABLES, (run, result, item, acceptance)))

    def test_another_company_is_out_of_reach(self):
        for model, record in self.rows(self.other_company, self.other_manager).items():
            for user in (self.manager, self.admin, self.auditor):
                with self.subTest(model=model, user=user.login):
                    self.assertFalse(self.env[model].with_user(user).search([('id', '=', record.id)]))
                    with self.assertRaises(AccessError):
                        record.with_user(user).read(['company_id'])
            self.assertTrue(self.env[model].with_user(self.other_manager).search([('id', '=', record.id)]), model)

    def test_who_reads_what(self):
        for model, record in self.rows(self.company, self.manager).items():
            for user, reads in ((self.manager, True), (self.auditor, True), (self.finance, False), (self.plain, False),
                                (self.admin, model == 'jakh.health.run')):       # accounting is not an administrator's area
                with self.subTest(model=model, user=user.login):
                    self.assertEqual(record.with_user(user).has_access('read'), reads)

    def test_an_administrator_reads_access_and_approvals(self):
        rows = self.rows(self.company, self.manager)
        for area in ('access', 'approvals'):
            rows['jakh.health.result'].area = area
            rows['jakh.health.acceptance'].area = area
            self.env.flush_all()
            for model in TABLES:
                self.assertTrue(rows[model].with_user(self.admin).has_access('read'), (area, model))

    def test_nobody_writes_except_the_server(self):
        rows = self.rows(self.company, self.manager)
        for user in (self.manager, self.admin, self.auditor, self.finance, self.plain):
            for model, record in rows.items():
                with self.subTest(model=model, user=user.login):
                    for operation in ('create', 'write', 'unlink'):
                        self.assertFalse(self.env[model].with_user(user).has_access(operation), operation)
                    with self.assertRaises(AccessError):
                        record.with_user(user).write({'company_id': self.company.id})

    def test_facts_and_keys_never_reach_a_reader_and_amounts_follow_financial_access(self):
        item = self.rows(self.company, self.manager)['jakh.health.item']
        for name in ('facts', 'stable_key', 'facts_key'):
            with self.subTest(field=name), self.assertRaises(AccessError):
                item.with_user(self.manager).read([name])
        self.assertEqual(item.with_user(self.manager).read(['amount'])[0]['amount'], 1250.5)
        item.result_id.area = 'access'
        self.env.flush_all()
        with self.assertRaises(AccessError):
            item.with_user(self.admin).read(['amount'])

    def test_who_may_ask_for_a_run(self):
        Run = self.env['jakh.health.run'].with_company(self.company)
        with self.checks(A1=passes):
            for user in (self.finance, self.plain, self.auditor):
                with self.subTest(user=user.login), self.assertRaises(AccessError):
                    Run.with_user(user).request_run()
            for user in (self.manager, self.admin):
                answer = Run.with_user(user).request_run()
                self.assertFalse(answer['existing'])
                run = Run.browse(answer['run_id'])
                self.assertEqual((run.requested_by_id, run.company_id), (user, self.company))
                run.sudo().state = 'done'

    def test_a_record_is_named_only_to_people_who_may_open_it(self):
        event = self.env['jakh.audit.event'].sudo()._append(self.company, 'qa.health', self.company)
        with self.checks(A1=flags('jakh.audit.event', event.id), B1=lambda self, context: R.found([R.Item('jakh.approval.rule', key=('x',))])):
            run = self.run_now()
        item, no_record = run.sudo().result_ids.item_ids
        self.assertEqual(item.with_user(self.manager).record_label, event.with_user(self.manager).display_name)
        self.env['res.lang']._activate_lang('ar_001')
        for lang, label in (('en_US', 'A record you cannot open'), ('ar_001', 'سجل لا يمكنك فتحه')):
            self.assertEqual(item.with_user(self.admin).with_context(lang=lang).record_label, label)
        self.assertEqual(item.with_user(self.manager).record_label, event.with_user(self.manager).display_name, 'No name kept from another reader')
        self.assertFalse(no_record.with_user(self.manager).record_label)

    def test_business_areas_require_director_or_auditor(self):
        rows = self.rows(self.company, self.manager)
        for area in ('accounting', 'master_data', 'projects'):
            rows['jakh.health.result'].area = area
            rows['jakh.health.acceptance'].area = area
            self.env.flush_all()
            for model in TABLES[1:]:
                for user in (self.admin, self.finance, self.plain):
                    self.assertFalse(rows[model].with_user(user).has_access('read'), (area, model))
                for user in (self.manager, self.auditor):
                    self.assertTrue(rows[model].with_user(user).has_access('read'), (area, model))
