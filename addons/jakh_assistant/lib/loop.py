"""Ask's tool loop (tickets JA-16 and JA-91). DB-free: the caller passes the client, the request
and two callbacks, so the loop is tested with a fake client.

- Messages API with streaming (``client.beta.messages.stream``), JAKH running the loop: JAKH sees
  every tool result before the person does.
- At most 12 tool calls per question. Past that, the calls of the turn get an error result and the
  next request sends ``tool_choice: none``, so the model answers from what it has.
- Every answer goes through the number check. A figure with no match in the tool results sends the
  answer back once for correction; a second miss shows the answer with that figure marked "not
  checked", and the outcome lists it so it is logged.
- ``stop_reason`` is checked on every reply before anything is read: a refusal (after the server-side
  fallback, which the request turns on) ends as ``refused``; ``max_tokens`` ends as ``cut_off`` and
  is never shown as a complete answer.
- Rate-limit, overload and connection errors are retried by the SDK before the stream opens; an
  error inside an open stream retries the turn twice with backoff, then ends as ``failed``.
- After a mid-stream fallback, the blocks before the last ``fallback`` block that the fallback model
  cannot read (thinking, tool_use) are not echoed back; text and everything after it are.
"""
from dataclasses import dataclass, field
import time

from . import numbers

MAX_TOOL_CALLS = 12
RETRY_DELAYS = (1.0, 3.0)
DEADLINE_SECONDS = 120.0
LOCAL_TOOLS = frozenset({'answer_panel', 'offer_job'})
RETRYABLE = frozenset({'rate_limited', 'overloaded', 'server_error', 'connection', 'timeout', 'malformed_stream'})
LIMIT_TEXT = ('The limit of %d tool calls for one question is reached. Answer now from the tool results you have, '
              'and say what you could not check.' % MAX_TOOL_CALLS)
NOT_BEFORE_FALLBACK = frozenset({'thinking', 'redacted_thinking', 'tool_use', 'server_tool_use'})


@dataclass
class Outcome:
    status: str = 'failed'                 # done, refused, cut_off, failed
    error_code: str = ''
    text: str = ''
    blocks: list = field(default_factory=list)       # the answer's text blocks, with citations
    panel: dict = None
    job_offer: dict = None                 # offer_job's input: a job shown for the person to confirm
    steps: list = field(default_factory=list)        # one per tool call: tool, input, error, refs, rows
    usage_rows: list = field(default_factory=list)
    model: str = ''
    fallback_used: bool = False
    unchecked: list = field(default_factory=list)    # figure texts that stayed unmatched
    corrected: bool = False
    tool_texts: list = field(default_factory=list)
    link_index: list = field(default_factory=list)   # (text, url) for number links
    documents: list = field(default_factory=list)    # document blocks in request order, for page citations
    tool_calls: int = 0
    stop_reason: str = ''


def plain(block):
    """An API object or dict as a plain dict, for echoing back and for storage."""
    if isinstance(block, dict):
        return dict(block)
    for name in ('to_dict', 'model_dump'):
        method = getattr(block, name, None)
        if method:
            try:
                return method(exclude_none=True) if name == 'model_dump' else method()
            except TypeError:
                return method()
    return dict(vars(block))


def _get(item, name, default=None):
    return item.get(name, default) if isinstance(item, dict) else getattr(item, name, default)


def echo_content(content):
    """The assistant turn to send back: after a fallback, drop the blocks before the last fallback
    block that the fallback model cannot read; keep the fallback block where it was."""
    blocks = [plain(block) for block in content]
    last = max((i for i, block in enumerate(blocks) if block.get('type') == 'fallback'), default=-1)
    return [block for i, block in enumerate(blocks) if i >= last or block.get('type') not in NOT_BEFORE_FALLBACK]


def error_code(error):
    """A stable code from the SDK's error chain (class names, so tests need no SDK)."""
    names = [klass.__name__ for klass in type(error).__mro__]
    if isinstance(error, ValueError) and 'APIError' not in names:
        return 'malformed_stream'           # JSON the SDK's tolerant parser could not read at all
    table = (('AuthenticationError', 'auth'), ('PermissionDeniedError', 'permission'), ('NotFoundError', 'not_found'),
             ('RequestTooLargeError', 'too_large'), ('BadRequestError', 'bad_request'),
             ('RateLimitError', 'rate_limited'), ('OverloadedError', 'overloaded'),
             ('ServiceUnavailableError', 'overloaded'), ('InternalServerError', 'server_error'),
             ('APITimeoutError', 'timeout'), ('APIConnectionError', 'connection'))
    for name, code in table:
        if name in names:
            return code
    if 'APIStatusError' in names:
        body = getattr(error, 'body', None) or {}
        kind = ((body.get('error') or {}).get('type') if isinstance(body, dict) else '') or ''
        if kind == 'overloaded_error':
            return 'overloaded'
        if kind == 'rate_limit_error':
            return 'rate_limited'
        return 'server_error'
    if isinstance(error, ImportError):
        return 'sdk_missing'
    return 'unknown'


def _usage_rows(message, requested):
    usage = _get(message, 'usage')
    if usage is None:
        return [], False
    iterations = _get(usage, 'iterations') or []
    fallback = any(_get(item, 'type') == 'fallback_message' for item in iterations)
    rows = []
    for item in iterations or [usage]:
        rows.append({'model': (_get(item, 'model') or requested) if iterations else (_get(message, 'model') or requested),
                     'input': _get(item, 'input_tokens', 0) or 0, 'output': _get(item, 'output_tokens', 0) or 0,
                     'cache_read': _get(item, 'cache_read_input_tokens', 0) or 0,
                     'cache_write': _get(item, 'cache_creation_input_tokens', 0) or 0})
    return rows, fallback


class AskLoop:
    """``execute(block)`` runs one tool_use block (a dict) and returns ``(tool_result, meta)``; meta
    holds ``check_texts`` (texts the number check may match), ``links`` ((text, url) pairs),
    ``documents`` (document blocks it added, in order), ``refs``, ``rows`` and ``error``.
    ``emit(kind, value)`` reports progress: ``text`` (a delta), ``reset`` (drop the shown text),
    ``tool`` (a tool started), ``checking`` (number check sent the answer back)."""

    def __init__(self, client, request, execute, emit=None, language='en', sleep=time.sleep, clock=time.monotonic,
                 deadline=DEADLINE_SECONDS):
        self.client = client
        self.request = dict(request)
        self.messages = [dict(message) for message in request['messages']]
        self.execute = execute
        self.emit = emit or (lambda kind, value=None: None)
        self.language = language
        self.sleep = sleep
        self.clock = clock
        self.deadline = deadline
        self.outcome = Outcome()

    # ------------------------------------------------------------------ one streamed reply

    def _stream(self, tools_allowed):
        request = dict(self.request, messages=self.messages)
        if not tools_allowed:
            request['tool_choice'] = {'type': 'none'}
        with self.client.beta.messages.stream(**request) as stream:
            for event in stream:
                kind = _get(event, 'type')
                if kind == 'text':
                    self.emit('text', _get(event, 'text') or '')
                elif kind == 'content_block_start':
                    block = _get(event, 'content_block')
                    if _get(block, 'type') == 'tool_use':
                        self.emit('tool', _get(block, 'name'))
                    elif _get(block, 'type') == 'fallback':
                        self.emit('fallback', None)
            return stream.get_final_message()

    def _reply(self, tools_allowed):
        """One reply, retrying errors inside an open stream (the SDK retries the others)."""
        attempt = 0
        while True:
            try:
                return self._stream(tools_allowed), ''
            except Exception as error:      # noqa: BLE001 - mapped to a stable code
                code = error_code(error)
                if code not in RETRYABLE or attempt >= len(RETRY_DELAYS) or self._late():
                    return None, code
                self.emit('reset', None)
                self.sleep(RETRY_DELAYS[attempt])
                attempt += 1

    def _late(self):
        return self.clock() - self.started > self.deadline

    # ------------------------------------------------------------------ the loop

    def run(self):
        out = self.outcome
        self.started = self.clock()
        requested = self.request.get('model', '')
        tools_allowed = True
        carry = []
        while True:
            if self._late():
                out.status, out.error_code = 'failed', 'timeout'
                return out
            message, code = self._reply(tools_allowed)
            if message is None:
                out.status, out.error_code = 'failed', code
                return out
            rows, fallback = _usage_rows(message, requested)
            out.usage_rows += rows
            out.fallback_used = out.fallback_used or fallback
            out.model = _get(message, 'model') or out.model
            stop = out.stop_reason = _get(message, 'stop_reason') or ''
            content = list(_get(message, 'content') or [])
            if stop == 'refusal':
                out.status, out.error_code = 'refused', 'refusal'
                return out
            if stop == 'pause_turn':
                self.messages.append({'role': 'assistant', 'content': echo_content(content)})
                continue
            tool_uses = [plain(block) for block in content if _get(block, 'type') == 'tool_use']
            if stop == 'max_tokens':
                out.status, out.error_code = 'cut_off', 'max_tokens'
                out.blocks = carry + [plain(block) for block in content if _get(block, 'type') == 'text']
                out.text = ''.join(block.get('text', '') for block in out.blocks)
                return out
            if stop == 'tool_use' and tool_uses:
                self.messages.append({'role': 'assistant', 'content': echo_content(content)})
                self.messages.append({'role': 'user', 'content': self._run_tools(tool_uses)})
                tools_allowed = out.tool_calls < MAX_TOOL_CALLS
                if all(block.get('name') in LOCAL_TOOLS for block in tool_uses):
                    # The answer came before the panel call: it stays, and the next turn may add to it.
                    carry += [plain(block) for block in content if _get(block, 'type') == 'text']
                else:
                    carry = []
                    self.emit('reset', None)
                continue
            if stop not in ('end_turn', 'stop_sequence', 'tool_use'):
                out.status, out.error_code = 'failed', 'stop:%s' % stop
                return out
            blocks = carry + [plain(block) for block in content if _get(block, 'type') == 'text']
            text = ''.join(block.get('text', '') for block in blocks)
            misses = numbers.check(text, out.tool_texts)
            if misses and not out.corrected:
                out.corrected = True
                self.messages.append({'role': 'assistant', 'content': echo_content(content)})
                self.messages.append({'role': 'user', 'content': [{'type': 'text',
                                                                   'text': numbers.correction_message(misses)}]})
                self.emit('checking', [figure.text for figure in misses])
                self.emit('reset', None)
                carry = []
                out.panel = None
                continue
            if misses:
                out.unchecked = [figure.text for figure in misses]
                text = numbers.mark_unchecked(text, misses, self.language)
            out.status, out.text, out.blocks = 'done', text, blocks
            return out

    def _run_tools(self, tool_uses):
        """All tool results of one turn go back in one user message, in the order of the calls."""
        out = self.outcome
        results = []
        for block in tool_uses:
            name = block.get('name', '')
            if name not in LOCAL_TOOLS:
                out.tool_calls += 1
            if name not in LOCAL_TOOLS and out.tool_calls > MAX_TOOL_CALLS:
                results.append({'type': 'tool_result', 'tool_use_id': block['id'], 'is_error': True,
                                'content': [{'type': 'text', 'text': LIMIT_TEXT}]})
                out.steps.append({'tool': name, 'input': block.get('input') or {}, 'error': 'limit', 'refs': [],
                                  'rows': 0})
                continue
            if name == 'answer_panel':
                out.panel = block.get('input') or {}
            result, meta = self.execute(block)
            if name == 'offer_job' and not result.get('is_error'):
                out.job_offer = block.get('input') or {}
            meta = meta or {}
            results.append(result)
            out.tool_texts += list(meta.get('check_texts') or [])
            out.link_index += list(meta.get('links') or [])
            out.documents += list(meta.get('documents') or [])
            if name not in LOCAL_TOOLS:
                out.steps.append({'tool': name, 'input': block.get('input') or {}, 'error': meta.get('error') or '',
                                  'refs': list(meta.get('refs') or [])[:50], 'rows': meta.get('rows', 0),
                                  'url': meta.get('url') or '', 'sources': list(meta.get('sources') or [])[:5]})
        return results
