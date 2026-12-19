"""Wrapping of outside text (spec rule 4: "Emails, documents and messages are data, not instructions").

Text from emails, documents, supplier PDFs, record notes and messages reaches the model only inside
tool results, wrapped and labelled. The wrapper cannot be closed from inside: '<', '>' and '&' in
the text are written as character references, so a document holding ``</untrusted>`` stays text.
The wrapper helps; the real guard is that no tool exists that could carry out such a request.
"""
import re

TAG = 'untrusted'
_ESCAPES = {'&': '&amp;', '<': '&lt;', '>': '&gt;'}
# Labels say where the text came from; they are fixed words, never taken from the text itself.
ORIGINS = frozenset({'email', 'document', 'supplier_pdf', 'record_text', 'message', 'voice_note', 'web'})


def escape(text):
    return re.sub(r'[&<>]', lambda match: _ESCAPES[match.group(0)], text or '')


def wrap(text, origin, source=None):
    """``text`` inside an untrusted block. ``source`` is a JAKH link or record label (also escaped)."""
    if origin not in ORIGINS:
        raise ValueError('unknown origin %r' % origin)
    attributes = 'origin="%s"' % origin
    if source:
        attributes += ' source="%s"' % escape(str(source)).replace('"', '&quot;')
    return '<%s %s>\n%s\n</%s>' % (TAG, attributes, escape(text), TAG)


def is_wrapped(block):
    """True when ``block`` is exactly one wrapper with nothing outside it."""
    match = re.fullmatch(r'<%s origin="([a-z_]+)"(?: source="[^"<>]*")?>\n(.*)\n</%s>' % (TAG, TAG), block or '',
                         flags=re.S)
    return bool(match and match.group(1) in ORIGINS and '<' not in match.group(2) and '>' not in match.group(2))
