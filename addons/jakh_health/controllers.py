from odoo import http
from odoo.http import request


class HealthExport(http.Controller):
    @http.route('/jakh/health/<int:run_id>.xlsx', type='http', auth='user', methods=['GET'], readonly=True)
    def download(self, run_id):
        run = request.env['jakh.health.run'].browse(run_id).exists()
        if not run:
            return request.not_found()
        return request.make_response(run._xlsx(), headers=[
            ('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
            ('Content-Disposition', 'attachment; filename="health-%d.xlsx"' % run_id),
            ('Cache-Control', 'private, no-store')])
