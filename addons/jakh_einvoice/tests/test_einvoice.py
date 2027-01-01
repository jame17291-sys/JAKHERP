"""The records, access and sending of e-invoices inside Odoo. The provider is made up: no test opens a connection."""
from contextlib import contextmanager
import json
import os
import tempfile
from unittest.mock import patch

from psycopg2.errors import UniqueViolation

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import mute_logger

from ..lib.wafeq import Answer, Wafeq
from ..models.connection import KEY_FILE_VARIABLE, platform_key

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

    def test_minus_lines_on_an_ordinary_invoice_are_refused(self):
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

    def contract(self, taxed=True):
        """A contract with 10% retention and 10% advance recovery. Without ``taxed``, VAT is charged on the retention with the work."""
        env, company = self.env, self.company
        self.manager = new_test_user(env, login='qa.einvoice.manager', groups='jakh_core.group_manager', company_id=company.id,
                                     company_ids=[Command.set(company.ids)])

        def account(code, name, kind):
            return env['account.account'].create({'name': name, 'code': code, 'account_type': kind})
        bank = env['account.journal'].create({'name': 'QA bank', 'code': 'QAEB', 'type': 'bank', 'company_id': company.id,
                                              'default_account_id': account('QAE110', 'QA bank', 'asset_cash').id})
        method = bank.inbound_payment_method_line_ids.filtered(lambda row: row.code == 'manual')[:1]
        method.payment_account_id = bank.default_account_id
        project = env['project.project'].create({'name': 'QA e-invoice project', 'company_id': company.id, 'privacy_visibility': 'employees'})
        wbs = env['jakh.wbs'].create({'name': 'QA work', 'code': 'EINV-QA', 'project_id': project.id, 'budget_amount': 1000})
        vat, control = [Command.set(self.tax.ids)], [Command.set(self.tax.ids if taxed else [])]
        contract = env['jakh.project.contract'].with_user(self.manager).create({
            'name': 'QA e-invoice contract', 'project_id': project.id, 'partner_id': self.customer.id, 'journal_id': self.journal.id,
            'income_account_id': self.journal.default_account_id.id, 'tax_ids': vat, 'retention_tax_ids': control, 'recovery_tax_ids': vat,
            'retention_percent': 10, 'retention_cap': 100, 'retention_account_id': account('QAE120', 'QA retention', 'asset_current').id,
            'recovery_percent': 10, 'advance_cap': 100, 'advance_account_id': account('QAE200', 'QA advance', 'liability_current').id,
            'deduction_account_id': account('QAE500', 'QA delay damages', 'expense').id,
            'line_ids': [Command.create({'name': 'QA concrete', 'code': 'EINV-1', 'wbs_id': wbs.id, 'quantity': 10, 'unit_price': 100,
                                         'uom_id': env.ref('uom.product_uom_unit').id})]})
        contract.action_activate()
        advance = self.cash(contract, 'advance')
        env['account.payment.register'].with_user(self.manager).with_context(
            active_model='account.move', active_ids=advance.ids).create({
                'journal_id': bank.id, 'payment_method_line_id': method.id, 'payment_date': fields.Date.today()})._create_payments()
        return contract, advance

    def cash(self, contract, kind, amount=100):
        document = self.env['jakh.contract.cash.document'].with_user(self.manager).create({
            'name': 'QA ' + kind, 'contract_id': contract.id, 'kind': kind, 'amount': amount, 'reason': 'QA evidence.'})
        document.action_submit()
        document.action_approve()
        document.action_create_invoice()
        document.invoice_id.action_post()
        return document.invoice_id

    def certificate(self, contract, quantity, **values):
        certificate = self.env['jakh.payment.certificate'].with_user(self.manager).create({
            'name': 'QA certificate %s' % quantity, 'contract_id': contract.id,
            'line_ids': [Command.create({'contract_line_id': contract.line_ids.id, 'cumulative_quantity': quantity})], **values})
        certificate.action_submit()
        certificate.action_approve()
        certificate.action_create_invoice()
        certificate.invoice_id.action_post()
        return certificate.invoice_id

    def sent(self, move):
        """What is kept to be sent for this invoice."""
        move.with_user(self.manager).action_jakh_einvoice_send()
        return json.loads(move.jakh_einvoice_ids.sorted('id')[-1:].sudo().body)

    def test_a_contract_from_advance_to_retention_release(self):
        contract, advance = self.contract()
        with self.provider(submit=Answer('accepted', 'queued', '', 'inv_qa', {})):
            body = self.sent(advance)
            self.assertEqual((body['line_items'][0]['unit_price'], body['transaction_type_code']), (100, '00001000'))
            invoice = self.certificate(contract, 5, other_deductions=50, deduction_reason='Two days late')
            self.assertEqual((invoice.amount_untaxed, invoice.amount_tax), (350, 20))
            body = self.sent(invoice)
            # 500 of work less 50 retention and 50 of the advance. The delay damages carry no VAT and stay off it.
            self.assertEqual([(row['quantity'], row['unit_price'], row['tax_percent']) for row in body['line_items']], [(1, 400, 5)])
            self.assertEqual(body['preceding_invoices'], [{'invoice_number': advance.name, 'issue_date': str(advance.invoice_date)}])
            self.assertEqual(body['contract_reference'], 'QA e-invoice contract')
            self.Submission._cron_send()
            note = invoice._reverse_moves([{'invoice_date': invoice.invoice_date}])
            note.jakh_einvoice_reason = 'DL8.61.1.E'
            kind, body = note._jakh_einvoice_document()['kind'], note._jakh_einvoice_document()
            self.assertEqual((kind, body['certificate'], body['original']['document_id']), ('credit_note', 'QA certificate 5', 'inv_qa'))
            self.assertEqual([row['role'] for row in body['lines']], ['work', 'held', 'held', 'deduction'])
            body = self.sent(self.cash(contract, 'retention', 50))
            self.assertEqual([(row['unit_price'], row['tax_percent']) for row in body['line_items']], [(50, 5)])
            self.assertNotIn('preceding_invoices', body)

    def test_a_certificate_that_goes_down_credits_the_earlier_invoice(self):
        contract, _advance = self.contract()
        unit = self.env.ref('uom.product_uom_unit').id
        contract.line_ids.wbs_id.with_user(self.manager).action_release()
        variation = self.env['jakh.project.variation'].with_user(self.manager).create({
            'name': 'QA omission', 'variation_type': 'owner', 'effect': 'omission', 'project_id': contract.project_id.id,
            'wbs_id': contract.line_ids.wbs_id.id, 'contract_id': contract.id, 'partner_id': self.customer.id, 'description': 'Left out.',
            'quantity': 1, 'uom_id': unit, 'unit_price': 150, 'estimated_cost': 100})
        for step in ('action_submit', 'action_price', 'action_approve'):
            getattr(variation, step)()
        with self.provider(submit=Answer('accepted', 'queued', '', 'inv_qa', {})):
            invoice = self.certificate(contract, 5)
            self.sent(invoice)
            self.Submission._cron_send()
            note = self.certificate(contract, 5, name='QA certificate down', variation_line_ids=[
                Command.create({'variation_id': variation.id, 'cumulative_quantity': 1})])
            self.assertEqual((note.move_type, note.state, note.amount_untaxed, note.amount_tax), ('out_refund', 'posted', 150, 7.5))
            with self.assertRaises(UserError):
                self.sent(note)
            note.jakh_einvoice_reason = 'DL8.61.1.C'
            body = self.sent(note)
            self.assertEqual((body['previous_document_id'], body['line_items'][0]['unit_price']), ('inv_qa', 150))

    def test_retention_takes_the_vat_of_the_work(self):
        contract = self.env['jakh.project.contract'].new({'tax_ids': [Command.set(self.tax.ids)], 'retention_percent': 10})
        contract._onchange_retention_taxes()
        self.assertEqual(contract.retention_tax_ids._origin, self.tax)

    def test_a_contract_that_charged_vat_on_the_retention_is_explained(self):
        contract, _advance = self.contract(taxed=False)
        with self.provider() as calls:
            for move, words in ((self.certificate(contract, 5), 'another VAT rate than the work'),
                                (self.cash(contract, 'retention', 50), 'its release needs no e-invoice')):
                with self.subTest(words=words), self.assertRaises(UserError) as error:
                    move.with_user(self.manager).action_jakh_einvoice_send()
                self.assertIn(words, str(error.exception))
                self.assertFalse(move.jakh_einvoice_ids)
            self.assertFalse(calls)

    def test_only_the_test_system_can_be_reached(self):
        """Nothing opens a connection with a live key, wherever it comes from, or for any system but the test one."""
        move, live = self.invoice(), 'pk_live_' + 'q' * 24
        connection = self.connection.with_user(self.admin)
        connection.key_entry = KEY
        move.with_user(self.finance).action_jakh_einvoice_send()
        submission = move.jakh_einvoice_ids.sudo()
        with patch('requests.Session.request') as network:
            # A live key put straight into the table, past the screen.
            secret = self.env['jakh.einvoice.secret'].sudo().search([('company_id', '=', self.company.id)])
            secret.value = live
            self.assertIsNone(connection._client())
            submission._send()
            self.assertEqual((submission.state, submission.message), ('ready', 'not_connected'))
            # A live key in the server's file.
            with tempfile.NamedTemporaryFile('w') as file, patch.dict(os.environ, {KEY_FILE_VARIABLE: file.name}):
                file.write(live)
                file.flush()
                self.assertEqual(platform_key(), (True, live))
                self.assertIsNone(connection._client())
            # A connection or a kept invoice marked with another system, straight in the database.
            secret.value = KEY
            self.assertTrue(connection._client())
            self.env.flush_all()
            for table, record in (('jakh_einvoice_submission', submission), ('jakh_einvoice_connection', connection)):
                self.env.cr.execute('UPDATE %s SET mode = %%s WHERE id = %%s' % table, ['live', record.id])
                self.env.invalidate_all()
                submission._send()
                self.assertEqual((submission.state, submission.message), ('ready', 'not_connected'))
            self.assertFalse(network.called)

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
