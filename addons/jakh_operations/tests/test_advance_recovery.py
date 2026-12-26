"""Advance recovery thresholds and advance payment guarantees (plan M5, 1 November 2026) and the advance recovery and
guarantee balance (K05): recovery starts and ends at the contract's thresholds, a contract without them recovers exactly as
before, an advance guarantee names its advance and may be reduced to what is not yet recovered, and 28 days before it
expires while its advance is not recovered its owner is asked to extend it, once. Fresh synthetic database only."""
from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from ..services import certificate_amounts


@tagged('post_install', '-at_install', 'jakh')
class TestAdvanceRecovery(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        user = lambda login, groups: new_test_user(cls.env, login='qa.advance.' + login, groups=groups, context=context, **companies)
        cls.administrator = user('administrator', 'base.group_system')
        cls.manager = user('manager', 'jakh_core.group_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.commercial = user('commercial', 'jakh_core.group_commercial')
        cls.pm = user('pm', 'jakh_core.group_project_manager')

        def account(code, kind, reconcile=False):
            return cls.env['account.account'].create({'code': code, 'name': 'QA advance ' + kind, 'account_type': kind,
                                                      'reconcile': reconcile, 'company_ids': [Command.set(cls.company.ids)]})
        cls.receivable, cls.income = account('QAV901', 'asset_receivable', True), account('QAV902', 'income')
        cls.advance_account, cls.liquidity = account('QAV903', 'liability_current'), account('QAV904', 'asset_cash')
        cls.sales = cls.env['account.journal'].create({'name': 'QA advance sales', 'code': 'QAVS', 'type': 'sale',
                                                       'company_id': cls.company.id, 'default_account_id': cls.income.id})
        cls.bank_journal = cls.env['account.journal'].create({'name': 'QA advance bank', 'code': 'QAVB', 'type': 'bank',
                                                              'company_id': cls.company.id, 'default_account_id': cls.liquidity.id})
        cls.method = cls.bank_journal.inbound_payment_method_line_ids.filtered(lambda row: row.code == 'manual')[:1]
        cls.method.payment_account_id = cls.liquidity
        cls.client = cls.env['res.partner'].create({'name': 'QA advance client', 'property_account_receivable_id': cls.receivable.id})
        cls.bank = cls.env['res.partner'].create({'name': 'QA advance bank', 'is_company': True})
        cls.today = fields.Date.context_today(cls.env['jakh.bank.guarantee'])

    def contract(self, code, **terms):
        """A 1,000 contract (10 × 100), with a 200 advance recovered at 25% unless ``terms`` say otherwise."""
        project = self.env['project.project'].with_user(self.manager).create({
            'name': 'QA advance ' + code, 'company_id': self.company.id, 'user_id': self.pm.id})
        wbs = self.env['jakh.wbs'].with_user(self.manager).create({'name': 'Works', 'code': 'QAV-' + code, 'project_id': project.id,
                                                                    'budget_amount': 1000})
        wbs.action_release()
        values = {'name': 'QA advance contract ' + code, 'project_id': project.id, 'partner_id': self.client.id,
                  'journal_id': self.sales.id, 'income_account_id': self.income.id, 'recovery_percent': 25, 'advance_cap': 200,
                  'advance_account_id': self.advance_account.id,
                  'line_ids': [Command.create({'name': 'Works', 'code': 'QAV-BOQ-' + code, 'wbs_id': wbs.id, 'quantity': 10,
                                               'unit_price': 100, 'uom_id': self.env.ref('uom.product_uom_unit').id})]}
        values.update(terms)
        return self.env['jakh.project.contract'].with_user(self.manager).create(values)

    def advance(self, contract, amount=200, paid=True):
        document = self.env['jakh.contract.cash.document'].with_user(self.manager).create({
            'name': 'QA advance', 'contract_id': contract.id, 'kind': 'advance', 'amount': amount,
            'reason': 'Advance payment under the contract, against the advance payment guarantee.'})
        document.action_submit()
        document.action_approve()
        document.action_create_invoice()
        document.invoice_id.action_post()
        if paid:
            wizard = self.env['account.payment.register'].with_user(self.manager).with_context(
                active_model='account.move', active_ids=document.invoice_id.ids,
            ).create({'journal_id': self.bank_journal.id, 'payment_method_line_id': self.method.id, 'payment_date': self.today})
            wizard._create_payments()
            self.assertTrue(document.settled)
        return document

    def certify(self, contract, quantity):
        certificate = self.env['jakh.payment.certificate'].with_user(self.manager).create({
            'name': 'QA advance certificate %s' % quantity, 'contract_id': contract.id})
        certificate.action_prepare_lines()
        certificate.line_ids.write({'cumulative_quantity': quantity})
        certificate.action_submit()
        certificate.action_approve()
        return certificate

    def guarantee(self, contract, expiry_days, **values):
        return self.env['jakh.bank.guarantee'].with_user(self.finance).create({
            'name': 'QA-APG-%s-%s' % (contract.id, values.pop('suffix', 1)), 'kind': 'advance', 'partner_id': self.client.id,
            'bank_id': self.bank.id, 'contract_id': contract.id, 'amount': 200, 'responsible_id': self.finance.id,
            'issue_date': self.today - relativedelta(days=300), 'expiry_date': self.today + relativedelta(days=expiry_days), **values})

    def person(self, code, login):
        preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id, 'name': login,
            'login': login, 'project_scope': 'company', 'designation': code, 'lang': 'en_US', 'reason': 'Synthetic advance acceptance'})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id or self.env['res.users'].search([('login', '=', login)], limit=1)

    # ------------------------------------------------------------------ thresholds

    def test_recovery_starts_and_ends_at_the_thresholds(self):
        contract = self.contract('T', recovery_start_percent=10, recovery_complete_percent=80)
        contract.action_activate()
        self.assertEqual(contract._jakh_recovery_terms(),
                         {'contract_value': 1000, 'recovery_start_percent': 10, 'recovery_complete_percent': 80})
        self.advance(contract)
        # 5% certified: below the start, nothing recovered. 30%: 25% of the 200 above the start point. 70%: 25% of 400.
        # 80%: the end point, so the rest (50) is recovered. 90%: nothing is left.
        recoveries = [self.certify(contract, quantity).recovery_amount for quantity in (0.5, 3, 7, 8, 9)]
        self.assertEqual(recoveries, [0, 50, 100, 50, 0])
        # The thresholds are finance policy: frozen with the contract once Finance approved it.
        with self.assertRaises(UserError):
            contract.with_user(self.finance).write({'recovery_start_percent': 0})
        # Checks on the terms themselves.
        with self.assertRaises(ValidationError):
            self.contract('V1', recovery_start_percent=50, recovery_complete_percent=40)
        with self.assertRaises(ValidationError):
            self.contract('V2', recovery_start_percent=100)
        no_rate = self.contract('V3', recovery_percent=0, recovery_start_percent=10)
        with self.assertRaises(UserError):
            no_rate.action_activate()
        self.assertEqual(self.contract('V4', recovery_percent=0, recovery_start_percent=10, recovery_complete_percent=60)
                         .with_user(self.finance).action_activate(), True)

    def test_contracts_without_thresholds_recover_as_before(self):
        contract = self.contract('D')
        contract.action_activate()
        self.assertEqual(contract._jakh_recovery_terms(), {'contract_value': 1000, 'recovery_start_percent': 0,
                                                           'recovery_complete_percent': 0})
        self.advance(contract)
        recoveries, previous, recovered = [], 0, 0
        for quantity in (0.5, 3, 7, 8, 9):
            certificate = self.certify(contract, quantity)
            # Today's formula: the rate on each period, up to the advance received; the thresholds' defaults change nothing.
            before = certificate_amounts([{'cumulative_quantity': quantity, 'prior_quantity': previous, 'contract_quantity': 10,
                                           'unit_price': 100}], previous * 100, 0, 0, 0, 25, 200, recovered)
            self.assertEqual(certificate.recovery_amount, float(before['recovery_amount']))
            self.assertEqual(certificate.net_before_tax, float(before['net_before_tax']))
            recoveries.append(certificate.recovery_amount)
            previous, recovered = quantity, recovered + certificate.recovery_amount
        self.assertEqual(recoveries, [12.5, 62.5, 100, 25, 0])
        # An advance not yet paid authorises no recovery, thresholds or not.
        unpaid = self.contract('U', recovery_start_percent=10, recovery_complete_percent=80)
        unpaid.action_activate()
        self.advance(unpaid, paid=False)
        self.assertEqual(self.certify(unpaid, 9).recovery_amount, 0)

    # ------------------------------------------------------------------ guarantees

    def test_advance_guarantee_is_reduced_with_recovery_and_alerts_before_expiry(self):
        contract = self.contract('G', recovery_start_percent=10, recovery_complete_percent=80)
        contract.action_activate()
        document = self.advance(contract)
        guarantee = self.guarantee(contract, 20)
        guarantee.action_activate()
        # Finance or a Director links it, also once live; commercial staff cannot.
        with self.assertRaises(AccessError):
            guarantee.with_user(self.commercial).write({'cash_document_id': document.id})
        guarantee.with_user(self.finance).write({'cash_document_id': document.id})
        self.assertTrue(self.env['jakh.audit.event'].search_count([('operation', '=', 'guarantee.advance_linked'),
                                                                   ('resource_model', '=', guarantee._name),
                                                                   ('resource_id', '=', guarantee.id)]))
        self.assertEqual(document.guarantee_ids, guarantee)
        self.assertEqual((guarantee.advance_outstanding, guarantee.advance_reducible_by), (200, 0))
        self.certify(contract, 3)
        # Read anew: computed from the certificates, without stored dependencies.
        self.env.invalidate_all()
        self.assertEqual((document.recovered_amount, document.outstanding_amount), (50, 150))
        self.assertEqual((guarantee.advance_outstanding, guarantee.advance_reducible_by), (150, 50))
        self.assertTrue(guarantee.advance_unrecovered)
        # Only an issued advance payment guarantee secures an advance, and only one of its own contract.
        bond = self.guarantee(contract, 200, kind='performance', suffix='PB')
        with self.assertRaises(ValidationError):
            bond.with_user(self.finance).write({'cash_document_id': document.id})
        other = self.contract('O')
        other.action_activate()
        foreign = self.guarantee(other, 200, suffix='O')
        with self.assertRaises(ValidationError):
            foreign.with_user(self.finance).write({'cash_document_id': document.id})
        # 28 days before expiry with 75% of the advance outstanding: one to-do and one note, percentages only.
        Guarantee = self.env['jakh.bank.guarantee']
        Guarantee._cron_expiry()

        def alerts(row):
            return row.activity_ids.filtered(lambda activity: ('لم يُسترد بعد' if self.env.lang == 'ar_001' else 'not recovered yet') in (activity.summary or ''))
        self.assertEqual(len(alerts(guarantee)), 1)
        self.assertIn('75%', alerts(guarantee).summary)
        self.assertEqual(alerts(guarantee).user_id, self.finance)
        self.assertIn('75%', guarantee.message_ids[:1].body)
        self.assertTrue(guarantee.advance_alerted)
        Guarantee._cron_expiry()
        self.assertEqual(len(alerts(guarantee)), 1, 'Once per expiry date')
        self.assertFalse(alerts(foreign), 'Expiring later than 28 days')
        # The reminder in the role centres counts it.
        rows = self.env['jakh.dashboard'].with_user(self.manager)._jakh_finance_rows()
        _label, model, domain, _action = rows['advance_guarantees']
        domain = domain + [('contract_id', 'in', (contract | other).ids)]
        self.assertEqual(self.env[model].with_user(self.manager).search(domain), guarantee)
        # Extended by the bank: checked again, and well clear of expiry now.
        guarantee.with_user(self.finance).write({'expiry_date': self.today + relativedelta(days=90)})
        self.assertFalse(guarantee.advance_alerted)
        Guarantee._cron_expiry()
        self.assertEqual(len(alerts(guarantee)), 1)
        # Recovered in full: a guarantee about to expire needs nothing more, and may be released.
        self.certify(contract, 8)
        self.env.invalidate_all()
        self.assertFalse(guarantee.advance_unrecovered)
        self.assertEqual(guarantee.advance_reducible_by, 200)
        guarantee.with_user(self.finance).write({'expiry_date': self.today + relativedelta(days=10)})
        Guarantee._cron_expiry()
        self.assertEqual(len(alerts(guarantee)), 1)
        self.assertFalse(self.env[model].with_user(self.manager).search(domain))

    def test_balance_report_shows_each_advance_and_its_cover(self):
        contract = self.contract('K', recovery_start_percent=10, recovery_complete_percent=80)
        contract.action_activate()
        first = self.advance(contract, 150)
        second = self.advance(contract, 50)
        linked = self.guarantee(contract, 20, amount=150, cash_document_id=first.id)
        linked.action_activate()
        unlinked = self.guarantee(contract, 120, amount=50, suffix='U')
        unlinked.action_activate()
        self.certify(contract, 7)  # 150 recovered: the first advance in full, the second not yet
        Balance = self.env['jakh.advance.recovery'].with_user(self.finance)
        rows = Balance.search([('contract_id', '=', contract.id)])
        self.assertEqual(len(rows.ids), len(set(rows.ids)))
        one = rows.filtered(lambda row: row.cash_document_id == first)
        two = rows.filtered(lambda row: row.cash_document_id == second)
        loose = rows.filtered(lambda row: row.line == 'unlinked')
        self.assertEqual((one.advance, one.recovered, one.outstanding, one.recovered_percent, one.paid), (150, 150, 0, 100, True))
        self.assertEqual((one.guarantee_id, one.guarantee_amount, one.reducible_by, one.status), (linked, 150, 150, 'recovered'))
        self.assertEqual((two.advance, two.recovered, two.outstanding, two.guarantee_count, two.status), (50, 0, 50, 0, 'unguarded'))
        self.assertEqual((loose.guarantee_id, loose.guarantee_amount, loose.outstanding, loose.status), (unlinked, 50, 0, 'unlinked'))
        # Totals by contract hold the advances and all their cover.
        self.assertEqual(sum(rows.mapped('outstanding')), 50)
        self.assertEqual(sum(rows.mapped('guarantee_amount')), 200)
        # It agrees with the advances themselves, and the unlinked guarantee is a data-quality issue (Z09).
        self.assertEqual((first.outstanding_amount, second.outstanding_amount), (0, 50))
        issue = self.env['jakh.data.quality.issue'].with_user(self.finance).search([('kind', '=', 'advance_guarantee_unlinked'),
                                                                                    ('res_id', '=', unlinked.id)])
        self.assertEqual(issue.res_model, 'jakh.bank.guarantee')
        # Who reads it: Finance, Directors and commercial staff, not project managers; amounts are financial data.
        self.assertTrue(Balance.with_user(self.commercial).search([('contract_id', '=', contract.id)]))
        with self.assertRaises(AccessError):
            Balance.with_user(self.pm).search([])
        self.assertEqual(Balance._fields['outstanding'].groups, 'jakh_core.group_financial')
        # The catalogue entry is live under Commercial › Analysis and reaches Finance, Directors and commercial staff.
        menu = self.env.ref('jakh_operations.menu_advance_recovery')
        self.assertEqual(menu.parent_id, self.env.ref('jakh_operations.menu_commercial_analysis'))
        for code in ('project_accountant', 'director', 'commercial_manager', 'quantity_surveyor'):
            person = self.person(code, 'qa.advance.hub.' + code)
            with self.subTest(designation=code):
                shown = {entry['code'] for section in self.env['jakh.report.catalogue'].with_user(person).get_catalogue()
                         for entry in section['entries']}
                self.assertIn('K05', shown)
        for code in ('project_manager', 'plant_manager', 'storekeeper'):
            person = self.person(code, 'qa.advance.hub.' + code)
            with self.subTest(designation=code):
                shown = {entry['code'] for section in self.env['jakh.report.catalogue'].with_user(person).get_catalogue()
                         for entry in section['entries']}
                self.assertNotIn('K05', shown)

    def test_guarantee_creation_checks_defaults_and_audits_links(self):
        contract = self.contract('CTX')
        contract.action_activate()
        advance = self.advance(contract)
        template = self.guarantee(contract, 30)
        values = template.copy_data()[0]
        values['name'] = 'QA-context-link'
        Guarantee = self.env['jakh.bank.guarantee']
        with self.assertRaises(AccessError), self.cr.savepoint():
            Guarantee.with_user(self.commercial).with_context(default_cash_document_id=advance.id).create(values)
        with self.assertRaises(AccessError), self.cr.savepoint():
            Guarantee.with_user(self.commercial).with_context(default_advance_alerted=True).create(values)
        linked = Guarantee.with_user(self.finance).with_context(default_cash_document_id=advance.id).create(values)
        self.assertTrue(self.env['jakh.audit.event'].search_count([
            ('operation', '=', 'guarantee.advance_linked'), ('resource_model', '=', linked._name), ('resource_id', '=', linked.id)]))
        with self.assertRaises(AccessError), self.cr.savepoint():
            linked.with_user(self.commercial).with_context(_jakh_guarantee_transition=True).write({'state': 'active'})
        duplicate = linked.with_user(self.commercial).with_context(default_cash_document_id=False).copy({'name': 'QA-unlinked-copy'})
        self.assertFalse(duplicate.cash_document_id)

    def test_only_settled_advances_absorb_recovery_and_unlinked_cover_is_restricted(self):
        contract = self.contract('PAID', advance_cap=300)
        contract.action_activate()
        unpaid = self.advance(contract, 100, paid=False)
        paid = self.advance(contract, 100)
        self.certify(contract, 4)
        self.env.invalidate_all()
        self.assertEqual((unpaid.outstanding_amount, unpaid.recovered_amount), (0, 0))
        self.assertEqual((paid.outstanding_amount, paid.recovered_amount), (0, 100))
        rows = self.env['jakh.advance.recovery'].with_user(self.finance).search([('contract_id', '=', contract.id)])
        self.assertEqual(sum(rows.mapped('outstanding')), 0)
        self.assertEqual(rows.filtered(lambda row: row.cash_document_id == paid).recovered, 100)
        self.advance(contract, 100)
        self.env.invalidate_all()
        loose = self.guarantee(contract, 20)
        loose.action_activate()
        loose._jakh_alert_unrecovered_advances()
        self.assertTrue(any('50%' in (activity.summary or '') for activity in loose.activity_ids),
                        'Unpaid advances must not dilute the unrecovered percentage')
        domain = [('kind', '=', 'advance_guarantee_unlinked'), ('res_id', '=', loose.id)]
        self.assertTrue(self.env['jakh.data.quality.issue'].with_user(self.finance).search(domain))
        self.assertFalse(self.env['jakh.data.quality.issue'].with_user(self.pm).search(domain))

    def test_cancelled_advance_link_remains_visible_and_alerts_for_replacement(self):
        contract = self.contract('CANCEL')
        contract.action_activate()
        old = self.env['jakh.contract.cash.document'].with_user(self.manager).create({
            'name': 'QA replaced advance', 'contract_id': contract.id, 'kind': 'advance', 'amount': 200, 'reason': 'Replaced'})
        guarantee = self.guarantee(contract, 20, cash_document_id=old.id)
        guarantee.action_activate()
        old.action_cancel()
        replacement = self.advance(contract)
        self.env.invalidate_all()
        self.assertEqual(guarantee.advance_outstanding, replacement.outstanding_amount)
        self.assertEqual(guarantee.advance_reducible_by, 0)
        guarantee._jakh_alert_unrecovered_advances()
        self.assertTrue(guarantee.advance_alerted)
        row = self.env['jakh.advance.recovery'].with_user(self.finance).search([('guarantee_id', '=', guarantee.id)])
        self.assertEqual(row.status, 'unlinked')
        self.assertTrue(self.env['jakh.data.quality.issue'].with_user(self.finance).search([
            ('kind', '=', 'advance_guarantee_unlinked'), ('res_id', '=', guarantee.id)]))
