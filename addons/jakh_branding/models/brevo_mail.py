"""Outgoing mail through Brevo's transactional email API (HTTPS, no SMTP).

An outgoing mail server with "Brevo API key" authentication keeps the API key
in the native password field (administrators only). The standard mail queue,
templates, From rewriting and failure handling stay unchanged: only the final
delivery step posts JSON to Brevo instead of speaking SMTP.
"""
import base64
from email.utils import getaddresses, parseaddr
import logging

import requests

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

BREVO_HOST = 'api.brevo.com'
TIMEOUT = 20
FORWARDED_HEADERS = ('Message-Id', 'In-Reply-To', 'References')


def _addresses(value):
    return [{'email': email, **({'name': name} if name else {})}
            for name, email in getaddresses([value or '']) if email]


def brevo_payload(message, smtp_from, smtp_to_list):
    """Translate a prepared email.message into a Brevo transactional payload."""
    name, email = parseaddr(message['From'] or smtp_from)
    payload = {'sender': {'email': email or smtp_from, **({'name': name} if name else {})},
               'subject': str(message['Subject'] or '')}
    envelope = {address.lower() for address in smtp_to_list}
    used = set()
    for key, header in (('to', 'To'), ('cc', 'Cc')):
        listed = [entry for entry in _addresses(message[header]) if entry['email'].lower() in envelope
                  and entry['email'].lower() not in used]
        used.update(entry['email'].lower() for entry in listed)
        if listed:
            payload[key] = listed
    hidden = [{'email': address} for address in smtp_to_list if address.lower() not in used]
    if 'to' not in payload:
        payload['to'], hidden = hidden[:1], hidden[1:]
    if hidden:
        payload['bcc'] = hidden
    reply_to = _addresses(message['Reply-To'])
    if reply_to:
        payload['replyTo'] = reply_to[0]
    headers = {header: str(message[header]) for header in FORWARDED_HEADERS if message[header]}
    if headers:
        payload['headers'] = headers
    attachments = []
    for part in message.walk():
        if part.is_multipart():
            continue
        filename = part.get_filename()
        content_type = part.get_content_type()
        if filename or part.get_content_disposition() == 'attachment':
            attachments.append({'name': filename or 'attachment',
                                'content': base64.b64encode(part.get_payload(decode=True) or b'').decode()})
        elif content_type in ('text/html', 'text/plain'):
            key = 'htmlContent' if content_type == 'text/html' else 'textContent'
            if key not in payload:
                payload[key] = (part.get_payload(decode=True) or b'').decode(part.get_content_charset() or 'utf-8', 'replace')
    if attachments:
        payload['attachment'] = attachments
    if not payload.get('htmlContent') and not payload.get('textContent'):
        payload['textContent'] = ' '
    return payload


class BrevoSession:
    """Stands in for smtplib.SMTP in the native send path."""

    def __init__(self, server, smtp_from):
        scheme = 'http' if server.smtp_encryption == 'none' else 'https'
        port = '' if server.smtp_port in (0, 443, 80) else ':%s' % server.smtp_port
        self.base_url = '%s://%s%s/v3' % (scheme, server.smtp_host or BREVO_HOST, port)
        self.api_key = server.smtp_pass or ''
        self.from_filter = server.from_filter
        self.smtp_from = smtp_from
        self.mail_server_name = server.display_name
        self.env = server.env

    def _request(self, method, path, **kwargs):
        response = requests.request(method, self.base_url + path, timeout=TIMEOUT, headers={
            'api-key': self.api_key, 'accept': 'application/json'}, **kwargs)
        if response.status_code >= 300:
            try:
                reason = response.json().get('message') or response.reason
            except ValueError:
                reason = response.reason
            # Never include the key or the request in the error.
            raise UserError(self.env._('Brevo refused the request (HTTP %(status)s): %(reason)s',
                              status=response.status_code, reason=reason))
        return response

    def send_message(self, message, smtp_from, smtp_to_list):
        self._request('POST', '/smtp/email', json=brevo_payload(message, smtp_from, smtp_to_list))

    def check(self):
        # Read-only call within the key's transactional-email permission; it
        # also counts as use, so the key is not expired for inactivity.
        self._request('GET', '/smtp/statistics/aggregatedReport', params={'days': 1})

    def quit(self):
        pass

    close = quit


class IrMailServer(models.Model):
    _inherit = 'ir.mail_server'

    smtp_authentication = fields.Selection(selection_add=[('brevo_api', 'Brevo API key')],
                                           ondelete={'brevo_api': 'set default'})

    @api.onchange('smtp_authentication')
    def _onchange_smtp_authentication_brevo(self):
        if self.smtp_authentication == 'brevo_api':
            self.update({'smtp_host': BREVO_HOST, 'smtp_port': 443, 'smtp_encryption': 'ssl_strict', 'smtp_user': False})

    def _compute_smtp_authentication_info(self):
        brevo = self.filtered(lambda server: server.smtp_authentication == 'brevo_api')
        brevo.smtp_authentication_info = _(
            'Mail is delivered over HTTPS through Brevo. Paste a Brevo API key restricted to '
            'Transactional email in the Password field. The sending domain must be authenticated in Brevo.')
        super(IrMailServer, self - brevo)._compute_smtp_authentication_info()

    def _brevo_server(self, host, mail_server_id, smtp_from, allow_archived):
        if mail_server_id:
            server = self.sudo().browse(mail_server_id)
        elif not host:
            server = self.sudo()._find_mail_server(smtp_from)[0]
        else:
            return None
        if server and server.smtp_authentication == 'brevo_api':
            if mail_server_id:
                self._check_forced_mail_server(server, allow_archived, smtp_from)
            if not server.smtp_pass:
                raise UserError(_('The Brevo API key is missing on the outgoing mail server "%s".', server.display_name))
            return server
        return None

    def _connect__(self, host=None, port=None, user=None, password=None, encryption=None,  # noqa: PLW3201
                   smtp_from=None, ssl_certificate=None, ssl_private_key=None, smtp_debug=False,
                   mail_server_id=None, allow_archived=False):
        if not self._disable_send():
            server = self._brevo_server(host, mail_server_id, smtp_from, allow_archived)
            if server:
                return BrevoSession(server, smtp_from)
        return super()._connect__(host, port, user, password, encryption, smtp_from=smtp_from,
                                  ssl_certificate=ssl_certificate, ssl_private_key=ssl_private_key,
                                  smtp_debug=smtp_debug, mail_server_id=mail_server_id,
                                  allow_archived=allow_archived)

    def test_smtp_connection(self):
        brevo = self.filtered(lambda server: server.smtp_authentication == 'brevo_api')
        for server in brevo:
            if not server.smtp_pass:
                raise UserError(_('Paste the Brevo API key first.'))
            try:
                BrevoSession(server, None).check()
            except requests.RequestException as error:
                raise UserError(_('Could not reach Brevo: %s', error.__class__.__name__)) from error
        if self - brevo:
            return super(IrMailServer, self - brevo).test_smtp_connection()
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'message': _('Brevo accepted the API key.'), 'type': 'success', 'sticky': False,
            'next': {'type': 'ir.actions.act_window_close'}}}

    @api.model
    def _cron_brevo_keepalive(self):
        # Brevo expires API keys after 90 days without use; a monthly read keeps
        # the key alive when little mail is sent. Failures are only logged.
        for server in self.search([('smtp_authentication', '=', 'brevo_api'), ('active', '=', True)]):
            if not server.smtp_pass:
                continue
            try:
                BrevoSession(server, None).check()
            except (requests.RequestException, UserError) as error:
                _logger.warning('Brevo key check failed for mail server %s: %s', server.id, error)
