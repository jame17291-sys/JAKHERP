"""Job types (spec: "Jobs"; tickets JA-19, JA-39, JA-40, JA-41). DB-free.

Each type's configuration is kept in git (JA-19): its model, effort, tools, budget in US dollars,
the inputs the owner gives when starting it, and its playbook (prompts/playbooks/job_<type>.md, whose
"## Checklist" section is the rubric the second check uses). The shared system prompt and the generic
job playbook are part of it too. ``config`` gathers all of it and ``digest`` names that exact
configuration, so a merge that changes any part makes a new version; JAKH keeps each version and gives
new jobs only to one that passed the evaluation cases. The playbooks are drafts: the spec asks a QS
lead (payment applications) and a contracts lead (notices) to sign them off before customer use.
"""
import hashlib
import json
from pathlib import Path

from . import request as request_lib
from . import tools as tool_registry

PLAYBOOKS = Path(__file__).resolve().parents[1] / 'prompts' / 'playbooks'
JOB_TOOLS = ('search_records', 'get_record', 'run_report', 'search_documents', 'read_document', 'list_site_events',
             'draft_record', 'propose_action', 'fix_field', 'notify', 'request_decision', 'report_step')

# type: model, effort, tools, budget (USD), inputs as (name, kind, required)
TYPES = {
    'payment_application': {
        'model': request_lib.MODEL, 'effort': 'high', 'tools': JOB_TOOLS,
        'budget_usd': 10.0,
        'inputs': [('project_id', 'project', True), ('contract_id', 'contract', False), ('period_end', 'date', True)],
    },
    'notice_of_claim': {
        'model': request_lib.MODEL, 'effort': 'high', 'tools': JOB_TOOLS,
        'budget_usd': 3.0,
        'inputs': [('project_id', 'project', True), ('event', 'text', True), ('event_date', 'date', True),
                   ('notice_kind', 'choice', True)],
        'choices': {'notice_kind': ('claim', 'delay')},
    },
}
MAX_CHECK_ROUNDS = 3


class JobInputError(ValueError):
    pass


def config(job_type):
    """Everything that decides how a job of this type behaves, as it stands in this release."""
    spec = TYPES[job_type]
    tools = sorted(spec['tools'])
    definitions = [definition for definition in tool_registry.definitions('job') if definition['name'] in tools]
    return {
        'type': job_type, 'model': spec['model'], 'effort': spec['effort'], 'budget_usd': spec['budget_usd'],
        'inputs': [list(row) for row in spec['inputs']], 'tools': tools, 'tool_definitions': definitions,
        'system': request_lib.system_prompt(), 'surface_playbook': request_lib.playbook('job'),
        'playbook': playbook(job_type),
    }


def digest(settings):
    """A short name for one exact configuration: any change to any part gives a new one."""
    blob = json.dumps(settings, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()[:16]


def digests():
    """job type -> digest of its configuration in this release (the evaluation report records these)."""
    return {job_type: digest(config(job_type)) for job_type in TYPES}


def playbook(job_type):
    path = PLAYBOOKS / ('job_%s.md' % job_type)
    return path.read_text(encoding='utf-8').rstrip() + '\n'


def checklist(job_type):
    """The rubric lines under "## Checklist" in the type's playbook."""
    lines, inside = [], False
    for line in playbook(job_type).splitlines():
        if line.startswith('## '):
            inside = line.strip().lower() == '## checklist'
            continue
        if inside and line.strip().startswith('- '):
            lines.append(line.strip()[2:])
    return lines


def clean_inputs(job_type, inputs):
    """The inputs, checked for presence and shape (the caller checks rights). Raises JobInputError."""
    if job_type not in TYPES:
        raise JobInputError('unknown job type')
    spec = TYPES[job_type]
    inputs = dict(inputs or {})
    clean = {}
    for name, kind, required in spec['inputs']:
        value = inputs.get(name)
        if value in (None, '', False):
            if required:
                raise JobInputError('missing %s' % name)
            continue
        if kind in ('project', 'contract'):
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                raise JobInputError('bad %s' % name)
        elif kind == 'date':
            if not isinstance(value, str) or len(value) != 10:
                raise JobInputError('bad %s' % name)
        elif kind == 'choice':
            if value not in spec['choices'][name]:
                raise JobInputError('bad %s' % name)
        elif kind == 'text':
            if not isinstance(value, str):
                raise JobInputError('bad %s' % name)
            value = value.strip()[:4000]
        clean[name] = value
    return clean


def brief(job_type, inputs, names):
    """The job's first user turn: what to do, with the inputs and their names."""
    parts = ['Job: %s.' % job_type.replace('_', ' ')]
    for name, _kind, _required in TYPES[job_type]['inputs']:
        if name in inputs:
            label = names.get(name)
            parts.append('%s: %s%s' % (name, inputs[name], ' (%s)' % label if label else ''))
    parts.append('Follow the playbook for this job. Record each thing you do with report_step. Ask the owner with '
                 'request_decision whenever an input is missing or two readings are plausible. End with a short '
                 'summary: what you drafted, what you could not do, and what the owner should check.')
    return '\n'.join(parts)
