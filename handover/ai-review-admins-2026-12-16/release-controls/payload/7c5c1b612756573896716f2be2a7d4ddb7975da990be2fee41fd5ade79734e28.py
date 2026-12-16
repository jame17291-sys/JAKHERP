"""Who gets the AI review, in which mode, and where the key comes from.

``ai_state`` returns (mode, reason) with mode ``full``, ``checks_only`` or ``off``, evaluated in
this order: the switch, entitlement (jakh_mcp.access.entitlement: internal user, valid demo
access on the demo, an active subscription elsewhere; on the demo a system administrator also
passes while the AI part cannot run, so the owner sees the checks), the company, the designation,
the provider (switched on, a key, the SDK), consent, the person's daily limit and the company's
monthly token budget. Consent comes after the provider: the notice is asked for only when the
AI part can run. Nothing here is callable over RPC.

View As (demonstration database): the session user is a shared demonstration user, so the
entitlement, the consent, the daily cap, the cache and the content rule use the lead who started
View As (``request.session['jakh_view_as']['origin_uid']``), stored on reviews as origin_user_id.
The designation restriction applies to the designation being viewed.

The key: the platform key file named by JAKH_AI_API_KEY_FILE wins over Settings. A key entered
in Settings is written by ``jakh.ai.admin.set_key`` straight into ``jakh.ai.secret``, a table
with no access rows. A Settings administrator can still add access rows or run sudo code, so a
JAKH-owned key belongs only in the platform key file (docs/AI-REVIEW.md).
"""
from datetime import timedelta
import os

from jakh_erp import fields

from jakh_erp.addons.jakh_mcp.access import entitlement

from .lib.provider import DEFAULT_MODEL, GEOS, MODELS, sdk_available

KEY_FILE_VARIABLE = 'JAKH_AI_API_KEY_FILE'
KEY_NAME = 'anthropic_api_key'
# Changing the disclosure text means a new version: everybody accepts it again.
DISCLOSURE_VERSION = '2026-11-01'
KEEP_METADATA_DAYS = 180
# Tokens a queued or running review is assumed to use until it finishes (about 8-15k uncached input,
# 6k cached and 3-8k output: docs/AI-REVIEW.md "Cost"), so a burst of requests cannot pass the budget
# test together before any of them has tokens.
PENDING_ESTIMATE = 25_000

ENABLED = 'jakh_ai.enabled'
PROVIDER = 'jakh_ai.provider'
MODEL = 'jakh_ai.model'
GEO = 'jakh_ai.inference_geo'
DAILY_LIMIT = 'jakh_ai.daily_limit'
MONTHLY_TOKENS = 'jakh_ai.monthly_tokens'
KEEP_DAYS = 'jakh_ai.keep_days'
DESIGNATIONS = 'jakh_ai.designations'
# Owner decisions, with conservative defaults (docs/AI-REVIEW.md "Owner decisions").
DEFAULTS = {
    PROVIDER: 'off', MODEL: DEFAULT_MODEL, GEO: 'global', DAILY_LIMIT: 10, MONTHLY_TOKENS: 2_000_000,
    KEEP_DAYS: 30, DESIGNATIONS: '',
}
# Kept across the demonstration database's nightly reset (jakh_branding demo_reset.PARAMETERS).
PARAMETERS = (ENABLED, PROVIDER, MODEL, GEO, DAILY_LIMIT, MONTHLY_TOKENS, KEEP_DAYS, DESIGNATIONS)


def params(env):
    store = env['ir.config_parameter'].sudo()
    model = store.get_str(MODEL) or DEFAULTS[MODEL]
    geo = store.get_str(GEO) or DEFAULTS[GEO]
    return {
        'enabled': store.get_bool(ENABLED),
        'provider': store.get_str(PROVIDER) or DEFAULTS[PROVIDER],
        'model': model if model in MODELS else DEFAULT_MODEL,
        'geo': geo if geo in GEOS else 'global',
        'daily_limit': max(0, store.get_int(DAILY_LIMIT, DEFAULTS[DAILY_LIMIT])),
        'monthly_tokens': max(0, store.get_int(MONTHLY_TOKENS, DEFAULTS[MONTHLY_TOKENS])),
        'keep_days': max(1, store.get_int(KEEP_DAYS, DEFAULTS[KEEP_DAYS])),
        'designations': [code for code in (store.get_str(DESIGNATIONS) or '').split(',') if code],
    }


def platform_key():
    """(managed, key): managed when JAKH_AI_API_KEY_FILE is set; the key is None when the file is unreadable."""
    path = os.environ.get(KEY_FILE_VARIABLE)
    if not path:
        return False, None
    try:
        with open(path, encoding='utf-8') as handle:
            return True, handle.read().strip() or None
    except OSError:
        return True, None


def api_key(env):
    managed, key = platform_key()
    if managed:
        return key
    secret = env['jakh.ai.secret'].sudo().search([('name', '=', KEY_NAME)], limit=1)
    return secret.value or None


def origin_user(env, request=None):
    """The person behind the session: the lead who started View As, else the session user."""
    user = env.user
    if request is None:
        return user
    try:
        viewing = request.session.get('jakh_view_as') or {}
    except (AttributeError, RuntimeError):
        return user
    if viewing and viewing.get('demo_uid') == user.id and viewing.get('origin_uid'):
        origin = env['res.users'].sudo().browse(viewing['origin_uid']).exists()
        if origin:
            return origin
    return user


def ai_part_ready(env, settings):
    """The AI part can run: provider Claude API, the SDK installed and a key."""
    return settings['provider'] == 'anthropic' and sdk_available() and bool(api_key(env))


def demo_administrator_checks(env, settings, origin, reason):
    """On the demo, a system administrator (the owner's own accounts) who is not a lead also gets JAKH's fixed
    checks, but only while the AI part cannot run: nothing leaves the system and nothing is counted. The AI part
    itself stays for leads with valid demo access (owner decision, 15 December 2026). AI connections (jakh_mcp)
    are unchanged. In View As, ``origin`` is the administrator who started it."""
    return (reason == 'demo_access_required' and origin.sudo().has_group('base.group_system')
            and not ai_part_ready(env, settings))


def ai_state(env, user, company, origin=None):
    """(mode, reason) for this person in this company. ``origin`` defaults to ``user``."""
    origin = origin or user
    settings = params(env)
    if not settings['enabled']:
        return 'off', 'switched_off'
    allowed, reason = entitlement(env, origin)
    if not allowed and not demo_administrator_checks(env, settings, origin, reason):
        return 'off', reason
    if not company.sudo().jakh_ai_enabled:
        return 'off', 'company_off'
    if settings['designations'] and (user.sudo().jakh_access_preset_id.code or '') not in settings['designations']:
        return 'off', 'designation'
    # The notice says the screen's data goes to Anthropic. While the AI part cannot run (provider off,
    # no SDK or no key) nothing is sent, so the notice is not shown and no acknowledgement is asked for:
    # checks-only mode never shows a statement that is not true on this system.
    # A demo administrator without lead entitlement can only use the built-in checks.
    # Do not reconsider provider readiness after granting that limited access.
    if not allowed or not ai_part_ready(env, settings):
        return 'checks_only', 'provider_off'
    if origin.sudo().jakh_ai_consent_version != DISCLOSURE_VERSION:
        return 'checks_only', 'consent_required'
    if used_today(env, origin) >= settings['daily_limit']:
        return 'checks_only', 'daily_limit'
    if settings['monthly_tokens'] and tokens_this_month(env, company, pending=('queued', 'running')) >= settings['monthly_tokens']:
        return 'checks_only', 'budget'
    return 'full', ''


def used_today(env, origin):
    """AI calls in the last 24 hours (cached results and checks-only reviews do not count)."""
    since = fields.Datetime.now() - timedelta(hours=24)
    return env['jakh.ai.review'].sudo().search_count([
        ('origin_user_id', '=', origin.id), ('create_date', '>=', since), ('cached', '=', False),
        ('state', 'in', ('queued', 'running', 'done', 'failed', 'refused')),
    ])


def tokens_this_month(env, company, pending=(), exclude=None):
    """Tokens the company used this month: recorded tokens (finished and failed calls), plus an
    estimate for each review in a ``pending`` state (queued or running), other than ``exclude``."""
    Review = env['jakh.ai.review'].sudo()
    today = fields.Date.context_today(Review)
    start = fields.Datetime.to_datetime(today.replace(day=1))
    domain = [('company_id', '=', company.id), ('create_date', '>=', start)]
    rows = Review._read_group(domain, aggregates=['input_tokens:sum', 'output_tokens:sum', 'cache_read_tokens:sum',
                                                  'cache_write_tokens:sum'])
    used = sum(value or 0 for value in rows[0]) if rows else 0
    if pending:
        waiting = Review.search_count(domain + [('state', 'in', tuple(pending))] + ([('id', '!=', exclude.id)] if exclude else []))
        used += waiting * PENDING_ESTIMATE
    return used
