"""Outgoing mail through Brevo's API, with Brevo simulated (nothing is sent)."""
import base64
import json
from unittest import mock

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from ..models import brevo_mail

KEY = 'xkeysib-' + 'a' * 64


def response(status=201, body=None):
    reply = mock.Mock(status_code=status, reason='Status %s' % status)
    reply.json.return_value = body or {}
    return reply


@tagged('post_install', '-at_install', 'jakh')
class TestBrevoMail(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.server = cls.env['ir.mail_server'].create({
            'name': 'Brevo', 'smtp_authentication': 'brevo_api', 'smtp_host': 'api.brevo.com', 'smtp_port': 443,
            'smtp_encryption': 'ssl_strict', 'smtp_pass': KEY, 'from_filter': 'jakh.net'})

    def message(self):
        return self.env['ir.mail_server']._build_email__(
            'JAKH ERP <notifications@jakh.net>', ['Client <client@example.com>'], 'Invitation',
            '<p>Welcome</p>', email_cc=['finance@example.com'], reply_to='owner@example.com',
            attachments=[('terms.pdf', b'%PDF-1.4 test', 'application/pdf')], subtype='html',
            message_id='<abc@jakh.net>')

    def test_payload_keeps_recipients_body_attachments_and_threading(self):
        payload = brevo_mail.brevo_payload(self.message(), 'notifications@jakh.net',
                                           ['client@example.com', 'finance@example.com', 'audit@example.com'])
        self.assertEqual(payload['sender'], {'email': 'notifications@jakh.net', 'name': 'JAKH ERP'})
        self.assertEqual(payload['to'], [{'email': 'client@example.com', 'name': 'Client'}])
        self.assertEqual(payload['cc'], [{'email': 'finance@example.com'}])
        self.assertEqual(payload['bcc'], [{'email': 'audit@example.com'}], 'Envelope-only recipients stay hidden')
        self.assertEqual(payload['replyTo'], {'email': 'owner@example.com'})
        self.assertIn('<p>Welcome</p>', payload['htmlContent'])
        self.assertEqual(payload['attachment'], [{'name': 'terms.pdf', 'content': base64.b64encode(b'%PDF-1.4 test').decode()}])
        self.assertEqual(payload['headers']['Message-Id'], '<abc@jakh.net>')
        json.dumps(payload)

    def test_native_send_path_posts_to_brevo_with_the_key_only_in_the_header(self):
        # This transport test simulates a customer installation. Public demo mail
        # suppression has its own tests. Both settings and mocks are test-local.
        self.env['ir.config_parameter'].sudo().set_bool('jakh_branding.demo_accounts', False)
        Server = self.env['ir.mail_server']
        with mock.patch.object(type(Server), '_disable_send', return_value=False), \
                mock.patch.object(brevo_mail.requests, 'request', return_value=response()) as request:
            Server.send_email(self.message(), mail_server_id=self.server.id)
        method, url = request.call_args.args
        self.assertEqual((method, url), ('POST', 'https://api.brevo.com/v3/smtp/email'))
        self.assertEqual(request.call_args.kwargs['headers']['api-key'], KEY)
        self.assertNotIn(KEY, json.dumps(request.call_args.kwargs['json']))

    def test_refusals_fail_the_mail_without_revealing_the_key(self):
        session = brevo_mail.BrevoSession(self.server, 'notifications@jakh.net')
        with mock.patch.object(brevo_mail.requests, 'request', return_value=response(401, {'message': 'Key not found'})), \
                self.assertRaises(UserError) as refused:
            session.send_message(self.message(), 'notifications@jakh.net', ['client@example.com'])
        self.assertIn('Key not found', str(refused.exception))
        self.assertNotIn(KEY, str(refused.exception))

    def test_connection_test_and_keepalive_only_read(self):
        with mock.patch.object(brevo_mail.requests, 'request', return_value=response(200)) as request:
            result = self.server.test_smtp_connection()
            self.env['ir.mail_server']._cron_brevo_keepalive()
        self.assertEqual(result['params']['type'], 'success')
        self.assertTrue(all(call.args[0] == 'GET' for call in request.call_args_list))
        self.assertTrue(self.env.ref('jakh_branding.ir_cron_brevo_keepalive').active)

    def test_smtp_servers_are_untouched(self):
        smtp = self.env['ir.mail_server'].create({'name': 'SMTP', 'smtp_host': 'smtp.example.com', 'smtp_port': 587})
        self.assertIsNone(self.env['ir.mail_server']._brevo_server(None, smtp.id, None, False))
        self.server.smtp_pass = False
        with self.assertRaises(UserError):
            self.env['ir.mail_server']._brevo_server(None, self.server.id, None, False)
