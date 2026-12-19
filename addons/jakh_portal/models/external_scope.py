"""Live project grants apply to native documents too; tokens never replace membership.

No access decision is cached in a stored field or a rule-domain list of record IDs.
The search helpers run again for every query, so expiry/revocation takes effect immediately.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.fields import Domain


def supplier_orders(env, user=None, tool='supplier'):
    user = user or env.user
    members = env['jakh.project.party.member']._jakh_live(user=user).filtered(
        lambda m: m.role in ('supplier', 'subcontractor') and m._jakh_can(tool))
    orders = env['purchase.order'].sudo().browse()
    for member in members:
        candidates = env['purchase.order'].sudo().search([
            ('company_id', '=', member.company_id.id),
            ('partner_id', 'child_of', member.party_id.partner_id.id), ('state', '!=', 'cancel')])
        orders |= candidates.filtered(lambda po: order_project(po) == member.project_id)
    return orders


def order_project(order):
    return order.jakh_request_id.project_id or order.jakh_portal_project_id


def invoice_ids(env, user=None):
    user = user or env.user
    members = env['jakh.project.party.member']._jakh_live(user=user)
    ids = set()
    # Preserve the reviewed owner contract scope, never all invoices of the partner.
    for member in members.filtered(lambda m: m._jakh_amounts() and m._jakh_can('money')):
        from ..controllers.views import contracts_of
        contracts = contracts_of(member)
        certificates = env['jakh.payment.certificate'].sudo().search([('contract_id', 'in', contracts.ids), ('state', '=', 'invoiced')])
        cash = env['jakh.contract.cash.document'].sudo().search([('contract_id', 'in', contracts.ids), ('state', '=', 'invoiced')])
        invoices = (certificates.invoice_id | cash.invoice_id).filtered(lambda m: m.state == 'posted' and m.commercial_partner_id == user.partner_id.commercial_partner_id)
        ids.update((invoices | invoices.reversal_move_ids.filtered(lambda m: m.state == 'posted')).ids)
    orders = supplier_orders(env, user)
    for bill in orders.invoice_ids.filtered(lambda m: m.state == 'posted' and m.move_type in ('in_invoice', 'in_refund')):
        linked = bill.invoice_line_ids.purchase_line_id.order_id
        if linked and not (linked - orders) and bill.commercial_partner_id == user.partner_id.commercial_partner_id:
            ids.add(bill.id)
    sub_orders = supplier_orders(env, user, tool='subcontract')
    agreements = env['jakh.subcontract.finance.agreement'].sudo().search([('purchase_order_id', 'in', sub_orders.ids)])
    cash = env['jakh.subcontract.cash.document'].sudo().search([('agreement_id', 'in', agreements.ids)])
    certificates = env['jakh.subcontract.payment.certificate'].sudo().search([('agreement_id', 'in', agreements.ids)])
    sub_bills = cash.invoice_id | certificates.invoice_id
    sub_bills |= sub_bills.reversal_move_ids
    ids.update(sub_bills.filtered(lambda bill: bill.state == 'posted' and bill.move_type in ('in_invoice', 'in_refund')
               and bill.commercial_partner_id == user.partner_id.commercial_partner_id).ids)
    return list(ids)


def managed(user):
    return user.share and bool(user.env['jakh.project.party.member'].sudo().search_count([('user_id', '=', user.id)]))


def governed_domain(env, model):
    """Native documents requiring an explicit grant, including their credit notes."""
    if model == 'purchase.order':
        return Domain.OR([Domain('jakh_request_id', '!=', False), Domain('jakh_portal_project_id', '!=', False)])
    if model == 'sale.order':
        return Domain('id', 'in', env['jakh.project.contract'].sudo().search([]).sale_order_id.ids)
    invoice_ids = set()
    for name in ('jakh.payment.certificate', 'jakh.contract.cash.document',
                 'jakh.subcontract.cash.document', 'jakh.subcontract.payment.certificate'):
        invoice_ids.update(env[name].sudo().search([('invoice_id', '!=', False)]).invoice_id.ids)
    base = Domain.OR([Domain('id', 'in', list(invoice_ids)),
        Domain('invoice_line_ids.purchase_line_id.order_id.jakh_request_id', '!=', False),
        Domain('invoice_line_ids.purchase_line_id.order_id.jakh_portal_project_id', '!=', False)])
    return base | Domain('reversed_entry_id', 'any', base)


def external_domain(env, model):
    if not env.user.share:
        return Domain.TRUE
    allowed = invoice_ids(env) if model == 'account.move' else (
        supplier_orders(env).ids if model == 'purchase.order' else sales_orders(env).ids)
    scope = Domain('id', 'in', allowed)
    # Native non-project documents keep their upstream policy. A firm's other contacts
    # do not inherit access to governed project documents just by sharing its partner.
    return scope if managed(env.user) else scope | ~governed_domain(env, model)


def check_document(env, model, record_id, level=None):
    """Explicit scope for native portal pages, even when a valid old token was retained."""
    user = env.user
    record = env[model].sudo().browse(record_id).exists()
    if user.share and record and not env[model].sudo().search_count(
            Domain('id', '=', record_id) & external_domain(env, model)):
        raise AccessError(_('This document requires current project access.'))


    if level and user.share and record:
        projects = env['project.project'].sudo().browse()
        if model == 'purchase.order':
            projects |= order_project(record)
        elif model == 'sale.order':
            projects |= env['jakh.project.contract'].sudo().search([('sale_order_id', '=', record.id)]).project_id
        elif model == 'account.move':
            original = record.reversed_entry_id or record
            for order in original.invoice_line_ids.purchase_line_id.order_id:
                projects |= order_project(order)
            projects |= env['jakh.payment.certificate'].sudo().search([('invoice_id', '=', original.id)]).contract_id.project_id
            projects |= env['jakh.contract.cash.document'].sudo().search([('invoice_id', '=', original.id)]).contract_id.project_id
            projects |= env['jakh.subcontract.cash.document'].sudo().search([('invoice_id', '=', original.id)]).agreement_id.project_id
            projects |= env['jakh.subcontract.payment.certificate'].sudo().search([('invoice_id', '=', original.id)]).agreement_id.project_id
        for project in projects:
            tool = 'supplier' if model == 'purchase.order' else 'money'
            members = env['jakh.project.party.member']._jakh_live(project=project)
            if not members.filtered(lambda member: member._jakh_can(tool, level)):
                raise AccessError(_('Your project role cannot perform this document action.'))


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'
    jakh_portal_project_id = fields.Many2one('project.project', string='Supplier portal project', check_company=True,
        help='Explicit project for requests for quotation without a JAKH requisition. Give the supplier a dated project party membership too.')
    jakh_external_scope = fields.Boolean(string='Shared with external parties', compute='_compute_external_scope', search='_search_external_scope', store=False)

    def _compute_external_scope(self):
        allowed = set(self.sudo().search(Domain('id', 'in', self.ids) & external_domain(self.env, self._name)).ids)
        for record in self:
            record.jakh_external_scope = record.id in allowed

    def _search_external_scope(self, operator, value):
        if not (operator == '=' and value is True or operator == 'in' and value == [True]):
            return NotImplemented
        return external_domain(self.env, self._name)


    @api.constrains('jakh_portal_project_id', 'jakh_request_id', 'company_id')
    def _check_portal_project(self):
        for po in self:
            if po.jakh_portal_project_id and po.jakh_request_id and po.jakh_portal_project_id != po.jakh_request_id.project_id:
                raise AccessError(_('The supplier portal project must match the approved requisition.'))


class AccountMove(models.Model):
    _inherit = 'account.move'
    jakh_external_scope = fields.Boolean(string='Shared with external parties', compute='_compute_external_scope', search='_search_external_scope', store=False)

    def _compute_external_scope(self):
        allowed = set(self.sudo().search(Domain('id', 'in', self.ids) & external_domain(self.env, self._name)).ids)
        for record in self:
            record.jakh_external_scope = record.id in allowed

    def _search_external_scope(self, operator, value):
        if not (operator == '=' and value is True or operator == 'in' and value == [True]):
            return NotImplemented
        return external_domain(self.env, self._name)



class Binary(models.AbstractModel):
    _inherit = 'ir.binary'

    def _find_record(self, xmlid=None, res_model='ir.attachment', res_id=None, access_token=None, field=None):
        # Check BEFORE the native binary helper elevates a bearer token.
        record = self.env.ref(xmlid, False) if xmlid else self.env[res_model].sudo().browse(res_id).exists() if res_id and res_model in self.env else False
        if record and self.env.user.share:
            if record._name == 'ir.attachment':
                if record.res_model in ('account.move', 'purchase.order', 'sale.order') and record.res_id:
                    check_document(self.env, record.res_model, record.res_id)
                elif record.res_model in ('jakh.supplier.submission', 'jakh.supplier.remittance', 'jakh.client.response',
                                           'jakh.document.revision', 'jakh.assurance.case', 'jakh.rfi'):
                    # These files are served only through the explicit, grant-aware file route.
                    raise AccessError(_('Use the scoped project portal to download this file.'))
            elif record._name.startswith('jakh.'):
                raise AccessError(_('Use the scoped project portal to download this file.'))
            elif record._name in ('account.move', 'purchase.order', 'sale.order'):
                check_document(self.env, record._name, record.id)
        return super()._find_record(xmlid=xmlid, res_model=res_model, res_id=res_id, access_token=access_token, field=field)


def sales_orders(env):
    from ..controllers.views import contracts_of
    orders = env['sale.order'].sudo().browse()
    for member in env['jakh.project.party.member']._jakh_live().filtered(lambda m: m._jakh_can('money') and m._jakh_amounts()):
        orders |= contracts_of(member).sale_order_id
    return orders.filtered(lambda po: po.partner_id.commercial_partner_id == env.user.partner_id.commercial_partner_id)


class SaleOrder(models.Model):
    _inherit = 'sale.order'
    jakh_external_scope = fields.Boolean(string='Shared with external parties', compute='_compute_external_scope', search='_search_external_scope', store=False)

    def _compute_external_scope(self):
        allowed = set(self.sudo().search(Domain('id', 'in', self.ids) & external_domain(self.env, self._name)).ids)
        for record in self:
            record.jakh_external_scope = record.id in allowed

    def _search_external_scope(self, operator, value):
        if not (operator == '=' and value is True or operator == 'in' and value == [True]):
            return NotImplemented
        return external_domain(self.env, self._name)



class MailThread(models.AbstractModel):
    _inherit = 'mail.thread'

    def _get_thread_with_access(self, thread_id, **kwargs):
        if self._name in ('account.move', 'purchase.order', 'sale.order') and self.env.user.share:
            try:
                check_document(self.env, self._name, thread_id, level='reviewer' if kwargs.get('mode', 'read') != 'read' else None)
            except AccessError:
                return self.browse()
        return super()._get_thread_with_access(thread_id, **kwargs)
