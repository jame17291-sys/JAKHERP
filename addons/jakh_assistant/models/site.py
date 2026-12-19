"""Site notes (spec: "Site app and voice"; tickets JA-48, JA-93, JA-49, JA-50, JA-94, JA-51, JA-95, JA-96,
JA-52).

The foreman records a voice note (or types one) and adds photos in the Site notes screen. Notes made
without signal wait on the phone and upload in pieces; an upload cut off part-way resumes from the
last piece JAKH has, and a note is never saved twice (each carries the phone's own id).

A voice note is transcribed by the company's speech-to-text supplier. Choosing that supplier is the
owner's decision (JA-47) and needs its own account and data agreement, so none is set up yet: until it
is, voice notes wait and the foreman can type the note instead. Audio is deleted 90 days after the
diary entry is confirmed.

The note is drafted into a diary entry (lib/sitenotes.py), with every quantity mapped to a BOQ item
or turned into a question. Possible hazards go to the HSE officers at once, with the photo. Nothing
is saved to the diary until the foreman confirms; the project manager then reads the entry in their
own language with the foreman's original beside it, and each follow-on (BOQ progress, a hire
deduction, a repair) goes to the right team as a proposal that changes nothing until approved.
"""
import base64
from datetime import timedelta
import logging

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.jakh_ai import access as ai_access
from odoo.addons.jakh_ai.models.review import estimate_cost

from ..lib import request as request_lib
from ..lib import sitenotes as site_lib

_logger = logging.getLogger(__name__)

NOTE_STATES = [('uploading', 'Uploading'), ('waiting_transcript', 'Waiting for transcription set-up'),
               ('transcribing', 'Transcribing'), ('drafting', 'Drafting'), ('to_check', 'For the foreman to check'),
               ('confirmed', 'Confirmed'), ('failed', 'Failed')]
TRANSCRIPTION_PROVIDER = 'jakh_assistant.transcription_provider'
AUDIO_DAYS = 90
MAX_AUDIO_BYTES = 25 * 1024 * 1024
MAX_CHUNK_BYTES = 512 * 1024
# A test hook, and the place a chosen supplier plugs in: a callable (env, audio bytes, mimetype, language)
# returning (transcript, detected language).
TRANSCRIBER = None
FOLLOW_ON_TEAMS = {
    'boq_progress': 'jakh_core.group_commercial',
    'hire_deduction': 'jakh_core.group_procurement',
    'repair': 'jakh_core.group_project_manager',
}


class SiteVoiceNote(models.Model):
    _inherit = 'jakh.assistant.voice.note'

    client_uid = fields.Char(string='Phone note id', readonly=True, index=True, copy=False)
    kind = fields.Selection([('voice', 'Voice'), ('text', 'Typed')], required=True, default='voice', readonly=True)
    state = fields.Selection(NOTE_STATES, string='Status', required=True, default='uploading', readonly=True)
    size = fields.Integer(string='Audio size', readonly=True)
    received = fields.Integer(string='Received', readonly=True)
    typed_text = fields.Text(string='Typed note', readonly=True)
    photo_ids = fields.Many2many('ir.attachment', 'jakh_assistant_voice_note_photo_rel', 'note_id', 'attachment_id',
                                 string='Photos', readonly=True)
    draft_json = fields.Json(string='Draft entry', readonly=True)
    questions_json = fields.Json(string='Questions', readonly=True)
    safety_json = fields.Json(string='Possible hazards', readonly=True)
    hse_notified_at = fields.Datetime(string='HSE told on', readonly=True)
    confirmed_at = fields.Datetime(string='Confirmed on', readonly=True)
    audio_delete_after = fields.Date(string='Audio deleted after', readonly=True)
    error = fields.Char(readonly=True)
    cost_usd = fields.Float(string='Cost (USD)', digits=(12, 6), readonly=True)

    _client_uid_unique = models.Constraint('UNIQUE(author_id, client_uid)', 'A note is saved once.')

    # ------------------------------------------------------------ the phone (JA-48, JA-93)

    @api.model
    def site_projects(self):
        projects = self.env['project.project'].search([], order='name', limit=200)
        return [{'id': project.id, 'name': project.display_name} for project in projects]

    def _own(self, note_id):
        note = self.sudo().browse(note_id).exists()
        if not note or note.author_id != self.env.user or note.company_id not in self.env.user.company_ids:
            raise AccessError(self.env._('That note is not yours.'))
        return note

    @api.model
    def start_note(self, project_id, client_uid, kind='voice', size=0, mimetype='audio/webm', language='en', text=''):
        """Start (or find again) a note from the phone. Returns its id, how much audio JAKH has and its status."""
        client_uid = str(client_uid or '')[:64]
        if not client_uid:
            raise UserError(self.env._('The note has no id from the phone.'))
        existing = self.sudo().search([('author_id', '=', self.env.uid), ('client_uid', '=', client_uid)], limit=1)
        if existing:
            return existing._phone_state()
        project = self.env['project.project'].browse(project_id).exists()
        if not project:
            raise UserError(self.env._('That project does not exist or you can\'t open it.'))
        project.check_access('read')
        if kind == 'text':
            if not (text or '').strip():
                raise UserError(self.env._('The note is empty.'))
            values = {'kind': 'text', 'typed_text': text.strip()[:20000], 'transcript': text.strip()[:20000],
                      'state': 'drafting'}
        else:
            if not 0 < int(size) <= MAX_AUDIO_BYTES:
                raise UserError(self.env._('A voice note can be up to 25 MB.'))
            values = {'kind': 'voice', 'size': int(size), 'state': 'uploading'}
        note = self.sudo().create(dict(values, project_id=project.id, author_id=self.env.uid, client_uid=client_uid,
                                       language='ar' if language == 'ar' else 'en'))
        if kind != 'text':
            note.audio_file_id = self.env['ir.attachment'].sudo().create({
                'name': 'site-note-%d' % note.id, 'raw': b'', 'mimetype': mimetype if str(mimetype).startswith('audio/')
                else 'audio/webm', 'res_model': self._name, 'res_id': note.id})
        else:
            note._wake()
        return note._phone_state()

    def upload_chunk(self, offset, data):
        """Append one piece of audio. A piece JAKH already has is ignored, so a resumed upload never doubles."""
        note = self._own(self.id)
        if note.state != 'uploading':
            return note._phone_state()
        piece = base64.b64decode(data or '')
        if len(piece) > MAX_CHUNK_BYTES:
            raise UserError(self.env._('Upload pieces are at most 512 KB.'))
        if offset < note.received:
            return note._phone_state()
        if offset > note.received:
            raise UserError(self.env._('A piece is missing: resend from %s.', note.received))
        audio = note.audio_file_id
        audio.raw = bytes(audio.raw or b'') + piece
        note.received = note.received + len(piece)
        if note.received >= note.size:
            note.state = 'transcribing' if self._provider() else 'waiting_transcript'
            note._wake()
        return note._phone_state()

    def add_photo(self, client_photo_uid, name, data, mimetype='image/jpeg'):
        note = self._own(self.id)
        key = 'site-photo:%s' % str(client_photo_uid)[:64]
        if note.photo_ids.filtered(lambda photo: photo.description == key):
            return note._phone_state()
        photo = self.env['ir.attachment'].sudo().create({
            'name': (name or 'photo.jpg')[:120], 'raw': base64.b64decode(data or ''), 'description': key,
            'mimetype': mimetype if str(mimetype).startswith('image/') else 'image/jpeg',
            'res_model': 'project.project', 'res_id': note.project_id.id})
        note.photo_ids = [Command.link(photo.id)]
        return note._phone_state()

    def type_instead(self, text):
        """While no speech-to-text supplier is set up, the foreman types the note."""
        note = self._own(self.id)
        if note.state not in ('waiting_transcript', 'uploading', 'failed') or not (text or '').strip():
            raise UserError(self.env._('This note can\'t take typed text now.'))
        note.write({'typed_text': text.strip()[:20000], 'transcript': text.strip()[:20000], 'state': 'drafting',
                    'error': False})
        note._wake()
        return note._phone_state()

    def _phone_state(self):
        self.ensure_one()
        labels = dict(self._fields['state']._description_selection(self.env))
        draft = self.draft_json or {}
        return {'id': self.id, 'client_uid': self.client_uid, 'state': self.state, 'state_label': labels[self.state],
                'received': self.received, 'size': self.size, 'project': self.project_id.display_name,
                'transcript': self.transcript or '', 'draft': draft, 'questions': self.questions_json or [],
                'safety': self.safety_json or [], 'error': self.error or '',
                'diary_id': self.diary_entry_id.id or False, 'work_text': site_lib.work_text(draft)}

    def screen(self):
        return self._own(self.id)._phone_state()

    @api.model
    def my_notes(self):
        notes = self.sudo().search([('author_id', '=', self.env.uid), ('company_id', 'in', self.env.user.company_ids.ids)],
                                   limit=30)
        return [note._phone_state() for note in notes]

    # ------------------------------------------------------------ processing (JA-49, JA-50, JA-94, JA-52)

    @api.model
    def _provider(self):
        return bool(TRANSCRIBER) or bool(self.env['ir.config_parameter'].sudo().get_str(TRANSCRIPTION_PROVIDER))

    def _wake(self):
        if self.env.context.get('jakh_assistant_sync'):
            return
        cron = self.env.ref('jakh_assistant.cron_site_notes', raise_if_not_found=False)
        if cron:
            cron.sudo()._trigger()

    @api.model
    def _cron_process(self):
        notes = self.sudo().search([('state', 'in', ('transcribing', 'drafting'))], order='id', limit=10)
        for note in notes:
            author = note.author_id
            if not author.active or note.company_id not in author.company_ids:
                note.write({'state': 'failed', 'error': 'author'})
                continue
            note.with_user(author).with_company(note.company_id)._process()
            if not self.env.context.get('jakh_assistant_sync'):
                self.env.cr.commit()
        # Pending: the audio deletion of confirmed notes past their date.
        due = self.sudo().search([('audio_delete_after', '<=', fields.Date.context_today(self)),
                                  ('audio_file_id', '!=', False)])
        for note in due:
            note.audio_file_id.unlink()
        return len(notes)

    def _process(self):
        self.ensure_one()
        note = self.sudo()
        if note.state == 'transcribing':
            try:
                transcript, language = self._transcribe(bytes(note.audio_file_id.raw or b''), note.audio_file_id.mimetype,
                                                        note.language)
            except Exception as error:      # noqa: BLE001 - shown to the foreman
                _logger.warning('Site note %s: transcription failed: %s', note.id, type(error).__name__)
                note.write({'state': 'failed', 'error': self.env._('The voice note could not be transcribed. Type it '
                                                                  'instead.')})
                return
            note.write({'transcript': transcript, 'language': language or note.language, 'state': 'drafting'})
        if note.state == 'drafting':
            self._draft_entry()

    @api.model
    def _transcribe(self, audio, mimetype, language):
        if TRANSCRIBER:
            return TRANSCRIBER(self.env, audio, mimetype, language)
        raise UserError(self.env._('No speech-to-text supplier is set up.'))

    def _boq_items(self):
        lines = self.env['jakh.project.contract.line'].search([('contract_id.project_id', '=', self.project_id.id),
                                                               ('contract_id.state', '=', 'active')], limit=300)
        return [{'id': line.id, 'code': line.code or '', 'name': line.name or '', 'unit': line.uom_id.name or ''}
                for line in lines]

    def _draft_entry(self):
        """Draft the diary entry as the foreman, with their rights (lib/sitenotes.py)."""
        note = self.sudo()
        today = fields.Date.context_today(self)
        diary = self.env['jakh.site.diary'].search([('project_id', '=', note.project_id.id), ('date', '=', today)],
                                                   limit=1)
        boq = self._boq_items()
        photos = [(photo.mimetype, bytes(photo.raw or b'')) for photo in note.photo_ids]
        params = ai_access.params(self.env)
        work = request_lib.build('site', {'currency': note.company_id.currency_id.name or 'AED'}, [], {
            'name': self.env.user.name, 'language': note.language}, [{'role': 'user', 'content': '-'}], params['geo'])
        built = site_lib.request(work, note.transcript or '', note.language or 'en', boq, diary.work_done or '', photos)
        try:
            client = self.env['jakh.assistant.ask']._client()
        except Exception as error:      # noqa: BLE001 - no key or SDK: shown on the note
            note.write({'state': 'failed', 'error': self.env._('The assistant is not set up yet.')})
            _logger.warning('Site note %s: no client: %s', note.id, type(error).__name__)
            return
        draft, rows, code = site_lib.call_tool(client, built, site_lib.DIARY_TOOL)
        cost = estimate_cost(rows, built.get('model'), params['geo'])
        if draft is None:
            note.write({'state': 'failed', 'cost_usd': note.cost_usd + cost,
                        'error': self.env._('The draft could not be made (%s). Try again or write the diary by hand.',
                                            code)})
            return
        draft, questions = site_lib.map_work(draft, boq, note.language or 'en')
        note.write({'draft_json': draft, 'questions_json': [{'text': text, 'answer': ''} for text in questions],
                    'safety_json': draft.get('safety') or [], 'state': 'to_check', 'cost_usd': note.cost_usd + cost,
                    'error': False})
        if draft.get('safety'):
            self._tell_hse(draft['safety'])

    def _tell_hse(self, hazards):
        """JA-52: possible hazards go to the HSE officers at once, with the photo; never "safe"."""
        note = self.sudo()
        officers = self.env['res.users'].sudo().search([('company_ids', 'in', note.company_id.id), ('share', '=', False)])
        officers = officers.filtered(lambda user: user.has_group('jakh_core.group_quality'))
        if not officers:
            return
        photos = list(note.photo_ids)
        attachments = []
        lines = []
        for hazard in hazards:
            number = hazard.get('photo')
            if number and 0 < number <= len(photos):
                attachments.append(photos[number - 1].id)
            lines.append('- %s' % hazard.get('observation'))
        self.env['mail.thread'].sudo().message_notify(
            partner_ids=officers.partner_id.ids, attachment_ids=list(set(attachments)),
            subject=self.env._('Possible hazard reported on %s', note.project_id.display_name),
            body=self.env._('%(name)s\'s site note mentions possible hazards. The assistant never marks an area safe; '
                            'check on site.\n%(lines)s', name=note.author_id.name, lines='\n'.join(lines)))
        note.hse_notified_at = fields.Datetime.now()

    # ------------------------------------------------------------ the foreman's check (JA-51) and after (JA-95, JA-96)

    def answer(self, answers=None, edits=None):
        """The foreman's answers to the questions and edits to the draft."""
        note = self._own(self.id)
        if note.state != 'to_check':
            raise UserError(self.env._('This note is not waiting for your check.'))
        questions = list(note.questions_json or [])
        for index, text in (answers or {}).items():
            index = int(index)
            if 0 <= index < len(questions):
                questions[index] = dict(questions[index], answer=str(text)[:500])
        draft = dict(note.draft_json or {})
        for key in ('delays',):
            if key in (edits or {}):
                draft[key] = str(edits[key])[:4000] or None
        if 'work_text' in (edits or {}):
            draft['work_text'] = str(edits['work_text'])[:8000]
        note.write({'questions_json': questions, 'draft_json': draft})
        return note._phone_state()

    def confirm(self):
        """Save the entry to the site diary, as the foreman. Nothing reaches the diary before this."""
        note = self._own(self.id)
        if note.state != 'to_check':
            raise UserError(self.env._('This note is not waiting for your check.'))
        draft = note.draft_json or {}
        answered = [row for row in note.questions_json or [] if row.get('answer')]
        work = draft.get('work_text') or site_lib.work_text(draft) or note.transcript or '-'
        if answered:
            work += '\n' + '\n'.join('%s %s' % (row['text'], row['answer']) for row in answered)
        Diary = self.env['jakh.site.diary']
        today = fields.Date.context_today(self)
        values = {
            'project_id': note.project_id.id, 'date': today, 'work_done': work, 'delays': draft.get('delays') or False,
            'hse_notes': '\n'.join(row.get('observation') or '' for row in draft.get('safety') or []) or False,
            'drafted_by_assistant': 'jakh.assistant.voice.note,%d' % note.id,
            'jakh_original_language': note.language or 'en',
            'manpower_line_ids': [Command.create({'trade': row['trade'][:120], 'count': max(1, int(row.get('workers') or 1)),
                                                  'hours': row.get('hours') or 8, 'party': row.get('subcontractor') or False})
                                  for row in draft.get('labour') or [] if row.get('trade')],
            'equipment_line_ids': [Command.create({'name': row['name'][:120], 'count': max(1, int(row.get('units') or 1)),
                                                   'hours': row.get('hours') or 0, 'idle_hours': row.get('idle_hours') or 0})
                                   for row in draft.get('equipment') or [] if row.get('name')],
            'photo_ids': [Command.set(note.photo_ids.ids)],
        }
        diary = Diary.create(values)
        note.write({'diary_entry_id': diary.id, 'state': 'confirmed', 'confirmed_at': fields.Datetime.now(),
                    'audio_delete_after': today + timedelta(days=AUDIO_DAYS)})
        note.with_user(self.env.user)._follow_ons(diary)
        note.with_user(self.env.user)._translate(diary)
        return note._phone_state()

    def _follow_ons(self, diary):
        """JA-96: each follow-on becomes a proposal to the team that owns it; nothing changes until approved."""
        note = self.sudo()
        draft = note.draft_json or {}
        Proposal = self.env['jakh.assistant.proposal']
        found = []
        for line in draft.get('work_done') or []:
            if line.get('boq_item_id') and line.get('quantity'):
                found.append(('boq_progress', ('jakh.project.contract.line', line['boq_item_id']), self.env._(
                    'Record BOQ progress from the site diary: %(text)s, %(qty)s %(unit)s.', text=line['description'],
                    qty=line['quantity'], unit=line.get('unit') or '')))
        for row in draft.get('equipment') or []:
            if row.get('hired') and row.get('idle_hours'):
                found.append(('hire_deduction', ('jakh.site.diary', diary.id), self.env._(
                    'Hired %(name)s stood idle %(hours)s hours: ask for a hire deduction.', name=row['name'],
                    hours=row['idle_hours'])))
            if row.get('broken_down'):
                found.append(('repair', ('jakh.site.diary', diary.id), self.env._(
                    '%s broke down on site: arrange a repair.', row['name'])))
        for team, (model, record_id), summary in found:
            approver = self._team_member(FOLLOW_ON_TEAMS[team])
            if not approver:
                continue
            record = self.env[model].sudo().browse(record_id).exists()
            if not record:
                continue
            Proposal._propose('follow_on', {'record': Proposal._ref(record), 'summary': summary, 'team': team,
                                            'diary': diary.id}, approver)

    def _team_member(self, group):
        users = self.env['res.users'].sudo().search([('company_ids', 'in', self.company_id.id), ('share', '=', False),
                                                     ('active', '=', True)], order='id')
        team = users.filtered(lambda user: user.has_group(group))
        return team[:1]

    def _translate(self, diary):
        """JA-95: the entry in the other language for readers of that language, the original kept beside it."""
        note = self.sudo()
        target = 'en' if (note.language or 'en') == 'ar' else 'ar'
        text = '\n\n'.join(filter(None, [diary.work_done, diary.delays, diary.hse_notes]))
        try:
            client = self.env['jakh.assistant.ask']._client()
            params = ai_access.params(self.env)
            built = {'model': request_lib.MODEL, 'max_tokens': 8000, 'inference_geo': params['geo'],
                     'thinking': {'type': 'adaptive', 'display': 'omitted'}, 'output_config': {'effort': 'low'},
                     'fallbacks': 'default', 'betas': [request_lib.FALLBACK_BETA],
                     'system': [{'type': 'text', 'text': 'Translate the site diary entry into %s for a project manager. '
                                 'Keep figures, units, codes and names exactly. Output only the translation.' %
                                 request_lib.LANGUAGES[target]}],
                     'messages': [{'role': 'user', 'content': [{'type': 'text', 'text': '<entry>%s</entry>' % text}]}]}
            with client.beta.messages.stream(**built) as stream:
                for _event in stream:
                    pass
                message = stream.get_final_message()
            translated = ''.join(block.get('text', '') for block in (
                site_lib.ask_loop.plain(item) for item in site_lib.ask_loop._get(message, 'content') or [])
                if block.get('type') == 'text').strip()
            rows, _fallback = site_lib.ask_loop._usage_rows(message, request_lib.MODEL)
            note.cost_usd += estimate_cost(rows, request_lib.MODEL, params['geo'])
        except Exception as error:      # noqa: BLE001 - the original stays; translation can be asked for again
            _logger.warning('Site note %s: translation failed: %s', note.id, type(error).__name__)
            return
        if translated:
            note.translation = translated
            diary.sudo().jakh_translation = translated


class SiteDiary(models.Model):
    _inherit = 'jakh.site.diary'

    jakh_original_language = fields.Selection([('en', 'English'), ('ar', 'Arabic')], string='Written in', readonly=True)
    jakh_translation = fields.Text(string='Assistant translation', readonly=True,
                                   help='The entry in the other language, for the project manager. The original stays '
                                        'as the foreman confirmed it.')
