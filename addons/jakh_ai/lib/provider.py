"""The call to Claude, through the official Anthropic Python SDK (anthropic 1.14.0).

The SDK is imported lazily: without it the addon installs and runs in checks-only mode.
It is never called from an HTTP worker; models/review.py runs it from the "AI reviews" cron.

Request shape (claude-api skill, Opus 5.5 / Sonnet 5.5):
- streaming with ``client.beta.messages.stream(...)`` and ``get_final_message()``; ``max_tokens``
  64,000 is a ceiling while streaming, and there is no larger retry;
- adaptive thinking with the display omitted (the reasoning is never requested or shown);
- ``output_config``: the effort fixed per family and the JSON schema (structured outputs);
- the two system blocks carry ``cache_control`` and are byte-stable; the date, language and data
  are in the user turn only;
- server-side refusal fallbacks: ``fallbacks="default"`` with the beta
  ``server-side-fallback-2026-07-01`` (Claude API only; both parameters are typed in 1.14.0);
- ``inference_geo`` is a top-level parameter (``us`` is priced higher than ``global``);
- no temperature, top_p, top_k, budget_tokens, disabled thinking, prefill, tools, tool_choice or
  citations (citations cannot be combined with output_config.format).

Operations:
- the overall deadline is enforced by a timer that closes the stream, so it holds while adaptive
  thinking streams nothing (display omitted: only pings, which the SDK does not yield);
- a call that fails after the stream opened records the tokens the API already reported
  (``current_message_snapshot``), so budgets and costs count what was billed;
- errors map to stable codes: an error event inside a 200 stream by its error type (overloaded or
  api error: server_error; rate limit: rate_limited), body read timeouts to timeout and dropped
  connections to connection;
- every attempt's usage is kept with the model that ran it (``usage_rows``), so a fallback-served
  review is costed at the fallback model's rate.
"""
from dataclasses import dataclass, field
import importlib
import importlib.util
import json
import threading
import time

MODELS = ('claude-opus-5-5', 'claude-sonnet-5-5')
DEFAULT_MODEL = 'claude-opus-5-5'
GEOS = ('global', 'us')
MAX_TOKENS = 64000
FALLBACK_BETA = 'server-side-fallback-2026-07-01'
DEADLINE_SECONDS = 360          # overall limit for one review call, retries included
READ_TIMEOUT_SECONDS = 120.0    # longest wait between two streamed events
CONNECT_TIMEOUT_SECONDS = 10.0
MAX_RETRIES = 1


def sdk_available():
    """True when the anthropic package can be imported (it is not imported here)."""
    return importlib.util.find_spec('anthropic') is not None


class DeadlineExceeded(Exception):
    """The overall deadline of one review call passed."""


@dataclass
class Outcome:
    status: str                    # done | refused | failed
    error_code: str = ''
    answer: dict | None = None
    model: str = ''
    stop_reason: str = ''
    fallback_used: bool = False
    tokens: dict = field(default_factory=lambda: {'input': 0, 'output': 0, 'cache_read': 0, 'cache_write': 0})
    request_id: str = ''
    duration_ms: int = 0
    usage_rows: list = field(default_factory=list)      # one row per attempt: {model, input, output, cache_read, cache_write}


def request_kwargs(model, effort, system_blocks, user_turn, schema, inference_geo):
    """The exact keyword arguments of the streamed request (tests compare them)."""
    return {
        'model': model,
        'max_tokens': MAX_TOKENS,
        'system': system_blocks,
        'messages': [{'role': 'user', 'content': user_turn}],
        'thinking': {'type': 'adaptive', 'display': 'omitted'},
        'output_config': {'effort': effort, 'format': {'type': 'json_schema', 'schema': schema}},
        'inference_geo': inference_geo,
        'betas': [FALLBACK_BETA],
        'fallbacks': 'default',
    }


def _usage(usage, requested=''):
    """(totals, fallback, rows): tokens summed over every attempt (with a fallback the top-level
    usage covers only the last one), and one row per attempt with the model that ran it
    (``fallback_message`` entries name the fallback model; ``message`` entries may name none: the
    requested model)."""
    totals = {'input': 0, 'output': 0, 'cache_read': 0, 'cache_write': 0}
    if usage is None:
        return totals, False, []
    iterations = getattr(usage, 'iterations', None) or []
    fallback = any(getattr(item, 'type', '') == 'fallback_message' for item in iterations)
    rows = []
    for item in iterations or [usage]:
        row = {'model': (getattr(item, 'model', None) or requested) if iterations else requested,
               'input': getattr(item, 'input_tokens', 0) or 0, 'output': getattr(item, 'output_tokens', 0) or 0,
               'cache_read': getattr(item, 'cache_read_input_tokens', 0) or 0,
               'cache_write': getattr(item, 'cache_creation_input_tokens', 0) or 0}
        rows.append(row)
        for key in totals:
            totals[key] += row[key]
    return totals, fallback, rows


def _tokens(usage):
    totals, fallback, _rows = _usage(usage)
    return totals, fallback


def read_message(message, started, requested=''):
    """Turn a final message into an Outcome: branch on stop_reason, join the text blocks in order."""
    tokens, fallback, rows = _usage(getattr(message, 'usage', None), requested or getattr(message, 'model', '') or '')
    outcome = Outcome(status='failed', model=getattr(message, 'model', '') or '', stop_reason=message.stop_reason or '',
                      fallback_used=fallback, tokens=tokens, request_id=getattr(message, '_request_id', '') or '',
                      duration_ms=int((time.monotonic() - started) * 1000), usage_rows=rows)
    if message.stop_reason == 'refusal':
        details = getattr(message, 'stop_details', None)     # informational only, and may be null
        outcome.status, outcome.error_code = 'refused', 'refusal:%s' % (getattr(details, 'category', None) or 'none')
        return outcome
    if message.stop_reason == 'max_tokens':
        outcome.error_code = 'max_tokens'
        return outcome
    if message.stop_reason != 'end_turn':
        outcome.error_code = 'stop:%s' % message.stop_reason
        return outcome
    # After a mid-stream fallback the JSON continues across text blocks around a fallback block.
    text = ''.join(block.text for block in message.content if getattr(block, 'type', '') == 'text')
    try:
        answer = json.loads(text)
    except ValueError:
        outcome.error_code = 'malformed'
        return outcome
    if not isinstance(answer, dict):
        outcome.error_code = 'malformed'
        return outcome
    outcome.status, outcome.answer = 'done', answer
    return outcome


class AnthropicProvider:
    """One review call. ``client_factory`` exists for tests (a fake client); production builds
    ``anthropic.Anthropic`` with the key, a float-based ``anthropic.Timeout`` and one retry."""

    def __init__(self, api_key, client_factory=None, deadline=DEADLINE_SECONDS):
        self.api_key = api_key
        self.client_factory = client_factory
        self.deadline = deadline

    def _sdk(self):
        return importlib.import_module('anthropic')

    def _client(self):
        if self.client_factory:
            return self.client_factory()
        anthropic = self._sdk()
        return anthropic.Anthropic(api_key=self.api_key, max_retries=MAX_RETRIES,
                                   timeout=anthropic.Timeout(READ_TIMEOUT_SECONDS, connect=CONNECT_TIMEOUT_SECONDS))

    def review(self, **request):
        started = time.monotonic()
        requested = request.get('model') or ''
        expired = threading.Event()
        holder = {}

        def expire():
            # The deadline passed: close the stream (or, before it opened, the client). The blocked
            # read in the cron thread then fails and the call ends as a timeout.
            expired.set()
            target = holder.get('stream') or holder.get('client')
            try:
                target.close()
            except Exception:      # noqa: BLE001 - closing is best effort; the loop checks the flag too
                pass
        timer = threading.Timer(max(0.0, self.deadline), expire)
        timer.daemon = True
        try:
            holder['client'] = client = self._client()
            timer.start()
            with client.beta.messages.stream(**request) as stream:
                holder['stream'] = stream
                for _event in stream:
                    if expired.is_set():
                        raise DeadlineExceeded()
                message = stream.get_final_message()
            return read_message(message, started, requested)
        except Exception as error:     # noqa: BLE001 - mapped to a stable code below, never re-raised to the cron
            code = 'timeout' if expired.is_set() or isinstance(error, DeadlineExceeded) else self.error_code(error)
            snapshot = _snapshot(holder.get('stream'))
            tokens, fallback, rows = _usage(getattr(snapshot, 'usage', None), requested)
            return Outcome(status='failed', error_code=code, model=getattr(snapshot, 'model', '') or '', tokens=tokens,
                           fallback_used=fallback, usage_rows=rows, duration_ms=int((time.monotonic() - started) * 1000))
        finally:
            timer.cancel()

    def _errors(self):
        """The SDK module whose error classes are matched, or None when only class names can be used."""
        return self._sdk() if not self.client_factory else _fake_or_real_sdk()

    def error_code(self, error):
        """Most specific class first (the SDK's error chain); unknown errors keep no message text."""
        if isinstance(error, ImportError):
            return 'sdk_missing'
        try:
            anthropic = self._errors()
        except ImportError:
            anthropic = None            # matched by class names below
        names = {klass.__name__ for klass in type(error).__mro__}
        if anthropic is not None:
            chain = (
                ('AuthenticationError', 'auth'), ('PermissionDeniedError', 'permission'), ('NotFoundError', 'not_found'),
                ('BadRequestError', 'bad_request'), ('RateLimitError', 'rate_limited'),
            )
            for name, code in chain:
                if isinstance(error, getattr(anthropic, name)):
                    return code
            if isinstance(error, anthropic.APIStatusError):
                # An error event inside a 200 stream comes as a bare APIStatusError(status 200): its
                # error type says what happened.
                kind = _error_type(error)
                if kind in ('overloaded_error', 'api_error'):
                    return 'server_error'
                if kind == 'rate_limit_error':
                    return 'rate_limited'
                if kind == 'authentication_error':
                    return 'auth'
                if kind == 'permission_error':
                    return 'permission'
                return 'server_error' if (getattr(error, 'status_code', 0) or 0) >= 500 else 'api_error'
            if isinstance(error, anthropic.APITimeoutError):      # a subclass of APIConnectionError: test it first
                return 'timeout'
            if isinstance(error, anthropic.APIConnectionError):
                return 'connection'
        # Transport errors raised while the body streams are not wrapped by the SDK: matched by the
        # transport library's class names (timeouts first: they are transport errors too).
        if names & {'TimeoutException', 'ReadTimeout', 'WriteTimeout', 'PoolTimeout', 'ConnectTimeout'}:
            return 'timeout'
        if names & {'TransportError', 'NetworkError', 'RemoteProtocolError', 'ReadError', 'StreamClosed', 'ProtocolError'}:
            return 'connection'
        return 'error:%s' % type(error).__name__

    def test_connection(self, model):
        """Models API: sends no business data. Returns a stable code ('ok' or an error code)."""
        try:
            anthropic = self._sdk()
            client = anthropic.Anthropic(api_key=self.api_key, max_retries=0, timeout=anthropic.Timeout(15.0, connect=5.0))
            client.models.retrieve(model)
            return 'ok'
        except ImportError:
            return 'sdk_missing'
        except Exception as error:     # noqa: BLE001
            return self.error_code(error)


def _fake_or_real_sdk():
    """With a test client the SDK may be absent; then errors are reported by class name only."""
    if sdk_available():
        return importlib.import_module('anthropic')
    return None


def _snapshot(stream):
    """The message as accumulated so far (its usage counts what was billed), or None before message_start."""
    if stream is None:
        return None
    try:
        return stream.current_message_snapshot
    except (AssertionError, AttributeError):
        return None


def _error_type(error):
    kind = getattr(error, 'type', None)
    if isinstance(kind, str) and kind:
        return kind
    body = getattr(error, 'body', None)
    if isinstance(body, dict):
        inner = body.get('error') if isinstance(body.get('error'), dict) else body
        return inner.get('type') or ''
    return ''
