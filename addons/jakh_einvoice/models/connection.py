"""A company's connection to its e-invoicing provider, and the provider's key.

The key: the file named by JAKH_EINVOICE_KEY_FILE on the server wins. Otherwise a system administrator enters it in
the connection, which writes it straight into ``jakh.einvoice.secret``. That table has no access rows, so nobody can
read it back over the screen or the API. Only a key of the provider's test system is accepted.
"""
import os
from pathlib import Path

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..lib.wafeq import KeyRefused, Wafeq, check_key

KEY_FILE_VARIABLE = 'JAKH_EINVOICE_KEY_FILE'


def platform_key():
    """(managed, key): managed when the variable is set; the key is None when the file cannot be read."""
    path = os.environ.get(KEY_FILE_VARIABLE)
    if not path:
        return False, None
    try:
        return True, Path(path).read_text().strip() or None
    except OSError:
        return True, None


class EinvoiceSecret(models.Model):
    _name = 'jakh.einvoice.secret'
    _description = 'E-invoicing provider key'

    company_id = fields.Many2one('res.company', string='Company', required=True, ondelete='cascade')
    value = fields.Char(string='Value', required=True, copy=False)
    _one_company = models.Constraint('UNIQUE(company_id)', 'One key per company.')


class EinvoiceConnection(models.Model):
    _name = 'jakh.einvoice.connection'
    _description = 'E-invoicing connection'
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company, ondelete='cascade')
    provider = fields.Selection([('wafeq', 'Wafeq')], string='Provider', required=True, default='wafeq')
    mode = fields.Selection([('test', 'Test system')], string='System', required=True, readonly=True, default='test')
    active = fields.Boolean(string='Active', default=True)
    taxpayer_id = fields.Char(string='Taxpayer ID', required=True, help='Shown by the provider once the company is connected. Starts with txpay_')
    grant_id = fields.Char(string='Grant ID', help='Starts with tgr_')
    key_entry = fields.Char(string='New key', compute='_compute_key_entry', inverse='_inverse_key_entry', store=False)
    key_state = fields.Char(string='Key', compute='_compute_key_state')

    _one_company = models.Constraint('UNIQUE(company_id)', 'A company has one e-invoicing connection.')

    def _compute_key_entry(self):
        self.key_entry = False

    def _inverse_key_entry(self):
        for connection in self:
            if connection.key_entry:
                connection._set_key(connection.key_entry)

    @api.depends_context('uid')
    def _compute_key_state(self):
        managed, key = platform_key()
        saved = self.env['jakh.einvoice.secret'].sudo().search([('company_id', 'in', self.company_id.ids)]).company_id
        for connection in self:
            if managed:
                connection.key_state = self.env._('Kept in a file on the server.') if key else self.env._('The key file on the server cannot be read.')
            else:
                connection.key_state = self.env._('Saved.') if connection.company_id in saved else self.env._('No key saved.')

    def _check_system(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only a system administrator can manage the e-invoicing key.'))

    def _set_key(self, key):
        self.ensure_one()
        self._check_system()
        if platform_key()[0]:
            raise UserError(self.env._('The e-invoicing key is kept in a file on the server. Change it there.'))
        try:
            key = check_key((key or '').strip())
        except KeyRefused as refused:
            if str(refused) == 'live':
                raise UserError(self.env._('This is a live key. JAKH connects to the test system only for now.')) from None
            raise UserError(self.env._('This is not a test key. Copy the one that starts with pk_test_.')) from None
        Secret = self.env['jakh.einvoice.secret'].sudo()
        secret = Secret.search([('company_id', '=', self.company_id.id)])
        if secret:
            secret.value = key
        else:
            Secret.create({'company_id': self.company_id.id, 'value': key})
        self.env['jakh.audit.event']._append(self.company_id, 'einvoice.key_set', self, {})

    def action_remove_key(self):
        self.ensure_one()
        self._check_system()
        self.env['jakh.einvoice.secret'].sudo().search([('company_id', '=', self.company_id.id)]).unlink()
        self.env['jakh.audit.event']._append(self.company_id, 'einvoice.key_removed', self, {})

    @api.model
    def _of(self, company):
        return self.sudo().search([('company_id', '=', company.id)], limit=1)

    def _client(self):
        """The provider's client, or None when the connection is not complete. Server use only.

        Test system only: another system is refused here, and ``Wafeq`` refuses any key but a test key."""
        self.ensure_one()
        if self.mode != 'test':
            return None
        managed, key = platform_key()
        if not managed:
            key = self.env['jakh.einvoice.secret'].sudo().search([('company_id', '=', self.company_id.id)]).value
        try:
            return Wafeq(key, (self.taxpayer_id or '').strip(), (self.grant_id or '').strip())
        except ValueError:
            return None
