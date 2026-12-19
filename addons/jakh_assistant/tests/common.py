"""Synthetic fixtures for the assistant tests (fresh synthetic database only)."""
from odoo import Command
from odoo.tests import TransactionCase
from odoo.tests.common import new_test_user

CONTEXT = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}


class AssistantCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.other_company = cls.env['res.company'].create({'name': 'QA Assistant Other Company'})
        mine = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        cls.manager = new_test_user(cls.env, login='qa.assistant.manager', groups='jakh_core.group_manager',
                                    context=CONTEXT, **mine)
        cls.plain = new_test_user(cls.env, login='qa.assistant.plain', groups='base.group_user', context=CONTEXT, **mine)
        cls.admin = new_test_user(cls.env, login='qa.assistant.admin', groups='base.group_system,jakh_core.group_manager',
                                  context=CONTEXT, **mine)
        cls.project = cls.env['project.project'].create({'name': 'QA Assistant Villa 12', 'company_id': cls.company.id})
        cls.other_project = cls.env['project.project'].with_company(cls.other_company).create(
            {'name': 'QA Assistant Other Tower', 'company_id': cls.other_company.id})

    def setUp(self):
        super().setUp()
        # The policy cache lives for the process: start and end each test with what its database holds.
        self.env['jakh.assistant.gateway']._policy_changed()
        self.addCleanup(self.env['jakh.assistant.gateway']._policy_changed)

    def gateway(self, user):
        return self.env['jakh.assistant.gateway'].with_user(user).with_company(self.company)

    def call(self, user, tool, tool_input, surface='ask'):
        return self.gateway(user)._run(surface, tool, tool_input, 'toolu_test')

    @staticmethod
    def text_of(result):
        parts = []
        for block in result['content']:
            if block['type'] == 'text':
                parts.append(block['text'])
            elif block['type'] == 'search_result':
                parts += [item['text'] for item in block['content']]
        return '\n'.join(parts)


def message(content, stop='end_turn'):
    """A fake Claude reply."""
    return {'content': content, 'stop_reason': stop, 'model': 'claude-opus-5-5',
            'usage': {'input_tokens': 1000, 'output_tokens': 200, 'cache_read_input_tokens': 500}}


def tool_use(name, tool_input, tool_id):
    return {'type': 'tool_use', 'id': tool_id, 'name': name, 'input': tool_input}


class FakeStream:
    def __init__(self, reply):
        self.reply = reply

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def __iter__(self):
        for block in self.reply['content']:
            if block['type'] == 'text':
                yield {'type': 'text', 'text': block['text']}
            else:
                yield {'type': 'content_block_start', 'content_block': block}

    def get_final_message(self):
        return self.reply


class FakeClient:
    """Replies in order to every streamed request, the second check's included."""

    def __init__(self, replies):
        from types import SimpleNamespace
        self.replies, self.requests = list(replies), []
        outer = self

        class Messages:
            def stream(self, **request):
                outer.requests.append(request)
                return FakeStream(outer.replies.pop(0))
        self.beta = SimpleNamespace(messages=Messages())


FAKE_KEY = 'sk-' + 'ant-' + 'test-' + 'Job7_' * 8


def make_ready(case, users):
    """Ask and jobs switched on and set up for ``users``, with a fake key and no network."""
    from datetime import timedelta
    from unittest.mock import patch

    from odoo import fields
    from odoo.addons.jakh_ai import access as ai_access
    from odoo.addons.jakh_branding.models.demo_access import DEMO_ACCOUNTS_PARAMETER
    from odoo.addons.jakh_branding.models.view_as import DEMONSTRATION_PARAMETER
    from odoo.addons.jakh_mcp.access import SUBSCRIPTION_STATUS, SUBSCRIPTION_VALID_UNTIL

    from ..models import ask as ask_module
    parameters = case.env['ir.config_parameter'].sudo()
    parameters.set_bool(DEMONSTRATION_PARAMETER, False)
    parameters.set_bool(DEMO_ACCOUNTS_PARAMETER, False)
    parameters.set_str(SUBSCRIPTION_STATUS, 'active')
    parameters.set_str(SUBSCRIPTION_VALID_UNTIL, fields.Date.to_string(fields.Date.today() + timedelta(days=30)))
    parameters.set_bool(ai_access.ENABLED, True)
    parameters.set_str(ai_access.PROVIDER, 'anthropic')
    case.company.jakh_ai_enabled = True
    case.env['jakh.ai.admin'].with_user(case.admin).set_key(FAKE_KEY)
    patcher = patch('odoo.addons.jakh_ai.access.sdk_available', return_value=True)
    patcher.start()
    case.addCleanup(patcher.stop)
    for user in users:
        user.sudo().write({'jakh_assistant_consent_version': ask_module.DISCLOSURE_VERSION})


class CommercialFixtures(AssistantCase):
    """An active contract with one remeasured BOQ item of 100 units, 20 already certified."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        mine = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        cls.finance = new_test_user(env, login='qa.assistant.finance', groups='jakh_core.group_finance',
                                    context=CONTEXT, **mine)
        cls.outsider = new_test_user(env, login='qa.assistant.outsider', groups='base.group_user', context=CONTEXT,
                                     company_id=cls.other_company.id, company_ids=[Command.set(cls.other_company.ids)])
        cls.client_partner = env['res.partner'].create({'name': 'QA Assistant client', 'email': 'client@example.com'})
        cls.supplier = env['res.partner'].create({'name': 'QA Assistant supplier', 'is_company': True})
        income = env['account.account'].create({'code': 'QAJ9001', 'name': 'QA Assistant revenue',
                                                'account_type': 'income', 'company_ids': [Command.set(cls.company.ids)]})
        journal = env['account.journal'].create({'name': 'QA Assistant sales', 'code': 'QAJ', 'type': 'sale',
                                                 'company_id': cls.company.id, 'default_account_id': income.id})
        cls.wbs = env['jakh.wbs'].with_user(cls.manager).create({'name': 'QA Assistant works', 'code': 'QAJ-1',
                                                                 'project_id': cls.project.id, 'budget_amount': 500000})
        cls.wbs.with_user(cls.manager).action_release()
        cls.contract = env['jakh.project.contract'].with_user(cls.manager).create({
            'name': 'QA Assistant main contract', 'project_id': cls.project.id, 'partner_id': cls.client_partner.id,
            'journal_id': journal.id, 'income_account_id': income.id,
            'line_ids': [Command.create({'code': 'B1', 'name': 'Blockwork', 'wbs_id': cls.wbs.id, 'quantity': 100,
                                         'unit_price': 50, 'uom_id': env.ref('uom.product_uom_unit').id})]})
        cls.contract.with_user(cls.manager).action_activate()
        cls.item = cls.contract.line_ids
        first = env['jakh.payment.certificate'].with_user(cls.manager).create({
            'name': 'QA Assistant IPC 1', 'contract_id': cls.contract.id})
        first.with_user(cls.manager).action_prepare_lines()
        first.line_ids.with_user(cls.manager).write({'cumulative_quantity': 20})
        first.with_user(cls.manager).action_submit()
        first.with_user(cls.finance).action_approve()
        cls.first_certificate = first

    def rec(self, record_type, record):
        return {'record_type': record_type, 'record_id': record.id}
