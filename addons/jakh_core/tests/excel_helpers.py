"""Shared steps for the Excel template and import tests (no test cases here)."""
import io

from openpyxl import load_workbook

from odoo.tools.binary import BinaryBytes


def download(transfer):
    """The workbook a person downloads from the Excel dialog, opened for editing."""
    action = transfer.action_download()
    attachment = transfer.env['ir.attachment'].sudo().browse(int(action['url'].split('/')[3].split('?')[0]))
    return load_workbook(io.BytesIO(attachment.raw))


def upload(transfer, book, filename='filled.xlsx'):
    stream = io.BytesIO()
    book.save(stream)
    transfer.write({'upload': BinaryBytes(stream.getvalue()), 'filename': filename})


def rows(sheet):
    """Data rows (from row 3) as lists of values."""
    return [[cell.value for cell in row] for row in sheet.iter_rows(min_row=3)]


def preview_and_import(transfer):
    transfer.action_preview()
    assert transfer.can_import, transfer.result
    transfer.reviewed = True
    transfer.action_import()
    return transfer.result
