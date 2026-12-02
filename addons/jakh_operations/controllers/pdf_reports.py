import json

from odoo.addons.web.controllers.report import ReportController
from odoo.http import request, route
from odoo.http.stream import content_disposition
from odoo.tools.safe_eval import safe_eval, time


class JakhPdfReports(ReportController):

    @route('/report/pdf/<string:reportname>/<string:docids>',
           type='http', auth='user', methods=['GET'], website=True, readonly=True)
    def jakh_pdf_download(self, reportname, docids, **data):
        reports = request.env['ir.actions.report']
        response = self.report_routes(reportname, docids, converter='pdf', **data)
        if reportname not in reports._jakh_governed_reports() or response.mimetype != 'application/pdf':
            return response

        report = reports._get_report_from_name(reportname)
        ids = [int(docid) for docid in docids.split(',') if docid.isdigit()]
        filename = report.name
        if len(ids) == 1 and report.print_report_name:
            context = json.loads(data.get('context') or '{}')
            records = request.env[report.model].with_context(**context).browse(ids)
            records.check_access('read')
            filename = safe_eval(report.print_report_name, {'object': records, 'time': time}) or filename
        response.headers['Content-Disposition'] = content_disposition(filename + '.pdf')
        return response
