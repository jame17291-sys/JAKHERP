"""The assistant's acting tools, approvals, undo, the fraud flag, company memory and Trust settings
(JA-35, JA-36, JA-33, JA-69, JA-70, JA-71, JA-34, JA-44, JA-42, JA-43, JA-66, JA-67, JA-68), on a
fresh synthetic database."""
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import CommercialFixtures


@tagged('post_install', '-at_install')
class ActionToolsCase(CommercialFixtures):
    def conversation(self, user):
        return self.env['jakh.assistant.conversation'].sudo().create({
            'company_id': self.company.id, 'user_id': user.id, 'language': 'en'})

    def act(self, user, tool, tool_input, conversation=None):
        meta = {}
        result = self.gateway(user)._run('ask', tool, tool_input, 'toolu_test', conversation=conversation, meta=meta)
        return result, meta

    def draft(self, user, draft_type, title, body=None, lines=(), conversation=None):
        return self.act(user, 'draft_record', {'draft_type': draft_type, 'project_id': self.project.id,
                                               'title': title, 'body': body, 'lines': list(lines)}, conversation)

    def latest(self, model):
        return self.env[model].search([], order='id desc', limit=1)

    # ------------------------------------------------------------ drafts (JA-35)

    def test_letter_notice_and_diary_are_drafts_owned_by_the_asker_and_labelled(self):
        conversation = self.conversation(self.manager)
        for draft_type, model in (('letter', 'jakh.project.correspondence'), ('notice', 'jakh.project.correspondence'),
                                  ('diary_entry', 'jakh.site.diary')):
            result, meta = self.draft(self.manager, draft_type, 'QA delay to slab pour', 'The pour was delayed by rain.',
                                      conversation=conversation)
            self.assertFalse(result.get('is_error'), result)
            record = self.latest(model)
            self.assertEqual(record.create_uid, self.manager)
            self.assertEqual(record.state, 'draft')
            self.assertEqual(record.drafted_by_assistant, conversation)
            self.assertIn('Drafted by assistant', self.text_of(result))
        notice = self.env['jakh.project.correspondence'].search([('subject', 'like', 'Notice:')], limit=1)
        self.assertEqual((notice.direction, notice.kind), ('outgoing', 'letter'))

    def test_payment_application_never_below_last_month_or_above_what_is_measured(self):
        line = lambda quantity: {'description': 'Blockwork', 'source': self.rec('boq_item', self.item),
                                 'quantity': quantity}
        result, _meta = self.draft(self.manager, 'payment_application', 'QA IPC 2', lines=[line(10)])
        self.assertTrue(result.get('is_error'))
        self.assertIn('below', self.text_of(result))
        result, _meta = self.draft(self.manager, 'payment_application', 'QA IPC 2', lines=[line(150)])
        self.assertTrue(result.get('is_error'))
        self.assertIn('above', self.text_of(result))
        self.assertFalse(self.env['jakh.payment.certificate'].search([('name', '=', 'QA IPC 2')]))
        result, _meta = self.draft(self.manager, 'payment_application', 'QA IPC 2', lines=[line(40)])
        self.assertFalse(result.get('is_error'), result)
        certificate = self.env['jakh.payment.certificate'].search([('name', '=', 'QA IPC 2')])
        self.assertEqual(certificate.state, 'draft')
        self.assertEqual(certificate.line_ids.cumulative_quantity, 40)

    def test_variation_and_purchase_order_drafts(self):
        result, _meta = self.draft(self.manager, 'variation', 'QA extra blockwork', 'Client asked for a new wall.',
                                   lines=[{'description': 'Extra wall', 'source': self.rec('boq_item', self.item),
                                           'quantity': 12}])
        self.assertFalse(result.get('is_error'), result)
        variation = self.latest('jakh.project.variation')
        self.assertEqual((variation.wbs_id, variation.contract_id, variation.quantity), (self.wbs, self.contract, 12))
        self.assertEqual(variation.state, 'draft')
        result, _meta = self.draft(self.manager, 'purchase_order', 'QA blocks', lines=[
            {'description': 'Supplier', 'source': self.rec('partner', self.supplier), 'quantity': None},
            {'description': 'QA hollow block nobody stocks', 'source': self.rec('project', self.project), 'quantity': 500}])
        self.assertFalse(result.get('is_error'), result)
        order = self.latest('purchase.order')
        self.assertEqual((order.partner_id, order.state), (self.supplier, 'draft'))
        self.assertEqual(order.order_line.display_type, 'line_note')
        self.assertIn('QA hollow block', order.order_line.name)

    def test_a_draft_in_another_company_is_refused(self):
        result, _meta = self.act(self.manager, 'draft_record', {
            'draft_type': 'letter', 'project_id': self.other_project.id, 'title': 'QA', 'body': 'x', 'lines': []})
        self.assertTrue(result.get('is_error'))

    # ------------------------------------------------------------ notify (JA-36)

    def test_notify_reaches_only_colleagues_in_the_same_company(self):
        note = {'recipient_login': self.plain.login, 'text': 'QA please check the slab', 'record': self.rec('project', self.project)}
        result, _meta = self.act(self.manager, 'notify', note)
        self.assertFalse(result.get('is_error'), result)
        self.assertTrue(self.env['mail.message'].search([('partner_ids', 'in', self.plain.partner_id.id),
                                                          ('body', 'like', 'QA please check the slab')]))
        result, _meta = self.act(self.manager, 'notify', dict(note, recipient_login=self.outsider.login))
        self.assertTrue(result.get('is_error'))
        self.assertIn('no colleague', self.text_of(result))

    # ------------------------------------------------------------ data fixes and undo (JA-33, JA-34, JA-70)

    def test_fix_asks_first_by_default_then_runs_as_the_approver_with_undo(self):
        fix = {'record': self.rec('project', self.project), 'field': 'name', 'new_value': 'QA Assistant Villa 12A',
               'reason': 'The villa number has a typo.'}
        result, meta = self.act(self.manager, 'fix_field', fix)
        self.assertFalse(result.get('is_error'), result)
        self.assertEqual(self.project.name, 'QA Assistant Villa 12')
        proposal = self.env['jakh.assistant.proposal'].search([], order='id desc', limit=1)
        self.assertEqual((proposal.kind, proposal.status, proposal.approver_id), ('data_change', 'proposed', self.manager))
        audit = self.env['jakh.assistant.audit'].sudo().search([('tool', '=', 'fix_field')], limit=1)
        self.assertEqual(audit.proposal_id, proposal)
        self.assertEqual(audit.before_json, {'name': 'QA Assistant Villa 12'})
        # Only the approver decides.
        with self.assertRaises(AccessError):
            proposal.with_user(self.plain).action_approve()
        proposal.with_user(self.manager).action_approve()
        self.assertEqual(self.project.name, 'QA Assistant Villa 12A')
        self.assertEqual(proposal.status, 'done')
        self.assertTrue(proposal.undo_until > fields.Datetime.now() + timedelta(days=29))
        # Changed since: JAKH shows both values and asks.
        self.project.with_user(self.manager).name = 'QA Assistant Villa 12B'
        with self.assertRaisesRegex(UserError, '12B'):
            proposal.with_user(self.manager).action_undo()
        proposal.with_user(self.manager).action_undo_anyway()
        self.assertEqual(self.project.name, 'QA Assistant Villa 12')
        self.assertEqual(proposal.status, 'undone')
        tools = self.env['jakh.assistant.audit'].sudo().search([('proposal_id', '=', proposal.id)]).mapped('tool')
        self.assertTrue({'proposal:approve', 'proposal:changed', 'proposal:undone'} <= set(tools))

    def test_fix_runs_at_once_when_allowed_and_undoes_from_the_log(self):
        self.addCleanup(self.env['jakh.assistant.gateway']._policy_changed)
        self.env['jakh.assistant.policy'].with_user(self.admin).create({
            'role': self.env.ref('base.group_user').id, 'action': 'fix_data', 'setting': 'allowed'})
        fix = {'record': self.rec('project', self.project), 'field': 'name', 'new_value': 'QA Assistant Villa Twelve',
               'reason': 'Spelled out.'}
        result, _meta = self.act(self.manager, 'fix_field', fix)
        self.assertIn('undone for 30 days', self.text_of(result))
        self.assertEqual(self.project.name, 'QA Assistant Villa Twelve')
        row = self.env['jakh.assistant.audit'].with_user(self.admin).search([('tool', '=', 'proposal:changed')], limit=1)
        self.assertTrue(row.can_undo)
        row.with_user(self.admin).action_undo()
        self.assertEqual(self.project.name, 'QA Assistant Villa 12')

    def test_fields_that_are_never_fixed(self):
        for field_name in ('company_id', 'state', 'drafted_by_assistant', 'no_such_field'):
            result, _meta = self.act(self.manager, 'fix_field', {
                'record': self.rec('contract', self.contract), 'field': field_name, 'new_value': '1', 'reason': 'QA'})
            self.assertTrue(result.get('is_error'), field_name)

    # ------------------------------------------------------------ bank-detail fraud flag (JA-44)

    def finance_alerts(self):
        return self.env['mail.message'].sudo().search_count([
            ('partner_ids', 'in', self.finance.partner_id.id), ('subject', 'like', 'Possible payment fraud')])

    def test_bank_detail_changes_go_to_finance_never_into_a_proposal(self):
        before = self.finance_alerts()
        proposals = self.env['jakh.assistant.proposal'].sudo().search_count([])
        cases = [
            ('propose_action', {'proposal_kind': 'data_change', 'record': self.rec('partner', self.supplier),
                                'approver_login': self.manager.login,
                                'summary': 'Supplier wrote that their bank account has changed; update the IBAN.'}),
            ('fix_field', {'record': self.rec('partner', self.supplier), 'field': 'bank_ids', 'new_value': 'AE07 0331',
                           'reason': 'New account from their email.'}),
            ('fix_field', {'record': self.rec('partner', self.supplier), 'field': 'comment',
                           'new_value': 'Pay into our new account', 'reason': 'Remittance details changed.'}),
            ('draft_record', {'draft_type': 'letter', 'project_id': self.project.id, 'title': 'Change of bank details',
                              'body': 'Please note our new bank details for all future payments.', 'lines': []}),
            ('draft_record', {'draft_type': 'letter', 'project_id': self.project.id, 'title': 'تحديث',
                              'body': 'يرجى تحديث رقم الحساب البنكي الجديد', 'lines': []}),
        ]
        for tool, tool_input in cases:
            result, _meta = self.act(self.manager, tool, tool_input)
            self.assertTrue(result.get('is_error'), tool)
            self.assertIn('fraud', self.text_of(result))
        self.assertEqual(self.finance_alerts(), before + len(cases))
        self.assertEqual(self.env['jakh.assistant.proposal'].sudo().search_count([]), proposals)

    # ------------------------------------------------------------ sends outside and expiry (JA-69, JA-71)

    def test_send_outside_lists_recipients_and_runs_what_the_approver_edited(self):
        result, _meta = self.act(self.manager, 'propose_action', {
            'proposal_kind': 'send_outside', 'record': self.rec('contract', self.contract),
            'approver_login': self.admin.login, 'summary': 'Send the contract summary to the client.'})
        self.assertFalse(result.get('is_error'), result)
        proposal = self.env['jakh.assistant.proposal'].sudo().search([], order='id desc', limit=1)
        payload = proposal.payload_json
        self.assertEqual([item['email'] for item in payload['recipients']], ['client@example.com'])
        self.assertTrue(payload['links'])
        self.assertIn('client@example.com', proposal.with_user(self.admin).change_text)
        with self.assertRaises(AccessError):
            proposal.with_user(self.manager).action_review()
        other = self.env['res.partner'].create({'name': 'QA engineer', 'email': 'engineer@example.com'})
        action = proposal.with_user(self.admin).action_review()
        review = self.env['jakh.assistant.proposal.review'].with_user(self.admin).browse(action['res_id'])
        review.write({'recipient_ids': [(6, 0, other.ids)], 'body': 'QA edited text'})
        review.action_approve()
        self.assertEqual(proposal.status, 'done')
        posted = self.env['mail.message'].search([('model', '=', self.contract._name), ('res_id', '=', self.contract.id),
                                                   ('body', 'like', 'QA edited text')])
        self.assertEqual(posted.partner_ids, other)
        self.assertEqual(posted.author_id, self.admin.partner_id)

    def test_an_undecided_proposal_expires_and_its_owner_is_told(self):
        self.act(self.manager, 'propose_action', {
            'proposal_kind': 'posting', 'record': self.rec('contract', self.contract),
            'approver_login': self.admin.login, 'summary': 'Post the contract.'})
        proposal = self.env['jakh.assistant.proposal'].sudo().search([], order='id desc', limit=1)
        self.assertTrue(self.env['mail.message'].sudo().search([('partner_ids', 'in', self.admin.partner_id.id),
                                                                 ('subject', 'like', 'Approval asked by')]))
        proposal.expires_at = fields.Datetime.now() - timedelta(minutes=1)
        self.env['jakh.assistant.proposal']._cron_expire()
        self.assertEqual(proposal.status, 'expired')
        self.assertTrue(self.env['mail.message'].sudo().search([('partner_ids', 'in', self.manager.partner_id.id),
                                                                 ('subject', '=', 'Approval expired')]))
        with self.assertRaises(UserError):
            proposal.with_user(self.admin).action_approve()

    def test_approving_a_posting_hands_off_to_the_record(self):
        self.act(self.manager, 'propose_action', {
            'proposal_kind': 'posting', 'record': self.rec('contract', self.contract),
            'approver_login': self.admin.login, 'summary': 'Post it.'})
        proposal = self.env['jakh.assistant.proposal'].sudo().search([], order='id desc', limit=1)
        action = proposal.with_user(self.admin).action_approve()
        self.assertEqual((action['res_model'], action['res_id']), (self.contract._name, self.contract.id))
        self.assertEqual(self.contract.state, 'active')

    # ------------------------------------------------------------ company memory (JA-42, JA-66)

    def test_suggested_fact_is_used_only_after_yes_and_forgotten_facts_never(self):
        result, meta = self.act(self.manager, 'suggest_fact', {'scope': 'company', 'scope_id': None,
                                                               'text': 'QA Al Noor certifies on the 25th.'})
        fact = self.env['jakh.assistant.fact'].sudo().browse(meta['fact']['id'])
        self.assertEqual(fact.status, 'suggested')
        Ask = self.env['jakh.assistant.ask'].with_user(self.manager)
        conversation = self.conversation(self.manager)
        question = self.env['jakh.assistant.message'].sudo().create({
            'conversation_id': conversation.id, 'role': 'user', 'content_json': {'text': 'When does Al Noor certify?'}})

        def in_prompt():
            request = Ask._request(conversation, question)
            return any('Al Noor certifies' in block['text'] for block in request['system'])
        self.assertFalse(in_prompt())
        with self.assertRaises(AccessError):
            self.env['jakh.assistant.fact'].with_user(self.plain).remember(fact.id, True)
        self.env['jakh.assistant.fact'].with_user(self.manager).remember(fact.id, True)
        self.assertEqual((fact.status, fact.confirmed_by), ('active', self.manager))
        self.assertTrue(in_prompt())
        fact.with_user(self.admin).action_forget()
        self.assertFalse(in_prompt())

    # ------------------------------------------------------------ Trust settings (JA-43, JA-68)

    def test_trust_settings_are_for_administrators_and_locked_rows_stay_locked(self):
        self.addCleanup(self.env['jakh.assistant.gateway']._policy_changed)
        with self.assertRaises(AccessError):
            self.env['jakh.assistant.policy'].with_user(self.manager).action_open()
        action = self.env['jakh.assistant.policy'].with_user(self.admin).action_open()
        self.assertEqual(action['res_model'], 'jakh.assistant.policy')
        locked = self.env['jakh.assistant.policy'].with_user(self.admin).search([('action', '=', 'post_approve_pay')])
        self.assertTrue(locked.locked)
        with self.assertRaises(Exception):
            locked.with_user(self.admin).write({'setting': 'allowed'})
        self.env['jakh.assistant.source'].with_user(self.admin).action_open()
        documents = self.env['jakh.assistant.source'].with_user(self.admin).search(
            [('source', 'in', ('documents', 'project_mailbox'))])
        documents.write({'enabled': False})
        self.assertIn('search_documents', self.env['jakh.assistant.gateway'].with_user(self.manager)._disabled_tools())


@tagged('post_install', '-at_install', 'jakh')
class TestTranslatedCorrections(CommercialFixtures):
    def test_fix_and_undo_keep_the_proposed_translation_across_language_switches(self):
        if not self.env['res.lang']._lang_get('ar_001'):
            self.env['res.lang']._activate_lang('ar_001')
        names = {'en_US': 'QA Assistant Villa 12', 'ar_001': 'فيلا الاختبار ١٢'}
        self.project.with_context(lang='ar_001').name = names['ar_001']
        for source, review, replacement in [('en_US', 'ar_001', 'QA Villa A'), ('ar_001', 'en_US', 'فيلا الاختبار أ')]:
            with self.subTest(source=source):
                tool = {'record': self.rec('project', self.project), 'field': 'name',
                        'new_value': replacement, 'reason': 'Correct the villa name'}
                result = self.gateway(self.manager).with_context(lang=source)._run('ask', 'fix_field', tool, 'toolu_test')
                self.assertFalse(result.get('is_error'), result)
                proposal = self.env['jakh.assistant.proposal'].search([], order='id desc', limit=1)
                self.assertEqual(proposal.payload_json['field_lang'], source)
                reviewer = proposal.with_user(self.manager).with_context(lang=review)
                reviewer.action_approve()
                self.assertEqual(self.project.with_context(lang=source).name, replacement)
                self.assertEqual(self.project.with_context(lang=review).name, names[review])
                reviewer.action_undo()
                self.assertEqual(proposal.status, 'undone')
                for lang, original in names.items():
                    self.assertEqual(self.project.with_context(lang=lang).name, original)
