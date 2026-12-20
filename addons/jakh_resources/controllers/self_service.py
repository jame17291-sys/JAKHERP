"""HR-14 (HR Phase 2, December 2026): the worker's own HR pages on the phone (/my/hr).

Every route first finds the employee whose phone sign-in is the signed-in portal user and answers 404 otherwise,
before anything is read. Records are read as superuser by the employee's own methods (models/self_service.py) and
reach the templates as plain values only. CSRF protection stays on for the time off form.
"""
from odoo import http
from odoo.exceptions import UserError, ValidationError
from odoo.http import request


def _worker():
    employee = request.env['hr.employee']._jakh_self()
    if not employee:
        raise request.not_found()
    return employee


class WorkerSelfService(http.Controller):

    @http.route('/my/hr', type='http', auth='user', methods=['GET'], readonly=True)
    def home(self, **_kw):
        employee = _worker()
        return request.render('jakh_resources.self_service_home', {
            'worker': {'name': employee.name, 'company': employee.company_id.name},
            'documents': employee._jakh_self_documents(), 'payslips': employee._jakh_self_payslips(limit=6),
            'leaves': employee._jakh_self_leaves(limit=5), 'page_name': 'jakh_hr'})

    @http.route('/my/hr/payslip/<int:slip_id>', type='http', auth='user', methods=['GET'], readonly=True)
    def payslip(self, slip_id, **_kw):
        employee = _worker()
        slip = employee._jakh_self_payslip(slip_id)
        if not slip:
            raise request.not_found()
        return request.render('jakh_resources.self_service_payslip', {
            'worker': {'name': employee.name, 'company': employee.company_id.name}, 'slip': slip,
            'page_name': 'jakh_hr'})

    @http.route('/my/hr/payslips', type='http', auth='user', methods=['GET'], readonly=True)
    def payslips(self, **_kw):
        employee = _worker()
        return request.render('jakh_resources.self_service_payslips', {
            'worker': {'name': employee.name}, 'payslips': employee._jakh_self_payslips(), 'page_name': 'jakh_hr'})

    @http.route('/my/hr/leave', type='http', auth='user', methods=['GET', 'POST'])
    def leave(self, **post):
        employee = _worker()
        error, sent = False, request.params.get('sent') == '1'
        if request.httprequest.method == 'POST':
            try:
                with request.env.cr.savepoint():
                    employee._jakh_self_request_leave(int(post.get('type_id') or 0), post.get('date_from'),
                                                      post.get('date_to'), post.get('reason'))
                return request.redirect('/my/hr/leave?sent=1', code=303)
            except (UserError, ValidationError) as failure:
                error = failure.args[0] if failure.args else str(failure)
        types = [{'id': kind.id, 'name': kind.with_context(lang=request.env.lang).name}
                 for kind in employee._jakh_self_leave_types()]
        return request.render('jakh_resources.self_service_leave', {
            'worker': {'name': employee.name}, 'types': types, 'leaves': employee._jakh_self_leaves(),
            'error': error, 'sent': sent, 'values': post if error else {}, 'page_name': 'jakh_hr'})
