"""Product-facing web-client aliases; native authentication and APIs stay intact."""

import json
from urllib.parse import urlencode, urlsplit, urlunsplit

from odoo import http
from odoo.http import request
from odoo.addons.web.controllers.home import Home

from .branding import JakhWebManifest
from .view_as import COMPANIES_COOKIE, COOKIE_AGE
from ..models.view_as import DEMONSTRATION_PARAMETER

DEMO_MANIFEST = 'jakh.sales_demo.manifest'


def canonical_backend_url(value):
    """Alias only a local native backend path, never a host or API URL."""
    if not value:
        return value
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc:
        return value
    if parsed.path == '/odoo' or parsed.path.startswith('/odoo/'):
        return urlunsplit(parsed._replace(path='/jakh' + parsed.path[5:]))
    return value


def demo_companies_on_login(uid):
    """An administrator signing in to a demonstration database starts with every company of theirs active, the one
    holding the demonstration data first (owner, 18 November 2026: "Both companies ticked"): the demonstration data
    is in Sandstone Contracting LLC while the Administrator's own company is Sandstone Fit-Out LLC, so one company
    alone, or Fit-Out as the current company, showed empty screens and dashboards. The
    company switcher still changes it during the session; other users and other databases keep the native default
    (the user's own company). Returns the companies set, or None."""
    env = request.env
    if not env['ir.config_parameter'].sudo().get_bool(DEMONSTRATION_PARAMETER):
        return None
    user = env['res.users'].sudo().browse(uid).exists()
    if not user or user.share or not user._is_system() or len(user.company_ids) < 2:
        return None
    # The company holding the demonstration data opens first (the current company: dashboards, role centres and
    # reports that read the current company show the demonstration figures), then the user's own, then the rest.
    first = user.company_id
    try:
        demo = json.loads(env['ir.config_parameter'].sudo().get_str(DEMO_MANIFEST) or '{}').get('company_id')
    except ValueError:
        demo = None
    if demo in user.company_ids.ids:
        first = env['res.company'].sudo().browse(demo)
    ids = [first.id] + [company.id for company in (user.company_id | user.company_ids.sorted('id')) if company != first]
    request.future_response.set_cookie(COMPANIES_COOKIE, '-'.join(map(str, ids)), max_age=COOKIE_AGE, path='/', samesite='Lax')
    return ids


def _sync_bootstrap_language(response):
    """Use the native refreshed user language for this lazy backend render.

    The HTTP environment starts with the incoming session context. Native
    session_info refreshes that session from the signed-in user's preferences,
    but the existing environment can still have the previous language. QWeb
    selects RTL assets from that environment, not from the JavaScript payload.
    Synchronize only the trusted bootstrap language after native authentication;
    never read a language/UID from URL parameters or replace company context.
    """
    if getattr(response, 'template', None) != 'web.webclient_bootstrap':
        return response
    session_info = (response.qcontext or {}).get('session_info') or {}
    uid = request.session.uid
    if not uid or request.env.uid != uid or session_info.get('uid') != uid:
        return response
    lang = (session_info.get('user_context') or {}).get('lang')
    # Native res.users.context_get() validates the language against installed
    # locales and provides its fallback; do not invent a second language policy.
    if lang and lang != request.env.context.get('lang'):
        request.update_context(lang=lang)
    return response


LOGIN_LANGUAGE_COOKIE = 'frontend_lang'
LOGIN_LANGUAGE_LABELS = {'en': 'English', 'ar': 'العربية'}


def login_language(installed, *, requested=None, cookie=None, accepted=()):
    """Choose the sign-in page language from installed languages only.

    An explicit choice wins, then the remembered cookie, then the browser's
    Accept-Language list. A bare or regional tag (ar, ar-AE) maps to the
    installed variant of that language (ar_001); native Odoo maps "ar" to the
    uninstalled ar_SY, so Arabic browsers previously always got English.
    Unknown values are ignored, never echoed or stored.
    """
    codes = list(installed)
    for value in (requested, cookie):
        if value in codes:
            return value
    for tag in accepted:
        code = str(tag).replace('-', '_')
        if code in codes:
            return code
        base = code.split('_')[0].lower()
        match = next((item for item in codes if item.split('_')[0].lower() == base), None)
        if match:
            return match
    return None


class JakhHome(Home):
    @http.route()
    def index(self, *args, **kwargs):
        response = super().index(*args, **kwargs)
        if response.headers.get('Location'):
            response.headers['Location'] = canonical_backend_url(response.headers['Location'])
        return response

    @http.route()
    def web_login(self, redirect=None, **kw):
        installed = [code for code, _name in request.env['res.lang'].sudo().get_installed()]
        requested = request.params.get('lang') if request.httprequest.method == 'GET' else None
        lang = login_language(installed, requested=requested,
                              cookie=request.httprequest.cookies.get(LOGIN_LANGUAGE_COOKIE),
                              accepted=request.httprequest.accept_languages.values())
        if lang and lang != request.env.context.get('lang'):
            request.update_context(lang=lang)
        response = super().web_login(redirect=redirect, **kw)
        qcontext = getattr(response, 'qcontext', None)
        if qcontext is not None and len(installed) > 1:
            current = request.env.context.get('lang')
            links = []
            for code in installed:
                query = {'lang': code}
                if redirect and redirect.startswith('/') and not redirect.startswith('//'):
                    query['redirect'] = redirect
                label = LOGIN_LANGUAGE_LABELS.get(code.split('_')[0]) or dict(
                    request.env['res.lang'].sudo().get_installed()).get(code, code)
                links.append({'code': code, 'label': label, 'current': code == current,
                              'href': '/web/login?' + urlencode(query)})
            qcontext['jakh_login_languages'] = links
        if qcontext is not None and request.env['jakh.demo.access'].sudo()._notice():
            # Demo accounts are given out by JAKH; the line points to the website's demo request.
            arabic = (request.env.context.get('lang') or '').startswith('ar')
            qcontext['jakh_demo_request_url'] = 'https://jakh.net/%s/demo/' % ('ar' if arabic else 'en')
        if requested and requested == lang:
            response.set_cookie(LOGIN_LANGUAGE_COOKIE, lang, max_age=365 * 24 * 3600, samesite='Lax',
                                secure=request.httprequest.scheme == 'https')
        return response

    def _login_redirect(self, uid, redirect=None):
        # Keep the native helper: partially authenticated/MFA sessions must
        # still go to identity verification, with a canonical return path.
        url = canonical_backend_url(super()._login_redirect(
            uid, redirect=canonical_backend_url(redirect)))
        demo_companies_on_login(uid)
        return url

    @http.route([
        '/web', '/odoo', '/odoo/<path:subpath>', '/scoped_app/<path:subpath>',
        '/jakh', '/jakh/<path:subpath>',
    ])
    def web_client(self, s_action=None, **kwargs):
        path = request.httprequest.path
        if path == '/odoo' or path.startswith('/odoo/'):
            # A fixed same-origin path alias; preserve encoded query parameters.
            # The destination then uses the original ensure_db/session checks.
            return request.redirect(canonical_backend_url(request.httprequest.full_path), 303)
        response = super().web_client(s_action=s_action, **kwargs)
        return _sync_bootstrap_language(response)


class JakhRouteManifest(JakhWebManifest):
    def _get_webmanifest(self):
        manifest = super()._get_webmanifest()
        for key in ('scope', 'start_url'):
            manifest[key] = canonical_backend_url(manifest[key])
        for shortcut in manifest.get('shortcuts', []):
            shortcut['url'] = canonical_backend_url(shortcut['url'])
        if manifest.get('share_target'):
            manifest['share_target']['action'] = canonical_backend_url(manifest['share_target']['action'])
        return manifest

    def _get_jakh_service_worker_content(self):
        content = super()._get_service_worker_content()
        replacements = {
            'const cacheName = "jakh-sw-cache-v2";': 'const cacheName = "jakh-sw-cache-v3";',
            'const homepageURL = "/odoo";': 'const homepageURL = "/jakh";',
            'Response.redirect("/odoo?share_target=trigger")': 'Response.redirect("/jakh?share_target=trigger")',
        }
        for old, new in replacements.items():
            if content.count(old) != 1:
                raise ValueError('Backend route service-worker compatibility requires review')
            content = content.replace(old, new)
        # Session extraction and user_logout messages remain native. Renaming
        # their namespaces would break logout and cached-secret protections.
        return content

    @http.route('/jakh/service-worker.js', type='http', auth='public', methods=['GET'], readonly=True)
    def jakh_service_worker(self):
        return request.make_response(self._get_jakh_service_worker_content(), [
            ('Content-Type', 'text/javascript'),
            ('Service-Worker-Allowed', '/jakh'),
            ('Cache-Control', 'no-cache'),
        ])

    @http.route(['/odoo/offline', '/jakh/offline'])
    def offline(self):
        return super().offline()
