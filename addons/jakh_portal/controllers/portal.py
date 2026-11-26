"""Owner (client) and subcontractor portal pages, home counters and safe file downloads.

Client and consultant routes resolve a live project membership first (access.py) and answer 404
for anything else; their templates receive read models only (views.py). The subcontractor pages
still follow the purchase order's company, as before. CSRF protection stays on for every form.
"""
import math

from odoo import fields, http
from odoo.http import request
from odoo.http.stream import content_disposition
from odoo.addons.portal.controllers.portal import CustomerPortal

from ..models.parties import CONSULTANT_ROLES
from ..models.portal import portal_partner
from . import views
from .access import (CERTIFICATE_STATES, FILE_TYPES, PHOTO_TYPES, VARIATION_STATES, in_view_as, live_members,
                     member_for, member_of)

from ..models.external_scope import order_project, supplier_orders
from .access import read_uploads, UploadRefused
ERRORS = ('comment', 'files', 'values', 'state')


def secure_headers(mimetype):
    return [('Content-Type', mimetype), ('Cache-Control', 'private, no-store'),
            ('X-Content-Type-Options', 'nosniff'), ('Content-Security-Policy', "default-src 'none'")]


class JakhPortal(CustomerPortal):

    # ------------------------------------------------------------------ ownership

    def _partner(self):
        return portal_partner(request.env)

    def _subcontract(self, agreement_id, level='viewer'):
        """The agreement and the user's live Subcontractor membership on its project at ``level``, or 404.

        A viewer reads the subcontract; only a reviewer (or approved signatory) submits payment
        applications, as the Give portal access preview tells staff ("Reads only: cannot answer")."""
        agreement = request.env['jakh.subcontract.finance.agreement'].sudo().browse(agreement_id).exists()
        if not agreement or agreement.purchase_order_id not in supplier_orders(request.env, tool='subcontract'):
            raise request.not_found()
        member = live_members(order_project(agreement.purchase_order_id)).filtered(
            lambda row: row._jakh_can('subcontract', level))[:1]
        if not member:
            raise request.not_found()
        return agreement, member

    def _member_projects(self):
        return live_members().filtered(lambda m: m._jakh_can('overview')).project_id

    @staticmethod
    def _error(kw):
        return kw.get('error') if kw.get('error') in ERRORS else ''

    # ------------------------------------------------------------------ portal home

    def _prepare_portal_counter_values(self, counter):
        if counter == 'jakh_project_count':
            return 'project.project', [('id', 'in', self._member_projects().ids)], 'sudo'
        if counter == 'jakh_subcontract_count':
            return 'jakh.subcontract.finance.agreement', [('purchase_order_id', 'in', supplier_orders(request.env, tool='subcontract').ids)], 'sudo'
        if counter == 'jakh_court_count':
            consultants = live_members().filtered(lambda member: member.role in CONSULTANT_ROLES)
            return 'jakh.project.party.member', [('id', 'in', consultants.ids)], 'sudo'
        return super()._prepare_portal_counter_values(counter)

    # ------------------------------------------------------------------ projects

    @http.route('/my/jakh/projects', type='http', auth='user', website=True)
    def jakh_projects(self, **kw):
        return request.render('jakh_portal.portal_projects', {'page_name': 'jakh_projects',
                                                              'projects': views.project_rows(request.env, live_members().filtered(lambda m: m._jakh_can('overview')))})

    @http.route('/my/jakh/projects/<int:project_id>', type='http', auth='user', website=True)
    def jakh_project(self, project_id, **kw):
        project, member = member_for(project_id, 'overview')
        env = request.env
        if member.role in CONSULTANT_ROLES:
            values = views.consultant_overview(env, member)
        else:
            values = views.owner_overview(env, member)
        return request.render('jakh_portal.portal_project', {'page_name': 'jakh_project', 'view': values})

    @http.route('/my/jakh/projects/<int:project_id>/photos', type='http', auth='user', website=True)
    def jakh_photos(self, project_id, month=None, page=1, **kw):
        project, member = member_for(project_id, 'photos')
        try:
            page = max(int(page), 1)
        except (TypeError, ValueError):
            page = 1
        if month and (len(month) != 7 or month[4] != '-' or not (month[:4] + month[5:]).isdigit()):
            month = None
        size = views.PHOTOS_PER_PAGE
        photos, total, months = views.photo_rows(request.env, project, month=month, limit=size, offset=(page - 1) * size)
        return request.render('jakh_portal.portal_photos', {
            'page_name': 'jakh_photos', 'header': views.header(request.env, member),
            'tabs': views.tabs(request.env, member, 'photos'), 'photos': photos, 'months': months, 'month': month or '',
            'page': page, 'pages': max(1, math.ceil(total / size))})

    @http.route('/my/jakh/photo/<int:attachment_id>', type='http', auth='user', website=False)
    def jakh_photo(self, attachment_id, **kw):
        photo = request.env['ir.attachment'].sudo().browse(attachment_id).exists()
        diary = request.env['jakh.site.diary'].sudo().browse(photo.res_id if photo.res_model == 'jakh.site.diary' else 0).exists()
        if (not diary or photo not in diary.photo_ids or diary.state != 'approved' or not diary.share_with_client
                or photo.mimetype not in PHOTO_TYPES):
            raise request.not_found()
        member_of(diary.project_id, 'photos')
        return request.make_response(photo.raw.content, secure_headers(photo.mimetype))

    # ------------------------------------------------------------------ certificates and variations

    def _certificate(self, certificate_id, level='viewer'):
        certificate = request.env['jakh.payment.certificate'].sudo().browse(certificate_id).exists()
        if not certificate or certificate.state not in CERTIFICATE_STATES:
            raise request.not_found()
        member = member_of(certificate.contract_id.project_id, 'money', level)
        if certificate.contract_id not in views.contracts_of(member):
            raise request.not_found()
        return certificate, member

    def _variation(self, variation_id, level='viewer'):
        variation = request.env['jakh.project.variation'].sudo().browse(variation_id).exists()
        if not variation or variation.variation_type != 'owner' or variation.state not in VARIATION_STATES:
            raise request.not_found()
        member = member_of(variation.project_id, 'money', level)
        if variation.contract_id not in views.contracts_of(member):
            raise request.not_found()
        return variation, member

    @http.route('/my/jakh/certificates/<int:certificate_id>', type='http', auth='user', website=True)
    def jakh_certificate(self, certificate_id, **kw):
        certificate, member = self._certificate(certificate_id)
        return request.render('jakh_portal.portal_certificate', {
            'page_name': 'jakh_certificate', 'view': views.certificate_view(request.env, member, certificate),
            'header': views.header(request.env, member), 'tabs': views.tabs(request.env, member, 'overview'),
            'error': self._error(kw)})

    @http.route('/my/jakh/certificates/<int:certificate_id>/respond', type='http', auth='user', methods=['POST'], website=False)
    def jakh_certificate_respond(self, certificate_id, decision=None, comment=None, **kw):
        certificate, member = self._certificate(certificate_id, 'reviewer')
        if decision not in ('acknowledged', 'disputed') or not views.certificate_view(request.env, member, certificate)['can_respond']:
            raise request.not_found()
        if decision == 'disputed' and not (comment or '').strip():
            return request.redirect('/my/jakh/certificates/%s?error=comment' % certificate.id)
        request.env['jakh.client.response']._jakh_respond(certificate, 'decision', decision, comment, member=member,
                                                          view_as=in_view_as())
        return request.redirect('/my/jakh/certificates/%s' % certificate.id)

    @http.route('/my/jakh/certificates/<int:certificate_id>/pdf', type='http', auth='user', website=False)
    def jakh_certificate_pdf(self, certificate_id, **kw):
        certificate, member = self._certificate(certificate_id)
        if not member._jakh_amounts():
            raise request.not_found()
        # Always a real PDF (Odoo would return HTML in test mode without force_report_rendering).
        pdf, _kind = request.env['ir.actions.report'].sudo().with_context(
            lang=request.env.user.lang, force_report_rendering=True)._render_qweb_pdf(
            'jakh_portal.report_client_certificate', certificate.ids)
        filename = (certificate.name or 'Payment certificate').replace('/', '-').replace('\\', '-')
        return request.make_response(pdf, [('Content-Type', 'application/pdf'), ('Content-Length', len(pdf)),
                                           ('Content-Disposition', content_disposition(filename + '.pdf'))])

    @http.route('/my/jakh/variations/<int:variation_id>', type='http', auth='user', website=True)
    def jakh_variation(self, variation_id, **kw):
        variation, member = self._variation(variation_id)
        return request.render('jakh_portal.portal_variation', {
            'page_name': 'jakh_variation', 'view': views.variation_view(request.env, member, variation),
            'header': views.header(request.env, member), 'tabs': views.tabs(request.env, member, 'overview'),
            'error': self._error(kw)})

    @http.route('/my/jakh/variations/<int:variation_id>/respond', type='http', auth='user', methods=['POST'], website=False)
    def jakh_variation_respond(self, variation_id, decision=None, comment=None, **kw):
        variation, member = self._variation(variation_id, 'reviewer')
        if decision not in ('approved', 'rejected') or not views.variation_view(request.env, member, variation)['can_respond']:
            raise request.not_found()
        if decision == 'rejected' and not (comment or '').strip():
            return request.redirect('/my/jakh/variations/%s?error=comment' % variation.id)
        request.env['jakh.client.response']._jakh_respond(variation, 'decision', decision, comment, member=member,
                                                          view_as=in_view_as())
        return request.redirect('/my/jakh/variations/%s' % variation.id)

    # ------------------------------------------------------------------ files

    def _file_visible(self, attachment):
        """A file is served only when it belongs to something the user's membership shows."""
        env = request.env
        if attachment.res_model == 'jakh.supplier.submission':
            response = env['jakh.supplier.submission'].sudo().browse(attachment.res_id).exists()
            return bool(response and attachment in response.attachment_ids and response.order_id in supplier_orders(env))
        if attachment.res_model == 'jakh.assurance.case':
            case = env['jakh.assurance.case'].sudo().browse(attachment.res_id).exists()
            if case and case.portal_inspection_party_id and attachment in case.portal_inspection_file_ids:
                return bool(case._portal_inspection_member(env.user))
        if attachment.res_model == 'jakh.client.response':
            response = env['jakh.client.response'].sudo().browse(attachment.res_id).exists()
            target = response and response._target()
            if not target or attachment not in (response.attachment_ids | response.letter_id):
                return False
            tool = {'jakh.rfi': 'rfi', 'jakh.submittal': 'submittal', 'jakh.assurance.case': 'inspection' if response.kind == 'inspection' else 'ncr'}.get(target._name)
            members = live_members(target._jakh_project()).filtered(lambda member: tool and member._jakh_can(tool))
            return any((target._portal_inspection_member(env.user) if response.kind == 'inspection' else target._jakh_visible_to(member)) and views.response_rows(env, response, member) for member in members)
        if attachment.res_model == 'jakh.document.revision':
            revision = env['jakh.document.revision'].sudo().browse(attachment.res_id).exists()
            if not revision or attachment not in views.revision_files(env, revision):
                return False
            submittals = env['jakh.submittal'].sudo().search([('document_revision_id', '=', revision.id),
                                                              ('state', 'not in', ('draft', 'void'))])
            return any(submittal._jakh_visible_to(member) for submittal in submittals
                       for member in live_members(submittal.project_id).filtered(lambda row: row._jakh_can('submittal')))
        if attachment.res_model == 'jakh.assurance.case':
            case = env['jakh.assurance.case'].sudo().browse(attachment.res_id).exists()
            if not case or attachment not in views.ncr_files(env, case):
                return False
            return any(case._jakh_visible_to(member)
                       for member in live_members(case.project_id).filtered(lambda row: row._jakh_can('ncr')))
        rfis = env['jakh.rfi'].sudo().search([('attachment_ids', 'in', attachment.id), ('state', 'not in', ('draft', 'void'))])
        return any(rfi._jakh_visible_to(member) for rfi in rfis
                   for member in live_members(rfi.project_id).filtered(lambda row: row._jakh_can('rfi')))

    @http.route('/my/jakh/files/<int:attachment_id>', type='http', auth='user', website=False)
    def jakh_file(self, attachment_id, **kw):
        attachment = request.env['ir.attachment'].sudo().browse(attachment_id).exists()
        if not attachment or attachment.mimetype not in FILE_TYPES or not self._file_visible(attachment):
            raise request.not_found()
        headers = secure_headers(attachment.mimetype)
        if attachment.mimetype == 'application/pdf':
            # RFC 6266 filename*: an Arabic file name downloads as written, not as a hidden ".pdf".
            headers.append(('Content-Disposition', content_disposition(attachment.name or 'document.pdf')))
        return request.make_response(attachment.raw.content, headers)

    # ------------------------------------------------------------------ subcontractor

    @http.route('/my/jakh/subcontracts', type='http', auth='user', website=True)
    def jakh_subcontracts(self, **kw):
        agreements = request.env['jakh.subcontract.finance.agreement'].sudo().search(
            [('purchase_order_id', 'in', supplier_orders(request.env, tool='subcontract').ids)], order='id desc')
        return request.render('jakh_portal.portal_subcontracts', {'page_name': 'jakh_subcontracts', 'agreements': agreements})

    @http.route('/my/jakh/subcontracts/<int:agreement_id>', type='http', auth='user', website=True)
    def jakh_subcontract(self, agreement_id, **kw):
        agreement, member = self._subcontract(agreement_id)
        lines = agreement.purchase_order_id.order_line.filtered(lambda line: not line.display_type)
        entries = request.env['jakh.subcontract.service.entry'].sudo().search(
            [('purchase_line_id', 'in', lines.ids)], order='service_date desc, id desc')
        certificates = request.env['jakh.subcontract.payment.certificate'].sudo().search(
            [('agreement_id', '=', agreement.id)], order='date desc, id desc')
        applications = request.env['jakh.subcontract.application'].sudo().search([('agreement_id', '=', agreement.id)])
        accepted = {line.id: sum(entries.filtered(lambda entry: entry.purchase_line_id == line and entry.state == 'approved').mapped('quantity'))
                    for line in lines}
        return request.render('jakh_portal.portal_subcontract', {
            'page_name': 'jakh_subcontract', 'agreement': agreement, 'lines': lines, 'accepted': accepted,
            'entries': entries, 'certificates': certificates, 'applications': applications,
            'can_apply': agreement.state == 'active' and member._jakh_can('subcontract', 'reviewer'),
            'error': self._error(kw), 'today': fields.Date.context_today(request.env.user)})

    @http.route('/my/jakh/subcontracts/<int:agreement_id>/apply', type='http', auth='user', methods=['POST'], website=False)
    def jakh_subcontract_apply(self, agreement_id, period_start=None, period_end=None, comment=None, **kw):
        agreement, _member = self._subcontract(agreement_id, 'reviewer')
        if agreement.state != 'active':
            raise request.not_found()
        lines = agreement.purchase_order_id.order_line.filtered(lambda line: not line.display_type)
        claims = []
        try:
            start, end = fields.Date.to_date(period_start), fields.Date.to_date(period_end)
            for line in lines:
                quantity = float(kw.get('qty_%s' % line.id) or 0)
                if not math.isfinite(quantity) or quantity < 0 or quantity > line.product_qty:
                    raise ValueError
                if quantity:
                    claims.append((line, quantity))
        except (TypeError, ValueError):
            return request.redirect('/my/jakh/subcontracts/%s?error=values' % agreement.id)
        if not (start and end and end >= start and claims):
            return request.redirect('/my/jakh/subcontracts/%s?error=values' % agreement.id)
        try:
            files = read_uploads('documents')
        except UploadRefused:
            return request.redirect('/my/jakh/subcontracts/%s?error=files' % agreement.id)
        application = request.env['jakh.subcontract.application'].sudo().create({
            'agreement_id': agreement.id, 'period_start': start, 'period_end': end, 'submitted_by': request.env.uid,
            'comment': (comment or '').strip()[:4000],
            'line_ids': [(0, 0, {'purchase_line_id': line.id, 'claimed_quantity': quantity}) for line, quantity in claims]})
        attachments = request.env['ir.attachment'].sudo()
        for name, data, mimetype in files:
            attachments |= attachments.create({'name': name, 'raw': data, 'mimetype': mimetype, 'public': False,
                                               'res_model': application._name, 'res_id': application.id})
        if attachments:
            application.write({'attachment_ids': [(6, 0, attachments.ids)]})
        return request.redirect('/my/jakh/subcontracts/%s' % agreement.id)
