"""Consultant portal: My court, the RFI, submittal and NCR registers, and the Engineer's answers.

The Engineer (reviewer level and up) gives the official RFI answer, codes submittals and verifies
NCR corrections; sub-consultants comment on their own disciplines. Owner-side members read RFIs,
submittals and shared NCRs. Every answer is stored by jakh.client.response._jakh_respond, which
checks the membership again before the register moves.
"""
from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import request

from ..models.parties import CONSULTANT_ROLES
from . import views
from .access import UploadRefused, in_view_as, live_members, member_for, member_of, read_uploads

REGISTERS = {'rfi': ('jakh.rfi', 'jakh_portal.portal_rfis'), 'submittal': ('jakh.submittal', 'jakh_portal.portal_submittals'),
             'ncr': ('jakh.assurance.case', 'jakh_portal.portal_ncrs')}
ROUTE_NAMES = {'rfis': 'rfi', 'submittals': 'submittal', 'ncrs': 'ncr'}


class JakhConsultantPortal(http.Controller):

    def _item(self, model, record_id, tool):
        record = request.env[model].sudo().browse(record_id).exists()
        if not record:
            raise request.not_found()
        member = member_of(record.project_id, tool)
        if not record._jakh_visible_to(member):
            raise request.not_found()
        return record, member

    def _receipt(self, record, member):
        """First opened by the addressed party: an audit event, once per user and item (not a contractual delivery).
        An administrator viewing as a demonstration persona never opens it on the party's behalf."""
        if member.role not in CONSULTANT_ROLES or in_view_as():
            return
        Event = request.env['jakh.audit.event']
        if not Event.sudo().search_count([('operation', '=', 'portal.first_opened'), ('resource_model', '=', record._name),
                                          ('resource_id', '=', record.id), ('actor_id', '=', request.env.uid)]):
            Event._append(record.company_id, 'portal.first_opened', record, {'party_id': member.party_id.id})

    def _answer(self, record, member, url, kind, decision, comment, review_code=False):
        try:
            uploads = read_uploads()
        except UploadRefused:
            return request.redirect(url + '?error=files')
        try:
            request.env['jakh.client.response']._jakh_respond(record, kind, decision, comment, member=member,
                                                              review_code=review_code, uploads=uploads, view_as=in_view_as())
        except AccessError:
            raise request.not_found()
        except UserError:
            return request.redirect(url + '?error=state')
        return request.redirect(url)

    @staticmethod
    def _error(kw):
        return kw.get('error') if kw.get('error') in ('comment', 'files', 'state') else ''

    # ------------------------------------------------------------------ my court and registers

    @http.route('/my/jakh/court', type='http', auth='user', website=True)
    def jakh_court(self, project=None, overdue=None, **kw):
        members = live_members().filtered(lambda member: member.role in CONSULTANT_ROLES)
        rows = []
        for member in members:
            rows += views.court_rows(request.env, member)
        projects = sorted({(member.project_id.id, member.project_id.name or '') for member in members}, key=lambda row: row[1])
        if project and str(project).isdigit():
            rows = [row for row in rows if row['project_id'] == int(project)]
        if overdue:
            rows = [row for row in rows if row['days_late']]
        counts = {'rfi': 0, 'submittal': 0, 'ncr': 0, 'inspection': 0}
        for row in rows:
            counts[row['type']] += 1
        return request.render('jakh_portal.portal_court', {
            'page_name': 'jakh_court', 'rows': rows, 'counts': counts, 'projects': projects,
            'summary': views.court_summary(request.env, counts, ('rfi', 'submittal', 'ncr', 'inspection')),
            'project': int(project) if project and str(project).isdigit() else 0, 'overdue': bool(overdue)})

    @http.route('/my/jakh/projects/<int:project_id>/<string:register>', type='http', auth='user', website=True)
    def jakh_register(self, project_id, register, **kw):
        tool = ROUTE_NAMES.get(register)
        if not tool:
            raise request.not_found()
        project, member = member_for(project_id, tool)
        model, template = REGISTERS[tool]
        items = views.visible_items(request.env, member, model)
        builder = {'rfi': views.rfi_rows, 'submittal': views.submittal_rows, 'ncr': views.ncr_rows}[tool]
        return request.render(template, {'page_name': 'jakh_register', 'header': views.header(request.env, member),
                                         'tabs': views.tabs(request.env, member, tool), 'rows': builder(request.env, items)})

    # ------------------------------------------------------------------ RFIs

    @http.route('/my/jakh/rfis/<int:rfi_id>', type='http', auth='user', website=True)
    def jakh_rfi(self, rfi_id, **kw):
        rfi, member = self._item('jakh.rfi', rfi_id, 'rfi')
        self._receipt(rfi, member)
        return request.render('jakh_portal.portal_rfi', {'page_name': 'jakh_rfi', 'view': views.rfi_view(request.env, member, rfi),
                                                         'error': self._error(kw)})

    @http.route('/my/jakh/rfis/<int:rfi_id>/answer', type='http', auth='user', methods=['POST'], website=False)
    def jakh_rfi_answer(self, rfi_id, comment=None, **kw):
        rfi, member = self._item('jakh.rfi', rfi_id, 'rfi')
        if not views.rfi_view(request.env, member, rfi)['can_answer']:
            raise request.not_found()
        if not (comment or '').strip():
            return request.redirect('/my/jakh/rfis/%s?error=comment' % rfi.id)
        return self._answer(rfi, member, '/my/jakh/rfis/%s' % rfi.id, 'answer', 'answered', comment)

    @http.route('/my/jakh/rfis/<int:rfi_id>/comment', type='http', auth='user', methods=['POST'], website=False)
    def jakh_rfi_comment(self, rfi_id, comment=None, **kw):
        rfi, member = self._item('jakh.rfi', rfi_id, 'rfi')
        if not views.rfi_view(request.env, member, rfi)['can_comment']:
            raise request.not_found()
        if not (comment or '').strip():
            return request.redirect('/my/jakh/rfis/%s?error=comment' % rfi.id)
        return self._answer(rfi, member, '/my/jakh/rfis/%s' % rfi.id, 'comment', 'commented', comment)

    # ------------------------------------------------------------------ submittals

    @http.route('/my/jakh/submittals/<int:submittal_id>', type='http', auth='user', website=True)
    def jakh_submittal(self, submittal_id, **kw):
        submittal, member = self._item('jakh.submittal', submittal_id, 'submittal')
        self._receipt(submittal, member)
        return request.render('jakh_portal.portal_submittal', {
            'page_name': 'jakh_submittal', 'view': views.submittal_view(request.env, member, submittal), 'error': self._error(kw)})

    @http.route('/my/jakh/submittals/<int:submittal_id>/review', type='http', auth='user', methods=['POST'], website=False)
    def jakh_submittal_review(self, submittal_id, code=None, comment=None, **kw):
        submittal, member = self._item('jakh.submittal', submittal_id, 'submittal')
        view = views.submittal_view(request.env, member, submittal)
        if not view['can_review'] or code not in [row['key'] for row in view['codes']]:
            raise request.not_found()
        if code in ('B', 'C', 'D') and not (comment or '').strip():
            return request.redirect('/my/jakh/submittals/%s?error=comment' % submittal.id)
        return self._answer(submittal, member, '/my/jakh/submittals/%s' % submittal.id, 'review', 'coded', comment, code)

    @http.route('/my/jakh/submittals/<int:submittal_id>/comment', type='http', auth='user', methods=['POST'], website=False)
    def jakh_submittal_comment(self, submittal_id, comment=None, **kw):
        submittal, member = self._item('jakh.submittal', submittal_id, 'submittal')
        if not views.submittal_view(request.env, member, submittal)['can_comment']:
            raise request.not_found()
        if not (comment or '').strip():
            return request.redirect('/my/jakh/submittals/%s?error=comment' % submittal.id)
        return self._answer(submittal, member, '/my/jakh/submittals/%s' % submittal.id, 'comment', 'commented', comment)

    # ------------------------------------------------------------------ NCRs

    @http.route('/my/jakh/ncrs/<int:case_id>', type='http', auth='user', website=True)
    def jakh_ncr(self, case_id, **kw):
        case, member = self._item('jakh.assurance.case', case_id, 'ncr')
        self._receipt(case, member)
        return request.render('jakh_portal.portal_ncr', {'page_name': 'jakh_ncr', 'view': views.ncr_view(request.env, member, case),
                                                         'error': self._error(kw)})

    @http.route('/my/jakh/ncrs/<int:case_id>/verify', type='http', auth='user', methods=['POST'], website=False)
    def jakh_ncr_verify(self, case_id, decision=None, comment=None, **kw):
        case, member = self._item('jakh.assurance.case', case_id, 'ncr')
        if not views.ncr_view(request.env, member, case)['can_verify'] or decision not in ('verified', 'not_accepted'):
            raise request.not_found()
        if decision == 'not_accepted' and not (comment or '').strip():
            return request.redirect('/my/jakh/ncrs/%s?error=comment' % case.id)
        return self._answer(case, member, '/my/jakh/ncrs/%s' % case.id, 'verification', decision, comment)

    @http.route('/my/jakh/ncrs/<int:case_id>/comment', type='http', auth='user', methods=['POST'], website=False)
    def jakh_ncr_comment(self, case_id, comment=None, **kw):
        case, member = self._item('jakh.assurance.case', case_id, 'ncr')
        if not views.ncr_view(request.env, member, case)['can_comment']:
            raise request.not_found()
        if not (comment or '').strip():
            return request.redirect('/my/jakh/ncrs/%s?error=comment' % case.id)
        return self._answer(case, member, '/my/jakh/ncrs/%s' % case.id, 'comment', 'commented', comment)
