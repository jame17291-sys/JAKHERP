import io

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools import BinaryBytes

from .common import PDF, SteelBatchCase


@tagged('post_install', '-at_install', 'jakh')
class TestCertificates(SteelBatchCase):
    def test_a_finished_lot_waits_for_its_certificate(self):
        self.make_beams()
        self.assertEqual(self.steel_heat.certificate_state, 'missing')
        self.assertIn(self.steel_heat, self.env['stock.lot'].search([('certificate_state', '=', 'missing')]))
        self.assertEqual(self.release.certificate_missing, 'HEAT-7')
        with self.assertRaisesRegex(UserError, 'HEAT-7'), self.cr.savepoint():
            self.decide(self.beams, 'pass', 'QC-1')
        found = self.certificate(lot_ids=[Command.clear()])
        self.refuse(found.with_user(self.store).action_accept, AccessError)
        self.refuse(found.with_user(self.quality).action_accept, UserError)  # It covers no lot yet.
        found.action_find_lots()
        self.assertEqual((found.lot_ids, self.steel_heat.certificate_state), (self.steel_heat, 'new'))
        self.refuse(lambda: self.decide(self.beams, 'pass', 'QC-1'), UserError)
        found.with_user(self.quality).action_accept()
        self.decide(self.beams, 'pass', 'QC-1')
        self.assertEqual((self.release.certificate_count, self.release.certificate_missing), (1, False))
        self.assertEqual(self.env['jakh.steel.certificate'].search(self.beams.action_certificates()['domain']), found)
        self.refuse(lambda: found.write({'heats': 'HEAT-8'}), UserError)
        self.refuse(lambda: found.write({'state': 'new'}), AccessError)
        self.refuse(found.unlink, UserError)
        found.with_user(self.quality).action_reopen()
        found.write({'heats': 'HEAT-7, HEAT-8'})

    def test_other_materials_need_none(self):
        self.section.needs_certificate = False
        self.make_beams()
        self.decide(self.beams, 'pass', 'QC-1')
        self.assertFalse(self.steel_heat.certificate_state)
        self.refuse(self.release.action_certificate_pack, UserError)

    def test_one_pdf_for_the_client(self):
        self.make_beams()
        picture = io.BytesIO()
        from PIL import Image
        Image.new('RGB', (30, 30), 'white').save(picture, 'PNG')
        self.accepted()
        self.accepted(name='MC-2', file=BinaryBytes(picture.getvalue()), filename='mc.png')
        html = self.env['ir.actions.report']._render_qweb_html('jakh_steel.certificate_cover', self.release.ids)[0].decode()
        for word in ('BEAMS-1', 'HEAT-7', 'MC-1', 'MC-2'):
            self.assertIn(word, html)
        self.assertNotIn('Not finished yet', html)
        self.assertIn('/jakh/steel/certificates/%s' % self.release.id, self.release.action_certificate_pack()['url'])
        report = type(self.env['ir.actions.report'])
        self.patch(report, '_render_qweb_pdf', lambda *_args, **_values: (PDF, 'pdf'))
        from odoo.tools.pdf import PdfFileReader
        self.assertEqual(len(PdfFileReader(io.BytesIO(self.release._certificate_pdf())).pages), 3)

    def test_damaged_and_locked_files(self):
        from odoo.tools.pdf import PdfFileReader, PdfFileWriter

        def locked(password):
            writer, raw = PdfFileWriter(), io.BytesIO()
            writer.append_pages_from_reader(PdfFileReader(io.BytesIO(PDF)))
            writer.encrypt(password, 'owner')
            writer.write(raw)
            return raw.getvalue()
        for raw in (b'not a certificate', b'%PDF-1.4 cut off', locked('secret')):
            self.refuse(lambda raw=raw: self.certificate(file=BinaryBytes(raw)), UserError)
        # Only its editing is locked, so the client still gets its pages.
        self.assertFalse(PdfFileReader(io.BytesIO(self.certificate(file=BinaryBytes(locked('')))._as_pdf())).is_encrypted)
