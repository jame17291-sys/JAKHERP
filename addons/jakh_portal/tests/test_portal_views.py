"""Read models hand templates plain values only, never a recordset; synthetic DB only."""
from odoo.models import BaseModel
from odoo.tests import tagged

from odoo.addons.jakh_portal.controllers import views

from .common import PortalCase


@tagged('post_install', '-at_install', 'jakh')
class TestPortalReadModels(PortalCase):

    def assertPlain(self, value, path='view'):
        self.assertNotIsInstance(value, BaseModel, path)
        if isinstance(value, dict):
            for key, item in value.items():
                self.assertIsInstance(key, str, path)
                self.assertPlain(item, '%s[%r]' % (path, key))
        elif isinstance(value, (list, tuple)):
            for index, item in enumerate(value):
                self.assertPlain(item, '%s[%s]' % (path, index))
        else:
            self.assertIsInstance(value, (str, int, float, bool, type(None)), path)

    def test_every_builder_returns_primitives(self):
        owner = self.env(user=self.client_user)
        consultant = self.env(user=self.engineer_user)
        client, engineer = self.client_member.sudo(), self.engineer_member.sudo()
        built = {
            'projects': views.project_rows(owner, client | self.other_member.sudo()),
            'owner': views.owner_overview(owner, client),
            'consultant': views.consultant_overview(consultant, engineer),
            'certificate': views.certificate_view(owner, client, self.certificate.sudo()),
            'variation': views.variation_view(owner, client, self.variation.sudo()),
            'rfi': views.rfi_view(consultant, engineer, self.rfi.sudo()),
            'submittal': views.submittal_view(consultant, engineer, self.submittal.sudo()),
            'ncr': views.ncr_view(consultant, engineer, self.ncr.sudo()),
            'court': views.court_rows(consultant, engineer),
            'photos': views.photo_rows(owner, self.project.sudo()),
            'registers': [views.rfi_rows(consultant, self.rfi.sudo()), views.submittal_rows(consultant, self.submittal.sudo()),
                          views.ncr_rows(consultant, self.ncr.sudo())],
        }
        for name, value in built.items():
            with self.subTest(builder=name):
                self.assertPlain(value, name)
        self.assertTrue(built['owner']['figures'])
        self.assertEqual({row['type'] for row in built['court']}, {'rfi', 'submittal', 'ncr'})
        self.assertEqual(len(built['projects']), 2)

    def test_figures_come_from_this_project_only(self):
        """Another project's invoice to the same client never enters this project's figures."""
        owner = self.env(user=self.client_user)
        before = views.owner_overview(owner, self.client_member.sudo())['figures']
        unit = self.env.ref('uom.product_uom_unit')
        wbs = self.env['jakh.wbs'].with_user(self.manager).create({'name': 'Second job', 'code': 'PRT-02',
            'project_id': self.other_project.id, 'budget_amount': 5000})
        wbs.action_release()
        contract = self.env['jakh.project.contract'].with_user(self.manager).create({
            'name': 'Second contract, same client', 'project_id': self.other_project.id, 'partner_id': self.client.id,
            'journal_id': self.contract.journal_id.id, 'income_account_id': self.contract.income_account_id.id,
            'line_ids': [(0, 0, {'name': 'Slab', 'code': 'S-1', 'wbs_id': wbs.id, 'uom_id': unit.id, 'quantity': 5, 'unit_price': 77})]})
        contract.action_activate()
        certificate = self.env['jakh.payment.certificate'].with_user(self.manager).create({
            'name': 'IPC 1 other', 'contract_id': contract.id,
            'line_ids': [(0, 0, {'contract_line_id': contract.line_ids.id, 'cumulative_quantity': 5})]})
        certificate.action_submit()
        certificate.action_approve()
        certificate.action_create_invoice()
        certificate.invoice_id.action_post()
        self.assertEqual(views.owner_overview(owner, self.client_member.sudo())['figures'], before)
