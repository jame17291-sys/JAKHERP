import io
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlencode

from odoo.exceptions import AccessError
from odoo.http.stream import content_disposition
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools.pdf import PdfReader

from ..models.pdf_renderer import (ENGINE, _chromium_binary, _offline_documents, _paper_spec, _pdf_service,
                                   _render_chromium_documents, _render_once_more, _render_service_documents)


@tagged('post_install', '-at_install', 'jakh')
class TestJakhOfflinePdf(HttpCase):
    def _paper(self):
        return _paper_spec(SimpleNamespace(format='A4', orientation='Landscape', page_width=0, page_height=0,
            margin_top=32, margin_bottom=20, margin_left=8, margin_right=8))

    def test_a_transient_failure_is_tried_once_more_and_bad_documents_are_not(self):
        calls = []

        def flaky():
            calls.append(len(calls))
            if len(calls) == 1:
                raise OSError('browser did not start')
            return b'%PDF-1.7'

        def refused():
            calls.append(len(calls))
            raise ValueError('document-size')
        with patch('odoo.addons.jakh_operations.models.pdf_renderer.time.sleep'):
            self.assertEqual(_render_once_more(flaky), b'%PDF-1.7')
            self.assertEqual(len(calls), 2)
            calls.clear()
            with self.assertRaises(ValueError):
                _render_once_more(refused)
            self.assertEqual(len(calls), 1, 'a malformed document is not retried')
            calls.clear()
            with self.assertRaises(OSError):
                _render_once_more(lambda: calls.append(1) or (_ for _ in ()).throw(OSError('still down')))
            self.assertEqual(len(calls), 2, 'only once more')

    def test_external_resources_and_scripts_are_blocked_with_private_inline_html(self):
        source = '''<html><head><link href="https://outside.invalid/style.css"/><script>alert(1)</script></head><body>
            <div class="header">JAKH company</div><div class="article" data-oe-id="42"><div dir="rtl" class="page">
            <h2 onclick="steal()">التقرير</h2><img src="https://outside.invalid/image"/><img src="file:///private/example"/>
            <iframe src="https://outside.invalid/"/><table><tr><td>275</td></tr></table></div></div><div class="footer">Approved company footer</div></body></html>'''
        documents, ids = _offline_documents(source, self._paper())
        self.assertEqual(ids, [42]); self.assertEqual(len(documents), 1)
        result = documents[0].decode()
        self.assertNotIn('outside.invalid', result)
        self.assertNotIn('file:///private', result)
        self.assertNotIn('<script', result); self.assertNotIn('onclick', result)
        self.assertIn('Content-Security-Policy', result)
        self.assertIn("connect-src 'none'", result)
        self.assertIn('dir="rtl"', result)
        self.assertIn('size:297mm 210mm', result)

    def test_only_jakh_reports_select_fallback_and_invoice_engine_is_unchanged(self):
        engine = self.env['ir.actions.report']
        report = self.env.ref('jakh_operations.report_construction_control')
        from odoo.addons.base_report_wkhtmltox.models.ir_actions_report import IrActionsReport as NativeEngine
        with patch.object(NativeEngine, 'get_pdf_engine_state', return_value='install'), patch('odoo.addons.jakh_operations.models.pdf_renderer._chromium_binary', return_value='/approved/chromium'):
            self.assertEqual(engine._get_pdf_engine(report), ENGINE)
            invoice = self.env.ref('account.account_invoices')
            self.assertNotEqual(engine._get_pdf_engine(invoice), ENGINE)
            with self.assertRaises(AccessError):
                engine._run_pdf_engine(ENGINE, '<html/>', 'account.account_invoices')

    def test_static_bilingual_real_browser_produces_valid_landscape_pdf(self):
        binary = _chromium_binary()
        if not binary:
            self.skipTest('Approved Chromium binary is not installed on this test host.')
        source = '''<html><body><div class="header"><b>JAKH ERP</b> - Synthetic company</div>
            <div class="article"><div class="page" dir="rtl"><h2>تقرير المشروع</h2>
            <p>العملة: SAR | Project cost report</p><table><thead><tr><th>البند</th><th>التكلفة</th></tr></thead>
            <tbody><tr><td>أعمال الخرسانة</td><td>275.00 SAR</td></tr></tbody></table></div></div>
            <div class="footer">Synthetic company footer | تقرير تجريبي</div></body></html>'''
        documents, _ids = _offline_documents(source, self._paper())
        data = _render_chromium_documents(documents, binary)
        self.assertTrue(data.startswith(b'%PDF-'))
        reader = PdfReader(io.BytesIO(data), strict=False)
        self.assertEqual(len(reader.pages), 1)
        self.assertGreater(float(reader.pages[0].mediabox.width), float(reader.pages[0].mediabox.height))
        self.assertIn('275', reader.pages[0].extract_text())
        self.assertIn('JAKH ERP', reader.pages[0].extract_text())
        self.assertIn('Synthetic company footer', reader.pages[0].extract_text())
        self.assertEqual(reader.metadata.get('/Creator'), 'JAKH ERP')

    def test_service_mode_renders_through_the_separate_pdf_service(self):
        """Production path: the ERP posts sanitised documents to pdf_service.py and validates the PDFs."""
        binary = _chromium_binary()
        if not binary:
            self.skipTest('Approved Chromium binary is not installed on this test host.')
        import importlib.util, os, sys, tempfile, threading
        from http.server import ThreadingHTTPServer
        folder = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        sys.path.insert(0, folder)
        spec = importlib.util.spec_from_file_location('jakh_pdf_service_native', os.path.join(folder, 'pdf_service.py'))
        service = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(service)
        token = 's' * 48
        server = ThreadingHTTPServer(('127.0.0.1', 0), service.make_handler(token, binary, threading.BoundedSemaphore(2)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with tempfile.NamedTemporaryFile('w', suffix='.token') as token_file:
            token_file.write(token); token_file.flush()
            environment = {'JAKH_PDF_SERVICE_URL': 'http://127.0.0.1:%s/render' % server.server_address[1],
                           'JAKH_PDF_SERVICE_TOKEN_FILE': token_file.name}
            with patch.dict(os.environ, environment):
                configured = _pdf_service()
                self.assertEqual(configured, (environment['JAKH_PDF_SERVICE_URL'], token))
                source = '''<html><body><div class="article"><div class="page" dir="rtl"><h2>تقرير الخدمة</h2>
                    <p>Service mode 4321</p></div></div><div class="footer">Synthetic service footer</div></body></html>'''
                documents, _ids = _offline_documents(source, self._paper())
                data = _render_service_documents(documents, configured)
                reader = PdfReader(io.BytesIO(data), strict=False)
                self.assertIn('4321', reader.pages[0].extract_text())
                self.assertEqual(reader.metadata.get('/Creator'), 'JAKH ERP')
                with self.assertRaises(Exception):
                    _render_service_documents(documents, (configured[0], 'x' * 40))  # wrong token: 403
            with patch.dict(os.environ, {'JAKH_PDF_SERVICE_URL': 'https://outside.invalid/render',
                                         'JAKH_PDF_SERVICE_TOKEN_FILE': token_file.name}), self.assertRaises(ValueError):
                _pdf_service()  # only plain HTTP on the private network, to /render

    def test_native_qweb_report_keeps_source_access_and_prints_actual_pdf(self):
        if not _chromium_binary():
            self.skipTest('Approved Chromium binary is not installed on this test host.')
        manager = new_test_user(self.env, login='jakh.pdf.manager', groups='jakh_core.group_manager')
        technical = new_test_user(self.env, login='jakh.pdf.technical', groups='jakh_core.group_technical')
        financial = self.env.ref('jakh_core.group_financial')
        self.assertNotIn(financial, manager.group_ids)
        self.assertIn(financial, manager.all_group_ids)
        project = self.env['project.project'].with_user(manager).create({'name': 'Synthetic PDF project',
            'company_id': self.env.company.id, 'user_id': manager.id, 'privacy_visibility': 'employees'})
        report = self.env['jakh.construction.report'].with_user(manager).create({'project_id': project.id})
        if self.env['ir.actions.report']._get_pdf_engine(self.env.ref('jakh_operations.report_construction_control')) == ENGINE:
            action = self.env.ref('jakh_operations.report_construction_control').with_user(manager).report_action(report)
            self.assertEqual(action['type'], 'ir.actions.act_url')
            self.assertIn('/report/pdf/jakh_operations.construction_control_document/', action['url'])
        printer = self.env['ir.actions.report'].with_user(manager).with_context(force_report_rendering=True)
        data, output_format = printer._render_qweb_pdf('jakh_operations.report_construction_control', report.ids)
        self.assertEqual(output_format, 'pdf'); self.assertTrue(data.startswith(b'%PDF-'))
        self.assertIn('Synthetic PDF project', PdfReader(io.BytesIO(data), strict=False).pages[0].extract_text())
        self.authenticate(manager.login, manager.login)
        query = urlencode({'context': '{"force_report_rendering": true}'})
        pdf = self.url_open(f'/report/pdf/jakh_operations.construction_control_document/{report.id}?{query}')
        self.assertEqual(pdf.status_code, 200)
        self.assertTrue(pdf.content.startswith(b'%PDF-'))
        self.assertEqual(pdf.headers['Content-Disposition'],
                         content_disposition(f'JAKH-BOQ-building-cost-{project.id}-{report.as_of_date}.pdf'))
        with self.assertRaises(AccessError):
            printer.with_user(technical)._render_qweb_pdf('jakh_operations.report_construction_control', report.ids)
