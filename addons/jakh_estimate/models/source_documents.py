"""Page-referenced PDF evidence beside the existing reviewed BOQ intake.

Extraction is a reading aid, never an approval or a guessed contract/budget.
Every submitted workbook still passes the existing mapping and reconciliation.
"""
import hashlib
import io
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from pypdf import PdfReader
from odoo.addons.jakh_core.workflow import has_server_defaults
from .estimate import FINANCIAL

GENERATED = {'source_sha256', 'page_count', 'extracted_text'}


class BoqSourceDocument(models.Model):
    _name = 'jakh.boq.source.document'
    _description = 'BOQ source document evidence'
    _check_company_auto = True

    batch_id = fields.Many2one('jakh.boq.import.batch', string='BOQ intake', required=True, ondelete='cascade', check_company=True)
    company_id = fields.Many2one(related='batch_id.company_id', string='Company', store=True)
    filename = fields.Char(required=True)
    upload = fields.Binary(string='Source PDF', required=True, attachment=True)
    purpose = fields.Char(string='Scope or mapping question', required=True,
        help='Identify what this document supports or what must be resolved before the BOQ is reviewed.')
    source_sha256 = fields.Char(string='Source SHA-256', readonly=True, copy=False)
    page_count = fields.Integer(string='Pages', readonly=True, copy=False)
    extracted_text = fields.Text(string='Page-referenced text', readonly=True, copy=False, groups=FINANCIAL)

    def _editable(self):
        for row in self:
            row.batch_id._locked()
            if row.batch_id.state != 'draft':
                raise UserError(self.env._('Reset the intake preview before changing source documents.'))

    @api.model_create_multi
    def create(self, values_list):
        if has_server_defaults(self.env, GENERATED) or any(set(v) & GENERATED for v in values_list):
            raise AccessError(self.env._('Generate source excerpts from the uploaded document.'))
        for value in values_list:
            batch = self.env['jakh.boq.import.batch'].browse(value.get('batch_id')).exists()
            if not batch:
                raise UserError(self.env._('Choose a saved BOQ intake before attaching evidence.'))
            batch._locked()
            if batch.state != 'draft':
                raise UserError(self.env._('Attach source documents to a draft intake.'))
        return super().create(values_list)

    def write(self, values):
        if set(values) & (GENERATED | {'batch_id'}):
            raise AccessError(self.env._('Source identity and generated excerpts cannot be reassigned.'))
        self._editable()
        if set(values) & {'upload', 'filename'}:
            super().write({'source_sha256': False, 'page_count': 0, 'extracted_text': False})
        return super().write(values)

    def unlink(self):
        self._editable()
        return super().unlink()

    def action_extract_text(self):
        self.ensure_one(); self.check_access('write'); self._editable()
        data = self.upload.content
        if not (self.filename or '').lower().endswith('.pdf') or not data.startswith(b'%PDF-') or len(data) > 20 * 1024 * 1024:
            raise UserError(self.env._('Use a PDF document no larger than 20 MiB.'))
        try:
            reader = PdfReader(io.BytesIO(data), strict=False)
            if reader.is_encrypted or not 1 <= len(reader.pages) <= 60:
                raise ValueError('bounded unlocked PDF required')
            pages = []
            remaining = 50000
            has_text = False
            for number, page in enumerate(reader.pages, 1):
                text = (page.extract_text() or '').strip()
                has_text = has_text or bool(text)
                if len(text) > remaining:
                    raise ValueError('source excerpt limit')
                remaining -= len(text)
                pages.append(self.env._('Page %(page)s\n%(text)s', page=number, text=text))
            if not has_text:
                raise ValueError('no text layer')
        except Exception as error:
            if isinstance(error, (AccessError, UserError)):
                raise
            raise UserError(self.env._('This PDF cannot provide a bounded text excerpt. Use an unlocked PDF with a text layer, at most 60 pages and 50,000 characters. Scanned documents need a reviewed transcription.')) from None
        super().write({'source_sha256': hashlib.sha256(data).hexdigest(),
                       'page_count': len(reader.pages), 'extracted_text': '\n\n'.join(pages)})
        return True


class SourceDocumentIntake(models.Model):
    _inherit = 'jakh.boq.import.batch'
    source_document_ids = fields.One2many('jakh.boq.source.document', 'batch_id', string='Supporting PDF evidence')

    def _input_fingerprint(self):
        original = super()._input_fingerprint()
        if not self.source_document_ids:
            return original  # Preserve fingerprints of previously reviewed workbook-only intakes.
        rows = [(doc.id, hashlib.sha256(doc.upload.content).hexdigest(), doc.purpose or '')
                for doc in self.source_document_ids.sorted('id')]
        return hashlib.sha256((original + repr(rows)).encode()).hexdigest()
