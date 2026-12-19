"""Site notes and the new watches (JA-48, JA-93, JA-49, JA-50, JA-94, JA-51, JA-95, JA-96, JA-52, JA-54, JA-55,
JA-98, JA-99), with a fake Claude client, on a fresh synthetic database."""
import base64
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from ..models import ask as ask_module
from ..models import site as site_module
from .common import CONTEXT, CommercialFixtures, FakeClient, make_ready, message, tool_use


@tagged('post_install', '-at_install')
class SiteNotesCase(CommercialFixtures):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        mine = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        cls.foreman = new_test_user(cls.env, login='qa.assistant.foreman', groups='jakh_core.group_technical',
                                    context=CONTEXT, **mine)
        cls.qs = new_test_user(cls.env, login='qa.assistant.qs', groups='jakh_core.group_commercial', context=CONTEXT, **mine)
        cls.hse = new_test_user(cls.env, login='qa.assistant.hse', groups='jakh_core.group_quality', context=CONTEXT, **mine)
        cls.project.sudo().message_subscribe(partner_ids=(cls.foreman | cls.qs | cls.hse).partner_id.ids)
        cls.project.sudo().privacy_visibility = 'employees'

    def setUp(self):
        super().setUp()
        make_ready(self, (self.foreman, self.manager, self.admin))

    def notes(self, user=None):
        return self.env['jakh.assistant.voice.note'].with_user(user or self.foreman).with_company(self.company) \
            .with_context(jakh_assistant_sync=True)

    def diary_reply(self):
        return message([tool_use('site_diary', {
            'work_done': [{'description': 'Blockwork to level 2', 'quantity': 40, 'unit': 'Units', 'boq_item_id': self.item.id,
                           'location': 'Level 2'},
                          {'description': 'Screed', 'quantity': 12, 'unit': 'm2', 'boq_item_id': None, 'location': None}],
            'labour': [{'trade': 'Masons', 'workers': 6, 'hours': 9, 'subcontractor': None}],
            'equipment': [{'name': 'Scissor lift', 'units': 1, 'hours': 2, 'idle_hours': 6, 'hired': True, 'broken_down': True}],
            'delays': 'Pump arrived late.',
            'safety': [{'observation': 'Open edge on level 2 without a guardrail', 'photo': 1}],
            'questions': []}, 's1')], 'tool_use')

    def process(self, replies):
        client = FakeClient(replies)
        with patch.object(ask_module, 'CLIENT_FACTORY', lambda: client):
            self.env['jakh.assistant.voice.note'].with_context(jakh_assistant_sync=True)._cron_process()
        return client

    def typed_note(self):
        state = self.notes().start_note(self.project.id, 'phone-1', kind='text',
                                        text='Masons did 40 blocks on level 2, screed 12 m2. Lift broke down.')
        self.notes().browse(state['id']).add_photo('p1', 'edge.jpg', base64.b64encode(b'\xff\xd8synthetic').decode())
        return state['id']

    def test_typed_note_to_draft_hse_flag_and_nothing_in_the_diary_until_confirmed(self):
        diaries = self.env['jakh.site.diary'].search_count([])
        note_id = self.typed_note()
        again = self.notes().start_note(self.project.id, 'phone-1', kind='text', text='duplicate')
        self.assertEqual(again['id'], note_id)              # saved once
        client = self.process([self.diary_reply()])
        note = self.env['jakh.assistant.voice.note'].browse(note_id)
        self.assertEqual(note.state, 'to_check')
        self.assertEqual(client.requests[0]['tools'][0]['name'], 'site_diary')
        self.assertEqual(client.requests[0]['output_config'], {'effort': 'medium'})
        # The unmapped screed became a question; the mapped blockwork kept its BOQ item.
        self.assertTrue(any('Screed' in row['text'] for row in note.questions_json))
        self.assertEqual(note.draft_json['work_done'][0]['boq_item_id'], self.item.id)
        # HSE heard at once, with the photo; nothing in the diary yet.
        alert = self.env['mail.message'].sudo().search([('partner_ids', 'in', self.hse.partner_id.id),
                                                         ('subject', 'like', 'Possible hazard')])
        self.assertTrue(alert)
        self.assertEqual(alert.attachment_ids, note.photo_ids)
        self.assertTrue(note.hse_notified_at)
        self.assertEqual(self.env['jakh.site.diary'].search_count([]), diaries)
        with self.assertRaises(AccessError):
            self.notes(self.qs).browse(note_id).confirm()
        # The foreman answers, edits and confirms.
        translated = message([{'type': 'text', 'text': 'أعمال البلوك في الطابق الثاني'}])
        client = FakeClient([translated])
        with patch.object(ask_module, 'CLIENT_FACTORY', lambda: client):
            self.notes().browse(note_id).answer({'0': 'Floor screed item S2'}, {'delays': 'Pump arrived 2 hours late.'})
            state = self.notes().browse(note_id).confirm()
        self.assertEqual(state['state'], 'confirmed')
        diary = note.diary_entry_id
        self.assertEqual((diary.create_uid, diary.state), (self.foreman, 'draft'))
        self.assertEqual(diary.drafted_by_assistant, note)
        self.assertIn('Blockwork to level 2', diary.work_done)
        self.assertIn('Floor screed item S2', diary.work_done)
        self.assertEqual(diary.delays, 'Pump arrived 2 hours late.')
        self.assertEqual((diary.manpower_line_ids.trade, diary.manpower_line_ids.count), ('Masons', 6))
        self.assertEqual(diary.equipment_line_ids.idle_hours, 6)
        self.assertEqual(diary.jakh_translation, 'أعمال البلوك في الطابق الثاني')
        self.assertEqual(note.audio_delete_after, fields.Date.context_today(note) + timedelta(days=90))
        # Follow-ons: BOQ progress to the QS team, the hire deduction and the repair, as proposals only.
        proposals = self.env['jakh.assistant.proposal'].sudo().search([('kind', '=', 'follow_on')])
        teams = sorted(proposal.payload_json['team'] for proposal in proposals)
        self.assertEqual(teams, ['boq_progress', 'hire_deduction', 'repair'])
        progress = proposals.filtered(lambda row: row.payload_json['team'] == 'boq_progress')
        self.assertTrue(progress.approver_id.has_group('jakh_core.group_commercial'))
        self.assertEqual(progress.status, 'proposed')

    def test_voice_upload_resumes_without_doubling_and_waits_for_a_supplier(self):
        audio = b'0123456789'
        state = self.notes().start_note(self.project.id, 'phone-2', size=len(audio), mimetype='audio/webm')
        note = self.notes().browse(state['id'])
        state = note.upload_chunk(0, base64.b64encode(audio[:6]).decode())
        self.assertEqual(state['received'], 6)
        state = note.upload_chunk(0, base64.b64encode(audio[:6]).decode())      # resent after a cut: ignored
        self.assertEqual(state['received'], 6)
        with self.assertRaises(UserError):
            note.upload_chunk(8, base64.b64encode(audio[8:]).decode())
        state = note.upload_chunk(6, base64.b64encode(audio[6:]).decode())
        self.assertEqual(state['state'], 'waiting_transcript')
        self.assertEqual(bytes(note.sudo().audio_file_id.raw), audio)
        state = note.type_instead('Masons did 40 blocks.')
        self.assertEqual(state['state'], 'drafting')

    def test_transcription_through_the_chosen_supplier(self):
        audio = b'abcd'
        with patch.object(site_module, 'TRANSCRIBER', lambda env, data, mimetype, language: ('Masons did 40 blocks.', 'en')):
            state = self.notes().start_note(self.project.id, 'phone-3', size=len(audio))
            note = self.notes().browse(state['id'])
            state = note.upload_chunk(0, base64.b64encode(audio).decode())
            self.assertEqual(state['state'], 'transcribing')
            self.process([self.diary_reply()])
        self.assertEqual(note.sudo().transcript, 'Masons did 40 blocks.')
        self.assertEqual(note.sudo().state, 'to_check')

    def test_audio_is_deleted_90_days_after_confirmation(self):
        state = self.notes().start_note(self.project.id, 'phone-4', size=2)
        note = self.env['jakh.assistant.voice.note'].browse(state['id'])
        audio = note.audio_file_id
        note.audio_delete_after = fields.Date.context_today(note) - timedelta(days=1)
        self.process([])
        self.assertFalse(audio.exists())


@tagged('post_install', '-at_install')
class WatchesCase(CommercialFixtures):
    def setUp(self):
        super().setUp()
        make_ready(self, (self.manager, self.plain, self.admin))

    def test_a_confirmed_rule_watch_posts_to_its_owner_only(self):
        guarantee = self.env['jakh.bank.guarantee'].with_user(self.finance).create({
            'name': 'QA watch guarantee', 'kind': 'performance', 'bank_id': self.supplier.id,
            'partner_id': self.client_partner.id, 'contract_id': self.contract.id,
            'amount': 1000, 'issue_date': fields.Date.today() - timedelta(days=100),
            'expiry_date': fields.Date.today() + timedelta(days=60)})
        guarantee.with_user(self.finance).action_activate()
        Watch = self.env['jakh.assistant.watch'].with_user(self.manager).with_company(self.company)
        with self.assertRaises(UserError):
            Watch.add_confirmed('Bad', 'rule', {'rule': 'subcontractor_insurance', 'days': 30})
        with self.assertRaises(UserError):
            self.env['jakh.assistant.watch'].with_user(self.plain).add_confirmed('x', 'rule', {'rule': 'guarantee_expiry'})
        Watch.add_confirmed('Guarantees within 90 days', 'rule', {'rule': 'guarantee_expiry', 'days': 90})
        self.env['jakh.assistant.brief']._build_company(self.company)
        items = self.env['jakh.assistant.brief.item'].sudo().search([('watch_key', '=', 'custom')])
        self.assertEqual(items.user_id, self.manager)
        self.assertIn('QA watch guarantee', str(items.text_json))

    def test_add_a_watch_from_words_needs_confirmation_and_says_when_nothing_fits(self):
        Watch = self.env['jakh.assistant.watch'].with_user(self.manager).with_company(self.company)
        before = self.env['jakh.assistant.watch'].sudo().search_count([])
        nothing = message([tool_use('watch_from_words', {
            'fits': False, 'name': '', 'template': None, 'metric': None, 'op': None, 'value': None, 'project_name': None,
            'rule': None, 'days': None, 'reason': 'JAKH does not record subcontractor insurance yet.'}, 'w1')], 'tool_use')
        fits = message([tool_use('watch_from_words', {
            'fits': True, 'name': 'Villa margin under 8%', 'template': 'report_threshold', 'metric': 'forecast_margin_percent',
            'op': 'below', 'value': 8, 'project_name': 'Villa 12', 'rule': None, 'days': None, 'reason': ''}, 'w2')], 'tool_use')
        client = FakeClient([nothing, fits])
        with patch.object(ask_module, 'CLIENT_FACTORY', lambda: client):
            answer = Watch.interpret('Tell me when a subcontractor\'s insurance is 30 days from expiry')
            proposal = Watch.interpret('Tell me when the villa margin drops under 8%')
        self.assertFalse(answer['fits'])
        self.assertIn('insurance', answer['reason'])
        self.assertTrue(proposal['fits'])
        self.assertEqual(proposal['params']['project_id'], self.project.id)
        self.assertEqual(self.env['jakh.assistant.watch'].sudo().search_count([]), before)   # nothing until confirmed
        watch_id = Watch.add_confirmed(proposal['name'], proposal['template'], proposal['params'])
        self.assertEqual([row['id'] for row in Watch.my_watches()], [watch_id])
        with self.assertRaises(UserError):
            self.env['jakh.assistant.watch'].with_user(self.admin).browse(watch_id).stop()
        Watch.browse(watch_id).stop()
        self.assertEqual(Watch.my_watches(), [])

    def test_margin_and_cash_rules_never_guess(self):
        Brief = self.env['jakh.assistant.brief']
        self.assertIsNone(Brief._margin_percent({'revised_revenue': 0, 'forecast_margin': 10}))
        self.assertAlmostEqual(Brief._margin_percent({'revised_revenue': 200, 'forecast_margin': 20}), 10.0)
        today = fields.Date.today()
        self.assertEqual(Brief._watch_margin_slip(self.company, today), [])
        self.assertEqual(Brief._payment_days(self.company, today), {})
        self.assertIsInstance(Brief._watch_cash_gap(self.company, today), list)
