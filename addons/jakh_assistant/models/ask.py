"""Ask in JAKH (tickets JA-16, JA-91, JA-92, JA-17, JA-18, JA-81, JA-82 and JA-83).

The browser calls ``ask`` with the question and the screen; JAKH saves the question and an empty
answer, commits, and runs the tool loop in a background thread with its own database cursor, as
the person, so no HTTP worker waits on Claude. The answer is written to the message row as it
streams, and the browser polls it (``poll``) until it is finished.

Who may ask: AI review must be switched on and set up (jakh_ai: provider, key, company switch,
entitlement), and the person must have accepted Ask's own notice, which says what Ask sends.
Limits: 200 questions per person per day (Asia/Dubai calendar day), and the company's monthly cost
cap. Threads are kept 12 months, then deleted by a daily job.
"""
from datetime import datetime, time as dtime, timedelta
import importlib
import logging
import threading
import time

import pytz

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.modules.registry import Registry
from odoo.tools import LazyTranslate

from odoo.addons.jakh_ai import access as ai_access
from odoo.addons.jakh_ai.models.review import estimate_cost

from ..lib import demo_gemini as demo
from ..lib import answer as answer_lib
from ..lib import loop as loop_lib
from ..lib import request as request_lib
from ..lib import tools as tools_lib
from .handlers import RECORD_TYPES

_logger = logging.getLogger(__name__)
_lt = LazyTranslate(__name__)

DISCLOSURE_VERSION = 'ask-2026-12-18'
DAILY_QUESTIONS = 200
KEEP_DAYS = 365
HISTORY_TURNS = 10
MAX_QUESTION = 2000
FLUSH_SECONDS = 0.25
STUCK_SECONDS = 180
MONTHLY_CAP = 'jakh_assistant.monthly_cap_usd'
DEFAULT_MONTHLY_CAP = 300.0
TIMEZONE = 'Asia/Dubai'
# Tests set this to a callable returning a fake client; production builds the SDK client.
CLIENT_FACTORY = None

OUTCOME_TEXTS = {
    'refused': _lt('Claude declined to answer this question, and so did the backup model. Try asking it another way.'),
    'cut_off': _lt('This answer was cut off before it finished, so it is not complete. Ask a narrower question.'),
    'setup': _lt('The assistant is not available: the connection to Claude is not set up. Ask your administrator.'),
    'busy': _lt('Claude is busy or cannot be reached right now. Try again in a minute.'),
    'timeout': _lt('The answer took too long and was stopped. Ask a narrower question.'),
    'failed': _lt('The answer did not finish. Try again.'),
}
SETUP_CODES = frozenset({'auth', 'permission', 'not_found', 'sdk_missing', 'bad_request'})
BUSY_CODES = frozenset({'rate_limited', 'overloaded', 'server_error', 'connection', 'malformed_stream'})


class Users(models.Model):
    _inherit = 'res.users'

    jakh_assistant_consent_version = fields.Char(string='Ask notice accepted', readonly=True, copy=False,
                                                 groups='base.group_system')
    jakh_assistant_consent_at = fields.Datetime(string='Ask notice accepted on', readonly=True, copy=False,
                                                groups='base.group_system')


class AssistantAsk(models.AbstractModel):
    _name = 'jakh.assistant.ask'
    _description = 'Ask the assistant'

    # ------------------------------------------------------------ who may ask

    @api.model
    def _today_start(self):
        zone = pytz.timezone(TIMEZONE)
        local = datetime.now(pytz.utc).astimezone(zone)
        start = zone.localize(datetime.combine(local.date(), dtime.min))
        return start.astimezone(pytz.utc).replace(tzinfo=None)

    @api.model
    def _questions_today(self, user):
        return self.env['jakh.assistant.message'].sudo().search_count([
            ('user_id', '=', user.id), ('role', '=', 'user'), ('create_date', '>=', self._today_start())])

    @api.model
    def _guided_used_today(self, user):
        # Pending requests reserve a slot to prevent concurrent submissions exceeding five.
        # Older completed replies retain the Gemini model but not the guided marker.
        replies = self.env['jakh.assistant.message'].sudo().search([
            ('user_id', '=', user.id), ('role', '=', 'assistant'),
            ('state', 'in', ['done', 'running']), ('create_date', '>=', self._today_start())])
        return sum(1 for reply in replies if (reply.content_json or {}).get('guided')
                   or (reply.content_json or {}).get('model') == demo.MODEL)

    @api.model
    def _month_cost(self, company):
        start = fields.Datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        total = 0.0
        # Ask answers, jobs and nightly runs all count towards the company's monthly cap (JA-80, JA-92).
        for model in ('jakh.assistant.message', 'jakh.assistant.job', 'jakh.assistant.nightly.run'):
            rows = self.env[model].sudo()._read_group(
                [('company_id', '=', company.id), ('create_date', '>=', start)], [], ['cost_usd:sum'])
            total += (rows[0][0] or 0.0) if rows else 0.0
        return total

    @api.model
    def _monthly_cap(self):
        value = self.env['ir.config_parameter'].sudo().get_str(MONTHLY_CAP)
        try:
            return max(0.0, float(value)) if value else DEFAULT_MONTHLY_CAP
        except ValueError:
            return DEFAULT_MONTHLY_CAP

    @api.model
    def _demo_key(self):
        # Only guided Ask uses this exception. AI Review and MCP keep their own access rules.
        user = self.env.user
        access = ai_access.entitlement(self.env, user)
        if access == (True, 'demo') or (
                access == (False, 'demo_access_required') and user.has_group('base.group_system')
                and not user.sudo().jakh_demo_lead):
            return demo.key(self.env.cr.dbname)
        return None

    @api.model
    def _state(self):
        """(mode, reason): mode is off, setup, consent, limit, budget or ready."""
        user, company = self.env.user, self.env.company
        if not user._is_internal():
            return 'off', 'not_internal'
        mode, reason = ai_access.ai_state(self.env, user, company)
        if mode == 'off':
            return 'off', reason
        if reason == 'provider_off' and self._demo_key():
            if user.sudo().jakh_assistant_consent_version != demo.VERSION:
                return 'consent', 'guided'
            if self._guided_used_today(user) >= demo.LIMIT:
                return 'limit', 'guided'
            return 'ready', 'guided'
        if reason == 'provider_off':
            return 'setup', reason
        if user.sudo().jakh_assistant_consent_version != DISCLOSURE_VERSION:
            return 'consent', 'consent_required'
        if self._questions_today(user) >= DAILY_QUESTIONS:
            return 'limit', 'daily_limit'
        cap = self._monthly_cap()
        if cap and self._month_cost(company) >= cap:
            return 'budget', 'monthly_cap'
        return 'ready', ''

    @api.model
    def _disclosure(self):
        # Draft notice: needs legal review before any customer use, like the AI review notice.
        return self.env._(
            'Ask sends your question, the screen you are on, and the records and documents it reads for you, as '
            'your role can see them, to Anthropic (Claude) for processing outside the UAE. It reads only what you '
            'can open, and never approves, posts, pays or sends anything. JAKH keeps your questions and answers '
            'for 12 months. Answers are generated by AI and can be wrong: every number links to where it came '
            'from, so check it before you rely on it.')

    @api.model
    def ui_state(self):
        mode, reason = self._state()
        if reason == 'guided':
            lang = 'ar' if (self.env.lang or '').startswith('ar') else 'en'
            limit = ('بلغت الحد اليومي للأسئلة. حاول غداً.' if lang == 'ar' else
                     'You have reached the daily demo limit. Try again tomorrow.')
            return {'mode': mode, 'reason': reason, 'text': limit if mode == 'limit' else '',
                    'samples': demo.QUESTIONS[lang], 'hint': demo.NOTICE[lang],
                    'disclosure': {'version': demo.VERSION, 'text': demo.NOTICE[lang]} if mode == 'consent' else None}
        texts = {
            'setup': self.env._('Ask is not set up yet: an administrator saves the Claude key in Settings.'),
            'limit': self.env._('You have asked %(count)s questions today, the daily limit. Ask again tomorrow.',
                                count=DAILY_QUESTIONS),
            'budget': self.env._('Your company has reached its monthly limit for the assistant. An administrator '
                                 'can raise it.'),
        }
        return {'mode': mode, 'reason': reason, 'text': texts.get(mode, ''),
                'disclosure': {'version': DISCLOSURE_VERSION, 'text': self._disclosure()} if mode == 'consent' else None}

    @api.model
    def accept_disclosure(self, version):
        expected = demo.VERSION if self._state()[1] == 'guided' else DISCLOSURE_VERSION
        if version != expected:
            raise UserError(self.env._('The Ask notice has changed. Read the new notice.'))
        user = self.env.user
        if not user._is_internal():
            raise AccessError(self.env._('Ask is for internal users of this system.'))
        user.sudo().write({'jakh_assistant_consent_version': version,
                           'jakh_assistant_consent_at': fields.Datetime.now()})
        return self.ui_state()

    # ------------------------------------------------------------ asking

    @api.model
    def _screen_context(self, screen):
        """The screen as the person sees it: only a record they can read is named."""
        screen = screen if isinstance(screen, dict) else {}
        out = {'screen': str(screen.get('title') or screen.get('client_tag') or screen.get('model') or '')[:120]}
        model, res_id = screen.get('model'), screen.get('res_id')
        known = {model_name: key for key, (model_name, *_rest) in RECORD_TYPES.items()}
        if model in known and isinstance(res_id, int) and res_id > 0:
            record = self.env[model].browse(res_id).exists()
            try:
                record.check_access('read')
            except AccessError:
                record = self.env[model]
            if record and (not 'company_id' in record._fields or not record.company_id
                           or record.company_id in self.env.companies):
                out['record'] = {'record_type': known[model], 'record_id': record.id,
                                 'name': (record.display_name or '')[:120]}
        return out

    @api.model
    def ask(self, question, conversation_id=False, screen=None):
        question = (question or '').strip()
        if not question:
            raise UserError(self.env._('Type a question.'))
        if len(question) > MAX_QUESTION:
            raise UserError(self.env._('Keep the question under %(count)s characters.', count=MAX_QUESTION))
        mode, _reason = self._state()
        if mode != 'ready':
            state = self.ui_state()
            raise UserError(state['text'] or self.env._('Ask is not available to you.'))
        Conversation = self.env['jakh.assistant.conversation'].sudo()
        language = 'ar' if (self.env.lang or '').startswith('ar') or _looks_arabic(question) else 'en'
        guided = _reason == 'guided'
        if guided:
            if question not in demo.QUESTIONS[language]:
                raise UserError(self.env._('Choose a demo question.'))
            # A concurrent submission under repeatable read must retry with a fresh count.
            self.env.cr.execute('UPDATE res_users SET write_date = write_date WHERE id = %s', [self.env.uid])
            if self._guided_used_today(self.env.user) >= demo.LIMIT:
                raise UserError(self.ui_state()['text'])
            context = {'screen': 'Guided demo'}
        else:
            context = self._screen_context(screen)
        conversation = Conversation.browse(conversation_id).exists() if conversation_id else Conversation
        if conversation and (conversation.user_id != self.env.user or conversation.company_id != self.env.company):
            raise AccessError(self.env._('You can\'t continue that conversation.'))
        if not conversation:
            conversation = Conversation.create({
                'company_id': self.env.company.id, 'user_id': self.env.uid, 'language': language,
                'page_context': '%s%s' % (context['screen'], ' · %s' % context['record']['name']
                                          if context.get('record') else '')})
        Message = self.env['jakh.assistant.message'].sudo()
        Message.create({'conversation_id': conversation.id, 'role': 'user',
                        'content_json': {'text': question, 'context': context, 'language': language}})
        reply = Message.create({'conversation_id': conversation.id, 'role': 'assistant', 'state': 'running',
                                'partial_text': '', 'question_text': question, 'content_json': {'language': language, 'guided': guided}})
        if self.env.context.get('jakh_assistant_sync') and not guided:
            self._answer(reply.id)
        else:
            self._start(reply.id)
        return {'conversation_id': conversation.id, 'message_id': reply.id}

    @api.model
    def _start(self, message_id):
        dbname, uid, context = self.env.cr.dbname, self.env.uid, dict(self.env.context)
        context['allowed_company_ids'] = [self.env.company.id] + [c for c in self.env.companies.ids
                                                                  if c != self.env.company.id]

        def run():
            try:
                with Registry(dbname).cursor() as cr:
                    env = api.Environment(cr, uid, context)
                    env['jakh.assistant.ask']._answer(message_id)
            except Exception:              # noqa: BLE001 - the poll marks a stuck answer as failed
                _logger.exception('Ask answer %s failed', message_id)

        self.env.cr.postcommit.add(lambda: threading.Thread(target=run, name='jakh-ask-%d' % message_id,
                                                            daemon=True).start())

    @api.model
    def _client(self):
        if CLIENT_FACTORY:
            return CLIENT_FACTORY()
        anthropic = importlib.import_module('anthropic')
        return anthropic.Anthropic(api_key=ai_access.api_key(self.env), max_retries=3,
                                   timeout=anthropic.Timeout(60.0, connect=10.0))

    @api.model
    def _history(self, conversation, before_id):
        """Earlier questions and finished answers of the thread, as text, newest last."""
        rows = self.env['jakh.assistant.message'].sudo().search(
            [('conversation_id', '=', conversation.id), ('id', '<', before_id)], order='id desc',
            limit=HISTORY_TURNS * 2)
        turns = []
        for row in reversed(rows):
            content = row.content_json or {}
            if row.role == 'user':
                turns.append({'role': 'user', 'content': [{'type': 'text', 'text': content.get('text') or ''}]})
            elif row.role == 'assistant' and row.state == 'done' and turns and turns[-1]['role'] == 'user':
                text = answer_lib.answer_text(content.get('segments') or [])
                turns.append({'role': 'assistant', 'content': [{'type': 'text', 'text': text or '-'}]})
        while turns and turns[-1]['role'] == 'user':
            turns.pop()              # a question whose answer failed is not repeated
        return turns

    @api.model
    def _request(self, conversation, question_row):
        user, company = self.env.user, self.env.company
        content = question_row.content_json or {}
        facts = [{'id': fact.id, 'scope': fact.scope, 'text': fact.text}
                 for fact in self.env['jakh.assistant.fact'].sudo().search(
                     [('company_id', '=', company.id), ('status', '=', 'active')])]
        preset = user.sudo()._fields.get('jakh_access_preset_id') and user.sudo().jakh_access_preset_id
        user_ctx = {'name': user.name, 'role': preset.name if preset else '', 'language': content.get('language'),
                    'screen': (content.get('context') or {}).get('screen'),
                    'record': (content.get('context') or {}).get('record'),
                    'today': fields.Date.context_today(self).isoformat()}
        messages = self._history(conversation, question_row.id)
        messages.append({'role': 'user', 'content': [{'type': 'text', 'text': content.get('text') or ''}]})
        company_ctx = {'currency': company.currency_id.name or 'AED'}
        params = ai_access.params(self.env)
        disabled = self.env['jakh.assistant.gateway']._disabled_tools()
        return request_lib.build('ask', company_ctx, facts, user_ctx, messages, params['geo'], disabled,
                                 content.get('text') or '')

    @api.model
    def _answer(self, message_id):
        """Run the tool loop for one answer, as the person who asked."""
        reply = self.env['jakh.assistant.message'].sudo().browse(message_id)
        conversation = reply.conversation_id
        if conversation.user_id.id != self.env.uid or reply.state != 'running':
            return
        question_row = self.env['jakh.assistant.message'].sudo().search(
            [('conversation_id', '=', conversation.id), ('role', '=', 'user'), ('id', '<', reply.id)],
            order='id desc', limit=1)
        language = (question_row.content_json or {}).get('language') or 'en'
        sync = bool(self.env.context.get('jakh_assistant_sync'))
        if reply.content_json.get('guided'):
            mode, reason = self._state()
            secret = self._demo_key() if reason == 'guided' and mode in ('ready', 'limit') else None
            text, error = demo.generate(secret, language, reply.question_text)
            outcome = loop_lib.Outcome(model=demo.MODEL, status='failed' if error else 'done',
                                       error_code=error, blocks=[{'type': 'text', 'text': text}] if text else [])
            self._finish(reply, outcome, {'model': demo.MODEL}, language)
            return
        buffer = {'text': '', 'flushed': 0.0, 'activity': '', 'started': time.monotonic(), 'first': 0}

        def flush(force=False):
            now = time.monotonic()
            if not force and now - buffer['flushed'] < FLUSH_SECONDS:
                return
            buffer['flushed'] = now
            reply.write({'partial_text': buffer['text'], 'activity': buffer['activity']})
            if not sync:
                self.env.cr.commit()

        def emit(kind, value=None):
            if kind == 'text':
                buffer['text'] += value or ''
                if not buffer['first'] and value:
                    buffer['first'] = int((time.monotonic() - buffer['started']) * 1000)
                buffer['activity'] = ''
            elif kind == 'reset':
                buffer['text'] = ''
            elif kind == 'tool':
                buffer['activity'] = value or ''
            elif kind == 'checking':
                buffer['activity'] = 'checking'
            flush(force=kind in ('reset', 'tool', 'checking'))

        gateway = self.env['jakh.assistant.gateway']

        facts = []

        def execute(block):
            meta = {}
            result = gateway._run('ask', block.get('name', ''), block.get('input') or {}, block['id'],
                                  conversation=conversation, meta=meta)
            if meta.get('fact'):
                facts.append(meta['fact'])
            if not sync:
                self.env.cr.commit()
            return result, meta

        try:
            request = self._request(conversation, question_row)
            client = self._client()
            outcome = loop_lib.AskLoop(client, request, execute, emit, language=language).run()
        except Exception as error:     # noqa: BLE001 - a setup problem is shown plainly
            code = loop_lib.error_code(error)
            if code == 'unknown':
                _logger.exception('Ask could not start')
            else:
                _logger.warning('Ask could not start: %s', code)
            outcome = loop_lib.Outcome(status='failed', error_code=code)
            request = {'model': request_lib.MODEL}
        self._finish(reply, outcome, request, language, facts)
        reply.write({'duration_ms': int((time.monotonic() - buffer['started']) * 1000), 'first_text_ms': buffer['first']})
        if not sync:
            self.env.cr.commit()

    @api.model
    def _finish(self, reply, outcome, request, language, facts=()):
        params = ai_access.params(self.env)
        cost = estimate_cost(outcome.usage_rows, request.get('model'), params['geo'])
        tokens_in = sum(row['input'] + row['cache_read'] + row['cache_write'] for row in outcome.usage_rows)
        tokens_out = sum(row['output'] for row in outcome.usage_rows)
        segments, sources = answer_lib.build(outcome.blocks, outcome.link_index, outcome.documents, outcome.unchecked)
        allowed = list(tools_lib.RECORD_TYPES) + ['document']
        steps = [dict(step, text=answer_lib.describe_step(step, language)) for step in outcome.steps]
        notice = None
        if outcome.status == 'refused':
            notice = OUTCOME_TEXTS['refused']
        elif outcome.status == 'cut_off':
            notice = OUTCOME_TEXTS['cut_off']
        elif outcome.status == 'failed':
            code = outcome.error_code
            notice = OUTCOME_TEXTS['setup' if code in SETUP_CODES else 'busy' if code in BUSY_CODES
                                   else 'timeout' if code == 'timeout' else 'failed']
        if outcome.model == demo.MODEL and notice:
            notice = OUTCOME_TEXTS['failed']
        content = {
            'guided': outcome.model == demo.MODEL,
            'language': language, 'segments': segments if outcome.status in ('done', 'cut_off') else [],
            'sources': sources, 'panel': answer_lib.panel(outcome.panel, allowed) if outcome.status == 'done' else None,
            'steps': steps, 'status': outcome.status, 'error_code': outcome.error_code,
            'notice': self.env._(notice) if notice else '', 'unchecked': outcome.unchecked,
            'corrected': outcome.corrected, 'fallback': outcome.fallback_used, 'model': outcome.model,
            'tool_calls': outcome.tool_calls,
            'facts': list(facts) if outcome.status == 'done' else [],
            'job_offer': self._job_offer(outcome.job_offer) if outcome.status == 'done' else None,
        }
        if outcome.model == demo.MODEL and notice:
            if outcome.error_code == 'rate_limited':
                content['notice'] = ('بلغ العرض التجريبي حدّ استخدام Gemini. حاول لاحقاً.' if language == 'ar' else
                                     'The demo reached its Gemini usage limit. Try again later.')
            else:
                content['notice'] = ('لم تصل إجابة كاملة من Gemini. حاول مجدداً بعد قليل.' if language == 'ar' else
                                     'Gemini did not return a complete answer. Try again shortly.')
        reply.write({'state': outcome.status, 'content_json': content, 'citations_json': sources,
                     'partial_text': answer_lib.answer_text(segments) if segments else '', 'activity': False,
                     'tokens_in': tokens_in, 'tokens_out': tokens_out, 'cost_usd': cost})
        if outcome.unchecked:
            _logger.warning('Ask answer %s: %d figure(s) not checked', reply.id, len(outcome.unchecked))

    @api.model
    def _job_offer(self, offer):
        """The job Ask offers, with its inputs and their names, for the person to confirm."""
        if not offer:
            return None
        job_type = offer.get('job_type')
        labels = dict(self.env['jakh.assistant.job']._fields['type']._description_selection(self.env))
        if job_type not in labels:
            return None
        project = self.env['project.project'].browse(offer.get('project_id') or 0).exists()
        if not project or not project.has_access('read'):
            return None
        inputs = {key: value for key, value in offer.items() if key != 'job_type' and value not in (None, '')}
        return {'job_type': job_type, 'label': labels[job_type], 'project': project.display_name, 'inputs': inputs}

    # ------------------------------------------------------------ reading answers

    @api.model
    def _own_message(self, message_id):
        reply = self.env['jakh.assistant.message'].sudo().browse(message_id).exists()
        if not reply or reply.role != 'assistant' or reply.conversation_id.user_id != self.env.user:
            raise AccessError(self.env._('You can\'t open that answer.'))
        return reply

    @api.model
    def poll(self, message_id):
        reply = self._own_message(message_id)
        if reply.state == 'running' and reply.write_date and \
                fields.Datetime.now() - reply.write_date > timedelta(seconds=STUCK_SECONDS):
            reply.write({'state': 'failed', 'content_json': dict(reply.content_json or {}, status='failed',
                                                                 notice=self.env._(OUTCOME_TEXTS['failed']))})
        payload = {'message_id': reply.id, 'conversation_id': reply.conversation_id.id, 'state': reply.state,
                   'text': reply.partial_text or '', 'activity': reply.activity or '',
                   'finished': reply.state != 'running'}
        if payload['finished']:
            payload.update(reply.content_json or {})
        return payload

    @api.model
    def thread(self, conversation_id):
        """A conversation's questions and finished answers, for reopening it."""
        conversation = self.env['jakh.assistant.conversation'].sudo().browse(conversation_id).exists()
        if not conversation or conversation.user_id != self.env.user:
            raise AccessError(self.env._('You can\'t open that conversation.'))
        turns = []
        for row in conversation.message_ids.sorted('id'):
            if row.role == 'user':
                turns.append({'role': 'user', 'text': (row.content_json or {}).get('text') or ''})
            elif row.role == 'assistant':
                turns.append(dict(self.poll(row.id), role='assistant'))
        return {'conversation_id': conversation.id, 'turns': turns}

    @api.model
    def open_action(self, record_type, record_id):
        """JA-83: an answer's action is checked again when clicked, against the person's rights and
        the record as it is now. A refusal says nothing about the record."""
        refusal = self.env._('You can\'t open this record, or it no longer exists.')
        if record_type == 'document':
            attachment = self.env['ir.attachment'].browse(record_id).exists()
            try:
                attachment.check_access('read')
            except AccessError:
                attachment = self.env['ir.attachment']
            if not attachment:
                raise UserError(refusal)
            return {'type': 'ir.actions.act_url', 'url': '/web/content/%d' % attachment.id, 'target': 'new'}
        if record_type not in RECORD_TYPES or not isinstance(record_id, int):
            raise UserError(refusal)
        model = RECORD_TYPES[record_type][0]
        record = self.env[model].browse(record_id).exists()
        try:
            record.check_access('read')
        except AccessError:
            record = self.env[model]
        if not record or ('company_id' in record._fields and record.company_id
                          and record.company_id not in self.env.companies):
            raise UserError(refusal)
        return {'type': 'ir.actions.act_window', 'res_model': model, 'res_id': record.id,
                'views': [[False, 'form']], 'target': 'current'}

    # ------------------------------------------------------------ housekeeping

    @api.model
    def _cron_housekeeping(self):
        """Delete threads older than 12 months; mark answers that never finished as failed."""
        cutoff = fields.Datetime.now() - timedelta(days=KEEP_DAYS)
        old = self.env['jakh.assistant.conversation'].sudo().search([('create_date', '<', cutoff)])
        old.unlink()
        stuck = self.env['jakh.assistant.message'].sudo().search([
            ('state', '=', 'running'), ('write_date', '<', fields.Datetime.now() - timedelta(seconds=STUCK_SECONDS))])
        stuck.write({'state': 'failed'})
        return len(old)


def _looks_arabic(text):
    letters = [ch for ch in text if ch.isalpha()]
    return bool(letters) and sum('\u0600' <= ch <= '\u06ff' for ch in letters) * 2 >= len(letters)
