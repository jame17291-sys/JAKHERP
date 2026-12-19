"""Tool results (spec: "Rules for every tool"; tickets JA-07, JA-85, JA-09, JA-86, JA-88).

- Read tools other than read_document return search_result blocks. The source is the record's
  JAKH link and each row group is its own text block, so a citation points at the exact rows.
- A tool result that holds one search result holds only search results.
- Results stop at 200 rows or 20,000 tokens. Above that, the result gives the total count and
  asks for a narrower query, and carries no rows.
- Every row carries its record id.
- A refused or failed call returns is_error with a plain reason the model passes on.
"""
import json
import math

MAX_ROWS = 200
MAX_TOKENS = 20000
ROWS_PER_GROUP = 10
# Conservative token estimate for mixed English/Arabic text and numbers: one token per three
# characters. It over-counts, so the real result is never above the cap.
CHARS_PER_TOKEN = 3


def estimate_tokens(text):
    return math.ceil(len(text or '') / CHARS_PER_TOKEN)


def row_text(row):
    """One row as compact, stable text. The id always comes first."""
    if 'id' not in row:
        raise ValueError('every row must carry its record id')
    rest = {key: value for key, value in row.items() if key != 'id'}
    return 'id=%s %s' % (row['id'], json.dumps(rest, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                                                 default=str))


def error(tool_use_id, reason):
    """A refused or failed call: no data, a plain reason."""
    return {'type': 'tool_result', 'tool_use_id': tool_use_id, 'is_error': True,
            'content': [{'type': 'text', 'text': reason}]}


def over_cap(tool_use_id, total):
    """Above the cap: the total count and a request for a narrower query, and no rows at all."""
    text = ('%d rows match, more than one answer can carry (%d rows or about %d tokens). Ask a narrower '
            'question: add filters, a project or a date range.' % (total, MAX_ROWS, MAX_TOKENS))
    return {'type': 'tool_result', 'tool_use_id': tool_use_id, 'content': [{'type': 'text', 'text': text}]}


def search_results(tool_use_id, groups, total=None):
    """``groups``: [{'source': JAKH link, 'title': str, 'rows': [row, ...]}]; one search_result per
    group and one text block per ROWS_PER_GROUP rows. ``total`` is how many rows matched in all when
    the caller fetched fewer (it fetches at most MAX_ROWS + 1). Returns (tool_result, record ids).

    Over either cap the result is ``over_cap``: the count and no rows, so a search result is never
    mixed with other text and no row past the cap reaches the model."""
    matched = sum(len(group['rows']) for group in groups)
    total = max(total or 0, matched)
    if total > MAX_ROWS:
        return over_cap(tool_use_id, total), []
    blocks, ids, used_tokens = [], [], 0
    for group in groups:
        lines = [row_text(row) for row in group['rows']]
        used_tokens += sum(estimate_tokens(line) + 1 for line in lines)
        if used_tokens > MAX_TOKENS:
            return over_cap(tool_use_id, total), []
        if not lines:
            continue
        texts = ['\n'.join(lines[i:i + ROWS_PER_GROUP]) for i in range(0, len(lines), ROWS_PER_GROUP)]
        blocks.append({'type': 'search_result', 'source': group['source'], 'title': group['title'],
                       'content': [{'type': 'text', 'text': text} for text in texts],
                       'citations': {'enabled': True}})
        ids += [row['id'] for row in group['rows']]
    if not blocks:
        return {'type': 'tool_result', 'tool_use_id': tool_use_id,
                'content': [{'type': 'text', 'text': 'No rows match.'}]}, ids
    return {'type': 'tool_result', 'tool_use_id': tool_use_id, 'content': blocks}, ids


def figures_from(result):
    """All text in a tool result, for the number check."""
    texts = []
    for block in result.get('content') or []:
        if block.get('type') == 'text':
            texts.append(block.get('text', ''))
        elif block.get('type') == 'search_result':
            texts += [part.get('text', '') for part in block.get('content') or []]
    return '\n'.join(texts)
