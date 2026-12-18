"""Sentence case for the engine's own menu and page names (18 December 2026, owner's decision).

JAKH writes its names in sentence case ("Project requisitions"); the engine's menus capitalised every
word ("Requests for Quotation"), so one sidebar mixed both styles. Only the English source name changes;
translations are kept, so Arabic reads as before. Acronyms (VAT, RFQ), mixed-case words (UoM) and proper
names (Google, Monday, Arabic) keep their capitals.

No framework import: portable tests load this file directly.
"""
import re

PROPER_NAMES = frozenset({
    'Google', 'Microsoft', 'Outlook', 'Gmail', 'WhatsApp', 'LinkedIn', 'Facebook', 'Instagram', 'Excel',
    'Odoo', 'Jisr', 'Primavera', 'Peppol', 'Intrastat', 'Gantt', 'Kanban', 'Stripe', 'PayPal', 'Brevo', 'Zoom',
    'English', 'Arabic', 'Emirates', 'Dubai', 'Abu', 'Dhabi', 'Sharjah', 'Ajman', 'Gulf', 'Europe', 'European',
    'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday',
    'January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
    'November', 'December', 'I',
})
_WORD = re.compile(r"[A-Za-z][A-Za-z'’]*")


def _lower_word(match):
    word = match.group(0)
    if word in PROPER_NAMES or word.isupper() and len(word) > 1:
        return word
    if word[1:] != word[1:].lower():
        return word  # mixed case such as UoM or eBay
    return word.lower()


def sentence_case(name):
    """'Requests for Quotation' -> 'Requests for quotation'; 'VAT Report' -> 'VAT report'."""
    if not name:
        return name
    first = _WORD.search(name)
    if not first:
        return name
    head, tail = name[:first.end()], name[first.end():]
    return head + _WORD.sub(_lower_word, tail)
