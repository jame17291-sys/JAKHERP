"""The drawing itself on the workshop screen (2 January 2027). Operators saw only its number.

An operator has no right to the document register and gets none here. The server checks that they may open the operation, and then
hands out only the files of the drawing revision that this batch was released with.
"""
from odoo import _, api, http, models
from odoo.exceptions import AccessError, UserError
from odoo.http import request

PICTURES = ('image/png', 'image/jpeg', 'image/webp', 'image/gif')


class DrawnRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    def _drawing_files(self):
        """The files of the released revision. The caller has checked who asks."""
        return self.sudo().revision_id.attachment_ids.filtered(lambda file: file.type == 'binary').sorted('id')

    def _drawing_notice(self):
        """Why this drawing must not be used now, or nothing."""
        batch = self.sudo()
        if batch.recalled:
            return _('This batch is on quality hold. Do not go on.')
        if batch.state == 'change':
            return _('The office is changing this drawing. Ask before you go on.')
        try:
            batch._drawing()
        except UserError:
            return _('The office has a newer revision of this drawing. Ask before you go on.')
        return ''


class DrawingScreen(models.AbstractModel):
    _inherit = 'jakh.workshop.screen'

    @api.model
    def get_details(self, work_id):
        details = super().get_details(work_id)
        batch = self._find(work_id).sudo().production_id._fabrication_releases()[:1]
        files = batch._drawing_files()
        return dict(details, drawing_notice=batch._drawing_notice() if files else '', drawing_files=[{
            'id': file.id, 'name': file.name, 'url': '/jakh/workshop/drawing/%s/%s' % (work_id, file.id),
            'kind': 'pdf' if file.mimetype == 'application/pdf' else 'picture' if file.mimetype in PICTURES else 'file'} for file in files])


class Drawing(http.Controller):
    @http.route('/jakh/workshop/drawing/<int:work_id>/<int:file_id>', type='http', auth='user', methods=['GET'], readonly=True)
    def drawing(self, work_id, file_id, **_params):
        try:
            work = request.env['jakh.workshop.screen']._find(work_id)
        except (AccessError, UserError):
            return request.not_found()
        file = work.sudo().production_id._fabrication_releases()[:1]._drawing_files().filtered(lambda row: row.id == file_id)
        if not file:
            return request.not_found()
        stream = request.env['ir.binary'].sudo()._get_stream_from(file, 'raw')
        # Only a PDF or a plain picture opens in the browser. Anything else, such as an SVG or a CAD file, is saved.
        return stream.get_response(as_attachment=file.mimetype not in ('application/pdf', *PICTURES))
