"""JA-06: the 14 tables exist, carry company_id, and a cross-company read fails for every one."""
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged

from .common import AssistantCase

TABLES = ['jakh.assistant.conversation', 'jakh.assistant.message', 'jakh.assistant.job', 'jakh.assistant.job.step',
          'jakh.assistant.decision', 'jakh.assistant.proposal', 'jakh.assistant.watch', 'jakh.assistant.brief.item',
          'jakh.assistant.fact', 'jakh.assistant.policy', 'jakh.assistant.source', 'jakh.assistant.audit',
          'jakh.assistant.notice.clause', 'jakh.assistant.voice.note']
DRAFTABLE = ['jakh.payment.certificate', 'jakh.project.correspondence', 'jakh.project.variation', 'purchase.order',
             'jakh.site.diary']


@tagged('post_install', '-at_install', 'jakh_assistant')
class TestTables(AssistantCase):

    def _other_company_rows(self):
        """One row in every table, all in the other company, created as superuser."""
        env = self.env(su=True)
        other = self.other_company
        owner = self.admin
        conversation = env['jakh.assistant.conversation'].create({'company_id': other.id, 'user_id': owner.id})
        job = env['jakh.assistant.job'].create({'company_id': other.id, 'type': 'payment_application', 'owner_id': owner.id})
        watch = env['jakh.assistant.watch'].create({'company_id': other.id, 'template': 'guarantees', 'owner_id': owner.id})
        other_manager = self.env['res.users'].create({
            'name': 'QA other manager', 'login': 'qa.assistant.other.manager', 'company_id': other.id,
            'company_ids': [(6, 0, other.ids)],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id, self.env.ref('jakh_core.group_manager').id])]})
        contract = self.env['jakh.project.contract'].with_user(other_manager).with_company(other).sudo().create(
            {'name': 'QA other contract', 'project_id': self.other_project.id, 'partner_id': other.partner_id.id})
        return {
            'jakh.assistant.conversation': conversation,
            'jakh.assistant.message': env['jakh.assistant.message'].create({'conversation_id': conversation.id, 'role': 'user'}),
            'jakh.assistant.job': job,
            'jakh.assistant.job.step': env['jakh.assistant.job.step'].create({'job_id': job.id, 'seq': 1, 'text': 'x'}),
            'jakh.assistant.decision': env['jakh.assistant.decision'].create({'job_id': job.id, 'question': 'x?'}),
            'jakh.assistant.proposal': env['jakh.assistant.proposal'].create(
                {'company_id': other.id, 'kind': 'data_change', 'requested_by': owner.id, 'approver_id': owner.id}),
            'jakh.assistant.watch': watch,
            'jakh.assistant.brief.item': env['jakh.assistant.brief.item'].create(
                {'company_id': other.id, 'user_id': owner.id, 'dedupe_key': 'k', 'watch_id': watch.id}),
            'jakh.assistant.fact': env['jakh.assistant.fact'].create({'company_id': other.id, 'text': 'Other fact'}),
            'jakh.assistant.policy': env['jakh.assistant.policy'].create(
                {'company_id': other.id, 'role': self.env.ref('base.group_user').id, 'action': 'draft', 'setting': 'ask_first'}),
            'jakh.assistant.source': env['jakh.assistant.source'].create({'company_id': other.id, 'source': 'documents'}),
            'jakh.assistant.audit': env['jakh.assistant.audit'].create(
                {'company_id': other.id, 'user_id': owner.id, 'surface': 'ask', 'tool': 'get_record'}),
            'jakh.assistant.notice.clause': env['jakh.assistant.notice.clause'].create(
                {'contract_id': contract.id, 'clause': '20.1', 'trigger': 'Delay event', 'days_limit': 28}),
            'jakh.assistant.voice.note': env['jakh.assistant.voice.note'].create(
                {'project_id': self.other_project.id, 'author_id': owner.id}),
        }

    def test_every_table_has_company_and_blocks_other_companies(self):
        rows = self._other_company_rows()
        self.assertEqual(sorted(rows), sorted(TABLES))
        for model, record in rows.items():
            self.assertIn('company_id', self.env[model]._fields, model)
            self.assertEqual(record.company_id, self.other_company, model)
            # The administrator reads every row of their own companies, and none of another's.
            as_admin = self.env[model].with_user(self.admin).with_company(self.company)
            self.assertFalse(as_admin.search([('id', '=', record.id)]), model)
            with self.assertRaises(AccessError, msg=model):
                as_admin.browse(record.id).read(['company_id'])

    def test_drafted_by_assistant_field_on_every_draftable_record(self):
        for model in DRAFTABLE:
            field = self.env[model]._fields.get('drafted_by_assistant')
            self.assertTrue(field, model)
            self.assertEqual(field.type, 'reference', model)
            self.assertTrue(field.readonly, model)

    def test_audit_rows_are_immutable(self):
        row = self.env['jakh.assistant.audit'].sudo().create(
            {'company_id': self.company.id, 'user_id': self.admin.id, 'surface': 'ask', 'tool': 'get_record'})
        with self.assertRaises(AccessError):
            row.write({'tool': 'search_records'})
        with self.assertRaises(AccessError):
            row.unlink()
        with self.assertRaises(AccessError):
            self.env['jakh.assistant.audit'].with_user(self.admin).create(
                {'company_id': self.company.id, 'user_id': self.admin.id, 'surface': 'ask', 'tool': 'x'})

    def test_locked_policy_rows_cannot_change(self):
        Policy = self.env['jakh.assistant.policy'].with_user(self.admin).with_company(self.company)
        role = self.env.ref('base.group_user').id
        with self.assertRaises(ValidationError):
            Policy.create({'company_id': self.company.id, 'role': role, 'action': 'post_approve_pay', 'setting': 'allowed'})
        with self.assertRaises(ValidationError):
            Policy.create({'company_id': self.company.id, 'role': role, 'action': 'read', 'setting': 'off'})
        row = Policy.create({'company_id': self.company.id, 'role': role, 'action': 'send_outside',
                             'setting': 'only_after_approval'})
        with self.assertRaises(ValidationError):
            row.write({'setting': 'allowed'})
        with self.assertRaises(ValidationError):
            self.env['jakh.assistant.source'].with_user(self.admin).create(
                {'company_id': self.company.id, 'source': 'whatsapp', 'enabled': True})

    def test_plain_user_cannot_write_policy_or_facts(self):
        with self.assertRaises(AccessError):
            self.env['jakh.assistant.fact'].with_user(self.plain).create({'company_id': self.company.id, 'text': 'x'})
        with self.assertRaises(AccessError):
            self.env['jakh.assistant.source'].with_user(self.plain).create(
                {'company_id': self.company.id, 'source': 'documents', 'enabled': False})
