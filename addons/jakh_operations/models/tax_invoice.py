"""Posted customer invoices print as the final tax invoice (demo test of 18 December 2026, finding 1).

Native Odoo shows a posted customer invoice as "Proforma Invoice" in the portal preview and in its fallback
PDF until the official PDF has been generated through Send & Print. A posted invoice has already been issued,
so in JAKH the preview and the fallback PDF render the final document: "Tax Invoice" with the seller TRN on the
UAE layout. Draft and cancelled invoices keep their draft or cancelled titles.
"""
from odoo import models
from odoo.exceptions import UserError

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

    def action_reload_imported_data(self):
        """Reset only inside the importer's decoder transaction, after its initial commit."""
        self.ensure_one()
        self.check_access('write')
        error = self.env._("Couldn't reload data.")
        if self.state != 'draft' or not self.import_source_attachment_id:
            raise UserError(error)
        move = self.with_context(skip_is_manually_modified=True)
        files = move._to_files_data(move.import_source_attachment_id)
        files.extend(move._unwrap_attachments(files))
        groups = move._group_files_data_into_groups_of_mixed_types(files)
        if not groups or not groups[0]:
            raise UserError(error)
        selected = move._get_selected_import_file_data(groups[0])
        info = selected['decoder_info']
        if not info or not info.get('priority'):
            raise UserError(error)

        def reload_draft(record, data, new):
            with record.env.cr.savepoint():
                record._reset_fields_for_reload()
                reason = info['decoder'](record, data, new)
                if reason:
                    raise UserError(reason)

        # The importer reuses the selected file's cached decoder and handles postprocessing.
        selected['decoder_info'] = dict(info, decoder=reload_draft)
        if not move._extend_with_attachments(groups[0]):
            raise UserError(error)
