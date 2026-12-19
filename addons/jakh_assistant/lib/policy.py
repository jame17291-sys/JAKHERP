"""What the assistant may do and read (spec: "Approvals, audit log and undo", "Trust settings"; JA-11).

The defaults and locked rows below are enforced by the gateway on every call, outside the model.
Admins change the unlocked rows per role in Trust settings; no role can change a locked row,
through the screen or the API (``validate_setting`` refuses it). The gateway reads the stored
settings through ``TtlCache``, so a change takes effect within 60 seconds and turning a source
off removes its tools within a minute.
"""
import time

ALLOWED, ASK_FIRST, OFF = 'allowed', 'ask_first', 'off'
ONLY_AFTER_APPROVAL, NEVER = 'only_after_approval', 'never'

# action: (default, choices an admin may pick, locked)
ACTIONS = {
    'read': (ALLOWED, (ALLOWED,), True),
    'draft': (ALLOWED, (ALLOWED, ASK_FIRST), False),
    'internal_note': (ALLOWED, (ALLOWED, ASK_FIRST, OFF), False),
    'fix_data': (ASK_FIRST, (ALLOWED, ASK_FIRST, OFF), False),
    'send_outside': (ONLY_AFTER_APPROVAL, (ONLY_AFTER_APPROVAL,), True),
    'post_approve_pay': (NEVER, (NEVER,), True),
}

# source: default. WhatsApp is off by default and has no connector in version 1. The bank feed is
# off until a customer connects one (a proposed default, not in the spec).
SOURCES = {
    'records': True,
    'documents': True,
    'project_mailbox': True,
    'site_app': True,
    'bank_feed': False,
    'whatsapp': False,
}
# HR and payroll records are never a source in version 1, whatever the settings say. The gateway
# refuses any model whose name starts with one of these.
NEVER_SOURCE_MODEL_PREFIXES = ('hr.', 'jakh.payroll', 'jakh.wps', 'jakh.hr')

# Which action and sources each tool needs. A tool whose sources are all off is not sent.
TOOL_RULES = {
    'search_records': ('read', ('records',)),
    'get_record': ('read', ('records',)),
    'run_report': ('read', ('records',)),
    'search_documents': ('read', ('documents', 'project_mailbox')),
    'read_document': ('read', ('documents', 'project_mailbox')),
    'list_site_events': ('read', ('records', 'site_app', 'project_mailbox')),
    'draft_record': ('draft', ('records',)),
    'propose_action': ('read', ('records',)),      # creates a proposal only; nothing runs
    'fix_field': ('fix_data', ('records',)),
    'notify': ('internal_note', ('records',)),
    'request_decision': ('read', ()),
    'report_step': ('read', ()),
    'answer_panel': ('read', ()),
    'post_brief_item': ('read', ('records',)),
    'suggest_fact': ('read', ()),
    'offer_job': ('read', ('records',)),
}
CACHE_SECONDS = 60


class PolicyError(ValueError):
    pass


def validate_setting(action, setting):
    """Raise PolicyError unless an admin may store ``setting`` for ``action``."""
    if action not in ACTIONS:
        raise PolicyError('Unknown action %r.' % action)
    default, choices, locked = ACTIONS[action]
    if locked and setting != default:
        raise PolicyError('This row is locked and cannot be changed.')
    if setting not in choices:
        raise PolicyError('%r is not a choice for %r.' % (setting, action))


def effective_settings(stored_rows, role_ids):
    """The setting per action for a user with ``role_ids``. ``stored_rows`` are
    (role_id, action, setting). Locked rows always hold their default. Where the user's roles
    disagree, the most restrictive setting wins."""
    order = {OFF: 0, NEVER: 0, ASK_FIRST: 1, ONLY_AFTER_APPROVAL: 1, ALLOWED: 2}
    result = {action: default for action, (default, _choices, _locked) in ACTIONS.items()}
    chosen = {}
    for role_id, action, setting in stored_rows:
        if role_id not in role_ids or action not in ACTIONS or ACTIONS[action][2]:
            continue
        try:
            validate_setting(action, setting)
        except PolicyError:
            continue
        if action not in chosen or order[setting] < order[chosen[action]]:
            chosen[action] = setting
    result.update(chosen)
    return result


def effective_sources(stored):
    """source -> enabled. Unknown names are ignored; missing ones keep their default."""
    result = dict(SOURCES)
    for source, enabled in (stored or {}).items():
        if source in result:
            result[source] = bool(enabled)
    return result


def tool_allowed(tool, settings, sources):
    """(allowed, needs_approval, reason). ``reason`` is plain text the model can pass on."""
    if tool not in TOOL_RULES:
        return False, False, 'That tool does not exist.'
    action, needed = TOOL_RULES[tool]
    if needed and not any(sources.get(source) for source in needed):
        return False, False, 'Your company has turned off the source this needs.'
    setting = settings.get(action, ACTIONS[action][0])
    if setting in (OFF, NEVER):
        return False, False, 'Your company does not let the assistant do this.'
    return True, setting == ASK_FIRST, ''


def disabled_tools(settings, sources):
    """Tools not to send at all for these settings and sources."""
    return sorted(tool for tool in TOOL_RULES if not tool_allowed(tool, settings, sources)[0])


def source_model_allowed(model_name):
    return not any(model_name.startswith(prefix) for prefix in NEVER_SOURCE_MODEL_PREFIXES)


class TtlCache:
    """A small per-key cache with a fixed lifetime (the gateway's 60-second policy cache)."""

    def __init__(self, seconds=CACHE_SECONDS, clock=time.monotonic):
        self.seconds, self.clock, self._items = seconds, clock, {}

    def get(self, key, load):
        now = self.clock()
        hit = self._items.get(key)
        if hit and now - hit[0] < self.seconds:
            return hit[1]
        value = load()
        self._items[key] = (now, value)
        return value

    def clear(self, key=None):
        if key is None:
            self._items.clear()
        else:
            self._items.pop(key, None)
