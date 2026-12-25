"""AI review: the public API the panel calls, the queue and the runner.

``request_review`` runs in the HTTP worker and takes about a second: it validates the screen,
collects the pack inside a rolled-back savepoint, runs the checks, and either returns the
checks-only review or queues the AI call and wakes the "AI reviews" cron with ``_trigger()``.
The AI call never runs in an HTTP worker. The runner reads only the stored pack, calls the
provider, verifies the answer, and writes only the review row, and only while it is still
``running``. The hourly schedule of the same cron fails stale rows and applies retention.
"""
from datetime import timedelta
import hashlib
import json
import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from odoo.tools import LazyTranslate

from .. import access as A
from ..lib import checks as C
from ..lib import prompts as P
from ..lib import provider as provider_lib
from ..lib.registry import FAMILIES, effort as family_effort, prompt_version
from ..lib.verifier import VerificationError, map_people, verify
from .collect import Refused, Rollback, money_text

_logger = logging.getLogger(__name__)
_lt = LazyTranslate(__name__)

STATES = [('queued', 'Queued'), ('running', 'Running'), ('done', 'Done'), ('checks_only', 'Checks only'),
          ('failed', 'Failed'), ('refused', 'Declined by the AI')]
STALE_RUNNING = timedelta(minutes=15)
STALE_QUEUED = timedelta(hours=1)
CACHE_HOURS = 24
REGENERATE_MINUTES = 10
# USD per million tokens (input, output, cache read, 5-minute cache write): the claude-api skill's model
# table (cached 6 October 2026). Input and output are the table's prices; cache reads are the stated
# rate for Opus 5.5 and Sonnet 5.5 and 0.1x input elsewhere; 5-minute cache writes are 1.25x input.
# The server-side fallback targets are priced too: a fallback attempt bills at the fallback model's rate.
PRICES = {
    'claude-opus-5-5': (4.0, 20.0, 0.20, 5.0),
    'claude-sonnet-5-5': (2.0, 10.0, 0.20, 2.5),
    'claude-opus-5': (5.0, 25.0, 0.50, 6.25),          # fallback target of Opus 5.5
    'claude-opus-4-8': (5.0, 25.0, 0.50, 6.25),        # fallback target of Opus 5.5
    'claude-sonnet-5': (2.0, 10.0, 0.20, 2.5),         # fallback target of Sonnet 5.5
}
US_ONLY_FACTOR = 1.1


def estimate_cost(rows, requested_model, inference_geo=None):
    """USD for the attempts of one call: each at the rate of the model that ran it (a fallback
    attempt at the fallback model's rate), an unknown model at the requested model's rate, never 0."""
    fallback_rate = PRICES.get(requested_model) or PRICES[provider_lib.DEFAULT_MODEL]
    total = 0.0
    for row in rows or []:
        rate = PRICES.get(row.get('model') or requested_model) or fallback_rate
        counts = (row.get('input', 0), row.get('output', 0), row.get('cache_read', 0), row.get('cache_write', 0))
        total += sum(count * price for count, price in zip(counts, rate))
    factor = US_ONLY_FACTOR if inference_geo == 'us' else 1.0
    return round(total / 1_000_000 * factor, 6)


AUDIT_KEYS = frozenset({'screen', 'family', 'model', 'view_type', 'records', 'checks_hit', 'findings', 'verdict', 'model_name',
                        'effort', 'tokens_in', 'tokens_out', 'cache_read', 'duration_ms', 'fingerprint', 'cached', 'fallback',
                        'refused', 'state', 'error'})
REASONS = {
    'switched_off': _lt('AI review is switched off for this system.'),
    'not_internal': _lt('AI review is for internal users of this system.'),
    'demo_access_required': _lt('On the demo, AI review is for leads with valid demo access.'),
    'subscription_inactive': _lt('AI review needs an active JAKH subscription for this system.'),
    'company_off': _lt('AI review is switched off for this company.'),
    'designation': _lt('AI review is not enabled for your designation.'),
    'consent_required': _lt('Read and accept the AI review notice to add the AI summary. The checks below ran without AI.'),
    'provider_off': _lt('The AI part is not set up on this system: these are JAKH checks only, no data left the system.'),
    'daily_limit': _lt('You reached today\'s AI review limit: these are JAKH checks only.'),
    'budget': _lt('This company\'s monthly AI budget is used up: these are JAKH checks only.'),
}
ERRORS = {
    'timeout': _lt('The AI took too long. The checks above are complete; try again later.'),
    'max_tokens': _lt('The AI answer was too long and was not used. The checks above are complete.'),
    'malformed': _lt('The AI answer could not be read and was not used. The checks above are complete.'),
    'rate_limited': _lt('The AI service is busy. The checks above are complete; try again in a few minutes.'),
    'server_error': _lt('The AI service is busy. The checks above are complete; try again in a few minutes.'),
    'connection': _lt('The AI service could not be reached. The checks above are complete; try again later.'),
    'provider_off': _lt('The AI part is not set up on this system: these are JAKH checks only.'),
    'expired': _lt('The review waited too long in the queue. Run it again.'),
}
SCREEN_ERRORS = {
    'nothing_saved': _lt('Save the record first: AI review uses the saved record.'),
}
def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), default=str)


class AiReview(models.Model):
    _name = 'jakh.ai.review'
    _description = 'AI review'
    _order = 'create_date desc, id desc'

    user_id = fields.Many2one('res.users', string='Session user', required=True, index=True, readonly=True, ondelete='cascade')
    origin_user_id = fields.Many2one('res.users', string='Person', required=True, index=True, readonly=True, ondelete='cascade',
                                     help='The person who asked; in View As on the demo, the lead who started it.')
    company_id = fields.Many2one('res.company', required=True, index=True, readonly=True, ondelete='cascade')
    screen_key = fields.Char(string='Screen', readonly=True)
    title = fields.Char(string='Title', readonly=True)
    family = fields.Char(string='Family', readonly=True)
    action_xmlid = fields.Char(string='Action', readonly=True)
    client_tag = fields.Char(string='Client action', readonly=True)
    model = fields.Char(string='Model', readonly=True)
    view_type = fields.Char(string='View', readonly=True)
    res_id = fields.Integer(string='Record ID', readonly=True)
    record_count = fields.Integer(string='Records', readonly=True)
    records_checked = fields.Integer(string='Records checked', readonly=True)
    lang = fields.Char(string='Language', readonly=True)
    state = fields.Selection(STATES, required=True, default='queued', readonly=True, index=True, string='Status')
    error_code = fields.Char(string='Error', readonly=True)
    fingerprint = fields.Char(string='Fingerprint', readonly=True, index=True)
    cached = fields.Boolean(string='Saved answer', readonly=True)
    regenerated = fields.Boolean(string='Run again', readonly=True)
    checks_run = fields.Integer(string='Checks', readonly=True)
    checks_hit = fields.Integer(string='Checks that need attention', readonly=True)
    findings_count = fields.Integer(string='Findings', readonly=True)
    dropped_findings = fields.Integer(string='Findings dropped', readonly=True)
    unverified_numbers = fields.Integer(string='Numbers to verify', readonly=True)
    verdict = fields.Char(string='Verdict', readonly=True)
    model_name = fields.Char(string='AI model', readonly=True)
    effort = fields.Char(string='Effort', readonly=True)
    inference_geo = fields.Char(string='Where Claude ran', readonly=True)
    input_tokens = fields.Integer(string='Input tokens', readonly=True)
    output_tokens = fields.Integer(string='Output tokens', readonly=True)
    cache_read_tokens = fields.Integer(string='Cache read tokens', readonly=True)
    cache_write_tokens = fields.Integer(string='Cache write tokens', readonly=True)
    estimated_cost = fields.Float(string='Estimated cost (USD)', readonly=True, digits=(16, 4))
    duration_ms = fields.Integer(string='Duration (ms)', readonly=True)
    fallback_used = fields.Boolean(string='Fallback model used', readonly=True)
    data_as_of = fields.Datetime(string='Data as of', readonly=True)
    started_at = fields.Datetime(string='Started', readonly=True)
    finished_at = fields.Datetime(string='Finished', readonly=True)
    content_ids = fields.One2many('jakh.ai.review.content', 'review_id', string='Content', readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(self.env._('AI reviews are created by the AI review button only.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            raise AccessError(self.env._('AI reviews are changed by the server only.'))
        return super().write(vals)

    def unlink(self):
        if not self.env.su:
            raise AccessError(self.env._('AI reviews are removed by the retention schedule only.'))
        return super().unlink()

    # ------------------------------------------------------------ helpers

    def _content(self):
        self.ensure_one()
        return self.sudo().content_ids[:1]

    @api.model
    def _jakh_ai_origin(self):
        return A.origin_user(self.env, request if request else None)

    def _jakh_ai_own(self, review_id):
        review = self.sudo().browse(review_id).exists() if type(review_id) is int else self.sudo().browse()
        if not review or review.origin_user_id != self._jakh_ai_origin() or review.user_id != self.env.user:
            raise AccessError(self.env._('This AI review is not yours.'))
        return review

    @api.model
    def _jakh_ai_reason_text(self, reason):
        return self.env._(REASONS[reason]) if reason in REASONS else ''

    @api.model
    def _jakh_ai_audit(self, review, operation, details):
        details = {key: value for key, value in details.items() if key in AUDIT_KEYS}
        self.env['jakh.audit.event']._append(review.company_id, operation, review, details)

    @api.model
    def _jakh_ai_check_labels(self, check, lang=None):
        env = self.with_context(lang=lang).env if lang else self.env
        family, severity, category, owner, label, action = C.CATALOGUE[check['id']]
        return env._(label), env._(action), category, owner

    @api.model
    def _jakh_ai_display_checks(self, checks, index, names=None):
        """Checks for the panel, in the person's language, with their evidence resolved. The person
        sees names, not the pseudonyms Claude gets."""
        names = names or {}

        def shown(item):
            return dict(item, value=map_people(item.get('value'), names)) if isinstance(item.get('value'), str) else item
        rows = []
        for check in checks:
            label, action, category, owner = self._jakh_ai_check_labels(check)
            # The record the check is about, for its selection labels (form fields and list rows carry it).
            model = next((index[eid]['model'] for eid in check.get('evidence_ids', []) if index.get(eid, {}).get('model')), None)
            measured = {}
            for key, value in (check.get('measured') or {}).items():
                value = value.get('value') if isinstance(value, dict) else value
                shown_key = self.env._(C.MEASURED_LABELS[key]) if key in C.MEASURED_LABELS else key.replace('_', ' ').capitalize()
                measured[shown_key] = self._jakh_ai_measured_value(key, value, names, model)
            source = self.env._(C.SOURCES[check['source']]) if check.get('source') in C.SOURCES else ''
            if check.get('policy'):
                source = '%s: %s' % (source, check['policy'])
            rows.append({
                'id': check['id'], 'label': label, 'action': action, 'category': category, 'owner_role': owner,
                'result': check['result'], 'severity': check['severity'], 'measured': measured,
                'threshold': check.get('threshold'), 'source': source, 'days_left': check.get('days_left'),
                'reason': self.env._(C.REASONS[check['reason']]) if check.get('reason') in C.REASONS else '',
                'counts': check.get('counts'),
                'evidence': [shown({'id': eid, **index[eid]}) for eid in check.get('evidence_ids', []) if eid in index],
            })
        return rows

    @api.model
    def _jakh_ai_measured_value(self, key, value, names, model=None):
        """A measured value as the person reads it: names instead of pseudonyms, codes in words,
        and certificate review steps ("technical:accepted:person_2") written out."""
        if isinstance(value, (list, tuple)):
            return [self._jakh_ai_measured_value(key, item, names, model) for item in value]
        if isinstance(value, bool):
            return self.env._('Yes') if value else self.env._('No')
        if not isinstance(value, str):
            return value
        if key == 'same_person_steps' and value.count(':') == 2:
            stage, decision, person = value.split(':')
            Review = self.env['jakh.certificate.review']
            stages = dict(Review._fields['stage']._description_selection(self.env))
            decisions = dict(Review._fields['decision']._description_selection(self.env))
            return self.env._('%(stage)s: %(decision)s by %(person)s', stage=stages.get(stage, stage),
                              decision=decisions.get(decision, decision), person=map_people(person, names))
        field = self.env[model]._fields.get(C.MEASURED_SELECTIONS.get(key)) if model and model in self.env else None
        if field is not None and field.type == 'selection':
            selection = dict(field._description_selection(self.env))
            if value in selection:
                return selection[value]
        if value in C.MEASURED_VALUES:
            return self.env._(C.MEASURED_VALUES[value])
        if value in C.CATALOGUE:
            return self._jakh_ai_check_labels({'id': value})[0]
        value = map_people(value, names)
        return value.replace('_', ' ') if ' ' not in value and '_' in value else value

    @api.model
    def _jakh_ai_model_checks(self, checks):
        """Checks as Claude reads them: ids and codes, English labels, no display text."""
        rows = []
        for check in checks:
            label = self._jakh_ai_check_labels(check, lang='en_US')[0]
            row = {key: check[key] for key in ('id', 'result', 'severity', 'measured', 'threshold', 'source', 'policy', 'reason',
                                               'evidence_ids', 'days_left', 'counts') if check.get(key) not in (None, [], {})}
            row['label'] = label
            rows.append(row)
        return rows

    @api.model
    def _jakh_ai_screen_block(self, screen, family, company, counts, title=None):
        """What Claude reads about the screen. The title is the server's (the record's title as sent,
        marked untrusted, or the action's name), never the browser's; the filters are labels only."""
        if screen.get('model') == 'jakh.health.run':
            return {
                'key': 'health.form', 'view_type': 'form', 'title': screen['title'],
                'purpose': 'Summarize only the visible Health Check totals. A record may occur in several checks. '
                           'Accepted findings remain included. Never infer a person, company, cause or compliance verdict.',
                'decides': 'Explain incomplete coverage first, then prioritize high and critical findings. '
                           'Neither untested nor inapplicable checks count as passed. Suggest review only.',
                'today': fields.Date.to_string(fields.Date.context_today(self)), 'tz': 'Asia/Dubai',
            }
        user = self.env.user
        preset = user.sudo().jakh_access_preset_id
        title = title or {}
        return {
            'key': '%s.%s' % (family, screen.get('view_type') or screen.get('client_tag')),
            'title': title.get('text') or '', **({'title_trust': title['trust']} if title.get('trust') else {}),
            'purpose': self.env._(FAMILIES[family].purpose), 'decides': self.env._(FAMILIES[family].decides),
            'role': {'designation': preset.code or user.jakh_designation or '', 'name': preset.name or ''},
            'view_type': screen.get('view_type') or 'client', 'records': counts.get('records', 0),
            'records_checked': counts.get('checked', 0), 'filters': screen.get('facets') or [],
            'company_currency': company.currency_id.name,
            'materiality': {'amount': money_text(company.jakh_ai_materiality, company.currency_id),
                            'percent': company.jakh_ai_materiality_percent},
            'today': fields.Date.to_string(fields.Date.context_today(self)), 'tz': 'Asia/Dubai',
        }

    def _jakh_ai_queue_position(self):
        self.ensure_one()
        if self.state != 'queued':
            return 0
        return self.sudo().search_count([('state', 'in', ('queued', 'running')), ('id', '<', self.id)]) + 1

    def _jakh_ai_payload(self, cached=False, extra=None):
        self.ensure_one()
        content = self._content()
        state = self.state
        payload = {
            'review_id': self.id, 'state': state, 'cached': cached, 'family': self.family, 'title': self.title or '',
            'glance': content.glance or {}, 'checks': content.checks or [], 'hidden': content.hidden or [],
            'unknowns': (content.unknowns or []), 'result': content.result if state == 'done' else None,
            'queue_position': self._jakh_ai_queue_position(), 'model_name': self.model_name or '',
            'data_as_of': fields.Datetime.to_string(self.data_as_of) if self.data_as_of else '',
            'error': self.env._(ERRORS[self.error_code]) if self.error_code in ERRORS else (
                self.env._('The AI declined this review. The checks above are complete.') if state == 'refused' else (
                    self.env._('The AI part did not finish. The checks above are complete.') if state == 'failed' else '')),
            'finished': state in ('done', 'checks_only', 'failed', 'refused'),
            'reason_text': self.env._(REASONS[self.error_code]) if state == 'checks_only' and self.error_code in REASONS else '',
        }
        payload.update(extra or {})
        return payload

    # ------------------------------------------------------------ public API

    @api.model
    def ui_state(self):
        origin = self._jakh_ai_origin()
        mode, reason = A.ai_state(self.env, self.env.user, self.env.company, origin)
        days = A.params(self.env)['keep_days']
        return {
            'mode': mode, 'reason': reason, 'reason_text': self._jakh_ai_reason_text(reason),
            'consent_required': reason == 'consent_required',
            'disclosure': {'version': A.DISCLOSURE_VERSION, 'text': self._jakh_ai_disclosure(days)},
        }

    @api.model
    def _jakh_ai_disclosure(self, days):
        # Draft disclosure: needs legal review before any customer use (docs/AI-REVIEW.md). It says only
        # what is true without a contract with Anthropic; nothing about Anthropic's own training or retention.
        return self.env._(
            'AI review sends the information shown on this screen, as your role can see it, to Anthropic (Claude) '
            'for processing outside the UAE. Colleagues are named only as person_1, person_2 and so on, and '
            'personal data such as phone numbers and identity numbers is not sent. JAKH keeps the result for '
            '%(days)s days and a record that you ran a review; it does not keep the data sent once the review is '
            'finished. The result is generated by AI and can be wrong: check it before you decide. AI never '
            'approves, posts, pays or changes anything.', days=days)

    @api.model
    def accept_disclosure(self, version):
        if version != A.DISCLOSURE_VERSION:
            raise UserError(self.env._('The AI review notice has changed. Read the new notice.'))
        origin = self._jakh_ai_origin()
        if not origin._is_internal():
            raise AccessError(self.env._('AI review is for internal users of this system.'))
        origin.sudo().write({'jakh_ai_consent_version': version, 'jakh_ai_consent_at': fields.Datetime.now()})
        self.env['jakh.audit.event']._append(self.env.company, 'ai.consent', origin, {'version': version})
        return self.ui_state()

    @api.model
    def request_review(self, screen, regenerate=False):
        Collector = self.env['jakh.ai.pack']
        try:
            clean = Collector._jakh_ai_screen(screen)
        except Refused as error:
            return {'state': 'refused_screen', 'code': error.code, 'message': str(error.args[0]), 'finished': True}
        company = self.env['res.company'].browse(clean['company_ids'][0])
        origin = self._jakh_ai_origin()
        mode, reason = A.ai_state(self.env, self.env.user, company, origin)
        if mode == 'off':
            raise AccessError(self._jakh_ai_reason_text(reason) or self.env._('AI review is not available.'))
        family = clean['family']
        if not FAMILIES[family].sends_data:
            # One message, not three versions of it (finding 21, 18 December 2026 demo test). A screen of records
            # that AI review does not read, such as the accounting dashboard, is not "a screen without records".
            if clean.get('model'):
                message = self.env._('AI review does not read this screen. No data is sent and no AI is used here. '
                                     'To review invoices, bills or other documents, open their list and ask again.')
            else:
                message = self.env._('This screen has no business records to review. No data is sent and no AI is used here.')
            return {'state': 'help', 'family': family, 'finished': True, 'title': clean.get('title') or '',
                    'message': message}
        self.env.flush_all()
        holder = {}
        try:
            with self.env.cr.savepoint():
                holder.update(Collector.with_context(allowed_company_ids=clean['company_ids'])._jakh_ai_collect(clean))
                raise Rollback()
        except Rollback:
            pass
        except Refused as error:
            return {'state': 'refused_screen', 'code': error.code, 'message': str(error.args[0]), 'finished': True}
        self.env.invalidate_all()
        settings = A.params(self.env)
        effort = family_effort(family)
        lang = self.env.user.lang or 'en_US'
        screen_block = self._jakh_ai_screen_block(clean, family, company, holder['counts'], holder.get('title'))
        model_checks = self._jakh_ai_model_checks(holder['checks'])
        fingerprint = hashlib.sha256(canonical({
            'pack': holder['pack'], 'checks': model_checks, 'hidden': holder['hidden'], 'screen': screen_block,
            'prompt': prompt_version(), 'model': settings['model'], 'effort': effort, 'lang': lang}).encode()).hexdigest()
        Review = self.sudo()
        since = fields.Datetime.now() - timedelta(hours=CACHE_HOURS)
        previous = Review.search([('origin_user_id', '=', origin.id), ('user_id', '=', self.env.user.id),
                                  ('fingerprint', '=', fingerprint), ('state', '=', 'done'), ('finished_at', '>=', since)],
                                 order='finished_at desc, id desc', limit=1)
        # A disabled provider must always return the local Health Check overview.
        local_health = clean.get('model') == 'jakh.health.run' and mode != 'full'
        if previous and not regenerate and not local_health:
            self._jakh_ai_audit(previous, 'ai.review', {'screen': previous.screen_key, 'family': family, 'cached': True,
                                                      'fingerprint': fingerprint[:16], 'state': 'done'})
            return previous._jakh_ai_payload(cached=True, extra={'dirty': clean['dirty']})
        # One paid call per person and data at a time: reopening the panel, pressing the hotkey again
        # or "Run again" while a review of the same data is queued or running returns that review.
        pending = Review.search([('origin_user_id', '=', origin.id), ('user_id', '=', self.env.user.id),
                                 ('fingerprint', '=', fingerprint), ('state', 'in', ('queued', 'running'))],
                                order='id desc', limit=1)
        if pending and not local_health:
            return pending._jakh_ai_payload(extra={'dirty': clean['dirty'], 'in_flight': True})
        if regenerate and not local_health:
            recent = Review.search([('origin_user_id', '=', origin.id), ('fingerprint', '=', fingerprint), ('cached', '=', False),
                                    ('state', '!=', 'checks_only'),
                                    ('create_date', '>=', fields.Datetime.now() - timedelta(minutes=REGENERATE_MINUTES))],
                                   order='id desc', limit=1)
            if recent:
                return recent._jakh_ai_payload(extra={'throttled': True, 'dirty': clean['dirty']})
        display_checks = self._jakh_ai_display_checks(holder['checks'], holder['index'], holder['names'])
        glance = holder['glance']
        for line in glance.get('lines', []):
            line['value'] = map_people(line.get('value'), holder['names'])
        queued = mode == 'full'
        review = Review.create({
            'user_id': self.env.user.id, 'origin_user_id': origin.id, 'company_id': company.id,
            'screen_key': screen_block['key'], 'title': (clean.get('title') or holder['pack'].get('main', {}).get('title') or '')[:200],
            'family': family, 'action_xmlid': clean.get('action_xmlid') or '', 'client_tag': clean.get('client_tag') or '',
            'model': clean.get('model') or '', 'view_type': clean.get('view_type') or 'client', 'res_id': clean.get('res_id') or 0,
            'record_count': holder['counts'].get('records', 0), 'records_checked': holder['counts'].get('checked', 0),
            'lang': lang, 'state': 'queued' if queued else 'checks_only', 'error_code': '' if queued else reason,
            'fingerprint': fingerprint, 'regenerated': bool(regenerate),
            'checks_run': len(holder['checks']), 'checks_hit': len([c for c in holder['checks'] if c['result'] == 'hit']),
            'effort': effort, 'model_name': settings['model'] if queued else '', 'inference_geo': settings['geo'],
            'data_as_of': fields.Datetime.now(),
            'finished_at': False if queued else fields.Datetime.now(),
        })
        self.env['jakh.ai.review.content'].sudo().create({
            'review_id': review.id, 'checks': display_checks, 'glance': glance, 'hidden': holder['hidden'],
            'unknowns': holder['pack'].get('unknowns', []),
            # Kept only until the review is finished (cleared by the runner); never shown.
            'pack': holder['pack'] if queued else False, 'model_checks': model_checks if queued else False,
            # Only the ids Claude receives: a table row trimmed from the pack cannot be cited.
            'index': holder['sent_index'] if queued else False, 'names': holder['names'] if queued else False,
            'screen': screen_block if queued else False,
        })
        self._jakh_ai_audit(review, 'ai.review', {
            'screen': review.screen_key, 'family': family, 'model': review.model, 'view_type': review.view_type,
            'records': review.record_count, 'checks_hit': review.checks_hit, 'cached': False,
            'fingerprint': fingerprint[:16], 'state': review.state, 'effort': effort})
        if queued:
            self.env.ref('jakh_ai.cron_run_reviews').sudo()._trigger()
        return review._jakh_ai_payload(extra={'dirty': clean['dirty'], 'reason': reason})

    @api.model
    def review_status(self, review_id):
        review = self._jakh_ai_own(review_id)
        return review._jakh_ai_payload()

    @api.model
    def give_feedback(self, review_id, finding_key, vote, note=None):
        review = self._jakh_ai_own(review_id)
        if vote not in ('up', 'down') or not isinstance(finding_key, str) or not 1 <= len(finding_key) <= 64:
            raise UserError(self.env._('Choose helpful or not helpful.'))
        if note is not None and (not isinstance(note, str) or len(note) > 300):
            raise UserError(self.env._('The note can have at most 300 characters.'))
        Feedback = self.env['jakh.ai.feedback'].sudo()
        existing = Feedback.search([('review_id', '=', review.id), ('finding_key', '=', finding_key),
                                    ('origin_user_id', '=', review.origin_user_id.id)], limit=1)
        values = {'vote': vote, 'note': (note or '').strip() or False}
        if existing:
            existing.write(values)
        else:
            Feedback.create({'review_id': review.id, 'finding_key': finding_key, 'user_id': self.env.user.id,
                             'origin_user_id': review.origin_user_id.id, **values})
        return True

    # ------------------------------------------------------------ runner (cron)

    @api.model
    def _cron_run_reviews(self):
        """The "AI reviews" cron: triggered by request_review, and hourly for stale rows and retention."""
        self._jakh_ai_expire()
        Cron = self.env['ir.cron']
        Cron._commit_progress(0)
        while True:
            review = self._jakh_ai_claim_next()
            if not review:
                break
            Cron._commit_progress(0)       # the "running" state is visible before the call starts
            try:
                review._jakh_ai_process()
            except Exception:              # noqa: BLE001 - one review never stops the queue
                _logger.exception('AI review %s failed', review.id)
                self.env.cr.rollback()
                review._jakh_ai_finish({'state': 'failed', 'error_code': 'internal'})
            remaining = Cron._commit_progress(1, remaining=self.sudo().search_count([('state', '=', 'queued')]))
            if remaining <= 0:
                break

    @api.model
    def _jakh_ai_claim_next(self):
        self.env.flush_all()
        self.env.cr.execute("SELECT id FROM jakh_ai_review WHERE state = 'queued' ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED")
        row = self.env.cr.fetchone()
        if not row:
            return self.browse()
        review = self.sudo().browse(row[0])
        review.write({'state': 'running', 'started_at': fields.Datetime.now()})
        return review

    @api.model
    def _jakh_ai_expire(self):
        now = fields.Datetime.now()
        Review = self.sudo()
        for review in Review.search([('state', '=', 'running'), ('started_at', '<', now - STALE_RUNNING)]):
            review._jakh_ai_finish({'state': 'failed', 'error_code': 'timeout'}, require_running=True)
        for review in Review.search([('state', '=', 'queued'), ('create_date', '<', now - STALE_QUEUED)]):
            review.write({'state': 'failed', 'error_code': 'expired', 'finished_at': now})
            review._content().write({'pack': False, 'model_checks': False, 'index': False, 'names': False, 'screen': False})
        keep = A.params(self.env)['keep_days']
        self.env['jakh.ai.review.content'].sudo().search([('create_date', '<', now - timedelta(days=keep))]).unlink()
        Review.search([('create_date', '<', now - timedelta(days=A.KEEP_METADATA_DAYS))]).unlink()

    def _jakh_ai_provider(self, key):
        """The provider for one call; tests replace it with a fake client."""
        return provider_lib.AnthropicProvider(key)

    def _jakh_ai_describe(self, check):
        """A deterministic finding for a high or critical check hit the AI did not cite."""
        lang_self = self.with_context(lang=self.lang or 'en_US')
        label, action, category, owner = lang_self._jakh_ai_check_labels(check)
        source = lang_self.env._(C.SOURCES[check['source']]) if check.get('source') in C.SOURCES else ''
        return {
            'severity': check['severity'], 'category': category, 'title': label, 'evidence_ids': check.get('evidence_ids', []),
            'check_ids': [check['id']], 'why_it_matters': lang_self.env._('Found by a fixed JAKH check (%(source)s).', source=source),
            'suggested_action': action, 'owner_role': owner, 'due_date': None, 'confidence': 'confirmed_by_data',
        }

    def _jakh_ai_process(self):
        """One queued review: build the request from the stored pack, call Claude, verify, finish."""
        self.ensure_one()
        review = self.sudo()
        content = review._content()
        settings = A.params(self.env)
        key = A.api_key(self.env)
        if settings['provider'] != 'anthropic' or not key or not provider_lib.sdk_available():
            return review._jakh_ai_finish({'state': 'checks_only', 'error_code': 'provider_off'})
        # The budget again, just before the call: requests that passed while others were queued must
        # not overrun it. Finished reviews count their tokens, other running ones an estimate.
        if settings['monthly_tokens'] and A.tokens_this_month(self.env, review.company_id, pending=('running',),
                                                              exclude=review) >= settings['monthly_tokens']:
            return review._jakh_ai_finish({'state': 'checks_only', 'error_code': 'budget'})
        user_turn = P.user_turn(content.screen, content.pack, content.model_checks, content.hidden or [], review.lang,
                                content.screen.get('today'))
        request_kwargs = provider_lib.request_kwargs(review.model_name or settings['model'], review.effort,
                                                     P.system_blocks(review.family), user_turn, P.schema(),
                                                     review.inference_geo or settings['geo'])
        outcome = review._jakh_ai_provider(key).review(**request_kwargs)
        requested = request_kwargs['model']
        values = {'model_name': outcome.model or review.model_name, 'duration_ms': outcome.duration_ms,
                  'fallback_used': outcome.fallback_used, 'input_tokens': outcome.tokens['input'],
                  'output_tokens': outcome.tokens['output'], 'cache_read_tokens': outcome.tokens['cache_read'],
                  'cache_write_tokens': outcome.tokens['cache_write'], 'error_code': outcome.error_code,
                  # Each attempt at the rate of the model that ran it (a fallback at the fallback's rate).
                  'estimated_cost': estimate_cost(outcome.usage_rows or [dict(outcome.tokens, model=outcome.model or requested)],
                                                  requested, review.inference_geo)}
        result = None
        if outcome.status == 'done':
            try:
                result, stats = verify(outcome.answer, content.index or {}, content.model_checks or [], review._jakh_ai_describe,
                                       names=content.names or {}, sources=(content.screen, content.pack),
                                       view_type=(content.screen or {}).get('view_type'))
                values.update(state='done', verdict=result['verdict'], findings_count=len(result['findings']),
                              dropped_findings=stats['dropped_findings'], unverified_numbers=stats['unverified_numbers'])
            except VerificationError:
                values.update(state='failed', error_code='malformed')
        else:
            values['state'] = outcome.status
        return review._jakh_ai_finish(values, result)

    def _jakh_ai_finish(self, values, result=None, require_running=True):
        """Write the outcome only while the row is still running, clear the pack, notify, audit."""
        self.ensure_one()
        review = self.sudo()
        self.env.flush_all()
        self.env.cr.execute('SELECT state FROM jakh_ai_review WHERE id = %s FOR UPDATE', [review.id])
        row = self.env.cr.fetchone()
        if not row or (require_running and row[0] != 'running'):
            return False
        review.invalidate_recordset(['state'])
        values = dict(values, finished_at=fields.Datetime.now())
        if 'estimated_cost' not in values and any(values.get(name) for name in ('input_tokens', 'output_tokens')):
            values['estimated_cost'] = estimate_cost([{
                'input': values.get('input_tokens', 0), 'output': values.get('output_tokens', 0),
                'cache_read': values.get('cache_read_tokens', 0), 'cache_write': values.get('cache_write_tokens', 0)}],
                review.model_name or provider_lib.DEFAULT_MODEL, review.inference_geo)
        review.write(values)
        content = review._content()
        content.write({'result': result or False, 'pack': False, 'model_checks': False, 'index': False, 'names': False,
                       'screen': False})
        review.user_id._bus_send('jakh_ai.review', {'review_id': review.id, 'state': review.state})
        refused = review.error_code if review.state == 'refused' else ''
        # The second, final event, as the person who asked (the runner itself is the cron user).
        self.with_user(review.user_id)._jakh_ai_audit(review, 'ai.review.finished', {
            'screen': review.screen_key, 'family': review.family, 'state': review.state, 'findings': review.findings_count,
            'verdict': review.verdict or '', 'model_name': review.model_name or '', 'effort': review.effort,
            'tokens_in': review.input_tokens, 'tokens_out': review.output_tokens, 'cache_read': review.cache_read_tokens,
            'duration_ms': review.duration_ms, 'fallback': review.fallback_used, 'refused': refused,
            'error': review.error_code or ''})
        return True


class AiReviewContent(models.Model):
    """Results and checks of one review. No access rows: only the API methods read it, after
    checking the review belongs to the person (in View As: the lead who started it)."""
    _name = 'jakh.ai.review.content'
    _description = 'AI review content'

    review_id = fields.Many2one('jakh.ai.review', required=True, ondelete='cascade', index=True)
    user_id = fields.Many2one(related='review_id.user_id', store=True)
    origin_user_id = fields.Many2one(related='review_id.origin_user_id', store=True)
    pack = fields.Json(string='Data sent')
    model_checks = fields.Json(string='Checks sent')
    index = fields.Json(string='Evidence index')
    names = fields.Json(string='People')
    screen = fields.Json(string='Screen')
    checks = fields.Json(string='Checks')
    glance = fields.Json(string='At a glance')
    hidden = fields.Json(string='Not visible')
    unknowns = fields.Json(string='Unknowns')
    result = fields.Json(string='Result')


class AiFeedback(models.Model):
    _name = 'jakh.ai.feedback'
    _description = 'AI review feedback'

    review_id = fields.Many2one('jakh.ai.review', required=True, ondelete='cascade', index=True)
    user_id = fields.Many2one('res.users', required=True, ondelete='cascade')
    origin_user_id = fields.Many2one('res.users', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='review_id.company_id', store=True)
    family = fields.Char(related='review_id.family', store=True)
    finding_key = fields.Char(string='Finding', required=True)
    vote = fields.Selection([('up', 'Helpful'), ('down', 'Not helpful')], required=True)
    note = fields.Char(string='Note', size=300)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(self.env._('Feedback is given from the AI review panel.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            raise AccessError(self.env._('Feedback is given from the AI review panel.'))
        return super().write(vals)
