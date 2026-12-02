import json

from odoo.addons.web.controllers.report import ReportController
from odoo.http import request, route
from odoo.http.stream import content_disposition

from ..models.construction_forms import REPORTS


class ConstructionFormsController(ReportController):

    @route('/report/pdf/' + REPORTS['mar'] + '/<int:docid>',
           type='http', auth='user', website=True, readonly=True)
    def material_approval_pdf(self, docid, **data):
        record = self._report_record('jakh.submittal', docid, data)
        record._check_mar_printable()
        return self._pdf_attachment('mar', record, record._mar_pdf_name(), data)

    @route('/report/pdf/' + REPORTS['mir'] + '/<int:docid>',
           type='http', auth='user', website=True, readonly=True)
    def material_inspection_pdf(self, docid, **data):
        return self._inspection_attachment('mir', docid, data)

    @route('/report/pdf/' + REPORTS['wir'] + '/<int:docid>',
           type='http', auth='user', website=True, readonly=True)
    def work_inspection_pdf(self, docid, **data):
        return self._inspection_attachment('wir', docid, data)

    def _inspection_attachment(self, form, docid, data):
        record = self._report_record('jakh.assurance.case', docid, data)
        record._check_inspection_printable(form)
        return self._pdf_attachment(form, record, record._inspection_request_number(form), data)

    def _report_record(self, model, docid, data):
        context = json.loads(data.get('context') or '{}')
        return request.env[model].with_context(**context).browse(docid)

    def _pdf_attachment(self, form, record, filename, data):
        response = self.report_routes(REPORTS[form], str(record.id), converter='pdf', **data)
        response.headers['Content-Disposition'] = content_disposition(filename + '.pdf')
        return response
