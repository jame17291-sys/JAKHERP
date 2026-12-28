import io
import re
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlencode

from odoo.exceptions import AccessError
from odoo.http.stream import content_disposition
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools.pdf import PdfReader

from ..models.pdf_renderer import (ENGINE, FONT_FALLBACK, NATIVE_MARGIN_CSS, PHONE_PREVIEW_CSS, _backend_available,
                                   _chromium_binary, _native_pdf_bytes, _offline_documents, _offline_stylesheet,
                                   _paper_spec, _pdf_service, _render_chromium_documents, _render_once_more,
                                   _render_service_documents)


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

    def test_every_pdf_prints_through_the_sandboxed_browser_when_wkhtmltopdf_is_missing(self):
        """1 December 2026: quotations from CRM and the customer portal failed with
        "Unable to find the pdf engine" because only governed reports had an engine."""
        engine = self.env['ir.actions.report']
        report = self.env.ref('jakh_operations.report_construction_control')
        invoice = self.env.ref('account.account_invoices')
        quotation = self.env.ref('sale.action_report_saleorder')
        from odoo.addons.base_report_wkhtmltox.models.ir_actions_report import IrActionsReport as NativeEngine
        browser = patch('odoo.addons.jakh_operations.models.pdf_renderer._chromium_binary', return_value='/approved/chromium')
        with patch.object(NativeEngine, 'get_pdf_engine_state', return_value='install'), browser:
            for printed in (report, invoice, quotation):
                self.assertEqual(engine._get_pdf_engine(printed), ENGINE, printed.report_name)
            # The web client's global status: Print downloads a PDF instead of the HTML preview.
            self.assertEqual(engine._get_pdf_engine(), ENGINE)
            self.assertEqual(engine.get_pdf_engine_state(engine._get_pdf_engine()), 'ok')
            with self.assertRaises(AccessError):
                engine._run_pdf_engine_without_processing(ENGINE, ['<html/>'], 'jakh_operations.report_construction_control')
        with patch.object(NativeEngine, 'get_pdf_engine_state', return_value='ok'), browser:
            self.assertEqual(engine._get_pdf_engine(invoice), 'wkhtmltopdf', 'an installed wkhtmltopdf is kept')
        with patch.object(NativeEngine, 'get_pdf_engine_state', return_value='install'), \
                patch('odoo.addons.jakh_operations.models.pdf_renderer._chromium_binary', return_value=None), \
                patch.dict('os.environ', {'JAKH_PDF_SERVICE_URL': ''}):
            self.assertEqual(engine._get_pdf_engine(quotation), 'wkhtmltopdf', 'no browser: the native message stays')

    def test_native_report_stylesheet_is_made_resource_free(self):
        css = _offline_stylesheet('''@import url("https://outside.invalid/a.css");
            @font-face { font-family: Lato; src: url(/web/static/fonts/lato.woff2) format("woff2"); }
            /* url(https://outside.invalid/comment) */
            .a { color: #123456; background: url(https://outside.invalid/x.png); }
            .b { background-image: url("data:image/svg+xml;charset=utf8,%3csvg%3e"); }
            .c { background: u\\72l(https://outside.invalid/escaped); content: "\\f00c"; }
            .d { font-family: Lato; } .e { font-family: Roboto, sans-serif; } .f { font-family: 'Tajawal' !important; }''')
        self.assertNotIn('outside.invalid', css)
        self.assertNotIn('@import', css); self.assertNotIn('@font-face', css); self.assertNotIn('\\', css)
        self.assertIn('color: #123456', css)
        self.assertIn('data:image/svg+xml', css)
        self.assertIn('font-family: Lato,%s' % FONT_FALLBACK, css)
        self.assertIn('font-family: Roboto, sans-serif;', css, 'an existing generic family is left alone')
        self.assertIn("font-family: 'Tajawal',%s!important" % FONT_FALLBACK, css)

    def test_native_documents_take_direction_from_the_record_language(self):
        calls = []

        def stylesheet(rtl):
            calls.append(rtl)
            return '.o_main_table { color: #010203; }'
        source = '''<html lang="en-US"><head><link rel="stylesheet" href="/web/assets/abc1234/web.report_assets_common.min.css"/></head>
            <body><main><div class="header"><address>Synthetic company</address></div>
            <div class="article" data-oe-model="sale.order" data-oe-id="7" data-oe-lang="en_US"><h2>Quotation</h2>
            <span dir="rtl">عميل تجريبي</span><table class="o_main_table"><tr><td>Service</td></tr></table></div>
            <div class="footer">Footer <span class="page"/> / <span class="topage"/></div>
            <div class="header"><address>Synthetic company</address></div>
            <div class="article" data-oe-model="sale.order" data-oe-id="8" data-oe-lang="ar_001"><h2>عرض سعر</h2></div>
            <div class="footer">تذييل</div></main></body></html>'''
        paper = _paper_spec(SimpleNamespace(format='A4', orientation='Portrait', page_width=0, page_height=0,
            margin_top=52, margin_bottom=32, margin_left=11, margin_right=11))
        documents, ids = _offline_documents(source, paper, native={'stylesheet': stylesheet, 'rtl_languages': {'ar_001'}})
        self.assertEqual(ids, [7, 8])
        english, arabic = (document.decode() for document in documents)
        self.assertIn('dir="ltr"', english, 'an Arabic customer name keeps an English quotation left-to-right')
        self.assertIn('dir="rtl"', arabic)
        self.assertEqual(calls, [False, True])
        self.assertIn('.o_main_table { color: #010203; }', english)
        self.assertNotIn('font:11px Arial', english, 'native documents keep their own report styles')
        self.assertIn(NATIVE_MARGIN_CSS, english, 'the margin header/footer get their letterhead styles')
        self.assertNotIn('/web/assets/', english)
        governed, _ids = _offline_documents(source, paper)
        self.assertIn('font:11px Arial', governed[0].decode(), 'governed JAKH reports are unchanged')
        many = '<html><body>%s</body></html>' % ''.join(
            '<div class="article" data-oe-id="%s" data-oe-lang="en_US">%s</div>' % (n, n) for n in range(1, 31))
        self.assertEqual(len(_offline_documents(many, paper, native={'stylesheet': stylesheet, 'rtl_languages': set()})[0]), 30)
        with self.assertRaises(ValueError):
            _offline_documents(many, paper)

    def test_merged_native_pdf_marks_each_record_like_wkhtmltopdf(self):
        from reportlab.pdfgen import canvas

        def pdf(pages):
            output = io.BytesIO(); drawing = canvas.Canvas(output)
            for page in range(pages):
                drawing.drawString(72, 720, 'Synthetic page %s' % page); drawing.showPage()
            drawing.save()
            return output.getvalue()
        reader = PdfReader(io.BytesIO(_native_pdf_bytes([pdf(2), pdf(1), pdf(3)])), strict=False)
        self.assertEqual(len(reader.pages), 6)
        root = reader.trailer['/Root']
        node, starts = root['/Outlines']['/First'], []
        while True:  # exactly how the native engine finds each record's first page
            starts.append(root['/Dests'][node['/Dest']][0])
            if '/Next' not in node:
                break
            node = node['/Next']
        self.assertEqual(starts, [0, 2, 3])
        single = PdfReader(io.BytesIO(_native_pdf_bytes([pdf(2)])), strict=False)
        self.assertNotIn('/Outlines', single.trailer['/Root'])

    def test_quotation_and_invoice_print_through_the_sandboxed_browser(self):
        if not _backend_available():
            self.skipTest('Neither the PDF service nor an approved Chromium binary is configured on this test host.')
        partner = self.env['res.partner'].create({'name': 'Synthetic Quote Client'})
        product = self.env['product.product'].create({'name': 'Synthetic repainting', 'type': 'service', 'list_price': 4000})
        description = ('Service flat needs full repainting of all walls and ceilings, two coats, with surface '
                       'preparation and protection of floors')
        orders = self.env['sale.order'].create([{'partner_id': partner.id, 'order_line': [(0, 0, {
            'product_id': product.id, 'name': description, 'product_uom_qty': quantity, 'price_unit': 4000})]}
            for quantity in (10, 3)])
        orders[1].write({'order_line': [(0, 0, {'product_id': product.id, 'name': 'Extra line %s' % line,
                                               'product_uom_qty': 1, 'price_unit': 10}) for line in range(60)]})
        printer = self.env['ir.actions.report'].with_context(force_report_rendering=True)
        data, output_format = printer._render_qweb_pdf('sale.action_report_saleorder', orders[0].ids)
        self.assertEqual(output_format, 'pdf'); self.assertTrue(data.startswith(b'%PDF-'))
        text = ' '.join(PdfReader(io.BytesIO(data), strict=False).pages[0].extract_text().split())
        self.assertIn(orders[0].name, text)
        self.assertIn('two coats', text, 'the description is printed in words, not one letter per line')
        self.assertIn('40,000.00', text)
        # Two records, one of several pages: the engine splits them back into one PDF each.
        streams = printer._render_qweb_pdf_prepare_streams('sale.action_report_saleorder', {}, res_ids=orders.ids)
        self.assertEqual(set(streams), set(orders.ids))
        self.assertGreater(len(PdfReader(streams[orders[1].id]['stream'], strict=False).pages), 1)
        orders[0].action_confirm()
        invoice = orders[0]._create_invoices()
        invoice.action_post()
        data, _format = printer._render_qweb_pdf('account.account_invoices', invoice.ids)
        # PDF text extraction may insert spaces between adjacent glyph runs at slashes.
        text = PdfReader(io.BytesIO(data), strict=False).pages[0].extract_text()
        # PDF extraction can emit Arabic presentation forms in visual order.
        # Require the same prefix and the complete unchanged numeric sequence.
        import unicodedata
        text = re.sub(r'[ \t]*/[ \t]*', '/', unicodedata.normalize('NFKC', text))
        identifier = unicodedata.normalize('NFKC', invoice.name)
        expected = [identifier]
        prefix, _, suffix = identifier.partition('/')
        if re.fullmatch(r'\d+/\d+', suffix) and any(unicodedata.bidirectional(c) == 'AL' for c in prefix):
            expected.append(suffix + '/' + prefix)
        self.assertRegex(text, r'(?<![\w/])(?:' + '|'.join(map(re.escape, expected)) + r')(?![\w/])')

    def test_phone_preview_scrolls_the_line_table_instead_of_breaking_words(self):
        order = self.env['sale.order'].create({'partner_id': self.env['res.partner'].create({'name': 'Synthetic preview'}).id})
        printer = self.env['ir.actions.report']
        preview = str(printer._render_qweb_html('sale.action_report_saleorder', order.ids)[0])
        self.assertIn(PHONE_PREVIEW_CSS, preview)
        self.assertLess(preview.index(PHONE_PREVIEW_CSS), preview.index('</head>'))
        self.assertIn('@media screen', PHONE_PREVIEW_CSS, 'printing is never affected')
        for_pdf = str(printer._render_qweb_html('sale.action_report_saleorder', order.ids, data={'report_type': 'pdf'})[0])
        self.assertNotIn(PHONE_PREVIEW_CSS, for_pdf)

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
        # Text extraction may insert repeated spaces or a line break between words.
        page_text = PdfReader(io.BytesIO(data), strict=False).pages[0].extract_text()
        self.assertIn('Synthetic PDF project', ' '.join(page_text.split()))
        self.authenticate(manager.login, manager.login)
        query = urlencode({'context': '{"force_report_rendering": true}'})
        pdf = self.url_open(f'/report/pdf/jakh_operations.construction_control_document/{report.id}?{query}')
        self.assertEqual(pdf.status_code, 200)
        self.assertTrue(pdf.content.startswith(b'%PDF-'))
        self.assertEqual(pdf.headers['Content-Disposition'],
                         content_disposition(f'JAKH-BOQ-building-cost-{project.id}-{report.as_of_date}.pdf'))
        with self.assertRaises(AccessError):
            printer.with_user(technical)._render_qweb_pdf('jakh_operations.report_construction_control', report.ids)
