"""Warning before the VAT on held retention can fall due.

UAE VAT Decree-Law 8 of 2017, article 26: the date of supply is the earliest of the payment, the tax invoice and one year from
the work. The tax authority's real estate guide (VATGRE1, 12.3) says the same of retention and counts the year from the work
being signed off as complete. The certificate's date plus one year is the earliest of these readings, so the warning never
comes late. It changes no invoice and posts nothing: finance decides, with a tax agent where the contract sets another date.
"""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.tools import format_date

from .certificate_completion import CertificateCompletion as ReviewedCertificate
from .procurement import FINANCIAL

WARNING_DAYS = 30


class ProjectContractRetentionVat(models.Model):
    _inherit = 'jakh.project.contract'

    retention_vat_date = fields.Date(
        string='Retention VAT can fall due on', compute='_compute_retention_vat', groups=FINANCIAL,
        help='One year after the oldest certificate whose retention is still held. VAT on it can fall due then, even if the '
             'client has not paid it. Empty when nothing is held or its VAT was already charged with the work.')
    retention_vat_warning = fields.Boolean(string='Retention VAT warning', compute='_compute_retention_vat', groups=FINANCIAL)

    def _jakh_retention_certificates(self):
        """The certificates, oldest first, whose retention is still held and carries VAT that was not charged yet. A release
        covers the oldest retention first."""
        self.ensure_one()
        contract = self.sudo()
        Certificate = contract.env['jakh.payment.certificate']
        if not any(tax.amount for tax in contract.retention_tax_ids):
            return Certificate  # VAT charged with the work, or none at all
        released, open_ids = contract.retention_released, []
        for certificate in Certificate.search([
                ('contract_id', '=', contract.id), ('state', '=', 'invoiced'), ('invoice_id.state', '=', 'posted'),
                ('retention_amount', '>', 0)], order='date, approval_sequence'):
            released -= certificate.retention_amount
            if contract.currency_id.compare_amounts(released, 0) < 0:
                open_ids.append(certificate.id)
        return Certificate.browse(open_ids)

    @api.depends('retention_tax_ids', 'retention_released', 'retention_held')
    def _compute_retention_vat(self):
        limit = fields.Date.context_today(self) + relativedelta(days=WARNING_DAYS)
        for contract in self:
            oldest = contract._jakh_retention_certificates()[:1]
            contract.retention_vat_date = oldest._jakh_retention_vat_date() if oldest else False
            contract.retention_vat_warning = bool(oldest) and contract.retention_vat_date <= limit


class CertificateRetentionVat(models.Model):
    _inherit = 'jakh.payment.certificate'

    retention_vat_reminded = fields.Boolean(string='Retention VAT reminder sent', readonly=True, copy=False)
    _server_fields = ReviewedCertificate._server_fields | {'retention_vat_reminded'}

    def _jakh_retention_vat_date(self):
        self.ensure_one()
        return self.date + relativedelta(years=1)

    @api.model
    def _cron_retention_vat(self):
        """30 days before retention has been held for a year, ask the contract's finance approver once per certificate. The to-do
        is for today, as the activity menu counts only what is due today or late; its text holds the day the VAT can fall due."""
        today = fields.Date.context_today(self)
        limit = today + relativedelta(days=WARNING_DAYS)
        due = self.search([('state', '=', 'invoiced'), ('retention_amount', '>', 0), ('retention_vat_reminded', '=', False),
                           ('date', '<=', limit - relativedelta(years=1))])
        for contract in due.contract_id:
            certificates = (contract._jakh_retention_certificates() & due).sorted(lambda row: (row.date, row.approval_sequence))
            if not certificates:
                continue
            user = (contract.finance_approved_by | contract.project_id.user_id).filtered('active')[:1]
            speaking = contract.with_context(lang=user.lang) if user else contract
            message = speaking.env._(
                'Retention from %(names)s is still held. VAT on it can fall due from %(date)s, even if the client has not paid it. '
                'Release it with a tax invoice, or ask a tax agent for the date that applies.',
                names=', '.join(certificates.mapped('name')),
                date=format_date(speaking.env, certificates[0]._jakh_retention_vat_date(), date_format='d MMMM yyyy'))
            if user:
                contract.activity_schedule('mail.mail_activity_data_todo', date_deadline=today, user_id=user.id,
                                           summary=speaking.env._('Retention held for a year: VAT can fall due'), note=message)
            contract.message_post(body=message)
            certificates._transition(retention_vat_reminded=True)
        return True
