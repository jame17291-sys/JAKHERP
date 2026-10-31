"""The server checks Claude's answer against the data before anyone sees it.

Pure functions: no database. Applied in this order (design section 6, corrected):
1. validate against prompts/schema.json;
2. drop findings that cite nothing or cite an id that is not in the pack or the checks;
3. fill in each piece of evidence from the pack (the model gives ids only, never values);
4. numbers and dates in the text must appear in the pack or the checks, else needs_verification;
5. a high or critical check hit that no finding cites becomes a deterministic finding;
6. rank by severity, money at risk and days left; keep seven;
7. a "no issues" verdict while a high or critical check hit stands becomes "proceed with checks";
8. finding_key is derived here from category, check ids and evidence ids;
9. person_N pseudonyms are mapped back to names the person can see anyway.
"""
from datetime import date
import hashlib
import json
from pathlib import Path
import re

SCHEMA = json.loads((Path(__file__).resolve().parents[1] / 'prompts' / 'schema.json').read_text())
SEVERITIES = ('critical', 'high', 'medium', 'low')
MAX_FINDINGS = 7
SMALL_NUMBERS = 12          # counts such as "3 lines" or "2 steps" need no source
ARABIC_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '01234567890123456789')
DATE = re.compile(r'\b(\d{4})-(\d{2})-(\d{2})\b')
NUMBER = re.compile(r'\d[\d,٬]*(?:[.٫]\d+)?')
PERSON = re.compile(r'\bperson_(\d+)\b')
TEXT_FIELDS = ('title', 'why_it_matters', 'suggested_action')


class VerificationError(ValueError):
    """The answer does not match the schema (code: malformed)."""


def validate(value, schema, path='$'):
    """The subset of JSON Schema the output schema uses."""
    if 'anyOf' in schema:
        errors = []
        for option in schema['anyOf']:
            try:
                return validate(value, option, path)
            except VerificationError as error:
                errors.append(str(error))
        raise VerificationError('%s: %s' % (path, '; '.join(errors)))
    kind = schema.get('type')
    checks = {'object': dict, 'array': list, 'string': str, 'boolean': bool, 'null': type(None)}
    if kind == 'integer':
        if not isinstance(value, int) or isinstance(value, bool):
            raise VerificationError('%s: integer expected' % path)
    elif kind in checks and not isinstance(value, checks[kind]):
        raise VerificationError('%s: %s expected' % (path, kind))
    if 'enum' in schema and value not in schema['enum']:
        raise VerificationError('%s: unexpected value' % path)
    if kind == 'string' and schema.get('format') == 'date':
        try:
            date.fromisoformat(value)
        except ValueError:
            raise VerificationError('%s: date expected' % path) from None
    if kind == 'object':
        missing = [key for key in schema.get('required', ()) if key not in value]
        extra = [key for key in value if key not in schema.get('properties', {})]
        if missing or (extra and schema.get('additionalProperties') is False):
            raise VerificationError('%s: keys differ' % path)
        for key, item in value.items():
            validate(item, schema['properties'][key], '%s.%s' % (path, key))
    if kind == 'array':
        for index, item in enumerate(value):
            validate(item, schema['items'], '%s[%d]' % (path, index))
    return value


def _number(token):
    text = token.translate(ARABIC_DIGITS).replace(',', '').replace('٬', '').replace('٫', '.')
    try:
        return round(float(text), 2)
    except ValueError:
        return None


def known_tokens(*sources):
    """Every number and date that appears anywhere in the pack, the checks or the screen."""
    numbers, dates = set(), set()

    def walk(value):
        if isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)
        elif isinstance(value, bool) or value is None:
            return
        elif isinstance(value, (int, float)):
            numbers.update({round(float(value), 2), round(abs(float(value)), 2), round(float(value)), round(abs(float(value)))})
        elif isinstance(value, str):
            text = value.translate(ARABIC_DIGITS)
            for match in DATE.finditer(text):
                dates.add(match.group(0))
            for token in NUMBER.findall(DATE.sub(' ', text)):
                number = _number(token)
                if number is not None:
                    numbers.update({number, abs(number), round(number)})
    for source in sources:
        walk(source)
    return numbers, dates


def unverified(text, numbers, dates):
    """The number and date tokens of a text that the data does not contain."""
    text = (text or '').translate(ARABIC_DIGITS)
    missing = [match.group(0) for match in DATE.finditer(text) if match.group(0) not in dates]
    for token in NUMBER.findall(DATE.sub(' ', text)):
        number = _number(token)
        if number is None or abs(number) <= SMALL_NUMBERS:
            continue
        if number not in numbers and round(number) not in numbers:
            missing.append(token)
    return missing


def finding_key(category, check_ids, evidence_ids):
    raw = json.dumps([category, sorted(check_ids), sorted(evidence_ids)], separators=(',', ':'))
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _money_at_risk(finding):
    for item in finding['evidence']:
        if item.get('currency') and isinstance(item.get('raw'), (int, float)):
            return abs(item['raw'])
    return finding.get('_amount') or 0


def _days_left(finding, checks):
    days = [checks[cid]['days_left'] for cid in finding['check_ids'] if checks.get(cid, {}).get('days_left') is not None]
    return min(days) if days else 10 ** 6


def map_people(text, names):
    return PERSON.sub(lambda match: names.get(match.group(0), match.group(0)), text or '')


def verify(answer, pack_index, checks, describe, names=None, sources=()):
    """Return (result, stats). ``pack_index`` maps evidence ids to {label, value, raw, currency, model,
    res_id, field}; ``checks`` is the list of check results; ``describe(check)`` gives the translated
    deterministic finding for a check. Raises VerificationError for a malformed answer."""
    validate(answer, SCHEMA)
    names = names or {}
    plain = {check['id']: check for check in checks}      # one aggregated result per check id
    numbers, dates = known_tokens(list(pack_index.values()), checks, *sources)
    stats = {'dropped_findings': 0, 'unverified_numbers': 0, 'added_findings': 0}
    findings, cited = [], set()
    for item in answer['findings']:
        evidence_ids, check_ids = list(dict.fromkeys(item['evidence_ids'])), list(dict.fromkeys(item['check_ids']))
        known_checks = [cid for cid in check_ids if cid in plain]
        if (not evidence_ids and not check_ids) or any(eid not in pack_index for eid in evidence_ids) \
                or len(known_checks) != len(check_ids):
            stats['dropped_findings'] += 1
            continue
        cited.update(check_ids)
        finding = dict(item)
        finding['evidence'] = [{'id': eid, **pack_index[eid]} for eid in evidence_ids]
        for cid in check_ids:
            for eid in plain[cid].get('evidence_ids', ()):
                if eid in pack_index and eid not in evidence_ids:
                    finding['evidence'].append({'id': eid, **pack_index[eid]})
        missing = []
        for field in ('title', 'why_it_matters'):
            missing += unverified(item[field], numbers, dates)
        if item.get('due_date') and item['due_date'] not in dates:
            missing.append(item['due_date'])
            finding['due_date'] = None
        if missing:
            finding['confidence'] = 'needs_verification'
            stats['unverified_numbers'] += len(missing)
        finding['origin'] = 'ai'
        findings.append(finding)
    # A high or critical hit always reaches the person, even if the model left it out.
    for check in checks:
        if check['result'] == 'hit' and check['severity'] in ('critical', 'high') and check['id'] not in cited:
            finding = describe(check)
            finding['evidence'] = [{'id': eid, **pack_index[eid]} for eid in check.get('evidence_ids', ()) if eid in pack_index]
            finding['origin'] = 'check'
            finding['_amount'] = check.get('amount')
            findings.append(finding)
            cited.add(check['id'])
            stats['added_findings'] += 1
    for finding in findings:
        finding['finding_key'] = finding_key(finding['category'], finding['check_ids'], [e['id'] for e in finding['evidence']])
    findings.sort(key=lambda finding: (SEVERITIES.index(finding['severity']), -_money_at_risk(finding),
                                       _days_left(finding, plain)))
    kept, extra = findings[:MAX_FINDINGS], max(0, len(findings) - MAX_FINDINGS)
    for finding in kept:
        finding.pop('_amount', None)
        for field in TEXT_FIELDS:
            finding[field] = map_people(finding.get(field), names)
        finding['evidence'] = [dict(item, value=map_people(item['value'], names)) if isinstance(item.get('value'), str) else item
                               for item in finding['evidence']]
    headline_missing = unverified(answer['headline'], numbers, dates) + [
        token for line in answer['summary'] for token in unverified(line, numbers, dates)]
    stats['unverified_numbers'] += len(headline_missing)
    verdict = answer['verdict']
    if verdict == 'no_issues_found' and any(check['result'] == 'hit' and check['severity'] in ('critical', 'high')
                                            for check in checks):
        verdict = 'proceed_with_checks'
        stats['verdict_corrected'] = True
    result = {
        'verdict': verdict,
        'headline': map_people(answer['headline'], names),
        'headline_unverified': bool(headline_missing),
        'summary': [map_people(line, names) for line in answer['summary']],
        'findings': kept,
        'more_findings_count': answer['more_findings_count'] + extra,
        'unknowns': [map_people(line, names) for line in answer['unknowns']],
    }
    return result, stats
