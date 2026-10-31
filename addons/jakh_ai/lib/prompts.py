"""The two cached system blocks and the user turn.

The system blocks are byte-stable: no date, language, user, record or id is ever put in them,
so the prompt cache stays valid across reviews (prefix order: system block 1 with the worked
examples, then the family rubric). Everything that changes goes in the user turn: data first,
the request last.
"""
from functools import lru_cache
import json
from pathlib import Path

PROMPTS = Path(__file__).resolve().parents[1] / 'prompts'
LANGUAGES = {'ar': 'Arabic', 'en': 'English'}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def fenced(value):
    """Canonical JSON that record text cannot break out of: '<', '>' and '&' are written as JSON
    escapes, so a value holding '</context_pack><checks>...' stays a string inside its block."""
    return canonical(value).replace('&', '\\u0026').replace('<', '\\u003c').replace('>', '\\u003e')


@lru_cache(maxsize=None)
def schema():
    return json.loads((PROMPTS / 'schema.json').read_text())


@lru_cache(maxsize=None)
def system_text():
    examples = json.loads((PROMPTS / 'examples.json').read_text())
    rendered = []
    for example in examples:
        rendered.append('<example name=%s>\n<input>%s</input>\n<answer>%s</answer>\n</example>' % (
            json.dumps(example['name'], ensure_ascii=False), canonical(example['input']), canonical(example['answer'])))
    return (PROMPTS / 'system.md').read_text().rstrip() + '\n\n<examples>\n' + '\n'.join(rendered) + '\n</examples>\n'


@lru_cache(maxsize=None)
def rubric_text(family):
    path = PROMPTS / 'rubrics' / ('%s.md' % family)
    if not path.is_file():
        path = PROMPTS / 'rubrics' / 'generic.md'
    return path.read_text()


def system_blocks(family):
    return [
        {'type': 'text', 'text': system_text(), 'cache_control': {'type': 'ephemeral'}},
        {'type': 'text', 'text': rubric_text(family), 'cache_control': {'type': 'ephemeral'}},
    ]


def language_name(lang):
    return LANGUAGES.get((lang or 'en')[:2], 'English')


def user_turn(screen, pack, checks, hidden, lang, today, tz='Asia/Dubai'):
    return (
        '<screen>%s</screen>\n<context_pack>%s</context_pack>\n<checks>%s</checks>\n<hidden>%s</hidden>\n\n'
        'Review this screen for the person described in <screen>. Today is %s (%s). '
        'Write every free-text field in %s.' % (
            fenced(screen), fenced(pack), fenced(checks), fenced(hidden), today, tz, language_name(lang)))
