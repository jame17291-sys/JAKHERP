"""The tool gateway (spec: "JAKH tool layer"; tickets JA-07 identity and rights, JA-84 audit rows,
JA-85 result caps, JA-11 policy and sources).

Every assistant tool call, from Ask, jobs, watches or the site app, runs through ``run``:

1. Identity: the company and the user come from the session (``self.env``), never from tool input.
   The gateway refuses to run as superuser, so JAKH's normal permission checks apply to every read;
   no input schema has a company or user field, and any such key in the input is refused.
2. The input is validated against the tool's strict schema.
3. Policy and sources (read through the 60-second cache) decide whether the tool may run.
4. The tool runs with the asker's rights. An access error becomes ``is_error`` with a plain
   reason, such as "You can't open payroll records", and no data.
5. Read results are capped (lib/results.py) and carry their record ids.
6. One audit row is written per call, refused and failed calls included: who it acted for, the
   surface, the tool, its input with secrets removed, rows and record ids, any error, and the model,
   effort, tokens and cost when the caller passes them.
"""
import logging
import re

from odoo import api, models
from odoo.exceptions import AccessError, MissingError, UserError, ValidationError

from ..lib import policy as policy_lib
from ..lib import results as results_lib
from ..lib import tools as tools_lib

_logger = logging.getLogger(__name__)

# Tools this release implements; the others are not sent to the model yet (phases 1 to 3).
IMPLEMENTED = frozenset({'search_records', 'get_record', 'run_report', 'search_documents', 'read_document',
                         'list_site_events', 'answer_panel', 'draft_record', 'notify', 'suggest_fact',
                         'propose_action', 'fix_field', 'request_decision', 'report_step', 'offer_job',
                         'post_brief_item'})
SECRET_KEYS = re.compile(r'(?i)(password|secret|token|api[_-]?key|iban|card)')
REFUSED = 'You can\'t open these records.'


class ToolRefused(Exception):
    """A plain reason for the model to pass on; no data. ``after`` runs once the refused call has been
    rolled back (the bank-detail fraud flag uses it to tell finance)."""

    def __init__(self, message, after=None):
        super().__init__(message)
        self.after = after


def scrub(value):
    """Tool input with secrets removed, for the audit row."""
    if isinstance(value, dict):
        return {key: ('[removed]' if SECRET_KEYS.search(key) else scrub(item)) for key, item in value.items()}
    if isinstance(value, list):
        return [scrub(item) for item in value]
    return value


class AssistantGateway(models.AbstractModel):
    _name = 'jakh.assistant.gateway'
    _description = 'Assistant tool gateway'

    @api.model
    def _policy_changed(self):
        self.env['jakh.assistant.settings']._clear()

    @api.model
    def _disabled_tools(self):
        """Tools not to send to the model for the session's user and company."""
        settings, sources = self.env['jakh.assistant.settings']._load(self.env.company, self.env.user)
        disabled = set(policy_lib.disabled_tools(settings, sources))
        return sorted(disabled | (set(tools_lib.registry()) - IMPLEMENTED))

    @api.model
    def _run(self, surface, tool, tool_input, tool_use_id, conversation=None, job=None, usage=None, meta=None,
             nightly_run=None):
        """Run one tool call for the session's user and return its tool_result block. Private: Ask,
        jobs and watches call it in-process; it is not reachable over RPC. When ``meta`` (a dict) is
        passed it receives what the caller needs besides the result: ``refs``, ``rows``, ``error``,
        ``check_texts`` for the number check, ``links`` (text, url) for number links, ``documents``
        for page citations and ``url`` for "How I worked this out". None of it goes to the model."""
        if self.env.su:
            raise AccessError(self.env._('The assistant never runs tools as superuser.'))
        record_refs, rows, error = [], 0, ''
        try:
            # JA-78: a job's calls run as the job's owner in the job's company, and the nightly run's as its
            # service user in its company. Both come from the running record, never from tool input.
            if job and (job.owner_id != self.env.user or job.company_id != self.env.company):
                raise ToolRefused(self.env._('A job\'s tools run only as its owner, in its company.'))
            if nightly_run and nightly_run.company_id != self.env.company:
                raise ToolRefused(self.env._('The nightly run\'s tools run only in its company.'))
            with self.env.cr.savepoint():
                result, record_refs = self._dispatch(surface, tool, tool_input, tool_use_id, conversation, job,
                                                     nightly_run)
            rows = len(record_refs)
        except ToolRefused as refusal:
            error = str(refusal)
            result = results_lib.error(tool_use_id, error)
            if refusal.after:
                try:
                    refusal.after()
                except Exception:
                    _logger.exception('Assistant follow-up after a refused %s call failed', tool)
        except (AccessError, MissingError) as refusal:
            error = self._plain_access_reason(refusal)
            result = results_lib.error(tool_use_id, error)
        except (UserError, ValidationError) as problem:
            error = str(problem.args[0]) if problem.args else self.env._('The tool could not run.')
            result = results_lib.error(tool_use_id, error)
        except Exception:
            _logger.exception('Assistant tool %s failed', tool)
            error = self.env._('The tool failed. Try again, or ask a narrower question.')
            result = results_lib.error(tool_use_id, error)
        private = {key: result.pop(key) for key in [key for key in result if key.startswith('_jakh')]}
        self._audit(surface, tool, tool_input, rows, record_refs, error, conversation, job, usage, private,
                    nightly_run)
        if meta is not None:
            meta.update(self._meta(result, private, record_refs, rows, error))
        return result

    @api.model
    def _meta(self, result, private, record_refs, rows, error):
        texts, links, sources = [], [], []
        for block in result.get('content') or []:
            if block.get('type') == 'search_result':
                url = block.get('source') or ''
                sources.append({'title': block.get('title') or '', 'url': url})
                for part in block.get('content') or []:
                    for line in (part.get('text') or '').splitlines():
                        texts.append(line)
                        links.append((line, url))
            elif block.get('type') == 'text':
                texts.append(block.get('text') or '')
        document = private.get('_jakh_document')
        for page, text in private.get('_jakh_pages') or []:
            texts.append(text)
            if document:
                links.append((text, '%s#page=%d' % (document['url'], page)))
        return {'fact': private.get('_jakh_fact'), 'refs': record_refs, 'rows': rows, 'error': error, 'check_texts': texts, 'links': links,
                'documents': [document] if document else [], 'sources': sources[:5],
                'url': (document or {}).get('url') or (sources[0]['url'] if len(sources) == 1 else '')}

    def _plain_access_reason(self, error):
        text = str(error.args[0]) if error.args else ''
        if 'hr.' in text or 'payroll' in text.lower() or 'jakh.wps' in text:
            return self.env._('You can\'t open payroll or HR records.')
        return self.env._(REFUSED)

    def _dispatch(self, surface, tool, tool_input, tool_use_id, conversation=None, job=None, nightly_run=None):
        registry = tools_lib.registry()
        if tool not in registry:
            raise ToolRefused(self.env._('That tool does not exist.'))
        if surface not in registry[tool]['surfaces']:
            raise ToolRefused(self.env._('That tool is not available here.'))
        problem = tools_lib.validate_input(tool, tool_input)
        if problem:
            raise ToolRefused(self.env._('The tool input is not valid: %s', problem))
        if tool not in IMPLEMENTED:
            raise ToolRefused(self.env._('That tool is not available yet.'))
        settings, sources = self.env['jakh.assistant.settings']._load(self.env.company, self.env.user)
        allowed, needs_approval, reason = policy_lib.tool_allowed(tool, settings, sources)
        if not allowed:
            raise ToolRefused(self.env._(reason))
        origin = ('jakh.assistant.job,%d' % job.id) if job else (
            'jakh.assistant.conversation,%d' % conversation.id) if conversation else False
        handler = getattr(self.env['jakh.assistant.tools'].with_context(
            jakh_assistant_origin=origin, jakh_assistant_needs_approval=needs_approval, jakh_assistant_surface=surface,
            jakh_assistant_conversation=conversation.id if conversation else False,
            jakh_assistant_job=job.id if job else False,
            jakh_assistant_nightly_run=nightly_run.id if nightly_run else False), '_tool_' + tool)
        return handler(tool_input, tool_use_id, sources)

    def _audit(self, surface, tool, tool_input, rows, record_refs, error, conversation, job, usage, private=None,
               nightly_run=None):
        usage, private = usage or {}, private or {}
        values = {
            'company_id': self.env.company.id, 'user_id': self.env.uid, 'surface': surface, 'tool': tool,
            'tool_input': scrub(tool_input), 'rows_returned': rows, 'record_refs': record_refs[:500],
            'error': error or False, 'conversation_id': conversation.id if conversation else False,
            'job_id': job.id if job else False, 'model': usage.get('model') or False,
            'effort': usage.get('effort') or False, 'tokens_in': usage.get('tokens_in', 0),
            'tokens_out': usage.get('tokens_out', 0), 'cost_usd': usage.get('cost_usd', 0.0),
            'proposal_id': private.get('_jakh_proposal') or False, 'before_json': private.get('_jakh_before'),
            'after_json': private.get('_jakh_after'), 'nightly_run_id': nightly_run.id if nightly_run else False,
        }
        self.env['jakh.assistant.audit'].sudo().create(values)
