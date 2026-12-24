"""What a health check is and what it may answer (tickets HC-01 and HC-02). DB-free.

A check is a fixed rule: a code such as A1, an area, one severity and the name of the method that runs
it. The method answers with ``not_applicable()`` or with ``found(items)``; no items means passed. A check
never says "could not check" itself: the engine does, when the check fails, runs out of time, breaks one
of the rules below or no longer exists.

Every flagged record is an ``Item``:

- its stable key (check, record, and the extra key parts of a finding that is not one record) is the same in
  every run, so runs can be compared and a known risk can be accepted;
- its facts key changes when the facts or the amount change, so an accepted risk comes back;
- money goes in ``amount`` only, because that field follows JAKH's financial access. Facts take text,
  whole numbers, yes/no and nothing else: a decimal number there is refused.
"""
from dataclasses import dataclass, field
import hashlib
import json
import re

AREAS = ('access', 'approvals', 'accounting', 'master_data', 'projects')
SEVERITIES = ('critical', 'high', 'medium', 'low')  # worst first
PASSED, PROBLEMS, NOT_APPLICABLE, COULD_NOT_CHECK = 'passed', 'problems', 'not_applicable', 'could_not_check'
MAX_ITEMS = 200             # records kept per check; the true total is always kept with them
CODE = re.compile(r'[A-Z][0-9]{1,2}')


@dataclass(frozen=True)
class Check:
    code: str
    area: str
    severity: str
    name: object            # translatable (LazyTranslate)
    method: str             # a method of jakh.health.check
    models: tuple = ()      # models it reads that another addon may bring; one missing: not applicable
    thresholds: dict = field(default_factory=dict)  # {name: whole number}, changeable by an administrator

    def __post_init__(self):
        if not CODE.fullmatch(self.code):
            raise ValueError('Health check code %r must be a capital letter and a number' % (self.code,))
        if self.area not in AREAS:
            raise ValueError('Health check %s: unknown area %r' % (self.code, self.area))
        if self.severity not in SEVERITIES:
            raise ValueError('Health check %s: unknown severity %r' % (self.code, self.severity))
        if not self.method.startswith('_'):
            raise ValueError('Health check %s: its method must be private, never callable from outside' % self.code)
        if any(type(value) is not int or value < 0 for value in self.thresholds.values()):
            raise ValueError('Health check %s: thresholds are whole numbers from zero' % self.code)


@dataclass(frozen=True)
class Item:
    model: str
    res_id: int = 0         # 0: the finding is not one record, such as a document type without a rule
    key: tuple = ()         # what tells such findings apart, as text
    facts: dict = field(default_factory=dict)
    amount: float = 0.0     # company currency
    severity: str = ''      # empty: the check's own


@dataclass(frozen=True)
class Outcome:
    applicable: bool
    items: tuple = ()
    total: int = 0


def not_applicable():
    return Outcome(False)


def found(items, total=None):
    """``total``: how many there are when the check read only the first ones."""
    items = tuple(items)
    return Outcome(True, items, len(items) if total is None else total)


def ordered(checks):
    """The checks by code (A1, A2, A10), refusing a code used twice."""
    checks = list(checks)
    codes = [check.code for check in checks]
    twice = sorted({code for code in codes if codes.count(code) > 1})
    if twice:
        raise ValueError('Health check codes used twice: %s' % ', '.join(twice))
    return sorted(checks, key=lambda check: (check.code[0], int(check.code[1:])))


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def stable_key(code, item):
    return _digest([code, item.model, item.res_id, list(item.key)])


def facts_key(item):
    return _digest([item.facts, '%.2f' % item.amount])


def plain(check, outcome):
    """The outcome as plain values ready to store, or ValueError when it breaks a rule."""
    if not isinstance(outcome, Outcome):
        raise ValueError('Health check %s must answer with found() or not_applicable()' % check.code)
    if not outcome.applicable:
        return {'result': NOT_APPLICABLE, 'severity': False, 'total': 0, 'items': []}
    if outcome.total < len(outcome.items) or bool(outcome.total) != bool(outcome.items):
        raise ValueError('Health check %s: its total does not match its records' % check.code)
    rows, seen = [], set()
    for item in outcome.items:
        severity = item.severity or check.severity
        if severity not in SEVERITIES:
            raise ValueError('Health check %s: unknown severity %r' % (check.code, severity))
        if not item.res_id and not item.key:
            raise ValueError('Health check %s: a finding needs a record or a key' % check.code)
        if any(not isinstance(part, str) for part in item.key):
            raise ValueError('Health check %s: key parts are text' % check.code)
        for name, value in item.facts.items():
            if not isinstance(name, str) or not (value is None or isinstance(value, (str, bool, int))):
                raise ValueError('Health check %s: fact %r must be text, a whole number or yes/no; money goes in amount'
                                 % (check.code, name))
        key = stable_key(check.code, item)
        if key in seen:
            raise ValueError('Health check %s: the same finding twice' % check.code)
        seen.add(key)
        rows.append({'stable_key': key, 'facts_key': facts_key(item), 'severity': severity, 'res_model': item.model,
                     'res_id': item.res_id, 'facts': dict(item.facts), 'amount': item.amount})
    rows.sort(key=lambda row: SEVERITIES.index(row['severity']))    # the worst are kept when there are too many
    return {'result': PROBLEMS if rows else PASSED, 'severity': rows[0]['severity'] if rows else False,
            'total': outcome.total, 'items': rows[:MAX_ITEMS]}
