"""Automation Builder R44 (18 November 2026): review bugs and risks, SuiteFlow-style triggers, conditions and actions,
lifecycle, dry run and history."""
import os
import importlib
import importlib.util
import sys
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from ..models import automation as automation_module

# Native tests run from the clean runtime, which has no scripts/ folder: native_staging.py names the
# repository's scripts in JAKH_SOURCE_SCRIPTS; a source checkout still finds them beside addons/.
SCRIPTS = Path(os.environ.get('JAKH_SOURCE_SCRIPTS') or Path(__file__).resolve().parents[3] / 'scripts')


def demo_phase():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module('demo_r44_automation')


@tagged('post_install', '-at_install', 'jakh', 'jakh_designer')
class TestAutomationR44(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.owner = cls._user('flow-owner', 'jakh_core.group_platform_owner')
        cls.director = cls._user('flow-director', 'jakh_core.group_manager')
        cls.pm = cls._user('flow-pm', 'jakh_core.group_project_manager')
        cls.project = cls.env['project.project'].create({'name': 'Flow test project', 'company_id': cls.company.id,
                                                         'user_id': cls.pm.id})
        cls.Rule = cls.env['jakh.designer.automation'].with_user(cls.owner).with_context(allowed_company_ids=[cls.company.id])

    @classmethod
    def _user(cls, login, group):
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': login.replace('-', ' ').title(), 'login': login, 'tz': 'Asia/Dubai',
            'group_ids': [Command.set([cls.env.ref(group).id])],
            'company_id': cls.env.company.id, 'company_ids': [Command.set([cls.env.company.id])]})

    def setUp(self):
        super().setUp()
        self.env.transaction.invalidate_ormcache()

    def document(self, code, **values):
        return self.env['jakh.document'].create({'name': 'Flow document ' + code, 'code': 'FLOW-' + code,
                                                 'project_id': self.project.id, **values})

    def spec(self, trigger, actions, conditions=(), match='all', catch_up=False):
        return {'schema': 2, 'trigger': trigger, 'match': match, 'conditions': list(conditions), 'actions': list(actions),
                'catch_up': catch_up}

    def todo(self, summary='Review it', to=None, days=0):
        return {'kind': 'todo', 'to': to or {'type': 'owner'}, 'summary': summary, 'note': '', 'days': days}

    def rule(self, model, spec, stage='live', name='Flow rule'):
        saved = self.Rule.save_rule(name, model, self.company.id, spec)
        if stage != 'draft':
            self.Rule.set_stage(saved['id'], stage)
        return self.Rule.sudo().browse(saved['id'])

    def receipts(self, rule, status='done'):
        return self.env['jakh.designer.automation.receipt'].sudo().search([('rule_id', '=', rule.id), ('status', '=', status)])

    def activities(self, record, summary='Review it'):
        return self.env['mail.activity'].sudo().search([('res_model', '=', record._name), ('res_id', '=', record.id),
                                                        ('summary', '=', summary)])

    # ------------------------------------------------------------------ review bug 2

    def test_changed_rule_does_not_fire_on_a_new_record_with_the_field_empty(self):
        """Bug 2: a "changed" rule fired on every new record, even with the watched field empty."""
        rule = self.rule('jakh.document', self.spec({'kind': 'save', 'fields': ['authority']}, [self.todo()]))
        document = self.document('EMPTY')
        self.assertFalse(document.authority)
        self.Rule.run_rule_now(rule.id)
        self.assertFalse(self.receipts(rule), 'Creating a record with the watched field empty is not a change')
        document.write({'name': 'Renamed, authority still empty'})
        self.assertFalse(self.receipts(rule), 'Saving another field is not a change of the watched one')
        document.write({'authority': 'Municipality'})
        self.assertEqual(len(self.receipts(rule)), 1)
        self.assertEqual(len(self.activities(document)), 1)

    def test_rule_saved_before_r44_is_read_compatibly_without_rewriting_it(self):
        """Protected table: a pre-R44 rule's stored definition and row stay as they were; it runs as it was meant."""
        legacy = {'trigger': 'changed', 'watch_field': 'authority', 'action': 'activity', 'field': '', 'value': '',
                  'summary': 'Legacy review'}
        rule = super(automation_module.JakhDesignerAutomation, self.Rule.sudo()).create({
            'name': 'Legacy rule', 'target_model': 'jakh.document', 'company_id': self.company.id,
            'owner_id': self.owner.id, 'spec': legacy, 'enabled': True, 'activation': 1})
        self.env.transaction.invalidate_ormcache()
        self.assertEqual(rule._stage(), 'live', 'An enabled rule without a stored stage is Live')
        self.assertFalse(rule.stage)
        document = self.document('LEGACY')
        self.assertFalse(self.receipts(rule))
        document.write({'authority': 'Civil Defence'})
        self.assertEqual(len(self.activities(document, 'Legacy review')), 1)
        self.assertEqual(rule.spec, legacy, 'The stored definition is never rewritten')

    # ------------------------------------------------------------------ review bug 7 and risks

    def test_failures_pause_with_translated_reasons_and_stop_the_schedule(self):
        self.env['res.lang']._activate_lang('ar_001')
        self.env['ir.module.module']._load_module_terms(['jakh_designer'], ['ar_001'], overwrite=True)
        rule = self.rule('jakh.document', self.spec({'kind': 'date', 'field': 'effective_date', 'offset': 0}, [self.todo()]))
        self.assertTrue(rule.cron_id.active)
        self.owner.write({'group_ids': [Command.set([self.env.ref('base.group_user').id])]})
        result = self.env['jakh.designer.automation'].with_user(self.owner).run_rule_now(rule.id)
        self.assertEqual((rule.stage, rule.failure_code, rule.enabled), ('paused', 'owner_rights', False))
        self.assertFalse(rule.cron_id.active, 'A paused rule keeps no active schedule')
        self.assertIn('الإعدادات' if self.env.lang == 'ar_001' else 'Settings', result['last_error'])
        arabic = dict(rule.with_context(lang='ar_001')._fields['failure_code']._description_selection(rule.with_context(lang='ar_001').env))
        self.assertNotEqual(arabic['owner_rights'], dict(automation_module.FAILURES)['owner_rights'], 'The reason reads in Arabic')
        statuses = dict(self.env['jakh.designer.automation.receipt'].with_context(lang='ar_001')._fields['status']._description_selection(
            self.env['jakh.designer.automation.receipt'].with_context(lang='ar_001').env))
        self.assertNotEqual(statuses['done'], 'Done', 'History outcomes read in Arabic, never as raw codes')

    def test_owner_without_the_company_or_archived_pauses_the_rule(self):
        other = self.env['res.company'].create({'name': 'Flow second company'})
        self.owner.write({'company_ids': [Command.link(other.id)]})
        rule = self.rule('jakh.document', self.spec({'kind': 'create'}, [self.todo()]))
        self.owner.write({'company_id': other.id, 'company_ids': [Command.set([other.id])]})
        self.env['jakh.designer.automation'].with_user(self.owner).run_rule_now(rule.id)
        self.assertEqual((rule._stage(), rule.failure_code), ('paused', 'owner_company'))
        self.owner.write({'company_ids': [Command.link(self.company.id)], 'company_id': self.company.id})
        self.Rule.set_stage(rule.id, 'live')
        self.owner.active = False
        self.document('ARCHIVED')
        self.assertEqual((rule._stage(), rule.failure_code), ('paused', 'owner_archived'),
                         'An archived owner pauses the rule visibly instead of skipping it silently')

    def test_record_cap_counts_the_rules_filtered_population(self):
        today = fields.Date.context_today(self.env.user)
        for code in ('A1', 'A2', 'B1', 'B2', 'B3'):
            self.document('POP-' + code, effective_date=today)
        narrowed = self.spec({'kind': 'date', 'field': 'effective_date', 'offset': 0}, [self.todo()], catch_up=True,
                             conditions=[{'field': 'code', 'operator': 'ilike', 'value': 'FLOW-POP-A'}])
        everything = self.spec({'kind': 'date', 'field': 'effective_date', 'offset': 0}, [self.todo()], catch_up=True)
        with patch.object(automation_module, 'MAX_POPULATION', 3):
            rule = self.rule('jakh.document', narrowed)
            self.Rule.run_rule_now(rule.id)
            self.assertEqual(len(self.receipts(rule)), 2, 'Only the rule\'s own records count against the cap')
            broad = self.rule('jakh.document', everything, stage='draft', name='Too broad')
            with self.assertRaises(UserError):
                self.Rule.set_stage(broad.id, 'live')
            for index, document in enumerate(self.env['jakh.document'].search([('code', 'like', 'FLOW-POP-B')])):
                document.write({'code': 'FLOW-POP-AX%d' % index})
            self.Rule.run_rule_now(rule.id)
            self.assertEqual((rule._stage(), rule.failure_code), ('paused', 'population'))

    def test_scheduled_run_reads_earlier_deliveries_once_not_per_record(self):
        today = fields.Date.context_today(self.env.user)
        counts = {}
        for size in (2, 8):
            documents = self.env['jakh.document'].browse([self.document('Q%d-%d' % (size, n), effective_date=today).id for n in range(size)])
            rule = self.rule('jakh.document', self.spec({'kind': 'date', 'field': 'effective_date', 'offset': 0}, [self.todo()],
                             conditions=[{'field': 'code', 'operator': 'ilike', 'value': 'FLOW-Q%d-' % size}], catch_up=True),
                             name='Queries %d' % size)
            self.Rule.run_rule_now(rule.id)
            self.assertEqual(len(self.receipts(rule)), size)
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            self.Rule.run_rule_now(rule.id)
            counts[size] = self.env.cr.sql_log_count - before
            self.assertEqual(len(self.receipts(rule)), size, 'A delivered record is never acted on twice')
            self.Rule.set_stage(rule.id, 'paused')
            documents.write({'effective_date': False})
        self.assertLessEqual(counts[8], counts[2] + 2, 'Checking earlier deliveries does not cost queries per record: %s' % counts)

    def test_date_rule_baselines_records_already_due_when_it_goes_live(self):
        today = fields.Date.context_today(self.env.user)
        already = self.document('DUE-OLD', effective_date=today - timedelta(days=3))
        rule = self.rule('jakh.document', self.spec({'kind': 'date', 'field': 'effective_date', 'offset': 0}, [self.todo()]))
        self.Rule.run_rule_now(rule.id)
        self.assertFalse(self.activities(already), 'Records already due when the rule went live are not acted on')
        later = self.document('DUE-NEW', effective_date=today + timedelta(days=5))
        self.Rule.run_rule_now(rule.id)
        self.assertFalse(self.activities(later), 'Not due yet')
        later.write({'effective_date': today})
        self.Rule.run_rule_now(rule.id)
        self.assertEqual(len(self.activities(later)), 1, 'A record that becomes due after going live is acted on')
        # Acting on records already due is a choice, capped at 50.
        catch_up = self.rule('jakh.document', self.spec({'kind': 'date', 'field': 'effective_date', 'offset': 0},
                             [self.todo('Catch up')], catch_up=True), name='Catch up')
        self.Rule.run_rule_now(catch_up.id)
        self.assertEqual(len(self.activities(already, 'Catch up')), 1)
        with patch.object(automation_module, 'MAX_CATCH_UP', 1):
            flood = self.rule('jakh.document', self.spec({'kind': 'date', 'field': 'effective_date', 'offset': 0},
                              [self.todo('Flood')], catch_up=True), stage='draft', name='Flood')
            with self.assertRaises(UserError):
                self.Rule.set_stage(flood.id, 'live')

    def test_records_without_a_company_are_included(self):
        shared = self.env['project.project'].create({'name': 'Flow shared project', 'company_id': False})
        rule = self.rule('project.project', self.spec({'kind': 'save', 'fields': ['date_start']}, [self.todo()]))
        today = fields.Date.context_today(self.env.user)
        shared.write({'date_start': today, 'date': today + timedelta(days=30)})
        self.assertEqual(len(self.activities(shared)), 1, 'A record every company shares is not skipped silently')
        self.assertTrue(rule.exists())

    # ------------------------------------------------------------------ triggers, conditions and actions

    def test_conditions_on_linked_fields_and_assignees_from_the_record(self):
        other_project = self.env['project.project'].create({'name': 'Flow other project', 'company_id': self.company.id})
        conditions = [{'field': 'project_id.display_name', 'operator': '=', 'value': self.project.id, 'label': self.project.name},
                      {'field': 'kind', 'operator': 'set', 'value': True}]
        rule = self.rule('jakh.document', self.spec({'kind': 'create'}, [
            self.todo('For the project manager', {'type': 'field', 'field': 'project_id.user_id'}, days=2)], conditions))
        matching = self.document('LINK-1')
        elsewhere = self.env['jakh.document'].create({'name': 'Elsewhere', 'code': 'FLOW-LINK-2', 'project_id': other_project.id})
        activity = self.activities(matching, 'For the project manager')
        self.assertEqual(activity.user_id, self.pm, "The to-do goes to the project's manager")
        # The rule runs in its owner's time zone (Asia/Dubai); context_today reads the zone from the context, not from
        # the record, so without it this compared against UTC's date and failed from 20:00 to 24:00 UTC.
        owner_today = fields.Date.context_today(self.owner.with_context(tz=self.owner.tz))
        self.assertEqual(activity.date_deadline, owner_today + timedelta(days=2))
        self.assertFalse(self.activities(elsewhere, 'For the project manager'), 'Another project does not match')
        any_rule = self.rule('jakh.document', self.spec({'kind': 'create'}, [self.todo('Any')], [
            {'field': 'code', 'operator': 'ilike', 'value': 'NOPE'}, {'field': 'code', 'operator': 'ilike', 'value': 'LINK-3'}],
            match='any'), name='Any rule')
        self.assertEqual(len(self.activities(self.document('LINK-3'), 'Any')), 1)
        self.assertTrue(any_rule.exists())
        # Nobody named on the record: the to-do falls back to the owner, and history says so.
        nobody = self.rule('jakh.document', self.spec({'kind': 'create'}, [
            self.todo('Fallback', {'type': 'field', 'field': 'project_id.user_id'})]), name='Fallback')
        unmanaged = self.env['project.project'].create({'name': 'Flow unmanaged', 'company_id': self.company.id, 'user_id': False})
        document = self.env['jakh.document'].create({'name': 'Unmanaged', 'code': 'FLOW-NOBODY', 'project_id': unmanaged.id})
        self.assertEqual(self.activities(document, 'Fallback').user_id, self.owner)
        self.assertTrue(self.receipts(nobody).details[0]['fallback'])

    def test_designation_assignee_note_task_and_set_field(self):
        preset = self.env['jakh.access.preset'].sudo().search([('available', '=', True)], limit=1)
        # Designations are applied through Users & Access; the test records one directly.
        self.env.cr.execute('UPDATE res_users SET jakh_access_preset_id = %s WHERE id = %s', [preset.id, self.pm.id])
        self.pm.invalidate_recordset()
        rule = self.rule('project.project', self.spec({'kind': 'create'}, [
            self.todo('Designation to-do', {'type': 'designation', 'preset': preset.id}),
            {'kind': 'note', 'body': 'Created <b>by</b> the rule', 'notify': False},
            {'kind': 'create', 'to': {'type': 'owner'}, 'name': 'Kick-off meeting', 'days': 3},
            {'kind': 'set', 'field': 'user_id', 'value': self.pm.id}]))
        project = self.env['project.project'].create({'name': 'Flow new project', 'company_id': self.company.id})
        self.assertIn(self.pm, self.activities(project, 'Designation to-do').user_id)
        note = project.message_ids.filtered(lambda message: 'the rule' in (message.body or ''))
        self.assertTrue(note and note.subtype_id == self.env.ref('mail.mt_note'), 'An internal note, its text escaped')
        self.assertNotIn('<b>', note.body)
        self.assertEqual(self.env['project.task'].search([('project_id', '=', project.id)]).name, 'Kick-off meeting')
        self.assertEqual(project.user_id, self.pm, 'A reviewed native field (the project manager) is set')
        self.assertEqual(len(self.receipts(rule)), 1, 'The rule\'s own field update does not start it again')

    def test_set_field_refuses_status_approval_amount_and_accounting(self):
        for model, field, value in (('purchase.order', 'state', 'purchase'), ('purchase.order', 'amount_total', 1.0),
                                    ('jakh.purchase.request', 'approved_by', self.owner.id), ('account.move', 'ref', 'X')):
            with self.subTest(field=field), self.assertRaises((AccessError, ValidationError)):
                self.Rule.save_rule('Refused', model, self.company.id, self.spec({'kind': 'create'},
                                    [{'kind': 'set', 'field': field, 'value': value}]))
        with self.assertRaises(ValidationError):
            self.Rule.save_rule('Code', 'jakh.document', self.company.id, self.spec({'kind': 'create'},
                                [{'kind': 'code', 'code': 'env.cr.execute("DROP TABLE x")'}]))

    def test_block_checks_the_translation_being_saved(self):
        self.env['res.lang']._activate_lang('ar_001')
        rule = self.rule('jakh.document', self.spec({'kind': 'save', 'fields': ['name']}, [
            {'kind': 'block', 'message': 'Blocked title'}],
            [{'field': 'name', 'operator': 'ilike', 'value': 'DRAFT'}]))
        document = self.document('TRANSLATED').with_user(self.owner)
        document.with_context(lang='ar_001').write({'name': 'رسم معتمد'})
        for owner_lang, edit_lang in [('en_US', 'ar_001'), ('ar_001', 'en_US')]:
            self.owner.lang = owner_lang
            edited = document.with_context(lang=edit_lang)
            original = edited.name
            with self.subTest(edit_lang=edit_lang), self.assertRaisesRegex(UserError, 'Blocked title'), self.env.cr.savepoint():
                edited.write({'name': 'DRAFT drawing'})
            self.assertEqual(edited.name, original)
            self.assertTrue(rule.enabled)

    def test_warning_and_refusal_for_the_person_saving(self):
        rule = self.rule('jakh.document', self.spec({'kind': 'save', 'fields': ['name']}, [
            {'kind': 'block', 'message': 'Drawings named DRAFT cannot be saved.'}],
            [{'field': 'name', 'operator': 'ilike', 'value': 'DRAFT'}]))
        document = self.document('BLOCK')
        with self.assertRaisesRegex(UserError, 'cannot be saved'), self.env.cr.savepoint():
            document.with_user(self.owner).write({'name': 'DRAFT drawing'})
        document.invalidate_recordset()
        self.assertNotEqual(document.name, 'DRAFT drawing', 'The save is refused (the transaction rolls back)')
        self.Rule.set_stage(rule.id, 'paused')
        sent = []
        warn = self.rule('jakh.document', self.spec({'kind': 'save', 'fields': ['name']}, [
            {'kind': 'warning', 'message': 'Check the revision letter.'}]), name='Warning')
        with patch.object(type(self.env['res.users']), '_bus_send', lambda user, kind, payload, **kw: sent.append((user, kind, payload))):
            document.with_user(self.owner).write({'name': 'Revised drawing'})
        self.assertEqual(document.name, 'Revised drawing', 'A warning never refuses the save')
        self.assertEqual([(user, kind, payload['message']) for user, kind, payload in sent],
                         [(self.owner, 'simple_notification', 'Check the revision letter.')])
        with self.assertRaises(ValidationError):
            self.Rule.save_rule('Date refusal', 'jakh.document', self.company.id, self.spec(
                {'kind': 'date', 'field': 'effective_date', 'offset': 0}, [{'kind': 'block', 'message': 'No'}]))
        self.assertTrue(warn.exists())

    def test_email_never_queued_on_the_demonstration_database(self):
        params = self.env['ir.config_parameter'].sudo()
        params.set_bool(automation_module.DEMO_PARAMETER, True)
        template = self.env.ref('purchase.email_template_edi_purchase')
        rule = self.rule('purchase.order', self.spec({'kind': 'create'}, [{'kind': 'email', 'template': template.id},
                         {'kind': 'note', 'body': 'Followers?', 'notify': True}]))
        mails = self.env['mail.mail'].sudo().search_count([])
        vendor = self.env['res.partner'].create({'name': 'Flow vendor', 'email': 'vendor@example.test'})
        self.env['purchase.order'].create({'partner_id': vendor.id, 'company_id': self.company.id})
        self.assertEqual(self.env['mail.mail'].sudo().search_count([]), mails, 'No email is queued on the demonstration database')
        details = self.receipts(rule).details
        self.assertEqual((details[0]['kind'], details[0]['sent']), ('email', False))
        self.assertTrue(details[1]['mail_off'])
        with self.assertRaises(ValidationError):
            self.Rule.save_rule('Any template', 'purchase.order', self.company.id, self.spec({'kind': 'create'},
                                [{'kind': 'email', 'template': self.env.ref('account.email_template_edi_invoice').id}]))

    def _requisition(self):
        if not getattr(self, '_flow_wbs', None):
            self._flow_wbs = self.env['jakh.wbs'].with_user(self.director).create({
                'name': 'Flow WBS', 'code': 'FLOW-WBS', 'project_id': self.project.id, 'budget_amount': 100000})
            self._flow_wbs.action_release()
            self._flow_product = self.env['product.product'].create({'name': 'Flow hire', 'type': 'service'})
            self._flow_supplier = self.env['res.partner'].create({'name': 'Flow supplier'})
            self._flow_buyer = self._user('flow-buyer', 'jakh_core.group_procurement')
        product = self._flow_product
        request = self.env['jakh.purchase.request'].with_user(self.director).create({
            'name': 'Flow requisition', 'project_id': self.project.id, 'wbs_id': self._flow_wbs.id, 'material_plan_reference': 'Flow plan',
            'supplier_id': self._flow_supplier.id,
            'line_ids': [Command.create({'name': 'Flow hire', 'product_id': product.id, 'quantity': 1, 'uom_id': product.uom_id.id})]})
        self.env['jakh.purchase.request.cost'].with_user(self._flow_buyer).create({'line_id': request.line_ids.id, 'unit_price': 900})
        return request

    def test_status_approval_and_submit_into_the_approval_route(self):
        status = self.rule('jakh.purchase.request', self.spec({'kind': 'status', 'to': 'submitted'}, [
            {'kind': 'note', 'body': 'Submitted: please price it.', 'notify': False}]), name='Status')
        approval = self.rule('jakh.purchase.request', self.spec({'kind': 'approval', 'decision': 'approved'}, [
            self.todo('Order it', {'type': 'field', 'field': 'project_id.user_id'})]), name='Approval')
        request = self._requisition()
        request.with_user(self.director).action_submit()
        self.assertEqual(len(self.receipts(status)), 1)
        self.assertTrue(request.message_ids.filtered(lambda message: 'please price it' in (message.body or '')))
        request.with_user(self.director).action_approve()
        self.assertEqual(request.state, 'approved')
        self.assertEqual(self.activities(request, 'Order it').user_id, self.pm)
        self.assertEqual(len(self.receipts(approval)), 1)
        self.Rule.set_stage(status.id, 'paused')
        submit = self.rule('jakh.purchase.request', self.spec({'kind': 'save', 'fields': ['material_plan_reference']},
                           [{'kind': 'submit'}]), name='Submit')
        draft = self._requisition()
        draft.with_user(self.director).write({'material_plan_reference': 'Flow plan v2'})
        self.assertEqual(draft.state, 'submitted', 'Submitted into its route; people still decide it')
        self.assertTrue(self.receipts(submit).details[0]['submitted'])
        with self.assertRaises(ValidationError):
            self.Rule.save_rule('Approve it', 'jakh.purchase.request', self.company.id, self.spec(
                {'kind': 'approval', 'decision': 'approved'}, [{'kind': 'submit'}]))

    # ------------------------------------------------------------------ lifecycle, dry run, history

    def test_lifecycle_testing_runs_only_for_the_owner(self):
        rule = self.rule('jakh.document', self.spec({'kind': 'create'}, [self.todo('Lifecycle')]), stage='draft')
        self.assertEqual(rule._stage(), 'draft')
        self.assertFalse(self.activities(self.document('L-DRAFT'), 'Lifecycle'), 'A draft never runs')
        self.Rule.set_stage(rule.id, 'testing')
        self.assertFalse(rule.cron_id.active)
        self.assertFalse(self.activities(self.document('L-OTHER'), 'Lifecycle'), 'Testing: another person\'s record does not start it')
        mine = self.env['jakh.document'].with_user(self.owner).create({'name': 'Mine', 'code': 'FLOW-L-MINE', 'project_id': self.project.id})
        self.assertEqual(len(self.activities(mine, 'Lifecycle')), 1, 'Testing: the owner\'s own save starts it')
        self.Rule.set_stage(rule.id, 'live')
        self.assertTrue(rule.cron_id.active)
        self.assertEqual(len(self.activities(self.document('L-LIVE'), 'Lifecycle')), 1)
        self.Rule.set_stage(rule.id, 'paused')
        self.assertFalse(rule.cron_id.active, 'Pausing stops the schedule')
        self.assertFalse(self.activities(self.document('L-PAUSED'), 'Lifecycle'))
        self.Rule.set_stage(rule.id, 'live')
        with self.assertRaises(UserError):
            self.Rule.save_rule('Live edit', 'jakh.document', self.company.id, self.spec({'kind': 'create'}, [self.todo()]), rule.id)
        payload = next(item for item in self.Rule.get_automation_catalog()['rules'] if item['id'] == rule.id)
        self.assertEqual(payload['stage'], 'live')
        events = self.env['jakh.audit.event'].sudo().search([('resource_model', '=', rule._name), ('resource_id', '=', rule.id)])
        self.assertTrue({'automation.testing', 'automation.live', 'automation.paused'} <= set(events.mapped('operation')))

    def test_dry_run_on_one_record_changes_nothing(self):
        rule = self.rule('jakh.document', self.spec({'kind': 'save', 'fields': ['authority']}, [
            self.todo('Dry', {'type': 'field', 'field': 'project_id.user_id'}),
            {'kind': 'set', 'field': 'effective_date', 'value': '2026-12-24'}],
            [{'field': 'code', 'operator': 'ilike', 'value': 'DRY'}]), stage='draft')
        document = self.document('DRY')
        activities = self.env['mail.activity'].sudo().search_count([])
        result = self.Rule.dry_run(rule.id, document.id)
        self.assertTrue(result['would_run'])
        self.assertEqual([check['passed'] for check in result['conditions']], [True])
        self.assertIn(self.pm.name, result['actions'][0]['text'])
        self.assertTrue(all(action['allowed'] for action in result['actions']))
        self.assertEqual(self.env['mail.activity'].sudo().search_count([]), activities, 'Nothing was scheduled')
        self.assertFalse(document.effective_date, 'Nothing was written')
        self.assertFalse(self.env['jakh.designer.automation.receipt'].sudo().search([('rule_id', '=', rule.id)]))
        other = self.document('OTHER')
        self.assertFalse(self.Rule.dry_run(rule.id, other.id)['would_run'])

    def test_history_on_the_record_and_run_log_per_rule(self):
        rule = self.rule('jakh.purchase.request', self.spec({'kind': 'create'}, [self.todo('History')]))
        request = self._requisition()
        history = self.env['jakh.designer.automation'].with_user(self.director).get_record_history(request._name, request.id)
        self.assertEqual(len(history), 1, 'Anyone who may read the record sees its automation history')
        self.assertEqual((history[0]['rule'], history[0]['status']), (rule.name, 'done'))
        self.assertIn('History', history[0]['text'])
        log = self.Rule.get_rule_history(rule.id)
        self.assertEqual(log['deliveries'][0]['record'], request.display_name)
        self.assertTrue(log['log'], 'Stage changes are in the run log')
        arch = self.env['jakh.purchase.request'].get_view(self.env.ref('jakh_operations.request_form').id, 'form')['arch']
        self.assertIn('jakh_automation_history', arch)

    def test_approval_engine_decisions_raise_events(self):
        calls = []
        Automation = type(self.env['jakh.designer.automation'])
        revision_model = 'jakh.project.budget.revision'
        wbs = self.env['jakh.wbs'].with_user(self.director).create({'name': 'Flow WBS 2', 'code': 'FLOW-WBS-2',
                                                                   'project_id': self.project.id, 'budget_amount': 1000})
        wbs.action_release()
        revision = self.env[revision_model].with_user(self.pm).create({'name': 'Flow revision', 'wbs_id': wbs.id,
                                                                      'proposed_budget': 1050, 'reason': 'Flow'})
        revision.action_submit()
        with patch.object(Automation, '_jakh_hooked', lambda self, records: True), \
                patch.object(Automation, '_jakh_event', lambda self, records, kind, **kw: calls.append((records, kind, kw.get('decision')))):
            revision.with_user(self.director).action_approve()
        self.assertIn((revision, 'approval', 'approved'), calls)

    def test_demo_phase_helpers_on_synthetic_records(self):
        """scripts/demo_r44_automation.py: the window reaches one of the manager's projects; its rule and reports
        validate and the rule gives the project's manager the to-do."""
        phase = demo_phase()
        today = fields.Date.context_today(self.owner)
        self.project.write({'date_start': today, 'date': today + timedelta(days=45)})
        self.assertEqual(phase.window(self.env, self.company, self.pm), 60)
        saved = self.Rule.save_rule(phase.RULE_NAME, 'project.project', self.company.id, phase.rule_spec(60))
        self.Rule.set_stage(saved['id'], 'live')
        self.Rule.run_rule_now(saved['id'])
        self.assertEqual(self.activities(self.project, phase.TODO).user_id, self.pm)
        far = self.env['project.project'].create({'name': 'Flow far project', 'company_id': self.company.id, 'user_id': self.pm.id,
                                                  'date_start': today, 'date': today + timedelta(days=200)})
        self.assertFalse(self.activities(far, phase.TODO), 'Outside the window')
        Report = self.env['jakh.designer.report'].with_user(self.owner).with_context(allowed_company_ids=[self.company.id])
        for model, spec in (('purchase.order', phase.PO_SPEC), ('project.project', phase.PROJECT_SPEC)):
            report = Report.save_report('Demo ' + model, model, self.company.id, spec)
            self.assertTrue(Report.get_report_data(report['id'])['columns'])

    def test_upgrade_step_stops_schedules_of_rules_that_are_not_running(self):
        """migrations/20.0.1.3.0/post-automation.py: before R44 a paused rule kept its schedule active. The step writes
        only ir_cron, never a rule row (protected table)."""
        rule = self.rule('jakh.document', self.spec({'kind': 'date', 'field': 'effective_date', 'offset': 0}, [self.todo()]))
        live = self.rule('jakh.document', self.spec({'kind': 'date', 'field': 'effective_date', 'offset': 0}, [self.todo('Live')]), name='Live')
        # A rule paused before R44: not enabled, its schedule still active.
        self.env.cr.execute('UPDATE jakh_designer_automation SET enabled = FALSE, stage = NULL, last_error = %s WHERE id = %s',
                            ['Population limit exceeded; rule paused.', rule.id])
        rule.invalidate_recordset()
        self.assertTrue(rule.cron_id.active)
        self.env.flush_all()
        self.env.cr.execute('SELECT md5(string_agg(to_jsonb(a)::text, \'\' ORDER BY id)) FROM jakh_designer_automation a')
        before = self.env.cr.fetchone()[0]
        path = Path(__file__).resolve().parents[1] / 'migrations/20.0.1.3.0/post-automation.py'
        spec = importlib.util.spec_from_file_location('jakh_designer_post_automation', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.migrate(self.env.cr, '20.0.1.2.2')
        self.env.invalidate_all()
        self.assertFalse(rule.cron_id.active, 'The paused rule no longer runs every five minutes')
        self.assertTrue(live.cron_id.active, 'A live rule keeps its schedule')
        self.env.cr.execute('SELECT md5(string_agg(to_jsonb(a)::text, \'\' ORDER BY id)) FROM jakh_designer_automation a')
        self.assertEqual(self.env.cr.fetchone()[0], before, 'No rule row changed')
        self.assertEqual(rule._stage(), 'paused')
