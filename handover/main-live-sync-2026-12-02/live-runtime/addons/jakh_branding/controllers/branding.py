from jakh_erp import http
from jakh_erp.http import request
from jakh_erp.http.stream import Stream
from jakh_erp.addons.web.controllers.webmanifest import WebManifest

from ..brand_assets import icon_png
from .demo import demo_available
from .training import MEDIA_TYPES, media_path
from .training_library import course, library


class JakhBranding(http.Controller):
    @http.route('/jakh/brand/icon/<int:size>.png', type='http', auth='public', methods=['GET'], readonly=True)
    def brand_icon(self, size, **kwargs):
        if size not in (32, 180, 192, 512):
            raise request.not_found()
        return request.make_response(icon_png(size), headers=[
            ('Content-Type', 'image/png'), ('Cache-Control', 'public, max-age=86400'),
            ('X-Content-Type-Options', 'nosniff')])

    @http.route('/jakh/help', type='http', auth='user', methods=['GET'], readonly=True)
    def help_page(self):
        response = request.render('jakh_branding.help_page', {
            'demo_available': demo_available(request.env, request.httprequest.cookies.get('cids')),
            'training_access': request.env.user._is_internal(),
            'training_ar': (request.env.user.lang or '').startswith('ar'),
        })
        response.headers['Cache-Control'] = 'no-store'
        return response

    @http.route('/jakh/help/training', type='http', auth='user', methods=['GET'], readonly=True)
    def training_library(self, topic='', q='', page='1', **kwargs):
        if not request.env.user._is_internal():
            raise request.not_found()
        arabic = (request.env.user.lang or '').startswith('ar')
        page = int(page) if isinstance(page, str) and page.isascii() and page.isdigit() and len(page) < 6 else 1
        context = library(arabic, topic, q.strip()[:100], page)
        if context is None:
            raise request.not_found()
        response = request.render('jakh_branding.training_library', context)
        response.headers['Cache-Control'] = 'private, no-store'
        return response

    @http.route('/jakh/help/training/course/<string:slug>', type='http', auth='user',
                methods=['GET'], readonly=True)
    def training_course(self, slug, lesson='', **kwargs):
        if not request.env.user._is_internal():
            raise request.not_found()
        arabic = (request.env.user.lang or '').startswith('ar')
        context = course(arabic, slug, lesson)
        if context is None:
            raise request.not_found()
        response = request.render('jakh_branding.training_course', context)
        response.headers['Cache-Control'] = 'private, no-store'
        return response

    @http.route('/jakh/help/training/media/<string:lesson>/<string:asset>',
                type='http', auth='user', methods=['GET'], readonly=True)
    def training_media(self, lesson, asset):
        if not request.env.user._is_internal():
            raise request.not_found()
        path = media_path(lesson, asset)
        if path is None:
            raise request.not_found()
        stream = Stream(type='path', path=str(path), mimetype=MEDIA_TYPES[asset],
                        download_name=asset, public=False)
        response = stream.get_response()
        response.headers['Cache-Control'] = 'private, no-store'
        return response


class JakhWebManifest(WebManifest):
    def _get_webmanifest(self):
        result = super()._get_webmanifest()
        result.update(name='JAKH ERP', short_name='JAKH', theme_color='#172e39', background_color='#f6f8f7')
        result['icons'] = [
            {'src': f'/jakh/brand/icon/{size}.png?v=2', 'sizes': f'{size}x{size}', 'type': 'image/png', 'purpose': 'any maskable'}
            for size in (192, 512)]
        return result

    def _get_service_worker_content(self):
        # Version the generated shell cache without modifying upstream source or
        # its session/logout protections. An older cached offline page must not
        # retain a previous product identity after an application update.
        body = super()._get_service_worker_content()
        marker = 'const cacheName = "odoo-sw-cache";'
        if body.count(marker) != 1:
            raise ValueError('Service-worker compatibility requires review for this build')
        return body.replace(marker, 'const cacheName = "jakh-sw-cache-v2";')

    @http.route()
    def offline(self):
        return request.render('web.webclient_offline', {})
