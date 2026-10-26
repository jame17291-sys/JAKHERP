"""Company lock dates for accounting administrators, without Settings or company-record rights.

Upstream keeps the lock dates on the company record, which only the system
administrator may edit. This screen lets an Accounting Administrator (the CFO, or
the Construction Director, whose role includes it) set them for one of their own
companies. Only the five lock-date fields are written; upstream's own checks still
run (a hard lock date is never removed or moved back), a reason is required and
every change is audited with the dates before and after.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

LOCK_FIELDS = ('sale_lock_date', 'purchase_lock_date', 'tax_lock_date', 'fiscalyear_lock_date', 'hard_lock_date')
ADMINISTRATOR = 'account.group_account_manager'


class LockDates(models.TransientModel):
    _name = 'jakh.lock.dates'
    _description = 'Company Lock Dates'

    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company,
                                 domain=lambda self: [('id', 'in', self.env.user.company_ids.ids)])
    sale_lock_date = fields.Date(string='Sales lock date')
    purchase_lock_date = fields.Date(string='Purchases lock date')
    tax_lock_date = fields.Date(string='Tax return lock date')
    fiscalyear_lock_date = fields.Date(string='Global lock date')
    hard_lock_date = fields.Date(string='Hard lock date')
    confirm_hard_lock = fields.Boolean(string='I understand a hard lock date can never be removed or moved back')
    reason = fields.Text(string='Reason for the change')

    @api.model
    def _check_administrator(self):
        if not self.env.user.has_group(ADMINISTRATOR):
            raise AccessError(self.env._('Only an accounting administrator can change the company lock dates.'))

    @api.model
    def default_get(self, fields_list):
        self._check_administrator()
        values = super().default_get(fields_list)
        company = self.env['res.company'].browse(values.get('company_id')) or self.env.company
        return values | {field: company[field] for field in LOCK_FIELDS if field in fields_list}

    @api.onchange('company_id')
    def _onchange_company_id(self):
        for field in LOCK_FIELDS:
            self[field] = self.company_id[field]

    def action_apply(self):
        self.ensure_one()
        self._check_administrator()
        company = self.company_id
        if company not in self.env.user.company_ids:
            raise AccessError(self.env._('You can change the lock dates of your own companies only.'))
        changes = {field: self[field] for field in LOCK_FIELDS if self[field] != company[field]}
        if not changes:
            raise UserError(self.env._('No lock date was changed.'))
        if not (self.reason or '').strip():
            raise UserError(self.env._('Give a reason for changing the lock dates.'))
        if 'hard_lock_date' in changes and not self.confirm_hard_lock:
            raise UserError(self.env._('Confirm that a hard lock date can never be removed or moved back.'))
        before = {field: fields.Date.to_string(company[field]) or False for field in changes}
        # Only these fields, and upstream's lock validation still runs inside the write.
        company.sudo().write(changes)
        after = {field: fields.Date.to_string(company[field]) or False for field in changes}
        self.env['jakh.audit.event']._append(company, 'accounting.lock_dates', company, {
            'before': before, 'after': after, 'reason': self.reason.strip()})
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'title': self.env._('Lock dates saved'), 'message': company.name,
            'next': {'type': 'ir.actions.act_window_close'}}}
