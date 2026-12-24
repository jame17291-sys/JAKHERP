"""HC-07/08. Synthetic findings and current-user output, including restricted administrators."""
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile

from odoo.exceptions import AccessError, UserError
from odoo.service.model import call_kw
from odoo.tests import tagged

from ..models import review
from .common import HealthCase, flags, passes


@tagged('post_install', '-at_install', 'jakh')
class TestReview(HealthCase):
    def sample(self, value=1):
        with self.checks(A1=flags('res.company', self.company.id, facts={'version': value}),
                         C1=flags('res.company', self.company.id)):
            return self.run_now().with_user(self.manager)

    def wizard(self, item, **values):
        return self.env['jakh.health.risk.wizard'].with_user(self.manager).create({
            'item_id': item.id, 'reason': 'QA review', 'date_until': review.today(), **values})

    def test_decision_and_changed_facts(self):
        first = self.sample().result_ids[0].item_ids
        self.wizard(first).action_confirm()
        self.assertEqual(first._decisions().accepted_by_id, self.manager)
        with self.assertRaises(UserError):
            self.wizard(first).action_confirm()
        same = self.sample().result_ids[0].item_ids
        self.assertEqual(same.change, self.env._('Unchanged'))
        self.assertIn(str(review.today()), same.risk_status)
        with patch.object(review, 'today', return_value=review.today() + timedelta(days=1)):
            same.invalidate_recordset(['risk_status'])
            self.assertEqual(same.risk_status, self.env._('Expired'))
        changed = self.sample(2).result_ids[0].item_ids
        self.assertEqual(changed.change, self.env._('Changed'))
        self.assertEqual(changed.risk_status, self.env._('Facts changed'))
        with self.assertRaises(UserError):
            self.wizard(first).action_confirm()

    def test_cleared_and_new(self):
        self.sample()
        with self.checks(A1=passes):
            self.assertEqual(self.run_now().result_ids.cleared, '1')
        self.assertEqual(self.sample().result_ids[0].item_ids.change, self.env._('New'))

    def test_denied_and_invalid(self):
        item = self.sample().result_ids[0].item_ids
        for values in [{'reason': '  '}, {'date_until': review.today() - timedelta(days=1)}]:
            with self.assertRaises(UserError):
                self.wizard(item, **values).action_confirm()
        for user in (self.admin, self.plain, self.auditor, self.other_manager):
            with self.assertRaises(AccessError):
                self.wizard(item).with_user(user).action_confirm()

    def test_exports(self):
        run = self.sample()
        for user in (self.plain, self.other_manager):
            with self.assertRaises(AccessError):
                run.with_user(user)._xlsx()
        for user in (self.admin, self.manager, self.auditor):
            report = run.with_user(user)
            rows = list(report._rows())
            self.assertEqual('C1' in {row[0] for row in rows}, user != self.admin)
            with ZipFile(BytesIO(report._xlsx())) as book:
                self.assertEqual(b'rightToLeft="1"' in book.read('xl/worksheets/sheet1.xml'),
                                 (report.env.lang or 'en_US').startswith('ar'))
                self.assertNotIn(b'stable_key', book.read('xl/sharedStrings.xml'))
            html, _ = report.env['ir.actions.report']._render_qweb_html('jakh_health.health_pdf', run.ids)
            self.assertEqual(b'>C1<' in html, user != self.admin)

    def test_start_from_list(self):
        runs = self.env['jakh.health.run'].with_user(self.manager)
        action = call_kw(runs, 'action_request_run', [[]], {})
        queued = runs.browse(action['res_id'])
        self.assertEqual(queued.state, 'queued')
        self.assertEqual(queued.company_id, self.company)
        self.assertEqual(call_kw(runs, 'action_request_run', [queued.ids], {})['res_id'], queued.id)
        with self.assertRaises(AccessError):
            call_kw(runs.with_user(self.auditor), 'action_request_run', [[]], {})

    def test_catalogue(self):
        for user in (self.manager, self.plain, self.admin, self.auditor):
            hub = self.env['jakh.report.catalogue'].with_user(user).get_catalogue()
            codes = {entry['code'] for section in hub for entry in section['entries']}
            self.assertEqual('Z10' in codes, user != self.plain, user.login)

    def test_pdf(self):
        from odoo.addons.jakh_operations.models.pdf_renderer import _backend_available
        if not _backend_available():
            self.skipTest('PDF service or Chromium required')
        run = self.sample()
        printer = run.env['ir.actions.report'].with_context(force_report_rendering=True)
        data, kind = printer._render_qweb_pdf('jakh_health.health_pdf', run.ids)
        self.assertEqual(kind, 'pdf')
        self.assertTrue(data.startswith(b'%PDF'))
        with self.assertRaises(AccessError):
            printer.with_user(self.other_manager)._render_qweb_pdf('jakh_health.health_pdf', run.ids)
