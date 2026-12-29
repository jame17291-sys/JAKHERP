"""Shared synthetic fixture for the portal tests (fresh synthetic database only).

One project with an Employer, a project management consultant, an Engineer and an MEP
sub-consultant; a finance-approved, invoiced certificate with real figures; a priced variation; a
shared site photo; RFIs, a submittal and a shared NCR waiting for the Engineer. Contacts that must
never see the project: another project's client, an expired and a revoked contact, a
subcontractor, a contact of another company's project and an employee without a membership.
Internal values that must never reach a portal page carry sentinels.
"""
import base64
from datetime import timedelta

from odoo import Command, fields
from odoo.tests import HttpCase
from odoo.tests.common import new_test_user

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')
PDF = b'%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\ntrailer << /Root 1 0 R >>\n%%EOF\n'
CONTEXT = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
SENTINEL_AMOUNT = 987654.32
SENTINEL_TEXT = 'ZXQ-INTERNAL-SENTINEL'


class PortalCase(HttpCase):

    @classmethod
    def user(cls, login, groups, partner=None, company=None):
        company = company or cls.env.company
        user = new_test_user(cls.env, login=login, groups=groups, context=CONTEXT, company_id=company.id,
                             company_ids=[Command.set(company.ids)])
        if partner:
            user.partner_id.write({'parent_id': partner.id, 'email': login + '@example.com'})
        return user

    @classmethod
    def grant(cls, party, user, level='reviewer', show_amounts=True, disciplines=None):
        """Give portal access the only supported way: the external-access wizard, as the project manager."""
        wizard = cls.env['jakh.external.access'].with_user(cls.manager).create({
            'project_id': party.project_id.id, 'party_id': party.id, 'contact_id': user.partner_id.id, 'level': level,
            'show_amounts': show_amounts, 'discipline_ids': [Command.set((disciplines or cls.env['jakh.discipline']).ids)],
            'send_invitation': False})
        wizard.action_apply()
        return cls.env['jakh.project.party.member'].search([('party_id', '=', party.id), ('user_id', '=', user.id)])

    @classmethod
    def appoint(cls, project, partner, role, contract=None):
        party = cls.env['jakh.project.party'].with_user(cls.manager).create({
            'project_id': project.id, 'partner_id': partner.id, 'role': role, 'contract_id': contract.id if contract else False,
            'appointment_reference': 'Appointment letter %s' % partner.name})
        party.action_activate()
        return party

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        cls.company = cls.env.company
        cls.manager = cls.user('portal.manager', 'jakh_core.group_manager')
        cls.controller = cls.user('portal.controller', 'jakh_core.group_document_controller')
        cls.technical = cls.user('portal.technical', 'jakh_core.group_technical')
        cls.quality = cls.user('portal.quality', 'jakh_core.group_quality')
        cls.staff = cls.user('portal.staff', 'base.group_user')

        def account(code, account_type, reconcile=False):
            return cls.env['account.account'].create({'code': code, 'name': 'Portal ' + code, 'account_type': account_type,
                                                      'reconcile': reconcile, 'company_ids': [Command.set(cls.company.ids)]})
        cls.payable = account('PRT901', 'liability_payable', True)
        cls.expense = account('PRT902', 'expense')
        cls.retention = account('PRT903', 'liability_current')
        cls.advance = account('PRT904', 'asset_prepayments')
        income = account('PRT905', 'income')
        receivable = account('PRT906', 'asset_receivable', True)
        client_retention = account('PRT907', 'asset_current')
        cls.journal = cls.env['account.journal'].create({'name': 'Portal AP', 'code': 'PRA', 'type': 'purchase',
                                                         'company_id': cls.company.id, 'default_account_id': cls.expense.id})
        sales = cls.env['account.journal'].create({'name': 'Portal sales', 'code': 'PRS', 'type': 'sale',
                                                   'company_id': cls.company.id, 'default_account_id': income.id})
        cls.vendor = cls.env['res.partner'].create({'name': 'Portal subcontractor', 'is_company': True,
                                                    'property_account_payable_id': cls.payable.id})
        cls.service = cls.env['product.product'].create({'name': 'Portal installation work', 'type': 'service',
            'purchase_ok': True, 'purchase_method': 'receive', 'property_account_expense_id': cls.expense.id})
        Partner = cls.env['res.partner']
        cls.client = Partner.create({'name': 'Portal client', 'is_company': True, 'property_account_receivable_id': receivable.id})
        cls.other_client = Partner.create({'name': 'Other client', 'is_company': True})
        cls.pmc_firm = Partner.create({'name': 'Portal PMC', 'is_company': True})
        cls.engineer_firm = Partner.create({'name': 'Portal Engineers', 'is_company': True})
        cls.mep_firm = Partner.create({'name': 'Portal MEP consultants', 'is_company': True})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Portal tower', 'company_id': cls.company.id, 'user_id': cls.manager.id, 'partner_id': cls.client.id})
        cls.other_project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Other tower', 'company_id': cls.company.id, 'user_id': cls.manager.id, 'partner_id': cls.other_client.id})
        Discipline = cls.env['jakh.discipline']
        cls.mep = Discipline.create({'name': 'Portal MEP', 'code': 'PRT-MEP', 'company_id': cls.company.id})
        cls.structure = Discipline.create({'name': 'Portal structure', 'code': 'PRT-STR', 'company_id': cls.company.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'Portal frame', 'code': 'PRT-01',
            'project_id': cls.project.id, 'budget_amount': SENTINEL_AMOUNT})
        cls.wbs.action_release()
        unit = cls.env.ref('uom.product_uom_unit')
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.manager).create({
            'name': 'Portal contract', 'project_id': cls.project.id, 'partner_id': cls.client.id, 'journal_id': sales.id,
            'income_account_id': income.id, 'retention_percent': 10, 'retention_cap': 1000,
            'retention_account_id': client_retention.id,
            'line_ids': [Command.create({'name': 'Frame', 'code': 'P-1', 'wbs_id': cls.wbs.id, 'uom_id': unit.id,
                                         'quantity': 10, 'unit_price': 100})]})
        cls.contract.action_activate()
        # Real figures: submitted, finance-approved, invoiced and posted through the normal actions.
        Certificate = cls.env['jakh.payment.certificate'].with_user(cls.manager)
        cls.certificate = Certificate.create({'name': 'IPC 7', 'contract_id': cls.contract.id, 'date': fields.Date.today(),
            'line_ids': [Command.create({'contract_line_id': cls.contract.line_ids.id, 'cumulative_quantity': 4})]})
        cls.certificate.action_submit()
        cls.certificate.action_approve()
        cls.certificate.action_create_invoice()
        cls.certificate.invoice_id.action_post()
        cls.pending = Certificate.create({'name': 'IPC 8', 'contract_id': cls.contract.id, 'date': fields.Date.today(),
            'line_ids': [Command.create({'contract_line_id': cls.contract.line_ids.id, 'cumulative_quantity': 6})]})
        cls.pending.action_submit()
        cls.pending.write({'review_note': SENTINEL_TEXT + ' certificate review note'})
        Variation = cls.env['jakh.project.variation'].with_user(cls.manager)
        common = {'variation_type': 'owner', 'project_id': cls.project.id, 'wbs_id': cls.wbs.id, 'contract_id': cls.contract.id,
                  'partner_id': cls.client.id, 'quantity': 2, 'uom_id': unit.id, 'unit_price': 300, 'estimated_cost': SENTINEL_AMOUNT}
        cls.variation = Variation.create({**common, 'name': 'VO 3', 'description': 'Extra parapet'})
        cls.variation.action_submit()
        cls.variation.action_price()
        cls.unpriced = Variation.create({**common, 'name': 'VO 4', 'description': 'Unpriced canopy'})
        cls.unpriced.action_submit()
        cls.event = cls.env['jakh.change.event'].with_user(cls.manager).create({
            'title': 'Extra parapet instruction', 'project_id': cls.project.id, 'description': 'Parapet raised by 300 mm',
            'rom_cost': SENTINEL_AMOUNT, 'rom_revenue': SENTINEL_AMOUNT, 'time_requested_days': 5, 'share_with_parties': True})
        # A shared, approved diary with a raster photo and an SVG that must never be served.
        diary = cls.env['jakh.site.diary'].with_user(cls.technical).create({
            'project_id': cls.project.id, 'date': fields.Date.today(), 'work_done': 'Level 5 slab poured',
            'delays': SENTINEL_TEXT + ' diary delay', 'share_with_client': True,
            'manpower_line_ids': [Command.create({'trade': 'Carpenters', 'count': 8, 'hours': 8})]})
        cls.photo = cls.env['ir.attachment'].with_user(cls.technical).create({
            'name': 'slab.png', 'raw': PNG, 'mimetype': 'image/png', 'res_model': 'jakh.site.diary', 'res_id': diary.id})
        # Superuser upload keeps the SVG type (Odoo relabels it for other users); the portal must still refuse it.
        cls.svg = cls.env['ir.attachment'].create({
            'name': 'plan.svg', 'raw': b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
            'mimetype': 'image/svg+xml', 'res_model': 'jakh.site.diary', 'res_id': diary.id})
        diary.write({'photo_ids': [Command.link(cls.photo.id), Command.link(cls.svg.id)]})
        diary.action_submit()
        diary.with_user(cls.manager).action_approve()
        cls.diary = diary
        cls.env['jakh.schedule.activity'].create([
            {'project_id': cls.project.id, 'code': 'PRT-A10', 'name': 'Frame to level 5', 'planned_start': fields.Date.today() - timedelta(days=10),
             'planned_finish': fields.Date.today() + timedelta(days=10), 'start': fields.Date.today() - timedelta(days=10),
             'finish': fields.Date.today() + timedelta(days=12), 'percent_complete': 40, 'critical': True},
            {'project_id': cls.project.id, 'code': 'PRT-M1', 'name': 'Roof slab poured', 'milestone': True,
             'planned_start': fields.Date.today() + timedelta(days=30), 'planned_finish': fields.Date.today() + timedelta(days=30)}])

        # Parties and their portal contacts.
        cls.employer = cls.appoint(cls.project, cls.client, 'employer', cls.contract)
        cls.pmc = cls.appoint(cls.project, cls.pmc_firm, 'pmc')
        cls.engineer = cls.appoint(cls.project, cls.engineer_firm, 'engineer')
        cls.sub_consultant = cls.appoint(cls.project, cls.mep_firm, 'sub_consultant')
        cls.other_employer = cls.appoint(cls.other_project, cls.other_client, 'employer')
        portal = 'base.group_portal'
        cls.client_user = cls.user('portal.client', portal, cls.client)
        cls.viewer_user = cls.user('portal.viewer', portal, cls.client)
        cls.pmc_user = cls.user('portal.pmc', portal, cls.pmc_firm)
        cls.engineer_user = cls.user('portal.engineer', portal, cls.engineer_firm)
        cls.mep_user = cls.user('portal.mep', portal, cls.mep_firm)
        cls.other_user = cls.user('portal.other', portal, cls.other_client)
        cls.expired_user = cls.user('portal.expired', portal, cls.engineer_firm)
        cls.revoked_user = cls.user('portal.revoked', portal, cls.client)
        cls.sub_user = cls.user('portal.sub', portal, cls.vendor)
        cls.subcontractor_party = cls.appoint(cls.project, cls.vendor, 'subcontractor')
        cls.subcontractor_member = cls.grant(cls.subcontractor_party, cls.sub_user)
        cls.client_member = cls.grant(cls.employer, cls.client_user)
        cls.viewer_member = cls.grant(cls.employer, cls.viewer_user, level='viewer')
        cls.pmc_member = cls.grant(cls.pmc, cls.pmc_user, level='viewer', show_amounts=False)
        cls.engineer_member = cls.grant(cls.engineer, cls.engineer_user)
        cls.mep_member = cls.grant(cls.sub_consultant, cls.mep_user, disciplines=cls.mep)
        cls.other_member = cls.grant(cls.other_employer, cls.other_user)
        cls.expired_member = cls.grant(cls.engineer, cls.expired_user)
        cls.expired_member.sudo().write({'date_to': fields.Date.today() - timedelta(days=1)})
        cls.revoked_member = cls.grant(cls.employer, cls.revoked_user)
        cls.env['jakh.member.revoke'].with_user(cls.manager).create({
            'member_id': cls.revoked_member.id, 'reason': 'Left the client company'}).action_apply()
        # A member of another company's project: the user's companies do not include it.
        cls.foreign_company = cls.env['res.company'].create({'name': 'Portal other company'})
        cls.foreign_project = cls.env['project.project'].create({'name': 'Foreign tower', 'company_id': cls.foreign_company.id})
        foreign_client = Partner.create({'name': 'Foreign client', 'is_company': True})
        foreign_party = cls.env['jakh.project.party'].create({'project_id': cls.foreign_project.id, 'partner_id': foreign_client.id,
                                                              'role': 'employer'})
        foreign_party._transition(state='active')
        cls.foreign_user = cls.user('portal.foreign', portal, foreign_client)
        cls.env['jakh.project.party.member'].sudo().create({'party_id': foreign_party.id, 'partner_id': cls.foreign_user.partner_id.id,
                                                            'user_id': cls.foreign_user.id, 'level': 'reviewer'})

        # Registers: RFIs (MEP and structure), a draft, a submittal and a shared NCR, all with the Engineer.
        Rfi = cls.env['jakh.rfi'].with_user(cls.technical)
        cls.rfi = Rfi.create({'subject': 'Chilled water riser size', 'project_id': cls.project.id, 'discipline_id': cls.mep.id,
                              'question': 'Drawing M-201 and the schedule disagree on the riser size. Which governs?',
                              'cost_impact': 'yes', 'manager_id': cls.manager.id})
        cls.rfi_structure = Rfi.create({'subject': 'Column C4 cover', 'project_id': cls.project.id, 'discipline_id': cls.structure.id,
                                        'question': 'Confirm 40 mm cover at C4.', 'manager_id': cls.manager.id})
        cls.rfi_draft = Rfi.create({'subject': 'Draft question', 'project_id': cls.project.id, 'question': 'Not sent yet.'})
        (cls.rfi | cls.rfi_structure).action_submit()
        cls.rfi.message_post(body=SENTINEL_TEXT + ' internal chatter note')
        document = cls.env['jakh.document'].with_user(cls.technical).create({
            'name': 'Chiller data sheet', 'code': 'PRT-SUB-001', 'project_id': cls.project.id, 'kind': 'submittal'})
        cls.revision = cls.env['jakh.document.revision'].with_user(cls.technical).create({
            'document_id': document.id, 'name': '00', 'summary': 'Chiller technical submittal', 'reviewer_id': cls.controller.id,
            'due_date': fields.Date.today() + timedelta(days=14)})
        cls.revision_pdf = cls.env['ir.attachment'].with_user(cls.technical).create({
            'name': 'chiller.pdf', 'raw': PDF, 'mimetype': 'application/pdf', 'res_model': cls.revision._name, 'res_id': cls.revision.id})
        cls.revision.action_submit()
        cls.submittal = cls.env['jakh.submittal'].with_user(cls.technical).create({
            'subject': 'Chillers', 'project_id': cls.project.id, 'document_revision_id': cls.revision.id,
            'mar_item_ids': [Command.create({'description': 'Acoustic chiller', 'manufacturer': 'Demo manufacturer',
                                              'standard': '23 64 00', 'evidence_reference': 'chiller.pdf'})],
            'discipline_id': cls.mep.id, 'manager_id': cls.manager.id})
        cls.submittal.action_submit()
        cls.ncr = cls.env['jakh.assurance.case'].with_user(cls.quality).create({
            'name': 'Honeycombing at column C4', 'kind': 'ncr', 'project_id': cls.project.id, 'responsible_id': cls.quality.id,
            'due_date': fields.Date.today() + timedelta(days=7), 'severity': 'high',
            'description': '<p>Honeycombing <b>found</b> after striking.</p>', 'share_with_parties': True})
        cls.ncr.action_submit()
        cls.ncr.action_start()
        cls.ncr.write({'resolution': '<p>Repaired with approved mortar.</p>'})
        cls.ncr.action_resolve()

    def post(self, url, data, files=None):
        return self.url_open(url, data={**data, 'csrf_token': self.csrf_token()}, files=files, allow_redirects=False)

    def login(self, user):
        self.authenticate(user.login, user.login)
