"""The number check (spec rule 3: "Every number comes from JAKH"; ticket JA-14).

Every figure in an answer is matched with the figures in that conversation's tool results before
the answer is shown. JAKH's reports engine does all sums, so a figure with no match is either a
model's own arithmetic or a misread, and is treated the same way: the answer goes back once for
correction, and a second miss shows the answer with the figure marked "not checked" and logs it.

What counts as a figure: amounts, quantities and percentages, in Western or Arabic-Indic digits,
with thousands separators, decimals and k / m / bn (or Arabic ألف / مليون) suffixes. Not figures:
dates, years, record codes such as PO-0042 or JA-14, citation markers such as [2], list numbers at
the start of a line, and whole numbers below 10 written alone (small counts such as "3 projects";
a count of 10 or more is checked).

Rounding: a figure matches a source figure when the two differ by no more than half a unit of the
figure's last written digit, so "AED 1.2M" matches 1,234,567 and "18%" matches 0.1834.
"""
from dataclasses import dataclass
import re

_ARABIC_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٬٫', '01234567890123456789,.')
_SCALE = {'k': 1e3, 'thousand': 1e3, 'ألف': 1e3, 'الف': 1e3, 'm': 1e6, 'mn': 1e6, 'million': 1e6, 'مليون': 1e6,
          'bn': 1e9, 'b': 1e9, 'billion': 1e9, 'مليار': 1e9}
_NUMBER = re.compile(
    r'(?<![\w\-/.])'                                  # not inside a code, path or another number
    r'(?P<sign>[-−])?'
    r'(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)'
    r'(?:\s?(?P<pct>%)|\s?(?P<scale>k|K|m|M|mn|bn|b|B|thousand|million|billion|ألف|الف|مليون|مليار)(?![\w]))?'
    r'(?![\w\-/]|\.\d)')
_DATE = re.compile(r'\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}[/.]\d{1,2}[/.]\d{2,4}\b|'
                   r'\b\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?(?:\s+\d{4})?\b|'
                   r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}(?:,\s*\d{4})?\b',
                   re.I)
_CITATION = re.compile(r'\[\d+\]')
_LIST_NUMBER = re.compile(r'(?m)^\s*\d+[.)]\s')


@dataclass(frozen=True)
class Figure:
    text: str
    start: int
    end: int
    value: float
    tolerance: float
    percent: bool


def _decimals(number_text):
    return len(number_text.split('.', 1)[1]) if '.' in number_text else 0


def _masked(text):
    """``text`` with dates, citations and list numbers blanked out (same length)."""
    for pattern in (_DATE, _CITATION, _LIST_NUMBER):
        text = pattern.sub(lambda match: ' ' * len(match.group(0)), text)
    return text


def figures(text, skip_small=True):
    """The figures written in ``text``."""
    normal = (text or '').translate(_ARABIC_DIGITS)
    found = []
    for match in _NUMBER.finditer(_masked(normal)):
        raw = match.group('num')
        value = float(raw.replace(',', ''))
        scale = _SCALE.get((match.group('scale') or '').lower(), 1.0)
        percent = bool(match.group('pct'))
        if not scale and not percent:
            scale = 1.0
        is_plain_int = '.' not in raw and ',' not in raw and scale == 1.0 and not percent
        if is_plain_int and len(raw) == 4 and 1990 <= value <= 2100:
            continue                                      # a year
        if skip_small and is_plain_int and value < 10:
            continue                                      # a small count
        tolerance = 0.5 * 10 ** (-_decimals(raw)) * scale
        sign = -1 if match.group('sign') else 1
        found.append(Figure(text[match.start():match.end()], match.start(), match.end(), sign * value * scale,
                            tolerance, percent))
    return found


def source_values(texts):
    """Every number in the tool results, as values to match (percent figures also as ratios)."""
    values = []
    for text in texts:
        for figure in figures(text, skip_small=False):
            values.append(figure.value)
            if figure.percent:
                values.append(figure.value / 100.0)
    return values


def _matches(figure, values):
    for value in values:
        for candidate in ((value, value * 100.0) if figure.percent else (value,)):
            if abs(abs(figure.value) - abs(candidate)) <= figure.tolerance + 1e-9:
                return True
    return False


def check(answer, tool_texts):
    """The figures in ``answer`` that match nothing in ``tool_texts`` (a list of strings)."""
    values = source_values(tool_texts)
    return [figure for figure in figures(answer) if not _matches(figure, values)]


NOT_CHECKED = {'en': ' (not checked)', 'ar': ' (لم يتم التحقق)'}


def mark_unchecked(answer, misses, language='en'):
    """``answer`` with each missed figure followed by the "not checked" mark."""
    mark = NOT_CHECKED.get(language, NOT_CHECKED['en'])
    for figure in sorted(misses, key=lambda item: item.start, reverse=True):
        answer = answer[:figure.end] + mark + answer[figure.end:]
    return answer


def correction_message(misses):
    """The system message that sends an answer back once for correction."""
    listed = ', '.join('"%s"' % figure.text for figure in misses)
    return ('These figures in your answer do not match any tool result: %s. Every figure must be quoted from a '
            'tool result, never computed. Call a tool that returns them, or remove them, and answer again.' % listed)
