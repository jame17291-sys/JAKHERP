"""Excel and CSV export for every internal user, recorded in Business Audit.

Native export keeps its own record rules, field groups and file formats. The
native list routes only hide the button from users without the export
permission; these routes also refuse the request on the server. Each finished
export appends one audit event with the model, the number of records and the
exported columns. Exported values never enter the audit trail.
"""
import json

from werkzeug.datastructures import FileStorage

from odoo import http
from odoo.exceptions import AccessError
from odoo.http import request
from odoo.addons.web.controllers.export import CSVExport, ExcelExport
from odoo.addons.web.controllers.pivot import TableExporter


def check_export_permission(env):
    if not env.user.has_group('base.group_allow_export'):
        raise AccessError(env._('Your access does not include exporting data. Ask an administrator to enable Excel export in Settings.'))


def record_export(env, file_format, model, details):
    """Append the export to Business Audit. The resource is the exported model."""
    if isinstance(model, str) and model in env:
        env['jakh.audit.event']._append(env.company, 'export.' + file_format, env['ir.model']._get(model),
                                        dict(details, model=model))


class _AuditedListExport:
    """Records each finished list export; the routes below refuse it first without the permission."""
    _jakh_format = None

    def base(self, data):
        response = super().base(data)
        params = json.loads(data)
        Model = request.env[params['model']].with_context(**params.get('context', {}))
        count = len(params['ids']) if params['ids'] else Model.search_count(params['domain'])
        record_export(request.env, self._jakh_format, params['model'], {
            'records': count, 'fields': [field['name'] for field in params['fields']], 'source': 'list'})
        return response


class JakhExcelExport(_AuditedListExport, ExcelExport):
    _jakh_format = 'xlsx'

    @http.route()
    def web_export_xlsx(self, data):
        check_export_permission(request.env)
        return super().web_export_xlsx(data)


class JakhCSVExport(_AuditedListExport, CSVExport):
    _jakh_format = 'csv'

    @http.route()
    def web_export_csv(self, data):
        check_export_permission(request.env)
        return super().web_export_csv(data)


class JakhTableExporter(TableExporter):
    def _jakh_records_export(self, rule, args):
        # Read/write: the download appends its Business Audit event.
        return False

    @http.route(readonly=_jakh_records_export)
    def export_xlsx(self, data, **kw):
        check_export_permission(request.env)
        if isinstance(data, FileStorage):
            params = json.load(data)
            data.stream.seek(0)
        else:
            params = json.loads(data)
        response = super().export_xlsx(data, **kw)
        if params:
            record_export(request.env, 'xlsx', params.get('model'), {
                'rows': len(params.get('rows') or ()), 'title': str(params.get('title') or '')[:100], 'source': 'pivot'})
        return response
