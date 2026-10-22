"""Client and subcontractor portal pages.

Every route first resolves the record through the signed-in user's commercial
partner (client of the contract, or the subcontractor on the purchase order)
and answers 404 for anything else. Internal records are then read with sudo
through explicit field lists: never the finance-only internal fields beyond
the figures a client or subcontractor is meant to see on their own documents.
"""
import math

from odoo import _, fields, http
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal

from ..models.portal import portal_partner

CERTIFICATE_STATES = ('submitted', 'approved', 'invoiced')
VARIATION_STATES = ('submitted', 'priced', 'approved', 'certified', 'rejected')
MAX_FILES, MAX_FILE_BYTES = 5, 10 * 1024 * 1024
# Raster formats only: an SVG or HTML upload must never run as a page on the ERP's origin.
PHOTO_TYPES = ('image/jpeg', 'image/png', 'image/webp', 'image/gif')


class JakhPortal(CustomerPortal):

    # ------------------------------------------------------------------ ownership

    def _partner(self):
        return portal_partner(request.env)

    def _client_projects(self):
        partner = self._partner()
        return request.env['project.project'].sudo().search([('partner_id', 'child_of', partner.id)], order='name')

    def _client_project(self, project_id):
        project = request.env['project.project'].sudo().browse(project_id).exists()
        if not project or project.partner_id.commercial_partner_id != self._partner():
            raise request.not_found()
        return project

    def _client_certificate(self, certificate_id):
        certificate = request.env['jakh.payment.certificate'].sudo().browse(certificate_id).exists()
        if (not certificate or certificate.state not in CERTIFICATE_STATES
                or certificate.contract_id.partner_id.commercial_partner_id != self._partner()):
            raise request.not_found()
        return certificate

    def _client_variation(self, variation_id):
        variation = request.env['jakh.project.variation'].sudo().browse(variation_id).exists()
        owner = variation.contract_id.partner_id or variation.project_id.partner_id
        if (not variation or variation.variation_type != 'owner' or variation.state not in VARIATION_STATES
                or owner.commercial_partner_id != self._partner()):
            raise request.not_found()
        return variation

    def _subcontract(self, agreement_id):
        agreement = request.env['jakh.subcontract.finance.agreement'].sudo().browse(agreement_id).exists()
        if not agreement or agreement.partner_id.commercial_partner_id != self._partner():
            raise request.not_found()
        return agreement

    # ------------------------------------------------------------------ portal home

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'jakh_project_count' in counters:
            values['jakh_project_count'] = len(self._client_projects())
        if 'jakh_subcontract_count' in counters:
            values['jakh_subcontract_count'] = request.env['jakh.subcontract.finance.agreement'].sudo().search_count(
                [('partner_id', 'child_of', self._partner().id)])
        return values

    # ------------------------------------------------------------------ client

    @http.route('/my/jakh/projects', type='http', auth='user', website=False)
    def jakh_projects(self, **kw):
        return request.render('jakh_portal.portal_projects', {'page_name': 'jakh_projects', 'projects': self._client_projects()})

    @http.route('/my/jakh/projects/<int:project_id>', type='http', auth='user', website=False)
    def jakh_project(self, project_id, **kw):
        project = self._client_project(project_id)
        certificates = request.env['jakh.payment.certificate'].sudo().search([
            ('contract_id.project_id', '=', project.id), ('contract_id.partner_id', 'child_of', self._partner().id),
            ('state', 'in', CERTIFICATE_STATES)], order='date desc, id desc')
        variations = request.env['jakh.project.variation'].sudo().search([
            ('project_id', '=', project.id), ('variation_type', '=', 'owner'), ('state', 'in', VARIATION_STATES)],
            order='date desc, id desc').filtered(
            lambda row: (row.contract_id.partner_id or project.partner_id).commercial_partner_id == self._partner())
        diaries = request.env['jakh.site.diary'].sudo().search([
            ('project_id', '=', project.id), ('state', '=', 'approved'), ('share_with_client', '=', True)],
            order='date desc', limit=20)
        return request.render('jakh_portal.portal_project', {
            'page_name': 'jakh_project', 'project': project, 'certificates': certificates, 'variations': variations,
            'photos': [(diary.date, photo) for diary in diaries for photo in diary.photo_ids
                       if photo.mimetype in PHOTO_TYPES]})

    @http.route('/my/jakh/certificates/<int:certificate_id>', type='http', auth='user', website=False)
    def jakh_certificate(self, certificate_id, **kw):
        certificate = self._client_certificate(certificate_id)
        return request.render('jakh_portal.portal_certificate', {
            'page_name': 'jakh_certificate', 'certificate': certificate, 'responses': certificate.client_response_ids,
            'can_respond': certificate.state in ('submitted', 'approved') and not certificate.client_response_ids})

    @http.route('/my/jakh/certificates/<int:certificate_id>/respond', type='http', auth='user', methods=['POST'], website=False)
    def jakh_certificate_respond(self, certificate_id, decision=None, comment=None, **kw):
        certificate = self._client_certificate(certificate_id)
        if decision not in ('acknowledged', 'disputed') or certificate.client_response_ids or certificate.state not in ('submitted', 'approved'):
            raise request.not_found()
        if decision == 'disputed' and not (comment or '').strip():
            return request.redirect('/my/jakh/certificates/%s?error=comment' % certificate.id)
        request.env['jakh.client.response'].sudo().create({
            'company_id': certificate.company_id.id, 'partner_id': self._partner().id, 'user_id': request.env.uid,
            'certificate_id': certificate.id, 'decision': decision, 'comment': (comment or '').strip()[:2000]})
        return request.redirect('/my/jakh/certificates/%s' % certificate.id)

    @http.route('/my/jakh/certificates/<int:certificate_id>/pdf', type='http', auth='user', website=False)
    def jakh_certificate_pdf(self, certificate_id, **kw):
        certificate = self._client_certificate(certificate_id)
        # Always a real PDF (Odoo would return HTML in test mode without force_report_rendering).
        pdf, _kind = request.env['ir.actions.report'].sudo().with_context(
            lang=request.env.user.lang, force_report_rendering=True)._render_qweb_pdf(
            'jakh_portal.report_client_certificate', certificate.ids)
        return request.make_response(pdf, [('Content-Type', 'application/pdf'), ('Content-Length', len(pdf)),
                                           ('Content-Disposition', 'inline; filename="certificate-%s.pdf"' % certificate.id)])

    @http.route('/my/jakh/variations/<int:variation_id>', type='http', auth='user', website=False)
    def jakh_variation(self, variation_id, **kw):
        variation = self._client_variation(variation_id)
        return request.render('jakh_portal.portal_variation', {
            'page_name': 'jakh_variation', 'variation': variation, 'responses': variation.client_response_ids,
            'can_respond': variation.state == 'priced' and not variation.client_response_ids})

    @http.route('/my/jakh/variations/<int:variation_id>/respond', type='http', auth='user', methods=['POST'], website=False)
    def jakh_variation_respond(self, variation_id, decision=None, comment=None, **kw):
        variation = self._client_variation(variation_id)
        if decision not in ('approved', 'rejected') or variation.state != 'priced' or variation.client_response_ids:
            raise request.not_found()
        if decision == 'rejected' and not (comment or '').strip():
            return request.redirect('/my/jakh/variations/%s?error=comment' % variation.id)
        request.env['jakh.client.response'].sudo().create({
            'company_id': variation.company_id.id, 'partner_id': self._partner().id, 'user_id': request.env.uid,
            'variation_id': variation.id, 'decision': decision, 'comment': (comment or '').strip()[:2000]})
        return request.redirect('/my/jakh/variations/%s' % variation.id)

    @http.route('/my/jakh/photo/<int:attachment_id>', type='http', auth='user', website=False)
    def jakh_photo(self, attachment_id, **kw):
        photo = request.env['ir.attachment'].sudo().browse(attachment_id).exists()
        diary = request.env['jakh.site.diary'].sudo().browse(photo.res_id if photo.res_model == 'jakh.site.diary' else 0).exists()
        if (not diary or photo not in diary.photo_ids or diary.state != 'approved' or not diary.share_with_client
                or diary.project_id.partner_id.commercial_partner_id != self._partner()
                or photo.mimetype not in PHOTO_TYPES):
            raise request.not_found()
        return request.make_response(photo.raw.content, [
            ('Content-Type', photo.mimetype), ('Cache-Control', 'private, max-age=3600'),
            ('X-Content-Type-Options', 'nosniff'), ('Content-Security-Policy', "default-src 'none'")])

    # ------------------------------------------------------------------ subcontractor

    @http.route('/my/jakh/subcontracts', type='http', auth='user', website=False)
    def jakh_subcontracts(self, **kw):
        agreements = request.env['jakh.subcontract.finance.agreement'].sudo().search(
            [('partner_id', 'child_of', self._partner().id)], order='id desc')
        return request.render('jakh_portal.portal_subcontracts', {'page_name': 'jakh_subcontracts', 'agreements': agreements})

    @http.route('/my/jakh/subcontracts/<int:agreement_id>', type='http', auth='user', website=False)
    def jakh_subcontract(self, agreement_id, **kw):
        agreement = self._subcontract(agreement_id)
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
            'error': kw.get('error'), 'today': fields.Date.context_today(request.env.user)})

    @http.route('/my/jakh/subcontracts/<int:agreement_id>/apply', type='http', auth='user', methods=['POST'], website=False)
    def jakh_subcontract_apply(self, agreement_id, period_start=None, period_end=None, comment=None, **kw):
        agreement = self._subcontract(agreement_id)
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
        files = request.httprequest.files.getlist('documents')[:MAX_FILES]
        application = request.env['jakh.subcontract.application'].sudo().create({
            'agreement_id': agreement.id, 'period_start': start, 'period_end': end, 'submitted_by': request.env.uid,
            'comment': (comment or '').strip()[:4000],
            'line_ids': [(0, 0, {'purchase_line_id': line.id, 'claimed_quantity': quantity}) for line, quantity in claims]})
        attachments = request.env['ir.attachment'].sudo()
        for upload in files:
            data = upload.read(MAX_FILE_BYTES + 1)
            if data and len(data) <= MAX_FILE_BYTES:
                attachments |= attachments.create({'name': upload.filename or 'document', 'raw': data, 'public': False,
                                                   'res_model': application._name, 'res_id': application.id})
        if attachments:
            application.write({'attachment_ids': [(6, 0, attachments.ids)]})
        return request.redirect('/my/jakh/subcontracts/%s' % agreement.id)
