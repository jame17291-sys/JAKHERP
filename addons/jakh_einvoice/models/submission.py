"""One attempt to send one posted invoice or credit note.

The bytes and the key are fixed when the attempt is made and never change, so sending them again after a lost answer
cannot make a second document: the provider knows the key. A refused attempt is finished; the next one has a new key.
Nothing is sent in a web request. The sender cron saves "being sent" before it opens a connection.
"""
from datetime import timedelta
import logging
import re
import uuid

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..lib.document import fingerprint
from ..lib.wafeq import RECONCILE_CODES, RETRY_CODES

_logger = logging.getLogger(__name__)

STATES = [('ready', 'Waiting to be sent'), ('sending', 'Being sent'), ('check', 'Being looked into'),
          ('accepted', 'Taken by the provider'), ('refused', 'Refused')]
DELIVERY = [('queued', 'On its way'), ('sending', 'On its way'), ('retrying', 'Trying again'), ('sent', 'Sent to the customer\'s provider'),
            ('received_by_ap', 'Reached the customer\'s provider'), ('forwarded', 'Passed on to the customer'),
            ('delivered_confirmed', 'Accepted by the customer\'s provider'), ('rejected', 'Rejected by the customer\'s provider'),
            ('failed', 'Not delivered'), ('attention_required', 'Not delivered'), ('not_applicable', 'Customer not on the network')]
AUTHORITY = [('not_reported', 'Not reported'), ('reporting', 'Being reported'), ('reported', 'Reported'), ('rejected', 'Rejected'),
             ('withdrawn', 'Withdrawn'), ('unresolved', 'Needs the provider')]
FINAL_DELIVERY = ('delivered_confirmed', 'rejected', 'failed', 'not_applicable')
STALE = timedelta(minutes=10)
FOLLOW = timedelta(days=7)
MAX_WAIT = 360      # minutes between two tries


class EinvoiceSubmission(models.Model):
    _name = 'jakh.einvoice.submission'
    _description = 'E-invoice sent to the provider'
    _order = 'id desc'
    _rec_name = 'number'

    move_id = fields.Many2one('account.move', string='Invoice', required=True, readonly=True, index=True, ondelete='restrict')
    company_id = fields.Many2one('res.company', string='Company', required=True, readonly=True, index=True, ondelete='restrict')
    number = fields.Char(string='Number', required=True, readonly=True)
    kind = fields.Selection([('invoice', 'Invoice'), ('credit_note', 'Credit note')], string='Document', required=True, readonly=True)
    mode = fields.Selection([('test', 'Test system')], string='System', required=True, readonly=True, default='test')
    state = fields.Selection(STATES, string='Status', required=True, readonly=True, default='ready', index=True)
    body = fields.Text(string='What was sent', required=True, readonly=True, groups='base.group_system')
    body_fingerprint = fields.Char(string='Fingerprint', required=True, readonly=True)
    source_id = fields.Char(string='JAKH reference', required=True, readonly=True)
    send_key = fields.Char(string='Sending key', required=True, readonly=True, groups='base.group_system')
    document_id = fields.Char(string='Provider reference', readonly=True)
    delivery_status = fields.Selection(DELIVERY, string='Delivery', readonly=True)
    authority_status = fields.Selection(AUTHORITY, string='Tax authority', readonly=True)
    message = fields.Char(string='Provider\'s answer', readonly=True)
    explanation = fields.Char(string='What it means', compute='_compute_explanation')
    attempts = fields.Integer(string='Tries', readonly=True)
    next_try = fields.Datetime(string='Next try', readonly=True)
    saved_at = fields.Datetime(string='Last looked at', readonly=True)
    accepted_at = fields.Datetime(string='Taken on', readonly=True)

    _one_open = models.UniqueIndex("(move_id) WHERE state != 'refused'", 'This invoice is already sent or waiting to be sent.')

    @api.depends('message', 'state')
    def _compute_explanation(self):
        _ = self.env._
        busy = _('The provider is busy or not ready. JAKH tries again by itself.')
        looking = _('The provider may already have it. JAKH is looking.')
        set_up = _('The provider did not accept the connection. Check the key, its permissions and the company\'s details there.')
        texts = {
            'not_connected': _('The connection is not complete: check its key and taxpayer ID.'),
            'no_answer': _('The provider did not answer. JAKH tries again by itself.'),
            'not_found': _('The provider does not have it, so JAKH sends it again.'),
            'internal_error': _('Something went wrong in JAKH. It tries again by itself.'),
            'grant_not_active': _('The company took back JAKH\'s permission at the provider.'),
            'duplicate_number': _('The provider already has a document with this number.'),
            **dict.fromkeys(('subscription_required', 'wallet_insufficient_funds', 'http_402'), _('The provider asks for a paid plan.')),
            **dict.fromkeys(('insufficient_scope', 'incomplete_profile', 'missing_supplier', 'http_401', 'http_403'), set_up),
            **dict.fromkeys((*RECONCILE_CODES, 'http_409', 'unreadable_answer', 'no_receipt'), looking),
            **dict.fromkeys(RETRY_CODES, busy)}
        for submission in self:
            code = (submission.message or '').split(':')[0]
            text = texts.get(code)
            if not text and submission.state in ('ready', 'check') and code.startswith('http_'):
                text = busy
            elif not text and submission.state == 'refused' and re.fullmatch(r'[a-z0-9_]+', code):
                text = _('The provider refused it (%(code)s).', code=code)
            submission.explanation = text or submission.message

    @api.model
    def _queue(self, move, body, source_id, kind):
        """Only ``account.move.action_jakh_einvoice_send`` calls this, after its role and document checks."""
        submission = self.sudo().create({
            'move_id': move.id, 'company_id': move.company_id.id, 'number': move.name, 'kind': kind, 'body': body.decode(),
            'body_fingerprint': fingerprint(body), 'source_id': source_id, 'send_key': 'jakh-' + uuid.uuid4().hex})
        self.env['jakh.audit.event']._append(move.company_id, 'einvoice.queued', move, {'fingerprint': submission.body_fingerprint})
        self.env.ref('jakh_einvoice.cron_send').sudo()._trigger()
        return submission

    def write(self, values):
        if {'body', 'body_fingerprint', 'source_id', 'move_id', 'company_id', 'number', 'kind', 'mode'} & set(values):
            raise UserError(self.env._('What was sent cannot be changed.'))
        return super().write(values)

    def unlink(self):
        raise UserError(self.env._('A record of what was sent cannot be deleted.'))

    # ------------------------------------------------------------ sending

    @api.model
    def _cron_send(self):
        Cron = self.env['ir.cron']
        now = fields.Datetime.now()
        # A worker that stopped mid-way: the same bytes and key are safe to send again.
        self.sudo().search([('state', '=', 'sending'), ('saved_at', '<', now - STALE)]).write({'state': 'ready', 'next_try': False})
        Cron._commit_progress(0)
        while submission := self._claim():
            looking = submission.state == 'check'
            if not looking:
                submission.write({'state': 'sending', 'saved_at': fields.Datetime.now(), 'attempts': submission.attempts + 1})
            Cron._commit_progress(0)
            try:
                submission._look() if looking else submission._send()
            except Exception:       # noqa: BLE001 - one document never stops the others
                _logger.exception('E-invoice attempt %s stopped', submission.id)
                Cron._rollback_progress()
                submission._wait(submission.state if looking else 'ready', 'internal_error')
            if Cron._commit_progress(1, remaining=self.sudo().search_count(self._due())) <= 0:
                break

    @api.model
    def _due(self):
        return [('state', 'in', ('ready', 'check')), '|', ('next_try', '=', False), ('next_try', '<=', fields.Datetime.now())]

    @api.model
    def _claim(self):
        self.env.flush_all()
        self.env.cr.execute("""SELECT id FROM jakh_einvoice_submission WHERE state IN ('ready', 'check') AND (next_try IS NULL OR next_try <= %s)
                               ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED""", [fields.Datetime.now()])
        row = self.env.cr.fetchone()
        return self.sudo().browse(row and row[0])

    def _client(self):
        connection = self.env['jakh.einvoice.connection']._of(self.company_id)
        return self.mode == 'test' and connection and connection._client()

    def _send(self):
        self.ensure_one()
        if not (client := self._client()):
            return self._wait('ready', 'not_connected')
        self._apply(client.submit(self.kind, self.body.encode(), self.send_key))

    def _apply(self, answer):
        self.ensure_one()
        if answer.kind == 'accepted':
            self.write({'state': 'accepted', 'document_id': answer.document_id, 'message': answer.message, 'next_try': False,
                        'accepted_at': fields.Datetime.now(), 'delivery_status': 'failed' if answer.code == 'failed' else 'queued'})
        elif answer.kind == 'refused':
            self.write({'state': 'refused', 'message': answer.message or answer.code, 'next_try': False})
        elif answer.kind == 'reconcile':
            self._wait('check', answer.code, answer.message)
        else:
            self._wait('ready', answer.code, answer.message)
            return
        self.env['jakh.audit.event']._append(self.company_id, 'einvoice.' + answer.kind, self, {'code': answer.code})

    def _wait(self, state, code, message=''):
        minutes = min(2 ** min(self.attempts, 10), MAX_WAIT)
        self.write({'state': state, 'message': ': '.join(filter(None, (code, message))),
                    'next_try': fields.Datetime.now() + timedelta(minutes=minutes)})

    def _look(self):
        """The provider may hold the document. First its record of the key, then its list for that day. Sent again with a new
        key only when the whole list was read and the document is not on it."""
        self.ensure_one()
        if not (client := self._client()):
            return self._wait('check', 'not_connected')
        answer = client.receipt(self.send_key)
        if answer.kind in ('accepted', 'refused'):
            return self._apply(answer)
        found, complete = client.find(self.kind, self.source_id, fields.Date.to_string(self.move_id.invoice_date))
        if found:
            return self._apply(found)
        self.attempts += 1
        if complete and answer.code == 'idempotency_unconfirmed':
            return self.write({'state': 'ready', 'send_key': 'jakh-' + uuid.uuid4().hex, 'next_try': False, 'message': 'not_found'})
        self._wait('check', answer.code)

    # ------------------------------------------------------------ what became of it

    @api.model
    def _cron_follow(self):
        Cron = self.env['ir.cron']
        since = fields.Datetime.now() - FOLLOW
        waiting = self.sudo().search([('state', '=', 'accepted'), ('delivery_status', 'not in', FINAL_DELIVERY), ('accepted_at', '>=', since)],
                                     order='saved_at, id', limit=200)
        for submission in waiting:
            submission._follow()
            if Cron._commit_progress(1) <= 0:
                break

    def _follow(self):
        self.ensure_one()
        client = self._client()
        found = client and client.status(self.document_id)
        values = {'saved_at': fields.Datetime.now()}
        if found:
            delivery, authority, reason = found
            if delivery in dict(DELIVERY):
                values['delivery_status'] = delivery
            if authority in dict(AUTHORITY):
                values['authority_status'] = authority
            values['message'] = reason or self.message
        self.write(values)
