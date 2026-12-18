"""Posted customer invoices print as the final tax invoice (demo test of 18 December 2026, finding 1).

Native Odoo shows a posted customer invoice as "Proforma Invoice" in the portal preview and in its fallback
PDF until the official PDF has been generated through Send & Print. A posted invoice has already been issued,
so in JAKH the preview and the fallback PDF render the final document: "Tax Invoice" with the seller TRN on the
UAE layout. Draft and cancelled invoices keep their draft or cancelled titles.
"""
from odoo import models

CUSTOMER_DOCUMENTS = ('out_invoice', 'out_refund')


def _issued(moves):
    moves = moves.exists()
    return bool(moves) and all(move.state == 'posted' and move.move_type in CUSTOMER_DOCUMENTS for move in moves)


class IrActionsReport(models.Model):
    _inherit = 'ir.actions.report'

    def _get_rendering_context(self, report, docids, data):
        data = super()._get_rendering_context(report, docids, data)
        if data.get('proforma') and report.model == 'account.move' and docids:
            if _issued(self.env['account.move'].browse(docids)):
                data['proforma'] = False
        return data


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _get_invoice_proforma_pdf_report_filename(self):
        self.ensure_one()
        if _issued(self):
            return self._get_invoice_report_filename()
        return super()._get_invoice_proforma_pdf_report_filename()
