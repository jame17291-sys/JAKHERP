"""Account-scoped transmittal delivery and downloads."""

from jakh_erp import http
from jakh_erp.exceptions import AccessError
from jakh_erp.http import request

from .access import in_view_as


class JakhTransmittalPortal(http.Controller):

    def _delivery(self, transmittal_id):
        record = request.env['jakh.project.correspondence'].sudo().browse(transmittal_id).exists()
        if not record or record.kind != 'transmittal' or not record.published_at:
            raise request.not_found()
        member = request.env['jakh.project.party.member']._jakh_live(project=record.project_id)
        if len(member) != 1 or member.party_id not in record.recipient_ids | record.cc_party_ids:
            raise request.not_found()
        return record, member

    @http.route('/my/jakh/transmittals', type='http', auth='user', website=True)
    def transmittals(self, **kw):
        parties = request.env['jakh.project.party.member']._jakh_live().party_id
        records = request.env['jakh.project.correspondence'].sudo().search([
            ('kind', '=', 'transmittal'), ('published_at', '!=', False), '|',
            ('recipient_ids', 'in', parties.ids), ('cc_party_ids', 'in', parties.ids),
        ], order='published_at desc, id desc')
        return request.render('jakh_portal.portal_transmittals', {'deliveries': records})

    @http.route('/my/jakh/transmittals/<int:transmittal_id>', type='http', auth='user', website=True)
    def transmittal(self, transmittal_id, **kw):
        record, member = self._delivery(transmittal_id)
        acknowledgement = record.acknowledgement_ids.filtered(lambda row: row.party_id == member.party_id)
        return request.render('jakh_portal.portal_transmittal', {
            'delivery': record, 'addressed': member.party_id in record.recipient_ids,
            'acknowledgement': acknowledgement,
            'can_acknowledge': (not acknowledgement and not in_view_as() and member.party_id in record.recipient_ids
                                and member._jakh_level() in ('reviewer', 'signatory')),
        })

    @http.route('/my/jakh/transmittals/<int:transmittal_id>/file/<int:file_id>',
                type='http', auth='user', methods=['GET'])
    def transmittal_file(self, transmittal_id, file_id, **kw):
        record, _member = self._delivery(transmittal_id)
        attachment = record.portal_file_ids.filtered(lambda item: item.id == file_id)
        if not attachment or attachment.type != 'binary' or attachment.public or attachment.url:
            raise request.not_found()
        response = attachment._to_http_stream().get_response(as_attachment=True)
        response.headers['Cache-Control'] = 'private, no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    @http.route('/my/jakh/transmittals/<int:transmittal_id>/acknowledge',
                type='http', auth='user', methods=['POST'], csrf=True)
    def acknowledge_transmittal(self, transmittal_id, **kw):
        record, _member = self._delivery(transmittal_id)
        if in_view_as():
            raise request.not_found()
        try:
            record._acknowledge_transmittal()
        except AccessError:
            raise request.not_found() from None
        return request.redirect(f'/my/jakh/transmittals/{record.id}')
