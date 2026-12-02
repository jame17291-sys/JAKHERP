"""Authenticated supplier workspace and consultant inspection inbox. CSRF remains enabled."""
import base64
from odoo import fields, http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request
from odoo.addons.account.controllers.portal import PortalAccount
from odoo.addons.purchase.controllers.portal import CustomerPortal as PurchasePortal
from ..models.external_scope import check_document, invoice_ids, order_project, supplier_orders
from ..models.supplier import payment_label
from .access import in_view_as, live_members, read_uploads, UploadRefused
from .portal import JakhPortal, secure_headers
from .views import day, money, file_rows, label, moment


class ScopedAccountPortal(PortalAccount):
    def _document_check_access(self, model_name, document_id, access_token=None):
        if model_name == 'account.move':
            check_document(request.env, model_name, document_id, level=('reviewer' if model_name == 'purchase.order' else 'signatory') if request.httprequest.method == 'POST' else None)
        return super()._document_check_access(model_name, document_id, access_token)


from odoo.addons.sale.controllers.portal import CustomerPortal as SalePortal


class ScopedSalePortal(SalePortal):
    def _document_check_access(self, model_name, document_id, access_token=None):
        if model_name == 'sale.order':
            check_document(request.env, model_name, document_id, level=('reviewer' if model_name == 'purchase.order' else 'signatory') if request.httprequest.method == 'POST' else None)
        return super()._document_check_access(model_name, document_id, access_token)


class ScopedPurchasePortal(PurchasePortal):
    def _document_check_access(self, model_name, document_id, access_token=None):
        if model_name == 'purchase.order':
            check_document(request.env, model_name, document_id, level=('reviewer' if model_name == 'purchase.order' else 'signatory') if request.httprequest.method == 'POST' else None)
        return super()._document_check_access(model_name, document_id, access_token)


def supplier_member(order, review=False):
    members = live_members(order_project(order)).filtered(lambda m: m.role in ('supplier', 'subcontractor') and m._jakh_can('supplier', 'reviewer' if review else 'viewer'))
    if order not in supplier_orders(request.env) or not members:
        raise request.not_found()
    return members[:1]


def order_rows(orders):
    env = request.env
    return [{'id': po.id, 'name': po.name, 'project': order_project(po).name, 'state': label(po, 'state'),
             'total': money(env, po.amount_total, po.currency_id)} for po in orders]


class SupplierPortal(JakhPortal):
    @http.route('/my/jakh/supply', type='http', auth='user', website=True)
    def supply(self, **kw):
        return request.render('jakh_portal.supplier_home', {'orders': order_rows(supplier_orders(request.env))})

    @http.route('/my/jakh/supply/<int:order_id>', type='http', auth='user', website=True)
    def supply_order(self, order_id, **kw):
        env = request.env
        order = env['purchase.order'].sudo().browse(order_id).exists()
        if not order:
            raise request.not_found()
        member = supplier_member(order)
        submissions = env['jakh.supplier.submission'].sudo().search([('order_id', '=', order.id)], order='id desc')
        allowed = set(invoice_ids(env))  # once per page, not once per bill
        bills = order.invoice_ids.filtered(lambda bill: bill.id in allowed)
        remittances = env['jakh.supplier.remittance'].sudo().search([('invoice_id', 'in', bills.ids), ('state', '=', 'published')])
        return request.render('jakh_portal.supplier_order', {
            'supply_order': order_rows(order)[0], 'today': fields.Date.today(),
            'can_quote': member._jakh_can('supplier', 'reviewer') and order.state in ('draft', 'sent'),
            'can_invoice': member._jakh_can('supplier', 'reviewer') and order.state == 'purchase',
            'can_message': member._jakh_can('supplier', 'reviewer'),
            'lines': [{'id': l.id, 'name': l.name, 'quantity': l.product_qty, 'unit': l.uom_id.name} for l in order.order_line if not l.display_type],
            'responses': [{'id': r.id, 'name': r.name, 'reference': r.reference, 'kind': label(r, 'kind'), 'state': label(r, 'state'),
                           'kind_key': r.kind, 'rejected': r.state == 'rejected',
                           'can_correct': r.state == 'rejected' and r.member_id == member and r.id not in submissions.mapped('previous_id').ids, 'reply': r.review_note or '', 'comment': r.comment or '',
                           'files': file_rows(r.attachment_ids), 'rows': [{'name': l.purchase_line_id.name, 'quantity': l.quantity,
                             'price': money(env, l.price, order.currency_id), 'available': l.available, 'delivery': day(env, l.delivery_date)} for l in r.line_ids]} for r in submissions],
            'bills': [{'id': b.id, 'name': b.name, 'reference': b.ref or '', 'total': money(env, b.amount_total, b.currency_id),
                       'residual': money(env, b.amount_residual, b.currency_id), 'payment': payment_label(env, b)} for b in bills],
            'remittances': [{'id': r.id, 'reference': r.reference, 'note': r.note or '', 'date': moment(env, r.published_at)} for r in remittances],
            'error': kw.get('error') in ('values', 'files', 'state')})

    @http.route('/my/jakh/supply/<int:order_id>/submit', type='http', auth='user', methods=['POST'], website=False)
    def supply_submit(self, order_id, kind=None, reference=None, comment=None, valid_until=None, invoice_date=None, previous_id=None, **kw):
        env = request.env
        order = env['purchase.order'].sudo().browse(order_id).exists()
        if not order:
            raise request.not_found()
        member = supplier_member(order, review=True)
        try:
            uploads = read_uploads()
            lines = []
            if kind in ('quote', 'invoice'):
                for l in order.order_line.filtered(lambda l: not l.display_type):
                    if kw.get('quantity_%s' % l.id):
                        lines.append((l, float(kw.get('quantity_%s' % l.id)), float(kw.get('price_%s' % l.id) or 0),
                                      float(kw.get('available_%s' % l.id) or 0), fields.Date.to_date(kw.get('delivery_%s' % l.id))))
            previous = env['jakh.supplier.submission'].sudo().browse(int(previous_id)).exists() if previous_id else None
            with env.cr.savepoint():
                env['jakh.supplier.submission']._submit(order, member, kind, reference, comment, lines, uploads, previous,
                                                       fields.Date.to_date(valid_until), fields.Date.to_date(invoice_date))
        except UploadRefused:
            return request.redirect('/my/jakh/supply/%s?error=files' % order.id)
        except AccessError:
            raise request.not_found()
        except (ValueError, TypeError, UserError, ValidationError):
            return request.redirect('/my/jakh/supply/%s?error=values' % order.id)
        return request.redirect('/my/jakh/supply/%s' % order.id)

    @http.route('/my/jakh/remittance/<int:remittance_id>', type='http', auth='user', website=False)
    def remittance(self, remittance_id, **kw):
        r = request.env['jakh.supplier.remittance'].sudo().browse(remittance_id).exists()
        if not r or r.state != 'published' or r.invoice_id.id not in invoice_ids(request.env):
            raise request.not_found()
        data = r.proof.content
        from odoo.tools.mimetypes import guess_mimetype
        return request.make_response(data, secure_headers(guess_mimetype(data)))

    @http.route('/my/jakh/inspections', type='http', auth='user', website=True)
    def inspections(self, **kw):
        members = live_members().filtered(lambda m: m._jakh_can('inspection'))
        records = request.env['jakh.assurance.case'].sudo().search([
            ('portal_inspection_party_id', 'in', members.party_id.ids), ('portal_inspection_requested_at', '!=', False)])
        records = records.filtered(lambda r: r._portal_inspection_member(request.env.user))
        return request.render('jakh_portal.inspection_home', {'rows': [{'id': r.id, 'name': r.name,
            'project': r.project_id.name, 'due': day(request.env, r.due_date),
            'state': request.env._('Response recorded') if r.portal_inspection_response_id else request.env._('Awaiting your decision'),
            'decision': label(r.portal_inspection_response_id, 'decision')} for r in records]})

    @http.route('/my/jakh/inspections/<int:case_id>', type='http', auth='user', website=True)
    def inspection(self, case_id, **kw):
        case, member = self._inspection(case_id)
        response = case.portal_inspection_response_id
        receipt = case.material_receipt_line_id
        installation = case.material_installation_id
        return request.render('jakh_portal.inspection_detail', {'view': {
            'id': case.id, 'name': case.name, 'project': case.project_id.name, 'location': case.location_id.display_name or '',
            'work_request': case.work_request,
            'activity': case.inspection_activity,
            'appointment': moment(request.env, case.inspection_appointment),
            'itp': case.inspection_itp_id.display_name or '',
            'checkpoints': [{'criterion': check.criterion, 'measured': check.measured or '',
                             'result': label(check, 'result'), 'note': check.note or ''}
                            for check in case.inspection_checkpoint_ids],
            'product': (receipt.product_id if receipt else installation.product_id).display_name,
            'quantity': receipt.quantity if receipt else installation.quantity,
            'unit': (receipt.uom_id if receipt else installation.plan_id.uom_id).display_name,
            'wbs': case.wbs_id.display_name,
            'reference': receipt.picking_id.name if receipt else installation.opening, 'lot': (receipt.lot_id if receipt else installation.lot_id).name or '',
            'due': day(request.env, case.due_date), 'files': file_rows(case.portal_inspection_file_ids),
            'can_respond': member._jakh_can('inspection', 'reviewer') and not response and case.state in ('in_progress', 'resolved'),
            'decision': label(response, 'decision'), 'comment': response.comment or '', 'response_files': file_rows(response.attachment_ids)},
            'error': bool(kw.get('error'))})

    def _inspection(self, case_id):
        case = request.env['jakh.assurance.case'].sudo().browse(case_id).exists()
        member = case._portal_inspection_member(request.env.user) if case else None
        if not member:
            raise request.not_found()
        return case, member

    @http.route('/my/jakh/inspections/<int:case_id>/respond', type='http', auth='user', methods=['POST'], website=False)
    def inspection_respond(self, case_id, decision=None, comment=None, **kw):
        case, member = self._inspection(case_id)
        try:
            uploads = read_uploads()
            with request.env.cr.savepoint():
                # Like RFI/submittal/NCR answers: a decision made while an administrator views as the
                # demonstration Engineer is marked as such in the audit, never presented as the party's own.
                request.env['jakh.client.response']._jakh_respond(case, 'inspection', decision, comment, member=member,
                                                                  uploads=uploads, view_as=in_view_as())
        except AccessError:
            raise request.not_found()
        except (UserError, ValidationError, UploadRefused):
            return request.redirect('/my/jakh/inspections/%s?error=values' % case.id)
        return request.redirect('/my/jakh/inspections/%s' % case.id)
