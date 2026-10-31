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
"""
from dataclasses import dataclass, field
import importlib
import importlib.util
import json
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


def _tokens(usage):
    """Tokens summed over every attempt: with a fallback the top-level usage covers only the last one."""
    totals = {'input': 0, 'output': 0, 'cache_read': 0, 'cache_write': 0}
    if usage is None:
        return totals, False
    iterations = getattr(usage, 'iterations', None) or []
    rows = iterations or [usage]
    fallback = any(getattr(item, 'type', '') == 'fallback_message' for item in iterations)
    for item in rows:
        totals['input'] += getattr(item, 'input_tokens', 0) or 0
        totals['output'] += getattr(item, 'output_tokens', 0) or 0
        totals['cache_read'] += getattr(item, 'cache_read_input_tokens', 0) or 0
        totals['cache_write'] += getattr(item, 'cache_creation_input_tokens', 0) or 0
    return totals, fallback


def read_message(message, started):
    """Turn a final message into an Outcome: branch on stop_reason, join the text blocks in order."""
    tokens, fallback = _tokens(getattr(message, 'usage', None))
    outcome = Outcome(status='failed', model=getattr(message, 'model', '') or '', stop_reason=message.stop_reason or '',
                      fallback_used=fallback, tokens=tokens, request_id=getattr(message, '_request_id', '') or '',
                      duration_ms=int((time.monotonic() - started) * 1000))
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
        limit = started + self.deadline
        try:
            client = self._client()
            with client.beta.messages.stream(**request) as stream:
                for _event in stream:
                    if time.monotonic() > limit:
                        raise DeadlineExceeded()
                message = stream.get_final_message()
            return read_message(message, started)
        except DeadlineExceeded:
            return Outcome(status='failed', error_code='timeout', duration_ms=int((time.monotonic() - started) * 1000))
        except Exception as error:     # noqa: BLE001 - mapped to a stable code below, never re-raised to the cron
            return Outcome(status='failed', error_code=self.error_code(error),
                           duration_ms=int((time.monotonic() - started) * 1000))

    def error_code(self, error):
        """Most specific class first (the SDK's error chain); unknown errors keep no message text."""
        try:
            anthropic = self._sdk() if not self.client_factory else _fake_or_real_sdk()
        except ImportError:
            return 'sdk_missing'
        if anthropic is None:
            return 'error:%s' % type(error).__name__
        chain = (
            ('AuthenticationError', 'auth'), ('PermissionDeniedError', 'permission'), ('NotFoundError', 'not_found'),
            ('BadRequestError', 'bad_request'), ('RateLimitError', 'rate_limited'),
        )
        for name, code in chain:
            if isinstance(error, getattr(anthropic, name)):
                return code
        if isinstance(error, anthropic.APIStatusError):
            return 'server_error' if getattr(error, 'status_code', 0) >= 500 else 'api_error'
        if isinstance(error, anthropic.APITimeoutError):      # a subclass of APIConnectionError: test it first
            return 'timeout'
        if isinstance(error, anthropic.APIConnectionError):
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
