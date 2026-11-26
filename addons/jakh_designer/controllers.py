from odoo.http import Controller, request, route
from odoo.http.stream import content_disposition


class DesignerPdf(Controller):

    @route('/jakh/designer/pdf/<int:report_id>', type='http', auth='user',
           methods=['GET'], readonly=False)
    def download_report(self, report_id):
        definition = request.env['jakh.designer.report']._get_definition(report_id)
        pdf, kind = request.env['ir.actions.report']._render_qweb_pdf(
            'jakh_designer.action_designer_report', definition.ids,
        )
        if kind != 'pdf':
            raise request.not_found()
        name = definition.name.replace('/', '-').replace('\\', '-')
        return request.make_response(pdf, [
            ('Content-Type', 'application/pdf'),
            ('Content-Disposition', content_disposition(name + '.pdf')),
            ('Cache-Control', 'no-store'),
        ])
