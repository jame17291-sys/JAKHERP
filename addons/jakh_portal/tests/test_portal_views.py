"""Read models hand templates plain values only, never a recordset, and the owner figures follow
the engine's own rules; synthetic DB only."""
from datetime import timedelta

from odoo import Command, fields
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

    def figure(self, figures, label):
        return next(row['value'] for group in ('sum', 'cash', 'retention', 'advance') for row in figures[group] if row['label'] == label)

    def zero(self, owner):
        return views.money(owner, 0.0, self.project.company_id.currency_id)

    def add_contract(self, partner, code, quantity):
        """Another active contract on the tower, with its own released WBS line at 100 per unit."""
        wbs = self.env['jakh.wbs'].with_user(self.manager).create({'name': 'Portal ' + code, 'code': code, 'project_id': self.project.id})
        wbs.action_release()
        contract = self.env['jakh.project.contract'].with_user(self.manager).create({
            'name': 'Portal contract ' + code, 'project_id': self.project.id, 'partner_id': partner.id,
            'journal_id': self.contract.journal_id.id, 'income_account_id': self.contract.income_account_id.id,
            'line_ids': [Command.create({'name': code, 'code': code, 'wbs_id': wbs.id, 'uom_id': self.env.ref('uom.product_uom_unit').id,
                                         'quantity': quantity, 'unit_price': 100})]})
        contract.action_activate()
        return contract

    def test_a_reversed_invoice_is_neither_invoiced_nor_paid(self):
        owner = self.env(user=self.client_user)
        before = views.owner_overview(owner, self.client_member.sudo())['figures']
        self.assertNotEqual(self.figure(before, ('صدرت الفاتورة' if self.env.lang == 'ar_001' else 'Invoiced')), self.zero(owner))
        credit = self.certificate.invoice_id._reverse_moves([{'invoice_date': fields.Date.today(), 'date': fields.Date.today()}],
                                                            cancel=True)
        self.assertEqual((credit.state, self.certificate.invoice_id.payment_state), ('posted', 'reversed'))
        self.assertEqual(self.certificate.state, 'invoiced', 'acknowledging the reversal is a separate finance step')
        after = views.owner_overview(owner, self.client_member.sudo())['figures']
        for label in (('صدرت الفاتورة' if self.env.lang == 'ar_001' else 'Invoiced'), ('مدفوعة' if self.env.lang == 'ar_001' else 'Paid'), ('المستحق' if self.env.lang == 'ar_001' else 'Outstanding')):
            with self.subTest(label=label):
                self.assertEqual(self.figure(after, label), self.zero(owner))

    def test_retention_is_released_once_its_invoice_is_posted(self):
        owner = self.env(user=self.client_user)
        before = views.owner_overview(owner, self.client_member.sudo())['figures']
        self.assertEqual(self.figure(before, ('المحتجزات المُفرج عنها' if self.env.lang == 'ar_001' else 'Retention released')), self.zero(owner))
        release = self.env['jakh.contract.cash.document'].with_user(self.manager).create({
            'name': 'Retention release 1', 'contract_id': self.contract.id, 'kind': 'retention', 'amount': 40,
            'reason': 'Taking over certificate'})
        release.action_submit()
        release.action_approve()
        approved = views.owner_overview(owner, self.client_member.sudo())['figures']
        self.assertEqual(approved['retention'], before['retention'], 'a contractor approval is not a release to the Employer')
        release.action_create_invoice()
        release.invoice_id.action_post()
        posted = views.owner_overview(owner, self.client_member.sudo())['figures']
        self.assertEqual(self.figure(posted, ('المحتجزات المُفرج عنها' if self.env.lang == 'ar_001' else 'Retention released')), views.money(owner, 40, self.project.company_id.currency_id))
        self.assertEqual(self.figure(posted, ('المحتجزات القائمة' if self.env.lang == 'ar_001' else 'Retention held')), self.zero(owner))

    def test_actual_progress_counts_every_contract_line(self):
        """A WBS line without accepted progress is 0 %, not left out of the weighting."""
        second = self.add_contract(self.client, 'PRT-09', 90)  # 9,000 against the first contract's 1,000
        progress = self.env['jakh.project.schedule.progress'].with_user(self.manager).create({
            'name': 'Week 12', 'source_system': 'verified', 'external_id': 'PRT-PROG-1', 'source_reference': 'Site survey',
            'project_id': self.project.id, 'wbs_id': self.wbs.id, 'as_of_date': fields.Date.today(),
            'planned_value': 100, 'earned_value': 50, 'progress_percent': 50})
        progress.action_submit()
        progress.action_accept()
        result = views.progress(self.env(user=self.client_user), self.project.sudo(), (self.contract | second).sudo())
        self.assertEqual(result['actual_value'], 5.0)

    def test_change_events_follow_the_members_contracts(self):
        """On a project with two Employers, each sees the change events of its own contract only."""
        second = self.add_contract(self.other_client, 'PRT-08', 5)
        other_party = self.appoint(self.project, self.other_client, 'employer', second)
        other_user = self.user('portal.second.employer', 'base.group_portal', self.other_client)
        other_member = self.grant(other_party, other_user)
        event = self.env['jakh.change.event'].with_user(self.manager).create({
            'title': 'Second contract canopy', 'project_id': self.project.id, 'contract_id': second.id,
            'description': 'Canopy added', 'share_with_parties': True})
        names = lambda member: {row['name'] for row in views.change_rows(self.env(user=member.user_id), member.sudo())}
        self.assertNotIn(event.name, names(self.client_member))
        self.assertNotIn(self.event.name, names(self.client_member), 'an event without a contract is not tied to this Employer')
        self.assertIn(event.name, names(other_member))
        self.assertEqual(names(self.engineer_member), {event.name, self.event.name}, 'the Engineer follows every contract')
        # The register status is typed by the contractor: never presented as a submission to the Employer.
        event.with_user(self.manager).write({'state': 'submitted'})
        attention = views.owner_overview(self.env(user=other_user), other_member.sudo())['attention']
        self.assertFalse([row for row in attention if event.name in row['text']])

    def test_certificate_status_follows_the_invoice(self):
        owner = self.env(user=self.client_user)
        self.assertEqual(views.certificate_view(owner, self.client_member.sudo(), self.certificate.sudo())['state'], ('صدرت الفاتورة' if self.env.lang == 'ar_001' else 'Invoice issued'))
        self.pending.with_user(self.manager).action_approve()
        self.pending.with_user(self.manager).action_create_invoice()
        self.assertEqual((self.pending.state, self.pending.invoice_id.state), ('invoiced', 'draft'))
        self.assertEqual(views.certificate_view(owner, self.client_member.sudo(), self.pending.sudo())['state'],
                         ('معتمدة من المقاول' if self.env.lang == 'ar_001' else 'Approved by the contractor'), 'a draft invoice is not issued to the client')
