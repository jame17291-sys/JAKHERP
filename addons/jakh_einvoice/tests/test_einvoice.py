"""The records, access and sending of e-invoices inside Odoo. The provider is made up: no test opens a connection."""
from contextlib import contextmanager
from unittest.mock import patch

from psycopg2.errors import UniqueViolation

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import mute_logger

from ..lib.wafeq import Answer, Wafeq

KEY = 'pk_test_' + 'q' * 24
CONTEXT = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}


@tagged('post_install', '-at_install', 'jakh')
class TestEinvoice(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.uae = cls.env.ref('base.ae')
        cls.company = cls.env['res.company'].create({'name': 'QA E-invoice Contracting', 'country_id': cls.uae.id,
                                                     'currency_id': cls.env.ref('base.AED').id, 'vat': '100000000200003'})
        cls.env.user.company_ids += cls.company
        cls.env = cls.env(context={**cls.env.context, 'allowed_company_ids': cls.company.ids, **CONTEXT})
        cls.company = cls.company.with_env(cls.env)
        Account = cls.env['account.account']
        income = Account.create({'name': 'QA income', 'code': 'QAE400', 'account_type': 'income'})
        receivable = Account.create({'name': 'QA receivable', 'code': 'QAE100', 'account_type': 'asset_receivable', 'reconcile': True})
        cls.journal = cls.env['account.journal'].create({'name': 'QA sales', 'code': 'QAE', 'type': 'sale', 'company_id': cls.company.id,
                                                         'default_account_id': income.id})
        group = cls.env['account.tax.group'].create({'name': 'QA VAT', 'company_id': cls.company.id, 'country_id': cls.uae.id})
        cls.tax = cls.env['account.tax'].create({'name': 'QA VAT 5%', 'amount': 5, 'amount_type': 'percent', 'type_tax_use': 'sale',
                                                 'company_id': cls.company.id, 'country_id': cls.uae.id, 'tax_group_id': group.id})
        cls.customer = cls.env['res.partner'].create({
            'name': 'QA Developments LLC', 'is_company': True, 'vat': '100000000100003', 'street': 'Sample Street 1', 'city': 'Dubai',
            'state_id': cls.env.ref('base.state_ae_du').id, 'country_id': cls.uae.id, 'property_account_receivable_id': receivable.id})
        mine = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        cls.finance = new_test_user(cls.env, login='qa.einvoice.finance', groups='jakh_core.group_finance', **mine)
        cls.admin = new_test_user(cls.env, login='qa.einvoice.admin', groups='base.group_system', **mine)
        cls.connection = cls.env['jakh.einvoice.connection'].create({'company_id': cls.company.id, 'taxpayer_id': 'txpay_qa'})
        cls.Submission = cls.env['jakh.einvoice.submission']

    def invoice(self, price=100.0, post=True, **values):
        move = self.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': self.customer.id, 'journal_id': self.journal.id, 'invoice_date': '2027-01-01',
            'invoice_date_due': '2027-01-31', 'company_id': self.company.id, 'currency_id': self.company.currency_id.id,
            'invoice_line_ids': [Command.create({'name': 'QA blockwork', 'quantity': 2, 'price_unit': price,
                                                 'tax_ids': [Command.set(self.tax.ids)]})], **values})
        if post:
            move.action_post()
        return move

    @contextmanager
    def provider(self, **answers):
        """A connection whose provider gives these answers; each call is noted."""
        calls = []

        def method(name):
            def call(_client, *args):
                calls.append((name, args))
                answer = answers[name]
                return answer.pop(0) if isinstance(answer, list) else answer
            return call
        self.connection.with_user(self.admin).key_entry = KEY
        patches = [patch.object(Wafeq, name, method(name)) for name in ('check', 'submit', 'receipt', 'find', 'status')]
        # The cron saves its progress with a commit, which a test transaction must not do.
        Cron = self.env.registry['ir.cron']
        patches += [patch.object(Cron, '_commit_progress', lambda *_args, **_kw: float('inf')),
                    patch.object(Cron, '_rollback_progress', lambda *_args, **_kw: None)]
        for item in patches:
            item.start()
        try:
            yield calls
        finally:
            for item in patches:
                item.stop()

    def test_the_key_cannot_be_read_back(self):
        connection = self.connection.with_user(self.admin)
        connection.key_entry = KEY
        connection.invalidate_recordset()
        self.assertFalse(connection.key_entry)
        self.assertEqual(connection.key_state, 'Saved.')
        for user in (self.admin, self.finance):
            with self.subTest(user=user.login), self.assertRaises(AccessError):
                self.env['jakh.einvoice.secret'].with_user(user).search_read([], ['value'])
        for key in ('pk_live_' + 'q' * 24, 'something else'):
            with self.subTest(key=key[:8]), self.assertRaises(UserError):
                connection.key_entry = key
        with self.assertRaises(AccessError):
            self.connection.with_user(self.finance)._set_key(KEY)

    def test_sent_once_and_followed(self):
        move = self.invoice()
        accepted = Answer('accepted', 'queued', '', 'inv_qa', {})
        with self.provider(submit=accepted, status=('delivered_confirmed', 'not_reported', '')) as calls:
            move.with_user(self.finance).action_jakh_einvoice_send()
            with self.assertRaises(UserError):
                move.with_user(self.finance).action_jakh_einvoice_send()
            self.assertFalse(calls, 'Nothing is sent in the web request')
            self.Submission._cron_send()
            self.Submission._cron_send()
            self.assertEqual([name for name, _args in calls], ['submit'])
            submission = move.jakh_einvoice_ids
            self.assertEqual((submission.state, submission.document_id, move.jakh_einvoice_state), ('accepted', 'inv_qa', 'accepted'))
            self.Submission._cron_follow()
            self.assertEqual(submission.delivery_status, 'delivered_confirmed')
        for change in (lambda: submission.write({'body': '{}'}), submission.unlink):
            with self.assertRaises(UserError):
                change()

    def test_a_lost_answer_is_repeated_with_the_same_bytes_and_key(self):
        move = self.invoice()
        answers = [Answer('retry', 'no_answer', '', '', {}), Answer('accepted', 'queued', '', 'inv_qa', {})]
        with self.provider(submit=answers) as calls:
            move.with_user(self.finance).action_jakh_einvoice_send()
            self.Submission._cron_send()
            submission = move.jakh_einvoice_ids
            self.assertEqual(submission.state, 'ready')
            self.assertGreater(submission.next_try, fields.Datetime.now())
            submission.next_try = False
            self.Submission._cron_send()
            self.assertEqual(submission.state, 'accepted')
            self.assertEqual(calls[0], calls[1])

    def test_a_refused_invoice_can_be_sent_again(self):
        move = self.invoice()
        answers = [Answer('refused', 'validation_failed', 'SCH:ibr-1 wrong', '', {}), Answer('accepted', 'queued', '', 'inv_qa', {})]
        with self.provider(submit=answers) as calls:
            for _turn in range(2):
                move.with_user(self.finance).action_jakh_einvoice_send()
                self.Submission._cron_send()
            self.assertEqual(move.jakh_einvoice_ids.sorted('id').mapped('state'), ['refused', 'accepted'])
            self.assertEqual(move.jakh_einvoice_state, 'accepted')
            self.assertNotEqual(calls[0][1][2], calls[1][1][2], 'A new attempt has a new key')

    def test_a_document_the_provider_may_hold_is_looked_for_first(self):
        unsure = Answer('reconcile', 'idempotency_unconfirmed', '', '', {})
        for found, state, key_changes in ((Answer('accepted', 'delivered', '', 'inv_qa', {}), 'accepted', False), (None, 'ready', True)):
            with self.subTest(state=state), self.provider(submit=unsure, receipt=unsure, find=(found, True)):
                move = self.invoice()
                move.with_user(self.finance).action_jakh_einvoice_send()
                submission = move.jakh_einvoice_ids.sudo()
                key = submission.send_key
                submission._send()
                self.assertEqual(submission.state, 'check')
                submission._look()
                self.assertEqual((submission.state, submission.send_key != key), (state, key_changes))

    def test_one_open_attempt_even_when_two_people_ask(self):
        move = self.invoice()
        with self.provider(submit=None):
            move.with_user(self.finance).action_jakh_einvoice_send()
            with mute_logger('odoo.sql_db'), self.assertRaises(UniqueViolation), self.env.cr.savepoint():
                self.Submission._queue(move, b'{}', 'qa', 'invoice')

    def test_what_is_missing_is_named_and_nothing_is_kept(self):
        self.customer.write({'state_id': False, 'street': False})
        move = self.invoice()
        with self.provider(), self.assertRaises(UserError) as error:
            move.with_user(self.finance).action_jakh_einvoice_send()
        self.assertIn('The customer has no emirate.', str(error.exception))
        self.assertIn('The customer has no street.', str(error.exception))
        self.assertFalse(move.jakh_einvoice_ids)

    def test_minus_lines_wait_for_the_accountant(self):
        move = self.invoice(invoice_line_ids=[
            Command.create({'name': name, 'quantity': 1, 'price_unit': price, 'tax_ids': [Command.set(self.tax.ids)]})
            for name, price in (('QA gross work', 1000), ('Retention control', -100))])
        with self.provider(), self.assertRaises(UserError) as error:
            move.with_user(self.finance).action_jakh_einvoice_send()
        self.assertIn('Retention control', str(error.exception))

    def test_drafts_and_companies_without_a_connection_are_refused(self):
        with self.assertRaises(UserError):
            self.invoice(post=False).with_user(self.finance).action_jakh_einvoice_send()
        move = self.invoice()
        self.connection.active = False
        move.invalidate_recordset(['jakh_einvoice_connected'])
        with self.assertRaises(UserError):
            move.with_user(self.finance).action_jakh_einvoice_send()

    def test_credit_note_names_the_sent_invoice(self):
        move = self.invoice()
        with self.provider(submit=Answer('accepted', 'queued', '', 'inv_qa', {})) as calls:
            move.with_user(self.finance).action_jakh_einvoice_send()
            self.Submission._cron_send()
            note = move._reverse_moves([{'invoice_date': '2027-01-02'}])
            note.action_post()
            with self.assertRaises(UserError):
                note.with_user(self.finance).action_jakh_einvoice_send()
            note.jakh_einvoice_reason = 'DL8.61.1.C'
            note.with_user(self.finance).action_jakh_einvoice_send()
            self.Submission._cron_send()
            kind, body, _key = calls[-1][1]
            self.assertEqual(kind, 'credit_note')
            self.assertIn(b'"previous_document_id":"inv_qa"', body)

    def test_a_certificate_invoice_waits_even_without_a_minus_line(self):
        manager = new_test_user(self.env, login='qa.einvoice.manager', groups='jakh_core.group_manager', company_id=self.company.id,
                                company_ids=[Command.set(self.company.ids)])
        project = self.env['project.project'].create({'name': 'QA e-invoice project', 'company_id': self.company.id,
                                                      'privacy_visibility': 'employees'})
        wbs = self.env['jakh.wbs'].create({'name': 'QA work', 'code': 'EINV-QA', 'project_id': project.id, 'budget_amount': 1000})
        contract = self.env['jakh.project.contract'].with_user(manager).create({
            'name': 'QA e-invoice contract', 'project_id': project.id, 'partner_id': self.customer.id, 'journal_id': self.journal.id,
            'income_account_id': self.journal.default_account_id.id, 'tax_ids': [Command.set(self.tax.ids)],
            'line_ids': [Command.create({'name': 'QA concrete', 'code': 'EINV-1', 'wbs_id': wbs.id, 'quantity': 10, 'unit_price': 100,
                                         'uom_id': self.env.ref('uom.product_uom_unit').id})]})
        contract.action_activate()
        certificate = self.env['jakh.payment.certificate'].with_user(manager).create({
            'name': 'QA certificate', 'contract_id': contract.id,
            'line_ids': [Command.create({'contract_line_id': contract.line_ids.id, 'cumulative_quantity': 5})]})
        certificate.action_submit()
        certificate.action_approve()
        certificate.action_create_invoice()
        invoice = certificate.invoice_id
        invoice.action_post()
        self.assertEqual(len(invoice.invoice_line_ids), 1)
        with self.provider() as calls, self.assertRaises(UserError) as error:
            invoice.with_user(manager).action_jakh_einvoice_send()
        self.assertIn('wait until the accountant', str(error.exception))
        self.assertFalse(calls or invoice.jakh_einvoice_ids)

    def test_the_screens_show_the_buttons_only_with_a_connection(self):
        view = self.env['account.move'].with_user(self.finance).get_view(self.env.ref('account.view_move_form').id, 'form')['arch']
        for name in ('action_jakh_einvoice_check', 'action_jakh_einvoice_send', 'jakh_einvoice_state'):
            self.assertIn(name, view)
        move = self.invoice()
        self.assertTrue(move.with_user(self.finance).jakh_einvoice_connected)
        other = self.env['res.company'].create({'name': 'QA without a connection'})
        self.assertFalse(self.env['account.move'].new({'company_id': other.id}).jakh_einvoice_connected)

    def test_every_answer_reads_as_a_sentence(self):
        from ..lib import wafeq
        move = self.invoice()
        with self.provider():
            move.with_user(self.finance).action_jakh_einvoice_send()
        submission = move.jakh_einvoice_ids
        for code in (*wafeq.SETUP_CODES, *wafeq.RETRY_CODES, *wafeq.RECONCILE_CODES, 'unreadable_answer', 'http_503', 'http_401'):
            submission.message = code
            with self.subTest(code=code):
                self.assertNotIn('_', submission.explanation)
                self.assertTrue(submission.explanation.endswith('.'))
        submission.message = 'SCH:ibr-1 The due date is wrong'
        self.assertEqual(submission.explanation, 'SCH:ibr-1 The due date is wrong')
