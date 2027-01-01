"""Downloads that need a check before the bytes leave: 3D shapes, machine files and the certificate pack."""
from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from odoo.http.stream import content_disposition


class Steel(http.Controller):
    @http.route('/jakh/steel/model/<int:list_id>', type='http', auth='user', methods=['GET'], readonly=True)
    def model(self, list_id, **_params):
        """The packed shapes of one parts list, as the browser unpacks them."""
        source = request.env['jakh.steel.list'].browse(list_id).exists()
        if not source or not source.has_access('read') or not source.has_model:
            return request.not_found()
        return request.make_response(source.sudo().shapes.content, headers=[
            ('Content-Type', 'application/json'), ('Content-Encoding', 'gzip'), ('Cache-Control', 'private, no-cache'), ('X-Content-Type-Options', 'nosniff')])

    @http.route('/jakh/steel/machine-files', type='http', auth='user', methods=['GET'])
    def machine_files(self, ids='', **_params):
        keys = [int(key) for key in ids.split(',') if key.isdigit()][:5000]
        files = request.env['jakh.steel.machine.file'].browse(keys).exists()
        try:
            files._hand_out()
        except (AccessError, UserError):
            return request.not_found()
        if len(files) == 1:
            name, body, kind = files.filename, files.content.content, 'application/octet-stream'
        else:
            name, body, kind = '%s.zip' % (files.list_id[:1].name or 'files').replace('/', '-'), files._pack(), 'application/zip'
        return self._download(name, body, kind)

    @http.route('/jakh/steel/certificates/<int:release_id>', type='http', auth='user', methods=['GET'])
    def certificates(self, release_id, **_params):
        batch = request.env['jakh.fabrication.release'].browse(release_id).exists()
        if not batch or not batch.has_access('read') or not batch.certificate_count:
            return request.not_found()
        return self._download('%s.pdf' % (batch.mark or batch.id), batch._certificate_pdf(), 'application/pdf')

    def _download(self, name, body, kind):
        return request.make_response(body, headers=[('Content-Type', kind), ('Content-Length', len(body)), ('Content-Disposition', content_disposition(name)),
                                                    ('X-Content-Type-Options', 'nosniff'), ('Cache-Control', 'private, no-store')])
