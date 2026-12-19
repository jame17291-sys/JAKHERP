"""The request builder (spec: "Prompts, context and company memory"; ticket JA-12).

Every request is built in the same order, and the stable part is cached:

1. System prompt: role, the seven rules, answer style and language rules (prompts/system.md,
   versioned in git, the same for every company).
2. Tool definitions for the surface (lib/tools.py, fixed order).
3. Playbooks: markdown files from prompts/playbooks, the short one for Ask or the job type's own.
4. Company context: confirmed facts, house rules, currency, VAT rate, financial year and the
   Arabic and English glossary. The cache breakpoint sits after this layer, so users of one company
   share layers 1 to 4.
5. User context: name, role, language, current screen and record (first block of the first user
   turn, after the breakpoint).
6. The conversation: messages and tool results.

The API renders tools before system, so layer 2 precedes layer 1 on the wire; both are fixed per
release. Nothing that changes per user or per request (dates, names, ids) is put in layers 1 to 4.
A change of policy in the middle of a conversation arrives as a system message appended to the
messages, never as an edit to the system prompt, so the cache stays valid.
"""
from functools import lru_cache
import json
from pathlib import Path

from . import tools as tool_registry
from .untrusted import escape

PROMPTS = Path(__file__).resolve().parents[1] / 'prompts'
MODEL = 'claude-opus-5-5'
FALLBACK_BETA = 'server-side-fallback-2026-07-01'
FACT_TOKEN_BUDGET = 8000
CHARS_PER_TOKEN = 3
MAX_TOKENS = {'ask': 16000, 'job': 64000, 'watch': 32000, 'site': 16000, 'settings': 4000}
# Effort per surface (spec: Ask low, medium for "why" and "what if"; jobs high; watches and site medium).
EFFORT = {'ask': 'low', 'job': 'high', 'watch': 'medium', 'site': 'medium', 'settings': 'low'}
REASONING_WORDS = ('why', 'what if', 'explain', 'compare', 'لماذا', 'ماذا لو', 'اشرح', 'قارن')
LANGUAGES = {'en': 'English', 'ar': 'Arabic'}


@lru_cache(maxsize=None)
def system_prompt():
    return (PROMPTS / 'system.md').read_text(encoding='utf-8').rstrip() + '\n'


@lru_cache(maxsize=None)
def playbook(surface):
    path = PROMPTS / 'playbooks' / ('%s.md' % surface)
    return path.read_text(encoding='utf-8').rstrip() + '\n' if path.is_file() else ''


def effort_for(surface, question=''):
    if surface == 'ask' and any(word in (question or '').lower() for word in REASONING_WORDS):
        return 'medium'
    return EFFORT[surface]


def _tokens(text):
    return -(-len(text) // CHARS_PER_TOKEN)


def select_facts(facts, question='', budget=FACT_TOKEN_BUDGET):
    """Active facts for layer 4. ``facts``: [{'id', 'scope', 'text'}] already limited to active,
    confirmed ones the company owns. All go in while they fit; beyond that, the ones sharing the
    most words with the question, then the rest by id. Output order is always by id, so the same
    set of facts gives the same bytes."""
    ordered = sorted(facts, key=lambda fact: fact['id'])
    if sum(_tokens(fact['text']) + 4 for fact in ordered) <= budget:
        return ordered
    words = {word for word in (question or '').lower().split() if len(word) > 2}
    ranked = sorted(ordered, key=lambda fact: (-len(words & set(fact['text'].lower().split())), fact['id']))
    chosen, used = [], 0
    for fact in ranked:
        cost = _tokens(fact['text']) + 4
        if used + cost > budget:
            continue
        chosen.append(fact)
        used += cost
    return sorted(chosen, key=lambda fact: fact['id'])


def company_context(company, facts):
    """Layer 4 as text. ``company``: {'currency', 'vat_rate', 'fiscal_year_start', 'house_rules',
    'glossary': [(english, arabic)]}. Fact and rule text was typed by people, so it is escaped."""
    lines = ['<company_context>',
             'Currency: %s' % company.get('currency', 'AED'),
             'VAT rate: %s%%' % company.get('vat_rate', 5),
             'Financial year starts: %s' % company.get('fiscal_year_start', '01-01')]
    rules = company.get('house_rules') or []
    if rules:
        lines.append('House rules:')
        lines += ['- %s' % escape(rule) for rule in rules]
    if facts:
        lines.append('Confirmed company facts (scope, text):')
        lines += ['- [%s] %s' % (fact['scope'], escape(fact['text'])) for fact in facts]
    glossary = company.get('glossary') or []
    if glossary:
        lines.append('Glossary (English = Arabic):')
        lines += ['- %s = %s' % (escape(english), escape(arabic)) for english, arabic in sorted(glossary)]
    lines.append('</company_context>')
    return '\n'.join(lines) + '\n'


def user_context(user):
    """Layer 5. ``user``: {'name', 'role', 'language', 'screen', 'record', 'today'}."""
    language = LANGUAGES.get(user.get('language'), 'English')
    payload = {key: user.get(key) for key in ('name', 'role', 'screen', 'record', 'today') if user.get(key)}
    return ('<user_context>%s</user_context>\nAnswer in %s.' %
            (escape(json.dumps(payload, ensure_ascii=False, sort_keys=True)), language))


def build(surface, company, facts, user, messages, inference_geo='global', disabled_tools=(), question='',
          job_playbook='', version=None):
    """The keyword arguments of the streamed Messages API request. ``messages`` is the
    conversation (layer 6); the first user turn gets the user context in front.

    ``version`` pins a job or nightly run to the configuration it started on (JA-19): a dict with
    ``model``, ``effort``, ``system``, ``surface_playbook``, ``playbook`` and ``tools`` (tool names), as
    ``jobtypes.config`` makes it. Layers 1 to 3, the model, the effort and the tool list then come
    from it instead of the files of the running release."""
    if surface not in tool_registry.SURFACES:
        raise ValueError('unknown surface %r' % surface)
    version = version or {}
    system = [{'type': 'text', 'text': version.get('system') or system_prompt()}]
    if version:
        job_playbook = version.get('playbook', job_playbook)
    section = version['surface_playbook'] if 'surface_playbook' in version else playbook(surface)
    if section:
        system.append({'type': 'text', 'text': section})
    if job_playbook:
        system.append({'type': 'text', 'text': job_playbook})
    system.append({'type': 'text', 'text': company_context(company, select_facts(facts, question)),
                   'cache_control': {'type': 'ephemeral'}})
    conversation = [dict(message) for message in messages]
    first = next((i for i, message in enumerate(conversation) if message['role'] == 'user'), None)
    if first is None:
        raise ValueError('the conversation needs a user turn')
    content = conversation[first]['content']
    content = [{'type': 'text', 'text': content}] if isinstance(content, str) else list(content)
    conversation[first] = {'role': 'user', 'content': [{'type': 'text', 'text': user_context(user)}] + content}
    definitions = tool_registry.definitions(surface, disabled_tools)
    if version.get('tools') is not None:
        pinned = set(version['tools'])
        definitions = [definition for definition in definitions if definition['name'] in pinned]
    for definition in definitions:
        definition['eager_input_streaming'] = True
    return {
        'model': version.get('model') or MODEL,
        'max_tokens': MAX_TOKENS[surface],
        'system': system,
        'tools': definitions,
        'tool_choice': {'type': 'auto'},
        'messages': conversation,
        'thinking': {'type': 'adaptive', 'display': 'omitted'},
        'output_config': {'effort': version.get('effort') or effort_for(surface, question)},
        'inference_geo': inference_geo,
        'fallbacks': 'default',
        'betas': [FALLBACK_BETA],
    }


def policy_change_message(text):
    """A change of policy mid-conversation: a system message appended after the latest user turn."""
    return {'role': 'system', 'content': text}
