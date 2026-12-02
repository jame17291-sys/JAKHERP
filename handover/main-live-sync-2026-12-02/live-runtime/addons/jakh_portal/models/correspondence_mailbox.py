"""Capture original mail fetched by a dedicated, project-mapped incoming server."""

from datetime import timezone
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from hashlib import sha256
from xmlrpc.client import Binary

from jakh_erp import api, fields, models
from jakh_erp.exceptions import AccessError, ValidationError


TARGET = 'jakh.project.correspondence'


class CorrespondenceMailboxServer(models.Model):
    _inherit = 'fetchmail.server'

    jakh_correspondence_project_id = fields.Many2one(
        'project.project', string='Correspondence project', ondelete='restrict',
        help='Use a dedicated incoming mailbox for this project. Messages become correspondence drafts.')

    @api.constrains('jakh_correspondence_project_id', 'object_id', 'server_type', 'is_ssl')
    def _check_correspondence_mailbox(self):
        for server in self:
            project = server.jakh_correspondence_project_id
            if bool(project) != (server.object_id.model == TARGET):
                raise ValidationError(self.env._('Select both Project Correspondence and its destination project.'))
            if project and (not project.company_id or server.server_type != 'imap' or not server.is_ssl):
                raise ValidationError(self.env._('Use a dedicated IMAP mailbox with SSL/TLS and a project with a legal entity.'))


class CorrespondenceMailThread(models.AbstractModel):
    _inherit = 'mail.thread'

    @api.model
    def message_process(self, model, message, custom_values=None, save_original=False,
                        strip_attachments=False, thread_id=None):
        if model != TARGET:
            return super().message_process(model, message, custom_values=custom_values, save_original=save_original,
                                           strip_attachments=strip_attachments, thread_id=thread_id)
        # The native IMAP cron runs under the administrator. External callers cannot direct mail at a project.
        server_id = self.env.context.get('default_fetchmail_server_id')
        if not self.env.is_admin() or not isinstance(server_id, int):
            raise AccessError(self.env._('Correspondence capture is available to configured mailboxes.'))
        server = self.env['fetchmail.server'].sudo().browse(server_id).exists()
        if (not server or not server.active or server.object_id.model != TARGET or server.server_type != 'imap'
                or not server.is_ssl or not server.jakh_correspondence_project_id or server.state != 'done'):
            raise AccessError(self.env._('This mailbox is not configured for correspondence capture.'))
        return self.env[TARGET].sudo()._capture_original_email(server.jakh_correspondence_project_id, message).id


class CorrespondenceMailboxCapture(models.Model):
    _inherit = TARGET

    captured_from = fields.Char(string='Email sender header', readonly=True, copy=False)
    capture_digest = fields.Char(readonly=True, copy=False)
    captured_at = fields.Datetime(string='Captured from mailbox at', readonly=True, copy=False, index=True)

    @api.model
    def _capture_original_email(self, project, raw):
        project.ensure_one()
        if not self.env.su or not project.company_id:
            raise AccessError(self.env._('Use a project mailbox to capture mail.'))
        if isinstance(raw, Binary):
            raw = raw.data
        if isinstance(raw, str):
            raw = raw.encode()
        if not isinstance(raw, bytes) or not 0 < len(raw) <= 25 * 1024 * 1024:
            raise ValidationError(self.env._('The original email must be 25 MB or less.'))
        message = BytesParser(policy=policy.default).parsebytes(raw)
        original_id = str(message.get('Message-ID', '')).strip().replace('\x00', '')
        fingerprint = sha256(raw).hexdigest()
        message_id = original_id if 0 < len(original_id) <= 998 else 'sha256:' + fingerprint
        lock_key = sha256(f'jakh.correspondence:{project.id}:{message_id}'.encode()).digest()[:8]
        self.env.cr.execute('SELECT pg_advisory_xact_lock(%s)', [int.from_bytes(lock_key, 'big', signed=True)])
        previous = self.search([('project_id', '=', project.id), ('email_message_id', '=', message_id)], limit=1)
        if previous:
            return previous
        received = fields.Datetime.now()
        try:
            sent_at = parsedate_to_datetime(str(message.get('Date', '')))
            mail_date = sent_at.astimezone(timezone.utc).replace(tzinfo=None) if sent_at.tzinfo else received
        except (ValueError, TypeError, OverflowError):
            mail_date = received
        part = message.get_body(preferencelist=('plain',))
        try:
            body = part.get_content(errors='replace').replace('\x00', '').strip() if part else ''
        except (LookupError, TypeError, ValueError):
            body = ''
        draft = self.with_context(mail_create_nosubscribe=True, mail_create_nolog=True,
                                  mail_notify_force_send=False).create({
            'project_id': project.id, 'kind': 'letter', 'direction': 'incoming', 'channel': 'email',
            'subject': str(message.get('Subject') or self.env._('Email without subject')).replace('\x00', '')[:500],
            'source_reference': message_id, 'body': body[:100000], 'sent_received_at': min(mail_date, received),
        })
        self.env['ir.attachment'].create({
            'name': 'original-email.eml', 'mimetype': 'message/rfc822', 'raw': raw,
            'res_model': self._name, 'res_id': draft.id,
        })
        draft._write_correspondence_system({
            'email_message_id': message_id, 'capture_digest': fingerprint,
            'captured_from': str(message.get('From', '')).replace('\x00', '')[:998], 'captured_at': received,
        })
        self.env['jakh.audit.event']._append(project.company_id, 'correspondence.mailbox.captured', draft)
        return draft
