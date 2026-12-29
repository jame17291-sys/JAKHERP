"""Billed quantities after a supplier's credit or debit note for the price alone (29 December 2026).

Such a note was counted as goods: a price credit made received goods look unbilled, and a price charge billed them
twice. The billed quantity is stored, so the lines that have a note are calculated again. No accounting entry, stock
value or project cost changes here.
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    notes = env['account.move.line'].search([('purchase_line_id', '!=', False), ('parent_state', '!=', 'cancel'),
                                             '|', ('move_type', '=', 'in_refund'), ('move_id.debit_origin_id', '!=', False)])
    lines = notes.purchase_line_id
    env.add_to_compute(lines._fields['qty_invoiced'], lines)
    lines._recompute_recordset(['qty_invoiced'])
