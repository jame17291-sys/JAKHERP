"""The server checks Claude's answer against the data before anyone sees it.

Pure functions: no database. Applied in this order (design section 6, corrected):
1. validate against prompts/schema.json;
2. drop findings that cite nothing or cite an id that is not in the pack as sent or the checks;
3. fill in each piece of evidence from the pack (the model gives ids only, never values);
4. a finding is at least as severe as the most severe check hit it cites;
5. numbers and dates in the title, the reason and the next step must appear in the pack or the
   checks, else needs_verification; decimals and amounts with a unit or a multiplier (3.4 million,
   AED 1.2m, 12.5%) are always checked, only small bare counts ("3 lines") are not; the headline,
   the summary and the unknowns are checked too and flagged for the panel;
6. a high or critical check hit that no finding cites becomes a deterministic finding;
7. rank by severity, money at risk and days left; keep seven, but every finding that carries a
   high or critical check hit is always kept;
8. the verdict: hold while a critical hit (or a refusing certificate dry run) stands; never "no
   issues" or "for information" while a high hit stands; "for information" only on lists and dashboards;
9. finding_key is derived here from category, check ids and evidence ids;
10. person_N pseudonyms are mapped back to names the person can see anyway.
"""
from datetime import date
import hashlib
import json
from pathlib import Path
import re

SCHEMA = json.loads((Path(__file__).resolve().parents[1] / 'prompts' / 'schema.json').read_text())
SEVERITIES = ('critical', 'high', 'medium', 'low')
MAX_FINDINGS = 7
SMALL_NUMBERS = 12          # bare counts such as "3 lines" or "2 steps" need no source; decimals always do
ARABIC_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '01234567890123456789')
DATE = re.compile(r'\b(\d{4})-(\d{2})-(\d{2})\b')
NUMBER = re.compile(r'\d[\d,٬]*(?:[.٫]\d+)?')
# A number, an optional percent sign and an optional multiplier word right after it.
TOKEN = re.compile(r'(?P<num>\d[\d,٬]*(?:[.٫]\d+)?)(?P<pct>\s?[%٪])?'
                   r'(?:\s*(?P<mult>million|millions|mn|billion|bn|thousand|مليون|ملايين|مليار|ألف|الف|آلاف|k|m)(?!\w))?', re.I)
MULTIPLIERS = {'million': 1e6, 'millions': 1e6, 'mn': 1e6, 'billion': 1e9, 'bn': 1e9, 'thousand': 1e3, 'مليون': 1e6, 'ملايين': 1e6,
               'مليار': 1e9, 'ألف': 1e3, 'الف': 1e3, 'آلاف': 1e3, 'k': 1e3, 'm': 1e6}
AMBIGUOUS = {'k', 'm'}      # "120 m" may be metres: either reading may match the data
CURRENCY = re.compile(r'(?:\b(?:AED|USD|SAR|EUR|GBP|QAR|OMR|KWD|BHD)\b|\$|درهم|ريال|دولار)')
PERSON = re.compile(r'\bperson_(\d+)\b')
TEXT_FIELDS = ('title', 'why_it_matters', 'suggested_action')
CHECKED_FIELDS = ('title', 'why_it_matters', 'suggested_action')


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
        return float(text)
    except ValueError:
        return None


class Known:
    """The numbers of the data, compared at the precision a text uses: "3.4 million" matches
    3,412,500.00 and "0.97" matches 0.9712, but "0.72" does not."""

    def __init__(self, values):
        self.values = tuple(sorted({abs(value) for value in values}))
        self._rounded = {}

    def __contains__(self, value):
        return self.has(value, 2)

    def has(self, value, decimals, scale=1.0):
        key = (decimals, scale)
        if key not in self._rounded:
            self._rounded[key] = {round(item / scale, decimals) for item in self.values}
        return round(abs(value), decimals) in self._rounded[key]


def known_tokens(*sources):
    """Every number and date that appears anywhere in the pack, the checks or the screen."""
    numbers, dates = [], set()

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
            numbers.append(float(value))
        elif isinstance(value, str):
            text = value.translate(ARABIC_DIGITS)
            for match in DATE.finditer(text):
                dates.add(match.group(0))
                numbers.extend(float(part) for part in match.groups())
            for token in NUMBER.findall(DATE.sub(' ', text)):
                number = _number(token)
                if number is not None:
                    numbers.append(number)
    for source in sources:
        walk(source)
    return Known(numbers), dates


def unverified(text, numbers, dates):
    """The number and date tokens of a text that the data does not contain."""
    if not isinstance(numbers, Known):
        numbers = Known(numbers)
    text = (text or '').translate(ARABIC_DIGITS)
    missing = [match.group(0) for match in DATE.finditer(text) if match.group(0) not in dates]
    body = DATE.sub(' ', text)
    for match in TOKEN.finditer(body):
        raw = match.group('num').replace('٫', '.')
        value = _number(raw)
        if value is None:
            continue
        decimals = len(raw.split('.', 1)[1]) if '.' in raw else 0
        word = (match.group('mult') or '').lower()
        around = body[max(0, match.start() - 6):match.start()] + ' ' + body[match.end():match.end() + 6]
        unit = bool(match.group('pct') or word or CURRENCY.search(around))
        if decimals == 0 and abs(value) <= SMALL_NUMBERS and not unit:
            continue
        scales = [MULTIPLIERS[word], 1.0] if word in AMBIGUOUS else ([MULTIPLIERS[word]] if word else [1.0])
        if not any(numbers.has(value, decimals, scale) for scale in scales):
            missing.append(match.group(0).strip())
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


def _floor(finding, hits):
    """The most severe check hit a finding cites: the finding is at least that severe."""
    levels = [SEVERITIES.index(hits[cid]['severity']) for cid in finding['check_ids'] if cid in hits]
    return SEVERITIES[min(levels)] if levels else None


def _protected(finding, hits):
    """A finding that carries a high or critical check hit survives the cap."""
    return finding.get('origin') == 'check' or any(hits.get(cid, {}).get('severity') in ('critical', 'high')
                                                   for cid in finding['check_ids'])


def correct_verdict(verdict, checks, findings, view_type=None):
    """Hold while a critical hit stands, or while the certificate dry run says approval will refuse;
    never "no issues" or "for information" while a high hit or a high finding stands; "for
    information" is for lists and dashboards, never for one record."""
    hits = [check for check in checks if check['result'] == 'hit']
    if any(check['severity'] == 'critical' for check in hits) or any(
            check['id'] == 'ipc.dry_run' and check['severity'] in ('critical', 'high') for check in hits):
        return 'hold'
    serious = any(check['severity'] == 'high' for check in hits) or any(
        finding['severity'] in ('critical', 'high') for finding in findings)
    if verdict == 'no_issues_found' and serious:
        return 'proceed_with_checks'
    if verdict == 'for_information' and (serious or view_type == 'form'):
        return 'proceed_with_checks' if (serious or findings) else 'no_issues_found'
    return verdict


def verify(answer, pack_index, checks, describe, names=None, sources=(), view_type=None):
    """Return (result, stats). ``pack_index`` maps the evidence ids of the pack as sent to {label,
    value, raw, currency, model, res_id, field}; ``checks`` is the list of check results;
    ``describe(check)`` gives the translated deterministic finding for a check; ``view_type`` is the
    screen's view ("form", "list", ... or "client"). Raises VerificationError for a malformed answer."""
    validate(answer, SCHEMA)
    names = names or {}
    plain = {check['id']: check for check in checks}      # one aggregated result per check id
    hits = {cid: check for cid, check in plain.items() if check['result'] == 'hit'}
    numbers, dates = known_tokens(list(pack_index.values()), checks, *sources)
    stats = {'dropped_findings': 0, 'unverified_numbers': 0, 'added_findings': 0, 'severity_raised': 0}
    findings, cited = [], set()
    for item in answer['findings']:
        evidence_ids, check_ids = list(dict.fromkeys(item['evidence_ids'])), list(dict.fromkeys(item['check_ids']))
        known_checks = [cid for cid in check_ids if cid in plain]
        if (not evidence_ids and not check_ids) or any(eid not in pack_index for eid in evidence_ids) \
                or len(known_checks) != len(check_ids):
            stats['dropped_findings'] += 1
            continue
        cited.update(check_ids)
        finding = dict(item, evidence_ids=evidence_ids, check_ids=check_ids)
        floor = _floor(finding, hits)
        if floor and SEVERITIES.index(floor) < SEVERITIES.index(finding['severity']):
            finding['severity'] = floor
            stats['severity_raised'] += 1
        finding['evidence'] = [{'id': eid, **pack_index[eid]} for eid in evidence_ids]
        for cid in check_ids:
            for eid in plain[cid].get('evidence_ids', ()):
                if eid in pack_index and eid not in evidence_ids:
                    finding['evidence'].append({'id': eid, **pack_index[eid]})
        missing = []
        for field in CHECKED_FIELDS:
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

    def rank(finding):
        return (SEVERITIES.index(finding['severity']), -_money_at_risk(finding), _days_left(finding, plain))
    findings.sort(key=rank)
    protected = [finding for finding in findings if _protected(finding, hits)]
    others = [finding for finding in findings if not _protected(finding, hits)]
    kept = sorted(protected + others[:max(0, MAX_FINDINGS - len(protected))], key=rank)
    extra = len(findings) - len(kept)
    for finding in kept:
        finding.pop('_amount', None)
        for field in TEXT_FIELDS:
            finding[field] = map_people(finding.get(field), names)
        finding['evidence'] = [dict(item, value=map_people(item['value'], names)) if isinstance(item.get('value'), str) else item
                               for item in finding['evidence']]
    headline_missing = unverified(answer['headline'], numbers, dates) + [
        token for line in answer['summary'] for token in unverified(line, numbers, dates)]
    unknowns_missing = [token for line in answer['unknowns'] for token in unverified(line, numbers, dates)]
    stats['unverified_numbers'] += len(headline_missing) + len(unknowns_missing)
    verdict = correct_verdict(answer['verdict'], checks, kept, view_type)
    if verdict != answer['verdict']:
        stats['verdict_corrected'] = True
    result = {
        'verdict': verdict,
        'headline': map_people(answer['headline'], names),
        'headline_unverified': bool(headline_missing),
        'summary': [map_people(line, names) for line in answer['summary']],
        'findings': kept,
        'more_findings_count': answer['more_findings_count'] + extra,
        'unknowns': [map_people(line, names) for line in answer['unknowns']],
        'unknowns_unverified': bool(unknowns_missing),
    }
    return result, stats
