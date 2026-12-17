"""Exercise the authenticated PDF download of each construction form."""
import io
import json
import os
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlencode

from odoo.http.stream import content_disposition
from odoo.tools.pdf import PdfReader
from odoo.addons.jakh_operations.models.pdf_renderer import _backend_available


def assert_construction_pdf(test, record, form, user, english, arabic, evidence, reference=None):
    action = getattr(record.with_user(user), 'action_print_' + form)()
    report_name = 'jakh_portal.construction_' + form + '_document'
    if action['type'] == 'ir.actions.act_url':
        test.assertIn('/report/pdf/' + report_name + '/', action['url'])
    else:
        test.assertEqual(action['report_name'], report_name)
    test.authenticate(user.login, user.login)
    html = test.url_open('/report/html/%s/%s' % (report_name, record.id))
    test.assertEqual(html.status_code, 200)
    reference = reference or record.name
    for expected in (english, arabic, evidence, reference):
        test.assertIn(expected, html.text)
    if not _backend_available():
        test.fail('The isolated construction PDF tests require the JAKH PDF renderer.')
    query = urlencode({'context': json.dumps({'force_report_rendering': True, 'lang': 'en_US', 'tz': 'Asia/Dubai'})})
    pdf = test.url_open('/report/pdf/%s/%s?%s' % (report_name, record.id, query), timeout=75)
    test.assertEqual(pdf.status_code, 200)
    test.assertTrue(pdf.headers['Content-Type'].startswith('application/pdf'))
    test.assertEqual(pdf.headers['Content-Disposition'], content_disposition(reference + '.pdf'))
    test.assertTrue(pdf.content.startswith(b'%PDF-'))
    pages = PdfReader(io.BytesIO(pdf.content)).pages
    content = '\n'.join(page.extract_text() for page in pages)
    # Chromium may emit extra spaces between positioned glyphs.
    # Keep the word sequence, punctuation and case significant.
    def pdf_words(value):
        return ' '.join(unicodedata.normalize('NFC', value).split())

    test.assertIn(pdf_words(english), pdf_words(content))
    if form == 'mir':
        # A serial can be split at a hyphen by Chromium's positioned text.
        # Match the whole identifier so ML-SERIAL-1 cannot match ML-SERIAL-10.
        serial = r'\s*-\s*'.join(re.escape(part) for part in evidence.split('-'))
        test.assertRegex(content, rf'(?<![\w-]){serial}(?![\w-])')
    else:
        test.assertIn(pdf_words(evidence), pdf_words(content))
    output = os.environ.get('JAKH_CONSTRUCTION_PDF_TEST_OUTPUT')
    if output:
        (Path(output) / (form + '.pdf')).write_bytes(pdf.content)
