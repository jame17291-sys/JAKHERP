"""The MCP endpoint: Streamable HTTP, stateless, JSON answers only (no event stream).

POST /jakh/mcp with "Authorization: Bearer <token>": an access token from /jakh/oauth/token,
or the person's own API key (Preferences, scope "AI connections (MCP)"). Browser sessions are
never accepted here. Every tool call runs as that person (see models/tools.py) inside a
savepoint, and is recorded in Business Audit with the tool, model and record count. Tool
calls are refused with a readable message while access_state() says no: no active
subscription, demo access ended, or AI connections switched off.
"""
import json
import logging

from odoo import SUPERUSER_ID, http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request
from odoo.modules.module import get_manifest

from ..access import access_state, public_base, refusal
from ..models.tools import TOOLS, ToolInputError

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


def _respond(payload, status=200, headers=()):
    body = '' if payload is None else json.dumps(payload, ensure_ascii=False, default=str)
    return request.make_response(body, status=status, headers=HEADERS + list(headers) + (
        [('Content-Type', 'application/json; charset=utf-8')] if payload is not None else []))


def _rpc_error(message_id, code, message, status=200):
    return _respond({'jsonrpc': '2.0', 'id': message_id, 'error': {'code': code, 'message': message}}, status=status)


def _challenge(error=None):
    metadata = public_base(request.httprequest) + '/.well-known/oauth-protected-resource/jakh/mcp'
    value = 'Bearer resource_metadata="%s"' % metadata + (', error="%s"' % error if error else '')
    return _respond({'error': error or 'unauthorized'}, status=401, headers=[('WWW-Authenticate', value)])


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
        request.update_env(user=user.id, context=context)
        env = request.env
        if name == 'initialize':
            requested = params.get('protocolVersion')
            return _respond({'jsonrpc': '2.0', 'id': message_id, 'result': {
                'protocolVersion': requested if requested in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
                'capabilities': {'tools': {'listChanged': False}},
                'serverInfo': {'name': 'jakh-erp', 'title': 'JAKH ERP', 'version': get_manifest('jakh_mcp')['version']},
                'instructions': INSTRUCTIONS}})
        if name == 'ping':
            return _respond({'jsonrpc': '2.0', 'id': message_id, 'result': {}})
        if name == 'tools/list':
            return _respond({'jsonrpc': '2.0', 'id': message_id, 'result': {'tools': list(TOOLS.values())}})
        if name != 'tools/call':
            return _rpc_error(message_id, -32601, 'Method not found')
        tool, arguments = params.get('name'), params.get('arguments') or {}
        if tool not in TOOLS:
            return _rpc_error(message_id, -32602, 'Unknown tool')
        if grant:
            grant._jakh_touch()
        allowed, reason = access_state(env, user)
        if not allowed:
            return self._tool_result(message_id, refusal(env, reason), error=True)
        try:
            with env.cr.savepoint():
                result = env['jakh.mcp.tools']._run_tool(tool, arguments)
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
        details = {'client': grant.client_name if grant else 'API key', 'model': arguments.get('model')}
        if isinstance(result, dict):
            rows = result.get('records', result.get('groups', result.get('models')))
            if isinstance(rows, list):
                details['records'] = len(rows)
        if error:
            details['refused'] = error
        resource = grant or user
        env['jakh.audit.event']._append(env.company, 'mcp.' + tool, resource, {k: v for k, v in details.items() if v is not None})
