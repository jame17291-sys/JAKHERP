"""The MCP endpoint: Streamable HTTP, stateless, JSON answers only (no event stream).

POST /jakh/mcp with "Authorization: Bearer <token>": an access token from /jakh/oauth/token,
or the person's own API key (Preferences, scope "AI connections (MCP)"). Browser sessions are
never accepted here. Every tool call runs as that person (see models/tools.py) inside a
savepoint, and is recorded in Business Audit with the tool, model and record count. Tool
calls are refused with a readable message while access_state() says no: no active
subscription, demo access ended, or AI connections switched off. The draft tools are listed
and run only on an OAuth connection the person allowed to prepare drafts, while Settings
allows AI drafts; API keys and every other connection only read. The Designer draft tools
also need a Settings administrator and the Designer addon.

A person who opens the address in a browser gets the same 401 and challenge, with a short
English or Arabic page saying how to add it to an AI app instead of the JSON body.
"""
from html import escape
import json
import logging

from odoo import SUPERUSER_ID, http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request
from odoo.modules.module import get_manifest

from odoo.addons.jakh_branding.models.demo_access import demo_accounts_on

from ..access import DISABLED_PARAMETER, DRAFTS_DISABLED_PARAMETER, access_state, mcp_url, public_base, refusal
from ..models.tools import DESIGNER_TOOLS, DRAFT_TOOLS, IMPLEMENTATION_TOOLS, TOOLS, ToolInputError

_logger = logging.getLogger(__name__)

PROTOCOL_VERSIONS = ('2025-11-25', '2025-06-18', '2025-03-26')
MAX_BODY = 1024 * 1024
MAX_RESULT = 400 * 1024
CORS = [('Access-Control-Allow-Origin', '*'), ('Access-Control-Allow-Methods', 'POST, GET, DELETE, OPTIONS'),
        ('Access-Control-Allow-Headers', 'Authorization, Content-Type, Accept, MCP-Protocol-Version, Mcp-Session-Id, Last-Event-ID'),
        ('Access-Control-Expose-Headers', 'WWW-Authenticate, Mcp-Session-Id, MCP-Protocol-Version'),
        ('Access-Control-Max-Age', '600')]
HEADERS = [('Cache-Control', 'no-store'), ('X-Robots-Tag', 'noindex, nofollow')] + CORS
INSTRUCTIONS = (
    'JAKH ERP is a construction contracting ERP (tender, BOQ, contract, WBS budget, procurement, site, '
    'certificates, invoices, quality and HSE). You act as the signed-in person and see exactly the records '
    'and fields their role can see. Everything is read-only. Start with get_context, then list_models and '
    'describe_model before searching. Prefer summarize_records for totals. Amounts carry their currency. '
    'Answer in the person\'s language (Arabic or English).')
INSTRUCTIONS_DRAFTS = INSTRUCTIONS.replace('Everything is read-only.', (
    'You may also prepare drafts through the Excel import: list_import_screens, then preview_import, then '
    'import_drafts with the preview_id once every row is valid. Show the person the preview before importing. '
    'Drafts only: people submit, approve, post and pay on their screens.'))
INSTRUCTIONS_DESIGNER = INSTRUCTIONS_DRAFTS + (
    ' As a Settings administrator you may also prepare Designer drafts: list_designer_items, then save_form_draft '
    '(a form layout draft that a person previews and publishes; nothing changes on the form until then) and '
    'save_report (your private report definition, with a preview).')


def _respond(payload, status=200, headers=()):
    body = '' if payload is None else json.dumps(payload, ensure_ascii=False, default=str)
    return request.make_response(body, status=status, headers=HEADERS + list(headers) + (
        [('Content-Type', 'application/json; charset=utf-8')] if payload is not None else []))


def _rpc_error(message_id, code, message, status=200):
    return _respond({'jsonrpc': '2.0', 'id': message_id, 'error': {'code': code, 'message': message}}, status=status)


def _challenge_header(error=None):
    metadata = public_base(request.httprequest) + '/.well-known/oauth-protected-resource/jakh/mcp'
    return ('WWW-Authenticate', 'Bearer resource_metadata="%s"' % metadata + (', error="%s"' % error if error else ''))


def _challenge(error=None):
    return _respond({'error': error or 'unauthorized'}, status=401, headers=[_challenge_header(error)])


def _opened_in_browser():
    """A person's browser, not an AI app: apps send a token, or ask for JSON or an event stream."""
    headers = request.httprequest.headers
    return request.httprequest.method == 'GET' and not headers.get('Authorization') and 'text/html' in headers.get('Accept', '')


PAGE_STYLE = (
    'body{margin:0;background:#f4f5f7;color:#1f2933;font:16px/1.55 system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif}'
    'main{box-sizing:border-box;max-width:40rem;margin:2.5rem auto;padding:1.75rem 1.5rem;background:#fff;border-radius:12px;'
    'box-shadow:0 1px 3px rgba(0,0,0,.08)}'
    '@media (max-width:42rem){main{margin:0;border-radius:0;min-height:100vh}}'
    '.brand{margin:0 0 .5rem;font-weight:700;letter-spacing:.04em;color:#52606d}'
    'h1{margin:0 0 .75rem;font-size:1.4rem}h2{margin:1.5rem 0 .5rem;font-size:1.1rem}'
    '.address{margin:1rem 0;padding:.75rem;background:#f4f5f7;border-radius:8px;overflow-wrap:anywhere}'
    'code{font:15px ui-monospace,Menlo,Consolas,monospace;direction:ltr;unicode-bidi:embed}'
    'ol{padding-inline-start:1.4rem}li{margin:.3rem 0}.note{color:#52606d}.links{margin-top:1.5rem}'
    'a{color:#0b5cad}'
)


def _browser_page():
    """The 401 and challenge every client gets, with a page for the person instead of JSON."""
    chosen = request.httprequest.args.get('lang')
    if chosen not in ('en_US', 'ar_001'):
        chosen = 'ar_001' if request.httprequest.accept_languages.best_match(['en', 'ar'], default='en') == 'ar' else 'en_US'
    if chosen == 'ar_001' and not request.env(user=SUPERUSER_ID)['res.lang']._lang_get('ar_001'):
        chosen = 'en_US'   # a language that is not active cannot be used at all
    env = request.env(user=SUPERUSER_ID, context={'lang': chosen})
    if env['ir.config_parameter'].sudo().get_bool(DISABLED_PARAMETER):
        note = refusal(env, 'disabled')
    elif demo_accounts_on(env):
        note = refusal(env, 'demo_access_required')
    else:
        note = env._('When the app asks, sign in with your own JAKH ERP account.')
    arabic = chosen == 'ar_001'
    switch = ('?lang=en_US', 'en', 'English') if arabic else ('?lang=ar_001', 'ar', 'العربية')
    page = ''.join((
        '<!DOCTYPE html><html lang="%s" dir="%s"><head><meta charset="utf-8">' % ('ar' if arabic else 'en', 'rtl' if arabic else 'ltr'),
        '<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex, nofollow">',
        '<title>%s</title><style>%s</style></head><body><main>' % (escape(env._('AI connection address - JAKH ERP')), PAGE_STYLE),
        '<p class="brand">JAKH ERP</p><h1>%s</h1>' % escape(env._('This address is for AI apps')),
        '<p>%s</p>' % escape(env._('It connects an AI app such as Claude or ChatGPT to JAKH ERP. A browser cannot open it, '
                                   'so you see this page instead.')),
        '<p class="address"><code>%s</code></p>' % escape(mcp_url(request.httprequest)),
        '<h2>%s</h2><ol>' % escape(env._('Connect Claude')),
        '<li>%s</li>' % escape(env._('In Claude, open Settings, then Connectors, then Add custom connector.')),
        '<li>%s</li>' % escape(env._('Paste the address above and press Connect.')),
        '<li>%s</li></ol>' % escape(env._('Sign in to JAKH ERP when Claude asks, and allow read-only access.')),
        '<p>%s</p>' % escape(env._('In ChatGPT or another app that supports MCP, add a custom connector with the same address.')),
        '<p>%s</p>' % escape(env._('The app sees only what your role can see and cannot create, change or delete anything. '
                                   'You can disconnect it at any time in Preferences, AI connections.')),
        '<p class="note">%s</p>' % escape(note),
        '<p class="links"><a href="/web/login">%s</a> · <a href="%s" lang="%s">%s</a></p>' % (
            escape(env._('Go to the JAKH ERP sign-in')), switch[0], switch[1], switch[2]),
        '</main></body></html>'))
    return request.make_response(page, status=401, headers=HEADERS + [
        _challenge_header(), ('Content-Type', 'text/html; charset=utf-8'), ('Content-Language', 'ar' if arabic else 'en')])


class JakhMcp(http.Controller):

    def _caller(self):
        """(user, grant or None) for the bearer token, else (None, None)."""
        authorization = request.httprequest.headers.get('Authorization', '')
        token = authorization[7:].strip() if authorization[:7].lower() == 'bearer ' else ''
        if not token or len(token) > 512:
            return None, None
        env = request.env(user=SUPERUSER_ID)
        grant = env['jakh.mcp.grant']._jakh_from_access_token(token)
        if grant:
            return grant.user_id, grant
        uid = env['res.users.apikeys']._check_credentials(scope='mcp', key=token)
        user = env['res.users'].browse(uid).exists() if uid else env['res.users']
        return (user, None) if user and user.active else (None, None)

    @http.route('/jakh/mcp', type='http', auth='none', methods=['POST', 'GET', 'DELETE', 'OPTIONS'], csrf=False,
                save_session=False, max_content_length=MAX_BODY, readonly=False)
    def mcp(self, **_kwargs):
        method = request.httprequest.method
        if method == 'OPTIONS':
            return _respond(None, status=204)
        user, grant = self._caller()
        if not user:
            if _opened_in_browser():
                return _browser_page()
            return _challenge('invalid_token' if request.httprequest.headers.get('Authorization') else None)
        if method != 'POST':
            # No server-initiated event stream and no sessions: everything is one request, one answer.
            return _respond({'error': 'method_not_allowed'}, status=405, headers=[('Allow', 'POST, OPTIONS')])
        version = request.httprequest.headers.get('MCP-Protocol-Version')
        if version and version not in PROTOCOL_VERSIONS:
            return _rpc_error(None, -32600, 'Unsupported MCP-Protocol-Version', status=400)
        try:
            message = json.loads(request.httprequest.get_data(cache=False))
        except (UnicodeDecodeError, ValueError):
            return _rpc_error(None, -32700, 'Parse error', status=400)
        if not isinstance(message, dict) or message.get('jsonrpc') != '2.0':
            return _rpc_error(None, -32600, 'Send one JSON-RPC 2.0 message per request', status=400)
        if 'method' not in message or 'id' not in message:
            return _respond(None, status=202)   # notifications and responses need no answer
        message_id, name, params = message['id'], message['method'], message.get('params') or {}
        if not isinstance(params, dict):
            return _rpc_error(message_id, -32602, 'params must be an object')
        context = dict(lang=user.lang or 'en_US', tz=user.tz or 'UTC',
                       allowed_company_ids=[user.company_id.id] + [company for company in user.company_ids.ids if company != user.company_id.id])
        can_draft = bool(grant) and grant._jakh_can_draft() and not request.env(user=SUPERUSER_ID)[
            'ir.config_parameter'].get_bool(DRAFTS_DISABLED_PARAMETER)
        can_design = can_draft and 'jakh.designer.design' in request.env and user.has_group('base.group_system')
        context.update(jakh_mcp_drafts=can_draft, jakh_mcp_client=grant.client_name if grant else 'API key')
        request.update_env(user=user.id, context=context)
        env = request.env
        if name == 'initialize':
            requested = params.get('protocolVersion')
            return _respond({'jsonrpc': '2.0', 'id': message_id, 'result': {
                'protocolVersion': requested if requested in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
                'capabilities': {'tools': {'listChanged': False}},
                'serverInfo': {'name': 'jakh-erp', 'title': 'JAKH ERP', 'version': get_manifest('jakh_mcp')['version']},
                'instructions': INSTRUCTIONS_DESIGNER if can_design else INSTRUCTIONS_DRAFTS if can_draft else INSTRUCTIONS}})
        if name == 'ping':
            return _respond({'jsonrpc': '2.0', 'id': message_id, 'result': {}})
        if name == 'tools/list':
            can_implement = can_draft and bool(env['jakh.mcp.implementation']._assignments(grant))
            return _respond({'jsonrpc': '2.0', 'id': message_id, 'result': {
                'tools': [tool for tool in TOOLS.values() if (can_draft or tool['name'] not in DRAFT_TOOLS)
                          and (can_design or tool['name'] not in DESIGNER_TOOLS)
                          and (can_implement or tool['name'] not in IMPLEMENTATION_TOOLS)]}})
        if name != 'tools/call':
            return _rpc_error(message_id, -32601, 'Method not found')
        tool, arguments = params.get('name'), params.get('arguments', {})
        if not isinstance(tool, str) or tool not in TOOLS:
            return _rpc_error(message_id, -32602, 'Unknown tool')
        if not isinstance(arguments, dict):
            return _rpc_error(message_id, -32602, 'arguments must be an object')
        if grant:
            grant._jakh_touch()
        allowed, reason = access_state(env, user)
        if not allowed:
            return self._tool_result(message_id, refusal(env, reason), error=True)
        if tool in DESIGNER_TOOLS and not can_design:
            return self._tool_result(message_id, 'Designer drafts need a connection allowed to prepare drafts, used by a '
                                                 'Settings administrator, on a system with the Designer.', error=True)
        if tool in DRAFT_TOOLS and not can_draft:
            return self._tool_result(message_id, 'This connection can only read. To prepare drafts, the person connects the app '
                                                 'again and leaves "Also let it prepare drafts" ticked (if Settings allows AI drafts).',
                                     error=True)
        if tool in IMPLEMENTATION_TOOLS and (
                not can_draft or not env['jakh.mcp.implementation']._assignments(grant)):
            return self._tool_result(message_id, env._('No active form draft assignment for this AI connection.'),
                                     error=True)
        try:
            with env.cr.savepoint():
                result = env['jakh.mcp.tools']._run_tool(tool, arguments, grant=grant)
        except (ToolInputError, AccessError, UserError, ValidationError) as error:
            text = error.args[0] if error.args else str(error)
            self._record(env, grant, user, tool, arguments, None, error=type(error).__name__)
            return self._tool_result(message_id, text, error=True)
        except Exception:
            _logger.exception('MCP tool %s failed', tool)
            return self._tool_result(message_id, env._('JAKH ERP could not complete this request.'), error=True)
        self._record(env, grant, user, tool, arguments, result)
        text = json.dumps(result, ensure_ascii=False, default=str)
        if len(text) > MAX_RESULT:
            return self._tool_result(message_id, 'The answer is too large. Ask for fewer fields or records, or use summarize_records.',
                                     error=True)
        return self._tool_result(message_id, text)

    def _tool_result(self, message_id, text, error=False):
        return _respond({'jsonrpc': '2.0', 'id': message_id,
                         'result': {'content': [{'type': 'text', 'text': text}], 'isError': error}})

    def _record(self, env, grant, user, tool, arguments, result, error=None):
        details = {'client': grant.client_name if grant else 'API key', 'model': arguments.get('model'),
                   'screen': arguments.get('screen'), 'preview_id': arguments.get('preview_id')}
        if isinstance(result, dict):
            rows = result.get('records', result.get('groups', result.get('models', result.get('screens'))))
            if isinstance(rows, list):
                details['records'] = len(rows)
            if isinstance(result.get('sheets'), dict):
                details['sheets'] = result['sheets']
                details['errors'] = len(result.get('errors') or [])
        if error:
            details['refused'] = error
        resource = grant or user
        env['jakh.audit.event']._append(env.company, 'mcp.' + tool, resource, {k: v for k, v in details.items() if v is not None})
