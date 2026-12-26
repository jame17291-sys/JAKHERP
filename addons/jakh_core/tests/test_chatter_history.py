"""Document history in the chatter (release R44, 18 November 2026): the product sweep and the helpers that rebuild a
document's missing history from stored facts only (jakh_core/chatter_history.py)."""
from datetime import timedelta

from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import SQL

from odoo.addons.jakh_core import chatter_history as history
from odoo.addons.jakh_core.models.approvals import _models_with_approval

SEEDED = {'tracking_disable': True, 'mail_create_nolog': True, 'mail_create_nosubscribe': True}


@tagged('post_install', '-at_install', 'jakh')
class TestChatterHistory(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(cls.env, login='jakh.history.manager', groups='jakh_core.group_manager', lang='en_US')
        cls.owner = new_test_user(cls.env, login='jakh.history.owner', groups='jakh_core.group_manager', lang='en_US')
        cls.project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'History project', 'company_id': cls.env.company.id, 'user_id': cls.manager.id})

    def seeded_wbs(self, code):
        """A WBS line as the demonstration seeds made them: no creation entry, no tracking."""
        return self.env['jakh.wbs'].with_user(self.manager).with_context(**SEEDED).create({
            'name': 'History line ' + code, 'code': code, 'project_id': self.project.id})

    def messages(self, record):
        return history.messages_by_record(record)[record.id]

    def test_every_listed_document_has_a_chatter_its_status_tracked_and_a_form_chatter(self):
        for name in history.HISTORY_MODELS:
            if name not in self.env:
                continue
            with self.subTest(model=name):
                Model = self.env[name]
                self.assertIn('message_ids', Model._fields, 'a chatter')
                self.assertTrue(getattr(Model._fields['state'], 'tracking', None), 'its status tracked')
                self.assertIn('state', Model._track_get_fields())
                arch = Model.get_views([(False, 'form')])['views']['form']['arch']
                self.assertTrue('<chatter' in arch or 'oe_chatter' in arch, 'the chatter on its form')
        self.assertFalse(set(history.HISTORY_MODELS) & set(history.NOT_DOCUMENTS))
        self.assertLessEqual(set(_models_with_approval(self.env)), set(history.HISTORY_MODELS), 'every document of My Approvals')

    def test_no_document_is_left_out_of_the_sweep(self):
        """Every JAKH model with a stored status and a workflow action is listed, or named as not a document."""
        unlisted = []
        for name, Model in self.env.registry.items():
            if not name.startswith('jakh.') or Model._abstract or Model._transient:
                continue
            state = Model._fields.get('state')
            if not (state and state.store and state.type == 'selection'):
                continue
            if any(hasattr(Model, action) for action in history.WORKFLOW_ACTIONS) and name not in history.HISTORY_MODELS \
                    and name not in history.NOT_DOCUMENTS:
                unlisted.append(name)
        self.assertEqual(unlisted, [])

    def test_missing_history_is_rebuilt_from_stored_facts(self):
        line = self.seeded_wbs('HIS-01')
        line.with_user(self.manager).with_context(**SEEDED).action_release()
        self.assertEqual(self.messages(line), [], 'seeded without history')
        event = self.env['jakh.audit.event'].sudo().search([('resource_model', '=', 'jakh.wbs'), ('resource_id', '=', line.id)])
        self.assertEqual(event.operation, 'wbs.released')
        planned = history.plan(line)[line.id]
        self.assertEqual(planned['created'], (line.create_date, self.manager))
        self.assertEqual([(row[1], row[2], row[3]) for row in planned['statuses']], [(self.manager, 'draft', 'released')])
        self.assertIsNone(planned['setup'])
        mail_before = self.env['mail.mail'].sudo().search_count([])
        notified_before = self.env['mail.notification'].sudo().search_count([])
        counts = history.apply(line, {line.id: planned}, self.owner, lambda record, label: 'Setup: ' + label)
        self.assertEqual(counts, {'created': 1, 'statuses': 1, 'setup': 0})
        created, released = self.messages(line)
        self.assertEqual((created.author_id, history.plain(created.body)), (self.manager.partner_id, line.with_context(lang='en_US')._creation_message()))
        self.assertLess(abs((created.date - line.create_date).total_seconds()), 1, 'at its creation time')
        label = line._fields['state']._description_string(line.with_context(lang='en_US').env)
        self.assertEqual((released.author_id, released.message_type, history.plain(released.body)),
                         (self.manager.partner_id, 'tracking', 'Draft → Released (%s)' % label))
        self.assertLess(abs((released.date - event.create_date).total_seconds()), 1, 'at the time of the business event')
        self.assertTrue(created.is_internal and released.is_internal and created.subtype_id == self.env.ref('mail.mt_note'))
        self.assertEqual(self.env['mail.mail'].sudo().search_count([]), mail_before, 'nothing mailed')
        self.assertEqual(self.env['mail.notification'].sudo().search_count([]), notified_before, 'nobody notified')
        self.assertFalse(line.message_follower_ids, 'nobody subscribed')
        self.assertEqual(history.plan(line), {}, 'a second pass writes nothing')

    def test_a_status_without_evidence_is_a_setup_entry_never_a_guessed_person(self):
        line = self.seeded_wbs('HIS-02')
        self.env.flush_all()
        self.env.cr.execute(SQL("UPDATE jakh_wbs SET state = 'released' WHERE id = %s", line.id))
        line.invalidate_recordset(['state'])
        planned = history.plan(line)[line.id]
        self.assertEqual(planned['statuses'], [])
        self.assertEqual(planned['setup'], (line.create_date, 'released'))
        history.apply(line, {line.id: planned}, self.owner, lambda record, label: 'Status at setup: ' + label)
        setup = self.messages(line)[-1]
        self.assertEqual((setup.author_id, history.plain(setup.body)), (self.owner.partner_id, 'Status at setup: Released'))

    def test_existing_history_is_kept(self):
        line = self.env['jakh.wbs'].with_user(self.manager).create({
            'name': 'History line with its log', 'code': 'HIS-03', 'project_id': self.project.id})
        self.assertTrue(history.has_creation_entry(line, self.messages(line)), 'the engine wrote its creation entry')
        self.assertEqual(history.plan(line), {}, 'nothing to add on a draft with its creation entry')
        # A record whose status is already tracked keeps its status history as it is.
        tracked = self.seeded_wbs('HIS-04')
        tracked.with_context(**SEEDED).action_release()
        history.post_status(tracked, tracked.create_date, self.manager, 'draft', 'released')
        planned = history.plan(tracked)[tracked.id]
        self.assertEqual((planned['statuses'], planned['setup']), ([], None))
        self.assertTrue(planned['created'])

    def test_facts_about_one_change_are_one_entry_at_the_latest_time(self):
        line = self.seeded_wbs('HIS-05')
        start = line.create_date
        facts = [(start, self.manager, 'released', 'event:1'), (start + timedelta(minutes=3), self.manager, 'released', 'field:x'),
                 (start + timedelta(minutes=1), self.env['res.users'], 'released', 'event:2')]
        entries = history.status_entries(line, facts)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0][:4], (start + timedelta(minutes=3), self.manager, 'draft', 'released'))
        self.assertEqual(entries[0][4], ['event:1', 'field:x'], 'a fact without a person is never used')
