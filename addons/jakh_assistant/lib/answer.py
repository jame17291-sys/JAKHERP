"""What the person sees under an Ask answer (tickets JA-17, JA-81 and JA-82). DB-free.

- Sources: search-result and PDF citations become numbered sources. A search-result citation
  points at the record's JAKH link; a page citation points at the document page, counting from the
  first page JAKH sent (``read_document`` sends a slice of the document).
- Number links: every figure in the answer links to the first tool-result line or document page
  that holds it, so a person can open where a number came from.
- How I worked this out: every tool call in plain words, in English or Arabic, refused calls
  included, each with links to what it read.
- The answer is plain text: markdown emphasis and headings are removed, line breaks kept.
"""
import re

from . import numbers

_EMPHASIS = re.compile(r'(\*\*|__)(.+?)\1')
_HEADING = re.compile(r'(?m)^#{1,6}\s+')

TOOL_WORDS = {
    'en': {
        'search_records': 'Searched %(record_type)s for "%(query)s"',
        'search_records_all': 'Listed %(record_type)s',
        'get_record': 'Opened one of the %(record_type)s (id %(record_id)s)',
        'run_report': 'Ran the %(report)s report',
        'search_documents': 'Searched documents for "%(query)s"',
        'read_document': 'Read pages %(page_from)s to %(page_to)s of a document',
        'list_site_events': 'Listed site events',
        'refused': 'Refused: %(reason)s',
        'limit': 'Not run: the limit of tool calls for one question was reached',
        'rows': '%(rows)s rows',
    },
    'ar': {
        'search_records': 'بحث في %(record_type)s عن "%(query)s"',
        'search_records_all': 'عرض %(record_type)s',
        'get_record': 'فتح %(record_type)s رقم %(record_id)s',
        'run_report': 'تشغيل تقرير %(report)s',
        'search_documents': 'بحث في المستندات عن "%(query)s"',
        'read_document': 'قراءة الصفحات من %(page_from)s إلى %(page_to)s من مستند',
        'list_site_events': 'عرض أحداث الموقع',
        'refused': 'مرفوض: %(reason)s',
        'limit': 'لم يُشغَّل: تم بلوغ الحد الأقصى لاستدعاءات الأدوات لسؤال واحد',
        'rows': '%(rows)s صفوف',
    },
}
RECORD_WORDS = {
    'en': {'project': 'projects', 'contract': 'contracts', 'partner': 'customers and suppliers',
           'cost_line': 'budget lines', 'boq_item': 'BOQ items', 'document': 'documents'},
    'ar': {'project': 'المشاريع', 'contract': 'العقود', 'partner': 'العملاء والموردين',
           'cost_line': 'بنود الميزانية', 'boq_item': 'بنود جدول الكميات', 'document': 'المستندات'},
}
REPORT_WORDS = {
    'en': {'budget_vs_actual': 'budget against actual', 'cost_to_complete': 'cost to complete',
           'boq_progress': 'BOQ progress', 'cash_forecast': 'cash forecast', 'aged_receivables': 'aged receivables',
           'aged_payables': 'aged payables'},
    'ar': {'budget_vs_actual': 'الميزانية مقابل الفعلي', 'cost_to_complete': 'التكلفة حتى الإنجاز',
           'boq_progress': 'تقدم جدول الكميات', 'cash_forecast': 'توقعات النقد', 'aged_receivables': 'أعمار الذمم المدينة',
           'aged_payables': 'أعمار الذمم الدائنة'},
}


def plain_text(text):
    """Markdown emphasis and heading marks removed; everything else as written."""
    return _HEADING.sub('', _EMPHASIS.sub(r'\2', text or ''))


def describe_step(step, language='en'):
    """One tool call in plain words."""
    words = TOOL_WORDS.get(language, TOOL_WORDS['en'])
    data = dict(step.get('input') or {})
    tool = step.get('tool', '')
    data['record_type'] = RECORD_WORDS.get(language, RECORD_WORDS['en']).get(data.get('record_type'),
                                                                            data.get('record_type') or '')
    data['report'] = REPORT_WORDS.get(language, REPORT_WORDS['en']).get(data.get('report'), data.get('report') or '')
    data['page_from'] = data.get('page_from') or 1
    data['page_to'] = data.get('page_to') or data['page_from']
    data['query'] = (data.get('text') or data.get('query') or '')[:80]
    key = tool
    if tool == 'search_records' and not data['query']:
        key = 'search_records_all'
    template = words.get(key) or tool.replace('_', ' ')
    try:
        line = template % data
    except (KeyError, TypeError, ValueError):
        line = tool.replace('_', ' ')
    if step.get('error') == 'limit':
        return '%s. %s' % (line, words['limit'])
    if step.get('error'):
        return '%s. %s' % (line, words['refused'] % {'reason': step['error']})
    if step.get('rows'):
        return '%s (%s)' % (line, words['rows'] % {'rows': step['rows']})
    return line


def _source_key(citation, documents):
    kind = citation.get('type')
    if kind == 'search_result_location':
        url = citation.get('source') or ''
        return url, {'kind': 'record', 'title': citation.get('title') or url, 'url': url}
    if kind in ('page_location', 'char_location', 'content_block_location'):
        index = citation.get('document_index')
        document = documents[index] if isinstance(index, int) and 0 <= index < len(documents) else None
        if document is None:
            title = citation.get('document_title') or ''
            document = next((item for item in documents if item.get('title') == title), None)
        if document is None:
            return None, None
        page = None
        if kind == 'page_location' and citation.get('start_page_number'):
            page = int(document.get('first_page') or 1) + int(citation['start_page_number']) - 1
        url = document.get('url') or ''
        if page:
            url = '%s#page=%d' % (url, page)
        return url, {'kind': 'document', 'title': document.get('title') or '', 'url': url, 'page': page}
    return None, None


def link_for(figure, link_index):
    """The URL of the first tool-result line or page that holds the figure, or ''."""
    for text, url in link_index:
        if url and numbers._matches(figure, numbers.source_values([text])):
            return url
    return ''


def build(blocks, link_index=(), documents=(), unchecked=()):
    """(segments, sources): the answer as segments ({'t': text}, {'t': figure, 'url': url},
    {'cite': n}) and the numbered sources."""
    sources, keys, segments = [], {}, []
    unchecked = set(unchecked or ())
    for block in blocks:
        text = plain_text(block.get('text', ''))
        position = 0
        for figure in numbers.figures(text):
            if figure.start < position:
                continue
            url = '' if figure.text in unchecked else link_for(figure, link_index)
            if not url:
                continue
            if figure.start > position:
                segments.append({'t': text[position:figure.start]})
            segments.append({'t': figure.text, 'url': url})
            position = figure.end
        if position < len(text):
            segments.append({'t': text[position:]})
        cited = []
        for citation in block.get('citations') or []:
            key, source = _source_key(citation, list(documents))
            if not key:
                continue
            if key not in keys:
                sources.append(dict(source, n=len(sources) + 1))
                keys[key] = len(sources)
            if keys[key] not in cited:
                cited.append(keys[key])
        segments += [{'cite': n} for n in cited]
    return segments, sources


def answer_text(segments):
    return ''.join(segment.get('t', '') if 'cite' not in segment else '[%d]' % segment['cite'] for segment in segments)


def panel(raw, allowed_record_types=()):
    """The answer_panel input, cleaned: a known confidence, at most three actions and follow-ups."""
    raw = raw or {}
    confidence = raw.get('confidence') if raw.get('confidence') in ('high', 'medium', 'low') else ''
    actions = []
    for action in (raw.get('actions') or [])[:3]:
        record = action.get('record') or {}
        if record.get('record_type') in allowed_record_types and isinstance(record.get('record_id'), int):
            actions.append({'label': str(action.get('label') or '')[:60], 'record_type': record['record_type'],
                            'record_id': record['record_id']})
    follow_ups = [str(item)[:200] for item in (raw.get('follow_ups') or [])[:3] if str(item).strip()]
    return {'confidence': confidence, 'confidence_reason': str(raw.get('confidence_reason') or '')[:200],
            'actions': actions, 'follow_ups': follow_ups}
