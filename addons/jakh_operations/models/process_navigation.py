"""Read-only process navigation. Searches retain the caller's ACLs and rules.

These buttons show linked evidence; creating, approving, posting and reconciling
remain the responsibility of the existing controlled workflow/native actions.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .procurement import FINANCIAL, form_action


def _scope(source, domain):
    source.ensure_one()
    source.check_access('read')
    return list(domain) + [('company_id', '=', source.company_id.id)]


def _count(source, model, domain, financial=False):
    if not source.id or financial and not source.env.user.has_group(FINANCIAL):
        return 0
    target = source.env[model]
    if not target.has_access('read'):
        return 0
    return target.search_count(_scope(source, domain))


def _action(source, model, title, domain, financial=False):
    scoped = _scope(source, domain)
    if financial and not source.env.user.has_group(FINANCIAL):
        raise AccessError(source.env._('Financial navigation requires the JAKH Financial Data role.'))
    source.env[model].check_access('read')
    return {'type': 'ir.actions.act_window', 'name': title, 'res_model': model,
            'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'domain': scoped,
            'context': {'create': False}, 'target': 'current'}


def _record(source, record, financial=False):
    source.ensure_one()
    source.check_access('read')
    if financial and not source.env.user.has_group(FINANCIAL):
        raise AccessError(source.env._('Financial navigation requires the JAKH Financial Data role.'))
    if not record:
        raise UserError(source.env._('The linked document has not been created yet.'))
    record.check_access('read')
    if record.company_id != source.company_id:
        raise AccessError(source.env._('The linked document must belong to the same company.'))
    return form_action(record)


class ProjectProcessNavigation(models.Model):
    _inherit = 'project.project'

    jakh_process_wbs_count = fields.Integer(string='Linked WBS lines', compute='_compute_jakh_process_counts')
    jakh_process_contract_count = fields.Integer(string='Contracts', compute='_compute_jakh_process_counts')
    jakh_process_request_count = fields.Integer(string='Requisitions', compute='_compute_jakh_process_counts')
    jakh_process_material_count = fields.Integer(string='Material requests', compute='_compute_jakh_process_counts', groups=FINANCIAL)
    jakh_process_service_count = fields.Integer(string='Service entries', compute='_compute_jakh_process_counts', groups=FINANCIAL)
    jakh_process_certificate_count = fields.Integer(string='Payment certificates', compute='_compute_jakh_process_counts')
    jakh_process_variation_count = fields.Integer(string='Variations', compute='_compute_jakh_process_counts', groups=FINANCIAL)
    jakh_process_final_count = fields.Integer(string='Final accounts', compute='_compute_jakh_process_counts', groups=FINANCIAL)

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_jakh_process_counts(self):
        for row in self:
            scope = [('project_id', '=', row.id)]
            row.jakh_process_wbs_count = _count(row, 'jakh.wbs', scope)
            row.jakh_process_contract_count = _count(row, 'jakh.project.contract', scope)
            row.jakh_process_request_count = _count(row, 'jakh.purchase.request', scope)
            row.jakh_process_material_count = _count(row, 'jakh.material.request', scope, financial=True)
            row.jakh_process_service_count = _count(row, 'jakh.subcontract.service.entry', scope, financial=True)
            row.jakh_process_certificate_count = _count(row, 'jakh.payment.certificate', [('contract_id.project_id', '=', row.id)])
            row.jakh_process_variation_count = _count(row, 'jakh.project.variation', scope, financial=True)
            row.jakh_process_final_count = _count(row, 'jakh.project.final.account', scope, financial=True)

    def action_jakh_process_wbs(self):
        return _action(self, 'jakh.wbs', self.env._('WBS and budgets'), [('project_id', '=', self.id)])

    def action_jakh_process_contracts(self):
        return _action(self, 'jakh.project.contract', self.env._('Project contracts'), [('project_id', '=', self.id)])

    def action_jakh_process_requests(self):
        return _action(self, 'jakh.purchase.request', self.env._('Project requisitions'), [('project_id', '=', self.id)])

    def action_jakh_process_materials(self):
        return _action(self, 'jakh.material.request', self.env._('Site materials and issues'), [('project_id', '=', self.id)], financial=True)

    def action_jakh_process_services(self):
        return _action(self, 'jakh.subcontract.service.entry', self.env._('Subcontract service entries'), [('project_id', '=', self.id)], financial=True)

    def action_jakh_process_certificates(self):
        return _action(self, 'jakh.payment.certificate', self.env._('Client certificates'), [('contract_id.project_id', '=', self.id)])

    def action_jakh_process_variations(self):
        return _action(self, 'jakh.project.variation', self.env._('Project variations'), [('project_id', '=', self.id)], financial=True)

    def action_jakh_process_final_accounts(self):
        return _action(self, 'jakh.project.final.account', self.env._('Final accounts and closeout'), [('project_id', '=', self.id)], financial=True)


class ContractProcessNavigation(models.Model):
    _inherit = 'jakh.project.contract'

    jakh_process_certificate_count = fields.Integer(string='Payment certificates', compute='_compute_jakh_process_counts')
    jakh_process_cash_count = fields.Integer(string='Advances and retention releases', compute='_compute_jakh_process_counts', groups=FINANCIAL)
    jakh_process_final_count = fields.Integer(string='Final accounts', compute='_compute_jakh_process_counts', groups=FINANCIAL)
    jakh_process_variation_count = fields.Integer(string='Variations', compute='_compute_jakh_process_counts', groups=FINANCIAL)

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_jakh_process_counts(self):
        for row in self:
            scope = [('contract_id', '=', row.id)]
            row.jakh_process_certificate_count = _count(row, 'jakh.payment.certificate', scope)
            row.jakh_process_cash_count = _count(row, 'jakh.contract.cash.document', scope, financial=True)
            row.jakh_process_final_count = _count(row, 'jakh.project.final.account', scope, financial=True)
            row.jakh_process_variation_count = _count(row, 'jakh.project.variation', scope, financial=True)

    def action_open_certificates(self):
        return _action(self, 'jakh.payment.certificate', self.env._('Client certificates'), [('contract_id', '=', self.id)])

    def action_open_cash_documents(self):
        return _action(self, 'jakh.contract.cash.document', self.env._('Advances and retention releases'), [('contract_id', '=', self.id)], financial=True)

    def action_open_final_accounts(self):
        return _action(self, 'jakh.project.final.account', self.env._('Final accounts and closeout'), [('contract_id', '=', self.id)], financial=True)

    def action_jakh_process_variations(self):
        return _action(self, 'jakh.project.variation', self.env._('Contract variations'), [('contract_id', '=', self.id)], financial=True)

    def action_jakh_process_project(self):
        return _record(self, self.project_id)

    def action_jakh_process_sale(self):
        return _record(self, self.sale_order_id, financial=True)


class PurchaseRequestProcessNavigation(models.Model):
    _inherit = 'jakh.purchase.request'

    jakh_process_order_count = fields.Integer(string='Purchase orders', compute='_compute_jakh_process_counts', groups=FINANCIAL)
    jakh_process_material_count = fields.Integer(string='Material requests', compute='_compute_jakh_process_counts', groups=FINANCIAL)

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_jakh_process_counts(self):
        for row in self:
            row.jakh_process_order_count = _count(row, 'purchase.order', [('jakh_request_id', '=', row.id)], financial=True)
            row.jakh_process_material_count = _count(row, 'jakh.material.request', [('request_id', '=', row.id)], financial=True)

    def action_jakh_process_orders(self):
        return _action(self, 'purchase.order', self.env._('Purchase orders'), [('jakh_request_id', '=', self.id)], financial=True)

    def action_jakh_process_materials(self):
        return _action(self, 'jakh.material.request', self.env._('Source site material demand'), [('request_id', '=', self.id)], financial=True)

    def action_jakh_process_project(self):
        return _record(self, self.project_id)


class MaterialProcessNavigation(models.Model):
    _inherit = 'jakh.material.request'

    jakh_process_picking_count = fields.Integer(string='Material issues', compute='_compute_jakh_process_counts')
    jakh_process_return_count = fields.Integer(string='Material returns', compute='_compute_jakh_process_counts')

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_jakh_process_counts(self):
        for row in self:
            row.jakh_process_picking_count = _count(row, 'stock.picking', [('jakh_material_request_id', '=', row.id)])
            row.jakh_process_return_count = _count(row, 'jakh.material.return', [('material_request_id', '=', row.id)])

    def action_jakh_process_request(self):
        return _record(self, self.request_id)

    def action_jakh_process_pickings(self):
        return _action(self, 'stock.picking', self.env._('Stock issues and returns'), [('jakh_material_request_id', '=', self.id)])

    def action_jakh_process_returns(self):
        return _action(self, 'jakh.material.return', self.env._('Material return requests'), [('material_request_id', '=', self.id)])

    def action_jakh_process_project(self):
        return _record(self, self.project_id)


class PurchaseOrderProcessNavigation(models.Model):
    _inherit = 'purchase.order'

    jakh_process_service_count = fields.Integer(string='Service entries', compute='_compute_jakh_process_counts', groups=FINANCIAL)
    jakh_process_agreement_count = fields.Integer(string='Finance agreements', compute='_compute_jakh_process_counts', groups=FINANCIAL)

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_jakh_process_counts(self):
        for row in self:
            row.jakh_process_service_count = _count(row, 'jakh.subcontract.service.entry', [('purchase_order_id', '=', row.id)], financial=True)
            row.jakh_process_agreement_count = _count(row, 'jakh.subcontract.finance.agreement', [('purchase_order_id', '=', row.id)], financial=True)

    def action_jakh_process_request(self):
        return _record(self, self.jakh_request_id)

    def action_jakh_process_services(self):
        return _action(self, 'jakh.subcontract.service.entry', self.env._('Subcontract service entries'), [('purchase_order_id', '=', self.id)], financial=True)

    def action_jakh_process_agreements(self):
        return _action(self, 'jakh.subcontract.finance.agreement', self.env._('Subcontract finance agreements'), [('purchase_order_id', '=', self.id)], financial=True)


class ServiceEntryProcessNavigation(models.Model):
    _inherit = 'jakh.subcontract.service.entry'

    jakh_process_certificate_count = fields.Integer(string='Payment certificates', compute='_compute_jakh_process_counts', groups=FINANCIAL)

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_jakh_process_counts(self):
        for row in self:
            row.jakh_process_certificate_count = _count(row, 'jakh.subcontract.payment.certificate', [('service_entry_id', '=', row.id)], financial=True)

    def action_jakh_process_order(self):
        return _record(self, self.purchase_order_id, financial=True)

    def action_jakh_process_certificates(self):
        return _action(self, 'jakh.subcontract.payment.certificate', self.env._('Supplier certificates'), [('service_entry_id', '=', self.id)], financial=True)

    def action_jakh_process_invoice(self):
        return _record(self, self.invoice_id, financial=True)


class CertificateProcessNavigation(models.Model):
    _inherit = 'jakh.payment.certificate'

    def action_jakh_process_contract(self):
        return _record(self, self.contract_id)

    def action_jakh_process_project(self):
        return _record(self, self.contract_id.project_id)

    def action_jakh_process_invoice(self):
        return _record(self, self.invoice_id, financial=True)


class CashDocumentProcessNavigation(models.Model):
    _inherit = 'jakh.contract.cash.document'

    def action_jakh_process_contract(self):
        return _record(self, self.contract_id, financial=True)

    def action_jakh_process_invoice(self):
        return _record(self, self.invoice_id, financial=True)


class AgreementProcessNavigation(models.Model):
    _inherit = 'jakh.subcontract.finance.agreement'

    jakh_process_certificate_count = fields.Integer(string='Payment certificates', compute='_compute_jakh_process_counts', groups=FINANCIAL)
    jakh_process_cash_count = fields.Integer(string='Advances and retention releases', compute='_compute_jakh_process_counts', groups=FINANCIAL)

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_jakh_process_counts(self):
        for row in self:
            row.jakh_process_certificate_count = _count(row, 'jakh.subcontract.payment.certificate', [('agreement_id', '=', row.id)], financial=True)
            row.jakh_process_cash_count = _count(row, 'jakh.subcontract.cash.document', [('agreement_id', '=', row.id)], financial=True)

    def action_jakh_process_order(self):
        return _record(self, self.purchase_order_id, financial=True)

    def action_jakh_process_certificates(self):
        return _action(self, 'jakh.subcontract.payment.certificate', self.env._('Supplier certificates'), [('agreement_id', '=', self.id)], financial=True)

    def action_jakh_process_cash(self):
        return _action(self, 'jakh.subcontract.cash.document', self.env._('Supplier advances and retention releases'), [('agreement_id', '=', self.id)], financial=True)


class SupplierCertificateProcessNavigation(models.Model):
    _inherit = 'jakh.subcontract.payment.certificate'

    def action_jakh_process_agreement(self):
        return _record(self, self.agreement_id, financial=True)

    def action_jakh_process_service(self):
        return _record(self, self.service_entry_id, financial=True)

    def action_jakh_process_invoice(self):
        return _record(self, self.invoice_id, financial=True)


class SupplierCashProcessNavigation(models.Model):
    _inherit = 'jakh.subcontract.cash.document'

    def action_jakh_process_agreement(self):
        return _record(self, self.agreement_id, financial=True)

    def action_jakh_process_invoice(self):
        return _record(self, self.invoice_id, financial=True)


class PickingProcessNavigation(models.Model):
    _inherit = 'stock.picking'

    def action_jakh_process_material(self):
        return _record(self, self.jakh_material_request_id)


class InvoiceProcessNavigation(models.Model):
    _inherit = 'account.move'

    def action_jakh_process_certificate(self):
        return _record(self, self.jakh_certificate_id, financial=True)

    def action_jakh_process_cash(self):
        return _record(self, self.jakh_cash_document_id, financial=True)

    def action_jakh_process_service(self):
        return _record(self, self.jakh_service_entry_id, financial=True)

    def action_jakh_process_supplier_certificate(self):
        return _record(self, self.jakh_subcontract_certificate_id, financial=True)

    def action_jakh_process_supplier_cash(self):
        return _record(self, self.jakh_subcontract_cash_document_id, financial=True)


class SaleOrderProcessNavigation(models.Model):
    _inherit = 'sale.order'

    jakh_process_contract_count = fields.Integer(string='Contracts', compute='_compute_jakh_process_counts', groups=FINANCIAL)
    jakh_process_invoice_count = fields.Integer(string='Invoices', compute='_compute_jakh_process_counts', groups=FINANCIAL)

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_jakh_process_counts(self):
        for row in self:
            row.jakh_process_contract_count = _count(row, 'jakh.project.contract', [('sale_order_id', '=', row.id)], financial=True)
            row.jakh_process_invoice_count = _count(row, 'account.move', row._jakh_client_invoice_domain(), financial=True)

    def _jakh_client_invoice_domain(self):
        self.ensure_one()
        # Measured invoices intentionally do not fabricate sale_line_ids or
        # change native sales invoicing quantities; they are contract evidence.
        # The documents are found as superuser and named by number: a tendering manager may not open an advance, and
        # which invoices show is decided by the rights on the invoices.
        contracts = self.env['jakh.project.contract'].sudo().search([('sale_order_id', '=', self.id)]).ids
        found = {name: self.env[self.env['account.move']._fields[name].comodel_name].sudo().search(
            [('contract_id', 'in', contracts)]).ids for name in ('jakh_certificate_id', 'jakh_cash_document_id')}
        return ['|'] + [(name, 'in', ids) for name, ids in found.items()]

    def action_jakh_process_contracts(self):
        return _action(self, 'jakh.project.contract', self.env._('Project contracts'), [('sale_order_id', '=', self.id)], financial=True)

    def action_jakh_process_client_invoices(self):
        return _action(self, 'account.move', self.env._('Measured client invoices and advances'), self._jakh_client_invoice_domain(), financial=True)
