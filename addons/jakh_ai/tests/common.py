"""Synthetic fixtures for the AI review tests (fresh synthetic database only).

Test keys are built from parts, never written as literals (verify_publish_tree.py scans for them).
"""
from datetime import timedelta
from types import SimpleNamespace

from odoo import Command, fields
from odoo.tests import TransactionCase
from odoo.tests.common import new_test_user

from odoo.addons.jakh_branding.models.demo_access import DEMO_ACCOUNTS_PARAMETER
from odoo.addons.jakh_branding.models.view_as import DEMONSTRATION_PARAMETER
from odoo.addons.jakh_mcp.access import DISABLED_PARAMETER, SUBSCRIPTION_STATUS, SUBSCRIPTION_VALID_UNTIL

from .. import access as A

FAKE_KEY = 'sk-' + 'ant-' + 'test-' + 'Qz7_' * 9
CONTEXT = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}


class FakeBlock(SimpleNamespace):
    pass


class FakeMessage(SimpleNamespace):
    """The shape of an anthropic Message the provider reads."""


def fake_message(answer_text, stop_reason='end_turn', model='claude-opus-5-5', iterations=None, stop_details=None, blocks=None):
    usage = SimpleNamespace(input_tokens=1200, output_tokens=800, cache_read_input_tokens=5000, cache_creation_input_tokens=0,
                            iterations=iterations)
    content = blocks if blocks is not None else [FakeBlock(type='thinking', thinking=''), FakeBlock(type='text', text=answer_text)]
    return FakeMessage(stop_reason=stop_reason, model=model, usage=usage, content=content, stop_details=stop_details,
                       _request_id='req_test')


class FakeStream:
    def __init__(self, message, events=3):
        self.message, self.events = message, events

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def __iter__(self):
        return iter(range(self.events))

    def get_final_message(self):
        return self.message


class FakeClient:
    """Records the keyword arguments of beta.messages.stream and returns a prepared message."""

    def __init__(self, message):
        self.calls = []
        client = self

        class Messages:
            def stream(self, **kwargs):
                client.calls.append(kwargs)
                return FakeStream(message)

        self.beta = SimpleNamespace(messages=Messages())


class AiCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.jakh_ai_enabled = True
        cls.other_company = cls.env['res.company'].create({'name': 'QA AI Other Company'})
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        cls.admin = new_test_user(cls.env, login='qa.ai.admin', groups='base.group_system,jakh_core.group_manager',
                                  context=CONTEXT, **companies)
        cls.manager = new_test_user(cls.env, login='qa.ai.manager', groups='jakh_core.group_manager', context=CONTEXT, **companies)
        cls.technical = new_test_user(cls.env, login='qa.ai.technical', groups='jakh_core.group_technical', context=CONTEXT,
                                      **companies)
        cls.portal = new_test_user(cls.env, login='qa.ai.portal', groups='base.group_portal', context=CONTEXT, **companies)
        Account = cls.env['account.account']
        income = Account.create({'code': 'QAI9002', 'name': 'QA AI revenue', 'account_type': 'income',
                                 'company_ids': [Command.set(cls.company.ids)]})
        receivable = Account.create({'code': 'QAI9001', 'name': 'QA AI receivables', 'account_type': 'asset_receivable',
                                     'reconcile': True, 'company_ids': [Command.set(cls.company.ids)]})
        journal = cls.env['account.journal'].create({'name': 'QA AI sales', 'code': 'QAI', 'type': 'sale',
                                                     'company_id': cls.company.id, 'default_account_id': income.id})
        cls.customer = cls.env['res.partner'].create({'name': 'QA AI client', 'property_account_receivable_id': receivable.id})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({'name': 'QA AI project', 'company_id': cls.company.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'QA AI substructure', 'code': 'QAI-01',
                                                                     'project_id': cls.project.id, 'budget_amount': 1000})
        cls.wbs.action_release()
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.manager).create({
            'name': 'QA AI contract', 'project_id': cls.project.id, 'partner_id': cls.customer.id, 'journal_id': journal.id,
            'income_account_id': income.id, 'line_ids': [Command.create({
                'code': 'QAI-BOQ', 'name': 'Substructure works', 'wbs_id': cls.wbs.id, 'quantity': 10, 'unit_price': 150,
                'uom_id': cls.env.ref('uom.product_uom_unit').id})]})
        cls.contract.action_activate()

    def setUp(self):
        super().setUp()
        self.parameters = self.env['ir.config_parameter'].sudo()
        self.parameters.set_bool(DEMONSTRATION_PARAMETER, False)
        self.parameters.set_bool(DEMO_ACCOUNTS_PARAMETER, False)
        self.parameters.set_bool(DISABLED_PARAMETER, True)        # AI review must not depend on the MCP switch
        self.parameters.set_str(SUBSCRIPTION_STATUS, 'active')
        self.parameters.set_str(SUBSCRIPTION_VALID_UNTIL, fields.Date.to_string(fields.Date.today() + timedelta(days=30)))
        self.parameters.set_bool(A.ENABLED, True)
        self.parameters.set_str(A.PROVIDER, 'anthropic')

    def demo_on(self):
        self.parameters.set_bool(DEMONSTRATION_PARAMETER, True)
        self.parameters.set_bool(DEMO_ACCOUNTS_PARAMETER, True)

    def consent(self, *users):
        for user in users:
            user.sudo().write({'jakh_ai_consent_version': A.DISCLOSURE_VERSION, 'jakh_ai_consent_at': fields.Datetime.now()})

    def set_key(self):
        return self.env['jakh.ai.admin'].with_user(self.admin).set_key(FAKE_KEY)

    def claim(self, user=None, **values):
        return self.env['jakh.claim'].with_user(user or self.manager).create({
            'title': 'QA AI late access', 'project_id': self.project.id, 'user_id': self.manager.id, **values})

    def form_screen(self, record, **extra):
        return {'v': 1, 'kind': 'window', 'view_type': 'form', 'model': record._name, 'res_id': record.id,
                'domain': [], 'context': {'allowed_company_ids': self.company.ids}, 'title': record.display_name, **extra}

    def list_screen(self, model, domain=None, **extra):
        return {'v': 1, 'kind': 'window', 'view_type': 'list', 'model': model, 'domain': domain or [],
                'context': {'allowed_company_ids': self.company.ids}, 'title': model, **extra}
