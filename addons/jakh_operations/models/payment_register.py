"""A bill is paid once (full test of 2 January 2027, no. 123).

Two payment windows open on the same bill, two people, or one Pay that the browser sent again, each recorded a payment: the window
keeps the amount it was opened with and never looked again. Now it remembers what was open on each bill when it was opened, and
compares that, with the bills locked, before it pays.
"""
import json

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import SQL


class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    # Filled when the window opens and sent back by the browser with Pay, which is when the record itself is created.
    jakh_open_then = fields.Char(string='Open when the window was opened')

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        if 'jakh_open_then' in fields_list and values.get('line_ids'):
            line_ids = [line_id for command in values['line_ids'] for line_id in (command[2] if command[0] == 6 else command[1:2])]
            values['jakh_open_then'] = self._jakh_open_now(self.env['account.move.line'].browse(line_ids))
        return values

    @api.model_create_multi
    def create(self, vals_list):
        windows = super().create(vals_list)
        for window in windows.filtered(lambda row: not row.jakh_open_then):
            window.jakh_open_then = self._jakh_open_now(window.line_ids)
        return windows

    @api.model
    def _jakh_open_now(self, lines):
        """What is open on ``lines`` now, with the payments of their bills that no bank entry shows yet."""
        return json.dumps({str(line.id): [
            str(line.amount_residual), str(line.amount_residual_currency),
            sorted(line.move_id.sudo().matched_payment_ids.filtered(lambda payment: payment.state not in ('canceled', 'rejected')).ids),
        ] for line in lines.sorted('id')})

    def _jakh_lock_bills(self):
        """A second payment of the same bill waits here for the first, then starts again and sees it: the row of each bill changes
        version, so PostgreSQL refuses the later of two transactions that run at the same time and Odoo repeats it."""
        lines, bills = self.line_ids, self.line_ids.move_id
        if not bills:
            return
        (lines | bills.line_ids).flush_recordset()
        bills.flush_recordset()
        self.env.cr.execute(SQL('SELECT id FROM account_move WHERE id IN %s ORDER BY id FOR UPDATE', tuple(bills.ids)))
        self.env.cr.execute(SQL('UPDATE account_move SET id = id WHERE id IN %s', tuple(bills.ids)))
        lines.invalidate_recordset(['amount_residual', 'amount_residual_currency', 'reconciled'])
        bills.invalidate_recordset(['matched_payment_ids', 'payment_state', 'amount_residual'])

    def _create_payments(self):
        self.ensure_one()
        self._jakh_lock_bills()
        then, now = json.loads(self.jakh_open_then or '{}'), json.loads(self._jakh_open_now(self.line_ids))
        changed = self.line_ids.filtered(lambda line: str(line.id) in then and then[str(line.id)] != now[str(line.id)])
        if changed:
            names = ', '.join(sorted({bill.name or bill.display_name for bill in changed.move_id}))
            if all(line.reconciled or line.move_id.payment_state in ('paid', 'in_payment') for line in changed):
                raise UserError(_('Already paid: %(bills)s. Nothing was paid again. Close this window and open the bill to see its payment.',
                                  bills=names))
            raise UserError(_('A payment was recorded on %(bills)s after this window was opened. Nothing was paid now. Close this window '
                              'and press Pay again: it then shows what is still open.', bills=names))
        return super()._create_payments()


class AccountMove(models.Model):
    _inherit = 'account.move'

    jakh_waits_for_bank = fields.Boolean(compute='_compute_jakh_waits_for_bank', string='Waits for the bank')

    @api.depends('payment_state', 'move_type', 'matched_payment_ids.is_matched', 'company_id.jakh_bill_waits_for_bank')
    def _compute_jakh_waits_for_bank(self):
        """A paid supplier bill whose payment no bank statement shows yet. Only for show: payment_state stays paid."""
        for move in self:
            move.jakh_waits_for_bank = (
                move.move_type in ('in_invoice', 'in_refund') and move.payment_state == 'paid'
                and move.company_id.sudo().jakh_bill_waits_for_bank
                and bool(move.sudo().matched_payment_ids.filtered(lambda payment: payment.outstanding_account_id and not payment.is_matched)))

    @api.depends('jakh_waits_for_bank')
    def _compute_status_in_payment(self):
        super()._compute_status_in_payment()
        self.filtered('jakh_waits_for_bank').status_in_payment = 'in_payment'
