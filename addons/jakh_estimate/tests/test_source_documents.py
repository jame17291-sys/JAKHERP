import hashlib
import io
from reportlab.pdfgen import canvas
from odoo.exceptions import AccessError, UserError
from odoo.tools.binary import BinaryBytes
from .test_boq_intake import TestReviewedBoqIntake


class TestBoqSourceDocuments(TestReviewedBoqIntake):
    def document(self, batch):
        stream = io.BytesIO()
        pdf = canvas.Canvas(stream)
        pdf.drawString(40, 700, 'Foundation scope: 12 cubic metres')
        pdf.showPage(); pdf.drawString(40, 700, 'Retention terms require contract review')
        pdf.save()
        return self.env['jakh.boq.source.document'].with_user(self.manager).create({
            'batch_id': batch.id, 'filename': 'scope.pdf', 'upload': BinaryBytes(stream.getvalue()),
            'purpose': 'Review foundation scope and retention clauses'})

    def test_extraction_preserves_pages_and_does_not_create_estimate_lines(self):
        batch = self._batch()
        doc = self.document(batch)
        doc.action_extract_text()
        self.assertEqual(doc.page_count, 2)
        self.assertIn(('الصفحة 1' if self.env.lang == 'ar_001' else 'Page 1'), doc.extracted_text)
        self.assertIn(('الصفحة 2' if self.env.lang == 'ar_001' else 'Page 2'), doc.extracted_text)
        self.assertIn('Foundation scope', doc.extracted_text)
        self.assertEqual(doc.source_sha256, hashlib.sha256(doc.upload.content).hexdigest())
        self.assertEqual(batch.state, 'draft')
        self.assertFalse(batch.estimate_id.line_ids)

    def test_documents_change_review_fingerprint_and_freeze_with_preview(self):
        batch = self._batch()
        self._file(batch, [self._row()], expected_direct_total=20)
        before = batch._input_fingerprint()
        doc = self.document(batch)
        self.assertNotEqual(before, batch._input_fingerprint())
        doc.action_extract_text()
        batch.action_preview()
        with self.assertRaises(UserError):
            doc.write({'purpose': 'Altered scope'})
        with self.assertRaises(UserError):
            doc.unlink()

    def test_generated_excerpt_and_hash_cannot_be_spoofed(self):
        doc = self.document(self._batch())
        with self.assertRaises(AccessError):
            doc.write({'source_sha256': 'fake', 'extracted_text': 'Invented quantities'})
        with self.assertRaises(AccessError):
            doc.with_user(self.technical).action_extract_text()

    def test_invalid_pdf_is_rejected_without_generated_evidence(self):
        doc = self.document(self._batch())
        doc.write({'upload': BinaryBytes(b'%PDF-not-a-document')})
        with self.assertRaises(UserError):
            doc.action_extract_text()
        self.assertFalse(doc.source_sha256)
