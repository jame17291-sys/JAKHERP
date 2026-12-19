"""The job loop (spec: "Jobs"; tickets JA-37, JA-59, JA-60, JA-61, JA-79, JA-80). DB-free, like Ask's
loop: the caller passes the client, the request and callbacks, so it is tested with a fake client.
The nightly run uses the same loop.

A job is a whole piece of delegated work, such as preparing a payment application. It runs inside
JAKH on the Messages API, with JAKH running the loop, as the job's owner and with the owner's
rights, like Ask, but longer:

- At most 60 tool calls and a fixed budget in US dollars per job. ``cost(rows)`` prices each reply;
  when the spend passes the budget the job stops as ``over_budget`` with its work so far kept.
- ``request_decision`` pauses the job: the outcome is ``waiting`` with the question and options, and
  the conversation is kept, so ``resume(messages, decision)`` carries on from the same point once the
  owner chooses. Nothing is guessed in the owner's place.
- The summary goes through the number check, as Ask's answers do, with one correction.
- Each turn is saved before its tools run, and each tool's result is saved as soon as the tool has run
  (``save``). A worker that stops part way is picked up again by ``continue_pending``, which runs only
  the tool calls of the saved turn that have no saved result, so no tool call runs twice (JA-79).
- Cost comes from the usage the API reports for every call, the second check's included, and the
  usage rows are kept so the cost can be matched to Anthropic's billing (JA-80).
- When the work is done a second, separate check (the grader) reads the job's own steps and records
  against the playbook's checklist and reports issues. With issues, the job gets one round to fix
  them; the check result is shown on the job either way, so a person sees what was flagged.
"""
from dataclasses import dataclass, field
import json
import time

from . import loop as ask_loop
from . import numbers

MAX_TOOL_CALLS = 60
DEADLINE_SECONDS = 20 * 60.0
PAUSE_TOOL = 'request_decision'
CHECK_TOOL = 'record_check'
LIMIT_TEXT = ('The limit of %d tool calls for one job is reached. Stop, report what you did with report_step, and '
              'say in your summary what is left.' % MAX_TOOL_CALLS)
CHECK_DEFINITION = {
    'name': CHECK_TOOL,
    'description': 'Record the result of the check of the job\'s work.',
    'strict': True,
    'input_schema': {
        'type': 'object', 'additionalProperties': False, 'required': ['passed', 'issues'],
        'properties': {
            'passed': {'type': 'boolean', 'description': 'True when nothing on the checklist failed.'},
            'issues': {'type': 'array', 'description': 'Each problem found, in one sentence; [] for none.',
                       'items': {'type': 'string'}},
        },
    },
}
CHECK_PROMPT = ('You check another assistant\'s work before a person sees it. You did not do the work. Read the '
                'checklist, the steps it reports and the records it produced, as given below. Report every item '
                'of the checklist that fails, and any figure in the summary that the records do not support. '
                'Do not redo the work. Call record_check once.')


@dataclass
class JobOutcome:
    status: str = 'failed'          # done, waiting, over_budget, refused, cut_off, failed
    error_code: str = ''
    text: str = ''                  # the summary
    messages: list = field(default_factory=list)     # the conversation, for resuming after a decision
    decision: dict = None           # {'tool_use_id', 'question', 'options'} while waiting
    usage_rows: list = field(default_factory=list)
    cost_usd: float = 0.0
    tool_calls: int = 0
    unchecked: list = field(default_factory=list)
    tool_texts: list = field(default_factory=list)
    model: str = ''
    fallback_used: bool = False
    done: dict = field(default_factory=dict)        # tool_use_id -> tool_result of the turn in progress


class JobLoop:
    """``execute(block)`` runs one tool_use block and returns ``(tool_result, meta)`` as in Ask;
    ``cost(rows)`` returns the US dollars of usage rows; ``emit(kind, value)`` reports progress."""

    def __init__(self, client, request, execute, cost, budget_usd, emit=None, language='en', sleep=time.sleep,
                 clock=time.monotonic, deadline=DEADLINE_SECONDS, spent_usd=0.0, tool_calls=0, save=None,
                 done=None):
        self.client = client
        self.request = dict(request)
        self.messages = [dict(message) for message in request['messages']]
        self.execute = execute
        self.cost = cost
        self.budget = budget_usd
        self.emit = emit or (lambda kind, value=None: None)
        self.language = language
        self.sleep, self.clock, self.deadline = sleep, clock, deadline
        self.outcome = JobOutcome(cost_usd=spent_usd, tool_calls=tool_calls, done=dict(done or {}))
        self.outcome.messages = self.messages
        # Figures from tool results of earlier runs (before a decision or a restart) still count for
        # the number check.
        self.outcome.tool_texts = result_texts(self.messages)
        self.save = save or (lambda outcome: None)
        self.started = clock()

    def _reply(self, tools_allowed):
        helper = ask_loop.AskLoop(self.client, dict(self.request, messages=self.messages), lambda block: ({}, {}),
                                  self.emit, sleep=self.sleep, clock=self.clock, deadline=self.deadline)
        helper.started = self.started
        helper.messages = self.messages
        return helper._reply(tools_allowed)

    def _late(self):
        return self.clock() - self.started > self.deadline

    def resume(self, decision_text):
        """Carry on after the owner's decision: the pending request_decision gets its answer."""
        pending = self.messages[-1] if self.messages else {}
        tool_use_id = next((block.get('id') for block in pending.get('content') or []
                            if isinstance(block, dict) and block.get('type') == 'tool_use'
                            and block.get('name') == PAUSE_TOOL), None)
        if pending.get('role') != 'assistant' or not tool_use_id:
            raise ValueError('the job is not waiting for a decision')
        results = [{'type': 'tool_result', 'tool_use_id': block['id'], 'content': [{'type': 'text', 'text': (
            'The owner chose: %s' % decision_text) if block.get('id') == tool_use_id else
            'Not run: the job paused for a decision.'}], 'is_error': block.get('id') != tool_use_id}
            for block in pending.get('content') or [] if isinstance(block, dict) and block.get('type') == 'tool_use']
        self.messages.append({'role': 'user', 'content': results})
        return self.run()

    def pending(self):
        """The tool_use blocks of a saved assistant turn whose results were never added, or []."""
        last = self.messages[-1] if self.messages else {}
        if last.get('role') != 'assistant':
            return []
        return [block for block in last.get('content') or []
                if isinstance(block, dict) and block.get('type') == 'tool_use']

    def continue_pending(self):
        """Carry on after a worker stopped part way: finish the saved turn's tool calls, then go on."""
        self.started = self.clock()
        tool_uses = self.pending()
        if not tool_uses:
            raise ValueError('the job has no saved turn to carry on from')
        pause = next((block for block in tool_uses if block.get('name') == PAUSE_TOOL), None)
        if pause:
            inputs = pause.get('input') or {}
            self.outcome.decision = {'tool_use_id': pause['id'], 'question': inputs.get('question') or '',
                                     'options': list(inputs.get('options') or [])[:4]}
            return self._stop('waiting', '')
        self.messages.append({'role': 'user', 'content': self._run_tools(tool_uses)})
        self.outcome.done = {}
        self.save(self.outcome)
        return self.run()

    def run(self):
        out = self.outcome
        self.started = self.clock()
        requested = self.request.get('model', '')
        tools_allowed, corrected = True, False
        while True:
            if self._late():
                return self._stop('failed', 'timeout')
            if self.budget and out.cost_usd >= self.budget:
                return self._stop('over_budget', 'budget')
            message, code = self._reply(tools_allowed)
            if message is None:
                return self._stop('failed', code)
            rows, fallback = ask_loop._usage_rows(message, requested)
            out.usage_rows += rows
            out.cost_usd += self.cost(rows)
            out.fallback_used = out.fallback_used or fallback
            out.model = ask_loop._get(message, 'model') or out.model
            stop = ask_loop._get(message, 'stop_reason') or ''
            content = list(ask_loop._get(message, 'content') or [])
            echo = ask_loop.echo_content(content)
            if stop == 'refusal':
                return self._stop('refused', 'refusal')
            if stop == 'pause_turn':
                self.messages.append({'role': 'assistant', 'content': echo})
                continue
            if stop == 'max_tokens':
                return self._stop('cut_off', 'max_tokens')
            tool_uses = [ask_loop.plain(block) for block in content if ask_loop._get(block, 'type') == 'tool_use']
            if stop == 'tool_use' and tool_uses:
                self.messages.append({'role': 'assistant', 'content': echo})
                pause = next((block for block in tool_uses if block.get('name') == PAUSE_TOOL), None)
                if pause:
                    inputs = pause.get('input') or {}
                    out.decision = {'tool_use_id': pause['id'], 'question': inputs.get('question') or '',
                                    'options': list(inputs.get('options') or [])[:4]}
                    return self._stop('waiting', '')
                out.done = {}
                self.save(out)                  # the turn is saved before its tools run
                self.messages.append({'role': 'user', 'content': self._run_tools(tool_uses)})
                out.done = {}
                self.save(out)
                tools_allowed = out.tool_calls < MAX_TOOL_CALLS
                continue
            if stop not in ('end_turn', 'stop_sequence', 'tool_use'):
                return self._stop('failed', 'stop:%s' % stop)
            text = ''.join(block.get('text', '') for block in (ask_loop.plain(item) for item in content)
                           if block.get('type') == 'text')
            misses = numbers.check(text, out.tool_texts)
            if misses and not corrected:
                corrected = True
                self.messages.append({'role': 'assistant', 'content': echo})
                self.messages.append({'role': 'user', 'content': [{'type': 'text',
                                                                   'text': numbers.correction_message(misses)}]})
                continue
            if misses:
                out.unchecked = [figure.text for figure in misses]
                text = numbers.mark_unchecked(text, misses, self.language)
            self.messages.append({'role': 'assistant', 'content': echo})
            out.text = text
            return self._stop('done', '')

    def _stop(self, status, code):
        self.outcome.status, self.outcome.error_code = status, code
        self.outcome.messages = self.messages
        return self.outcome

    def _run_tools(self, tool_uses):
        out = self.outcome
        results = []
        for block in tool_uses:
            saved = out.done.get(block['id'])
            if saved is not None:           # it ran before the worker stopped: never run it twice
                results.append(saved)
                out.tool_texts += result_texts([{'role': 'user', 'content': [saved]}])
                continue
            out.tool_calls += 1
            if out.tool_calls > MAX_TOOL_CALLS:
                result = {'type': 'tool_result', 'tool_use_id': block['id'], 'is_error': True,
                          'content': [{'type': 'text', 'text': LIMIT_TEXT}]}
            else:
                self.emit('tool', block.get('name'))
                result, meta = self.execute(block)
                out.tool_texts += list((meta or {}).get('check_texts') or [])
            results.append(result)
            out.done[block['id']] = result
            self.save(out)
        return results


def result_texts(messages):
    """The text of every tool result in the conversation (search results included)."""
    texts = []
    for message in messages:
        if message.get('role') != 'user' or not isinstance(message.get('content'), list):
            continue
        for block in message['content']:
            if not isinstance(block, dict) or block.get('type') != 'tool_result' or block.get('is_error'):
                continue
            for part in block.get('content') or []:
                if part.get('type') == 'text':
                    texts += (part.get('text') or '').splitlines()
                elif part.get('type') == 'search_result':
                    for inner in part.get('content') or []:
                        texts += (inner.get('text') or '').splitlines()
    return texts


def check_request(work_request, checklist, steps, records, summary):
    """The grader's request: the same model and settings, no JAKH tools, one record_check call."""
    material = json.dumps({'checklist': checklist, 'steps': steps, 'records': records, 'summary': summary},
                          ensure_ascii=False, default=str)
    request = {key: work_request[key] for key in ('model', 'thinking', 'inference_geo', 'fallbacks', 'betas')
               if key in work_request}
    request.update({
        'max_tokens': 8000,
        'system': [{'type': 'text', 'text': CHECK_PROMPT}],
        'tools': [CHECK_DEFINITION],
        'tool_choice': {'type': 'auto'},
        'output_config': {'effort': 'medium'},
        'messages': [{'role': 'user', 'content': [{'type': 'text', 'text': '<work>%s</work>' % material}]}],
    })
    return request


def run_check(client, request, cost):
    """(passed, issues, usage_rows, cost_usd). A check that could not run counts as not passed, with
    that as its issue, so the job never shows as checked when it was not."""
    try:
        with client.beta.messages.stream(**request) as stream:
            for _event in stream:
                pass
            message = stream.get_final_message()
    except Exception as error:      # noqa: BLE001 - shown on the job as "not checked"
        return False, ['The second check could not run (%s).' % ask_loop.error_code(error)], [], 0.0
    rows, _fallback = ask_loop._usage_rows(message, request.get('model', ''))
    for block in ask_loop._get(message, 'content') or []:
        block = ask_loop.plain(block)
        if block.get('type') == 'tool_use' and block.get('name') == CHECK_TOOL:
            inputs = block.get('input') or {}
            issues = [str(item) for item in inputs.get('issues') or []][:20]
            return bool(inputs.get('passed')) and not issues, issues, rows, cost(rows)
    return False, ['The second check gave no result.'], rows, cost(rows)
