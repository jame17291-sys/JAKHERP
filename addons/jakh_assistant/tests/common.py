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
