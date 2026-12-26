"""Project parties, portal contacts, external access, revocation, expiry and the 20.0.2 migration; synthetic DB only."""
import base64
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from .common import CONTEXT, PDF, PortalCase


@tagged('post_install', '-at_install', 'jakh')
class TestProjectParties(PortalCase):

    def test_portal_users_have_no_access_rule_on_any_jakh_model(self):
        for xmlid in ('base.group_portal', 'base.group_public'):
            group = self.env.ref(xmlid)
            rows = self.env['ir.access'].sudo().search([('group_id', '=', group.id)])
            self.assertFalse(rows.filtered(lambda row: row.model_id.model.startswith('jakh.')),
                             'portal pages read through memberships and read models, never ACLs')

    def test_party_rules(self):
        Party = self.env['jakh.project.party'].with_user(self.manager)
        second = Party.create({'project_id': self.project.id, 'partner_id': self.vendor.id, 'role': 'engineer'})
        with self.assertRaises(ValidationError):
            second.action_activate()
        contact = self.client_user.partner_id
        with self.assertRaises(ValidationError):
            Party.create({'project_id': self.project.id, 'partner_id': contact.id, 'role': 'pmc'})
        with self.assertRaises(ValidationError):
            Party.create({'project_id': self.project.id, 'partner_id': self.company.partner_id.id, 'role': 'pmc'})
        with self.assertRaises(AccessError):
            Party.create({'project_id': self.project.id, 'partner_id': self.vendor.id, 'role': 'pmc', 'state': 'active'})
        with self.assertRaises(AccessError):
            Party.with_context(default_state='active').create({'project_id': self.project.id, 'partner_id': self.vendor.id, 'role': 'pmc'})
        with self.assertRaises(UserError):
            self.engineer.with_user(self.manager).write({'role': 'employer'})
        with self.assertRaises(ValidationError):
            Party.create({'project_id': self.other_project.id, 'partner_id': self.vendor.id, 'role': 'pmc',
                          'contract_id': self.contract.id})
        self.engineer.with_user(self.manager).write({'appointment_reference': 'Letter ENG-7'})
        event = self.env['jakh.audit.event'].search([('operation', '=', 'party.changed'), ('resource_id', '=', self.engineer.id)])
        self.assertIn('ENG-7', event.details)
        outsider = new_test_user(self.env, login='portal.outsider.pm', groups='jakh_core.group_project_manager', context=CONTEXT)
        with self.assertRaises(AccessError):
            self.env['jakh.project.party'].with_user(outsider).create({'project_id': self.project.id, 'partner_id': self.vendor.id,
                                                                       'role': 'pmc'})

    def test_member_values_are_server_controlled(self):
        Member = self.env['jakh.project.party.member'].with_user(self.manager)
        with self.assertRaises(AccessError):
            Member.create({'party_id': self.engineer.id, 'partner_id': self.engineer_user.partner_id.id, 'level': 'signatory'})
        member = self.engineer_member.with_user(self.manager)
        for values in ({'level': 'signatory'}, {'show_amounts': True}, {'date_to': fields.Date.today() + timedelta(days=900)},
                       {'user_id': self.client_user.id}, {'state': 'active'}):
            with self.subTest(values=values), self.assertRaises(AccessError):
                member.write(values)
        member.write({'function': 'Resident Engineer', 'discipline_ids': [Command.set(self.mep.ids)]})
        self.assertTrue(self.env['jakh.audit.event'].search_count([('operation', '=', 'external_access.disciplines'),
                                                                   ('resource_id', '=', member.id)]))
        # Disciplines decide what a sub-consultant reads: a project manager of another project cannot widen them.
        outsider = new_test_user(self.env, login='portal.outsider.pm3', groups='jakh_core.group_project_manager', context=CONTEXT)
        self.assertTrue(self.mep_member.with_user(outsider).read(['discipline_ids']), 'readable to any project reader')
        with self.assertRaises(AccessError):
            self.mep_member.with_user(outsider).write({'discipline_ids': [Command.set((self.mep | self.structure).ids)]})
        self.assertEqual(self.mep_member.discipline_ids, self.mep)
        foreign = self.env['jakh.discipline'].create({'name': 'Foreign MEP', 'code': 'FRG-MEP', 'company_id': self.foreign_company.id})
        with self.assertRaises(ValidationError):
            self.mep_member.sudo().write({'discipline_ids': [Command.link(foreign.id)]})
        with self.assertRaises(UserError):
            member.unlink()
        with self.assertRaises(ValidationError):
            self.env['jakh.project.party.member'].sudo().create({
                'party_id': self.engineer.id, 'partner_id': self.client_user.partner_id.id, 'user_id': self.client_user.id})
        self.assertEqual(self.client_member.level, 'reviewer')
        self.assertTrue(self.client_member.show_amounts, 'Employer contacts always see amounts')
        self.assertFalse(self.pmc_member.show_amounts)

    def test_external_access_creates_a_portal_only_account(self):
        Wizard = self.env['jakh.external.access'].with_user(self.controller)
        wizard = Wizard.create({'project_id': self.project.id, 'party_id': self.engineer.id, 'contact_name': 'Omar Engineer',
                                'contact_email': 'omar.engineer@example.com', 'contact_lang': 'ar_001', 'level': 'reviewer',
                                'send_invitation': True})
        self.assertIn(('طلبات الاستيضاح' if self.env.lang == 'ar_001' else 'RFIs'), wizard.preview)
        wizard.action_apply()
        user = self.env['res.users'].search([('login', '=', 'omar.engineer@example.com')])
        self.assertTrue(user.share)
        self.assertFalse(user._is_internal())
        self.assertFalse(user.has_group('base.group_user'))
        self.assertTrue(user.has_group('base.group_portal'))
        self.assertIn(self.project.company_id, user.company_ids)
        member = self.env['jakh.project.party.member'].search([('user_id', '=', user.id)])
        self.assertEqual((member.level, member.role, member.invited_by, member.date_to),
                         ('reviewer', 'engineer', self.controller, wizard.date_to))
        self.assertGreater(member.date_to, fields.Date.today() + timedelta(days=360), 'new invitations end after 12 months')
        self.assertTrue(self.env['jakh.audit.event'].search_count([('operation', '=', 'external_access.granted'), ('resource_id', '=', member.id)]))
        # Never take over an existing sign-in, never give portal access to an employee.
        taken = self.env['res.partner'].create({'name': 'Same login', 'email': 'portal.staff', 'parent_id': self.engineer_firm.id})
        with self.assertRaises(UserError):
            Wizard.create({'project_id': self.project.id, 'party_id': self.engineer.id, 'contact_id': taken.id}).action_apply()
        employee = new_test_user(self.env, login='portal.employee.contact', groups='base.group_user', context=CONTEXT)
        employee.partner_id.parent_id = self.engineer_firm
        with self.assertRaises(UserError):
            Wizard.create({'project_id': self.project.id, 'party_id': self.engineer.id, 'contact_id': employee.partner_id.id}).action_apply()
        with self.assertRaises(UserError):
            Wizard.create({'project_id': self.project.id, 'party_id': self.engineer.id, 'contact_id': self.client_user.partner_id.id}).action_apply()
        outsider = new_test_user(self.env, login='portal.outsider.pm2', groups='jakh_core.group_project_manager', context=CONTEXT)
        with self.assertRaises(AccessError):
            self.env['jakh.external.access'].with_user(outsider).create({
                'project_id': self.project.id, 'party_id': self.engineer.id, 'contact_id': self.engineer_user.partner_id.id}).action_apply()

    def test_signatory_needs_the_letter_and_a_second_person(self):
        Wizard = self.env['jakh.external.access'].with_user(self.manager)
        values = {'project_id': self.project.id, 'party_id': self.engineer.id, 'contact_id': self.engineer_user.partner_id.id,
                  'level': 'signatory', 'send_invitation': False}
        with self.assertRaises(UserError):
            Wizard.create(values).action_apply()
        self.engineer.with_user(self.manager).write({'authority_letter': base64.b64encode(PDF).decode(), 'authority_letter_name': 'letter.pdf'})
        Wizard.create(values).action_apply()
        member = self.engineer_member
        self.assertEqual((member.level, member._jakh_level()), ('signatory', 'reviewer'), 'a reviewer until approved')
        with self.assertRaises(UserError):
            member.with_user(self.manager).action_approve_signatory()
        with self.assertRaises(AccessError):
            member.with_user(self.controller).action_approve_signatory()
        director = new_test_user(self.env, login='portal.director', groups='jakh_core.group_manager', context=CONTEXT)
        member.with_user(director).action_approve_signatory()
        self.assertEqual(member._jakh_level(), 'signatory')

    def test_revoke_and_expiry(self):
        Revoke = self.env['jakh.member.revoke'].with_user(self.manager)
        Revoke.create({'member_id': self.viewer_member.id, 'reason': 'Moved to another project', 'archive_user': True}).action_apply()
        self.assertEqual(self.viewer_member.state, 'revoked')
        self.assertFalse(self.viewer_user.active, 'no other membership: the sign-in is removed too')
        self.assertTrue(self.env['jakh.audit.event'].search_count([('operation', '=', 'external_access.revoked'),
                                                                   ('resource_id', '=', self.viewer_member.id)]))
        self.grant(self.appoint(self.other_project, self.mep_firm, 'sub_consultant'), self.mep_user)
        with self.assertRaises(UserError):
            Revoke.create({'member_id': self.mep_member.id, 'reason': 'Scope ended', 'archive_user': True}).action_apply()
        # Expiry: lapsed access ends; the inviter hears two weeks before an end date.
        self.engineer_member.sudo().write({'date_to': fields.Date.today() - timedelta(days=1)})
        self.client_member.sudo().write({'date_to': fields.Date.today() + timedelta(days=10)})
        self.env['jakh.project.party.member']._cron_expire()
        self.assertEqual(self.engineer_member.state, 'expired')
        self.assertTrue(self.client_member.expiry_warned)
        self.assertTrue(self.employer.message_ids.filtered(lambda message: ('ينتهي وصول' if self.env.lang == 'ar_001' else 'ends on') in (message.body or '')))
        self.assertFalse(self.env['jakh.project.party.member']._jakh_live(user=self.engineer_user, project=self.project))

    def test_a_party_appointed_from_a_later_date_is_not_live_yet(self):
        Member = self.env['jakh.project.party.member']
        self.assertTrue(Member._jakh_live(user=self.mep_user, project=self.project))
        self.sub_consultant.with_user(self.manager).write({'date_from': fields.Date.today() + timedelta(days=30)})
        self.assertFalse(Member._jakh_live(user=self.mep_user, project=self.project))

    def test_reactivating_an_archived_sign_in_brings_back_only_the_new_access(self):
        """Archiving the sign-in was how a contact was cut off; a new invitation must not revive old memberships."""
        self.client_user.active = False
        self.grant(self.appoint(self.other_project, self.client, 'pmc'), self.client_user)
        self.assertTrue(self.client_user.active)
        self.assertEqual(self.client_member.state, 'revoked')
        Member = self.env['jakh.project.party.member']
        self.assertFalse(Member._jakh_live(user=self.client_user, project=self.project))
        self.assertTrue(Member._jakh_live(user=self.client_user, project=self.other_project))

    def test_migration_keeps_every_client_contact(self):
        """20.0.1 followed the partner on the project; 20.0.2 follows memberships and loses nobody."""
        legacy_client = self.env['res.partner'].create({'name': 'Legacy client', 'is_company': True})
        contract_client = self.env['res.partner'].create({'name': 'Legacy contract client', 'is_company': True})
        project = self.env['project.project'].with_user(self.manager).create({
            'name': 'Legacy tower', 'company_id': self.company.id, 'user_id': self.manager.id, 'partner_id': legacy_client.id,
            'privacy_visibility': 'portal'})
        wbs = self.env['jakh.wbs'].with_user(self.manager).create({'name': 'Legacy frame', 'code': 'LEG-01', 'project_id': project.id})
        unit = self.env.ref('uom.product_uom_unit')
        self.env['jakh.project.contract'].with_user(self.manager).create({
            'name': 'Legacy contract', 'project_id': project.id, 'partner_id': contract_client.id,
            'line_ids': [Command.create({'name': 'Frame', 'code': 'L-1', 'wbs_id': wbs.id, 'uom_id': unit.id, 'quantity': 1, 'unit_price': 1})]})
        legacy_user = self.user('portal.legacy', 'base.group_portal', legacy_client)
        contract_user = self.user('portal.legacy.contract', 'base.group_portal', contract_client)
        response = self.env['jakh.client.response'].sudo().create({
            'company_id': self.company.id, 'partner_id': self.client.id, 'user_id': self.client_user.id,
            'variation_id': self.variation.id, 'decision': 'approved'})
        self.env.cr.execute('UPDATE jakh_client_response SET project_id = NULL WHERE id = %s', [response.id])
        self.env.invalidate_all()
        Party = self.env['jakh.project.party']
        # An archived sign-in (how a contact was cut off in 20.0.1) must not become a live membership.
        archived_user = self.user('portal.legacy.archived', 'base.group_portal', legacy_client)
        archived_user.active = False
        # A contact of the client's subsidiary works for the client in Odoo 20 (the commercial partner
        # is the topmost parent), so it keeps its access and the migration does not stop on it.
        subsidiary = self.env['res.partner'].create({'name': 'Legacy subsidiary', 'is_company': True, 'parent_id': legacy_client.id})
        subsidiary_user = self.user('portal.legacy.subsidiary', 'base.group_portal', subsidiary)
        self.assertEqual(subsidiary_user.partner_id.commercial_partner_id, legacy_client)
        # A service project that is not construction keeps Odoo's own sharing and its collaborator.
        service = self.env['project.project'].create({'name': 'Legacy service desk', 'company_id': self.company.id,
                                                      'partner_id': legacy_client.id, 'privacy_visibility': 'portal'})
        # A project without a legal entity holds no construction records: skipped, no crash.
        loose = self.env['project.project'].create({'name': 'Legacy loose project', 'company_id': False,
                                                    'partner_id': legacy_client.id, 'privacy_visibility': 'portal'})
        # Shared with invited users only: Odoo's portal pages also follow that setting.
        invited = self.env['project.project'].with_user(self.manager).create({
            'name': 'Legacy invited tower', 'company_id': self.company.id, 'user_id': self.manager.id,
            'partner_id': legacy_client.id, 'privacy_visibility': 'invited_users'})
        self.env['jakh.wbs'].with_user(self.manager).create({'name': 'Invited frame', 'code': 'LEG-02', 'project_id': invited.id})
        # Commercially closed, with an archived task: Odoo clears the task share tokens on a privacy change.
        closed = self.env['project.project'].with_user(self.manager).create({
            'name': 'Legacy closed tower', 'company_id': self.company.id, 'user_id': self.manager.id,
            'partner_id': legacy_client.id, 'privacy_visibility': 'portal'})
        self.env['jakh.wbs'].with_user(self.manager).create({'name': 'Closed frame', 'code': 'LEG-03', 'project_id': closed.id})
        self.env['project.task'].create({'name': 'Handover walk', 'project_id': closed.id})
        closed.with_user(self.manager)._jakh_set_closed(True)
        # Another legal entity's project: the client's existing sign-in was created in this company only.
        foreign = self.env['project.project'].create({'name': 'Legacy foreign tower', 'company_id': self.foreign_company.id,
                                                      'partner_id': legacy_client.id})
        self.assertNotIn(self.foreign_company, legacy_user.company_ids)
        Party._jakh_migrate_portal()
        self.assertEqual(response.project_id, self.project)
        self.assertEqual(project.privacy_visibility, 'employees')
        self.assertEqual((invited.privacy_visibility, closed.privacy_visibility, service.privacy_visibility),
                         ('employees', 'employees', 'portal'))
        self.assertTrue(service.collaborator_ids, 'a non-construction project keeps its collaborators')
        ended = self.env['jakh.audit.event'].search([('operation', '=', 'project.sharing_ended'), ('resource_id', '=', invited.id)])
        self.assertIn(str(legacy_client.id), ended.details, 'the removed collaborators are kept in the audit')
        self.assertFalse(Party.search_count([('project_id', '=', loose.id)]))
        member = self.env['jakh.project.party.member']._jakh_live(user=legacy_user, project=foreign)
        self.assertTrue(member, 'nobody loses a project of another legal entity')
        self.assertIn(self.foreign_company, legacy_user.company_ids)
        self.assertFalse(self.env['jakh.project.party.member'].sudo().search_count([('user_id', '=', archived_user.id)]))
        self.assertTrue(self.env['jakh.project.party.member']._jakh_live(user=subsidiary_user, project=project))
        with self.assertRaises(UserError):
            project.with_user(self.manager).write({'privacy_visibility': 'portal'})
        parties = Party.search([('project_id', '=', project.id)])
        self.assertEqual(set(parties.partner_id.ids), {legacy_client.id, contract_client.id})
        self.assertEqual(set(parties.mapped('origin')), {'migration'})
        self.assertEqual(set(parties.mapped('state')), {'active'})
        self.assertFalse(parties.contract_id, 'a migrated client follows all its contracts on the project, as before')
        for user in (legacy_user, contract_user):
            member = self.env['jakh.project.party.member']._jakh_live(user=user, project=project)
            with self.subTest(user=user.login):
                self.assertEqual((member.level, member.role, member.date_to, member.invited_by), ('reviewer', 'employer', False, self.manager))
                self.assertTrue(member._jakh_can('money', 'reviewer'), 'today\'s powers are kept')
        Party._jakh_migrate_portal()
        self.assertEqual(Party.search_count([('project_id', '=', project.id)]), 2, 'safe to rerun')
        self.assertTrue(self.env['jakh.audit.event'].search_count([('operation', '=', 'party.migrated'), ('resource_id', 'in', parties.ids)]))
