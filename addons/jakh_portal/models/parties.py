"""Project parties: who the Employer and the Engineer are on a project, and which of their
people use the portals.

A party is a company appointed on a project: the Employer (the owner), its representative or
project management consultant, the Engineer (supervision consultant) or a sub-consultant. Its
members are the contacts who sign in to the portal. Each member holds one role on a project and a
level: a viewer reads, a reviewer answers and comments, a signatory may later make binding acts
once a second internal person approves the appointment letter.

Portal pages follow live memberships only. The values that grant access (portal user, level,
amounts, dates, revocation) are written by the external-access wizard under sudo, never by a
form or a remote call, and every change is audited with its before and after values. Revoking a
member also cuts off project invoices, orders and downloads. Another current project
grant may remain; archiving the sign-in ends the whole account.
"""
from dateutil.relativedelta import relativedelta

from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_core.workflow import has_server_defaults

ROLES = [('employer', 'Employer / owner'), ('employer_rep', "Employer's representative"),
         ('pmc', 'Project management consultant'), ('engineer', 'Engineer / supervision consultant'),
         ('sub_consultant', 'Sub-consultant'), ('supplier', 'Supplier'), ('subcontractor', 'Subcontractor')]
OWNER_ROLES = ('employer', 'employer_rep', 'pmc')
CONSULTANT_ROLES = ('engineer', 'sub_consultant')
# Who may acknowledge certificates and answer priced variations, as client contacts could before.
RESPONDING_OWNER_ROLES = ('employer', 'employer_rep')
LEVELS = [('viewer', 'Viewer: reads'), ('reviewer', 'Reviewer: answers and comments'),
          ('signatory', 'Signatory: binding acts')]
LEVEL_RANK = {'viewer': 0, 'reviewer': 1, 'signatory': 2}
# What each role reads in the portal; the member's level decides whether it may also answer.
# The Employer reads RFIs and approved submittals; claims and incidents are never shown in the portals.
# NCRs carry no discipline, so sub-consultants (who work on their own disciplines) do not see them:
# only the Engineer verifies a correction.
ROLE_TOOLS = {
    'employer': {'overview', 'money', 'photos', 'rfi', 'submittal', 'ncr', 'changes'},
    'employer_rep': {'overview', 'money', 'photos', 'rfi', 'submittal', 'ncr', 'changes'},
    'pmc': {'overview', 'money', 'photos', 'rfi', 'submittal', 'ncr', 'changes'},
    'supplier': {'supplier'},
    'subcontractor': {'supplier', 'subcontract'},
    'engineer': {'inspection', 'overview', 'photos', 'rfi', 'submittal', 'ncr', 'changes', 'court'},
    'sub_consultant': {'overview', 'photos', 'rfi', 'submittal', 'court'},
}
INVITERS = ('jakh_core.group_manager', 'jakh_core.group_document_controller', 'jakh_core.group_project_manager')
INVITATION_MONTHS = 12
EXPIRY_WARNING_DAYS = 14


def require_inviter(env, project):
    """Directors and document controllers set up any project's parties; a project manager only their own."""
    user = env.user
    if user.has_group('jakh_core.group_manager') or user.has_group('jakh_core.group_document_controller'):
        return True
    if user.has_group('jakh_core.group_project_manager') and project.user_id == user:
        return True
    raise AccessError(env._('A director, a document controller or this project\'s manager gives portal access.'))


class ProjectParty(models.Model):
    _name = 'jakh.project.party'
    _description = 'Project party'
    _inherit = ['mail.thread']
    _check_company_auto = True
    _order = 'project_id, role, id'
    _rec_names_search = ['partner_id', 'project_id']

    project_id = fields.Many2one('project.project', required=True, index=True, ondelete='restrict', tracking=True)
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    contract_id = fields.Many2one('jakh.project.contract', domain="[('project_id', '=', project_id)]", ondelete='restrict',
                                  tracking=True, help='The contract this appointment belongs to, when the project has several.')
    partner_id = fields.Many2one('res.partner', string='Company', required=True, index=True, ondelete='restrict', tracking=True,
                                 domain=[('parent_id', '=', False)])
    role = fields.Selection(ROLES, required=True, tracking=True)
    appointment_reference = fields.Char(tracking=True, help='The appointment letter or contract clause that names this party.')
    authority_letter = fields.Binary(string='Authority letter', attachment=True, copy=False,
                                     help='Needed before a contact of this party can be a signatory.')
    authority_letter_name = fields.Char()
    authority_note = fields.Text(string='Limits of authority',
                                 help='For example: Particular Conditions 3.2, the Employer approves variations above a stated value.')
    date_from = fields.Date(string='Appointed from')
    date_to = fields.Date(string='Appointed until')
    state = fields.Selection([('draft', 'Draft'), ('active', 'Active'), ('ended', 'Ended')], default='draft',
                             required=True, readonly=True, tracking=True, string='Status')
    origin = fields.Selection([('manual', 'Set up by the contractor'), ('migration', 'Migrated from the client portal')],
                              default='manual', required=True, readonly=True)
    member_ids = fields.One2many('jakh.project.party.member', 'party_id', string='Portal contacts', readonly=True)
    member_count = fields.Integer(compute='_compute_member_count', string='Portal contacts (count)')

    _server_fields = {'state', 'origin', 'member_ids'}
    _locked_fields = {'project_id', 'contract_id', 'partner_id', 'role'}
    _audited_fields = ('appointment_reference', 'authority_note', 'date_from', 'date_to', 'authority_letter_name')

    @api.depends('partner_id', 'role')
    def _compute_display_name(self):
        roles = dict(self._fields['role']._description_selection(self.env))
        for party in self:
            party.display_name = '%s · %s' % (party.partner_id.name or '', roles.get(party.role, ''))

    @api.depends('member_ids.state')
    def _compute_member_count(self):
        for party in self:
            party.member_count = len(party.member_ids.filtered(lambda member: member.state == 'active'))

    @api.constrains('partner_id', 'contract_id', 'project_id', 'role', 'state')
    def _check_party(self):
        companies = self.env['res.company'].sudo().search([]).partner_id
        for party in self:
            partner = party.partner_id
            if partner != partner.commercial_partner_id:
                raise ValidationError(_('Appoint the company itself; its people become portal contacts.'))
            if partner in companies:
                raise ValidationError(_('One of our own companies cannot be a client or consultant party.'))
            if party.contract_id and party.contract_id.project_id != party.project_id:
                raise ValidationError(_('The contract must belong to the party\'s project.'))
            if party.state == 'active' and party.role in ('employer', 'engineer') and party.origin != 'migration':
                domain = [('id', '!=', party.id), ('state', '=', 'active'), ('role', '=', party.role),
                          ('origin', '!=', 'migration'), ('project_id', '=', party.project_id.id),
                          ('contract_id', '=', party.contract_id.id)]
                if self.sudo().search_count(domain):
                    raise ValidationError(_('A contract (or a project without one) has one active Employer and one active Engineer.'))

    @api.model_create_multi
    def create(self, values_list):
        if (has_server_defaults(self.env, self._server_fields)
                or any(set(values) & self._server_fields for values in values_list)):
            raise AccessError(_('Party states are set by the party actions.'))
        parties = super().create(values_list)
        if not self.env.su:
            for party in parties:
                require_inviter(self.env, party.project_id)
        return parties

    def write(self, values):
        if set(values) & self._server_fields:
            raise AccessError(_('Party states are set by the party actions.'))
        if set(values) & self._locked_fields and self.filtered(lambda party: party.state != 'draft'):
            raise UserError(_('An appointed party keeps its company, role, project and contract. End it and appoint a new party.'))
        if not self.env.su and set(values) - {'message_main_attachment_id'}:
            for party in self:
                require_inviter(self.env, party.project_id)
        audited = [name for name in self._audited_fields if name in values] + (['authority_letter'] if 'authority_letter' in values else [])
        before = {party.id: {name: str(party[name] or '') for name in audited if name != 'authority_letter'} for party in self}
        result = super().write(values)
        if audited:
            for party in self:
                after = {name: str(party[name] or '') for name in audited if name != 'authority_letter'}
                self.env['jakh.audit.event']._append(party.company_id, 'party.changed', party, {
                    'before': before[party.id], 'after': after, 'authority_letter_changed': 'authority_letter' in values})
        return result

    def unlink(self):
        if self.filtered(lambda party: party.state != 'draft' or party.member_ids):
            raise UserError(_('Only a draft party without portal contacts can be deleted; end an appointed party instead.'))
        return super().unlink()

    def _transition(self, **values):
        self.check_access('write')
        result = super().write(values)
        for party in self:
            self.env['jakh.audit.event']._append(party.company_id, 'party.' + party.state, party, {
                'role': party.role, 'partner_id': party.partner_id.id, 'contract_id': party.contract_id.id})
        return result

    def action_activate(self):
        for party in self:
            require_inviter(self.env, party.project_id)
            if party.state != 'draft':
                raise UserError(_('Only a draft party can be appointed.'))
            party._transition(state='active')
        return True

    def action_end(self):
        for party in self:
            require_inviter(self.env, party.project_id)
            if party.state != 'active':
                raise UserError(_('Only an appointed party can be ended.'))
            party._transition(state='ended')
        return True

    def action_invite(self):
        self.ensure_one()
        require_inviter(self.env, self.project_id)
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.external.access', 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new',
                'name': _('Give portal access'),
                'context': {'default_project_id': self.project_id.id, 'default_party_id': self.id}}

    # ------------------------------------------------------------------ migration from 20.0.1

    @api.model
    def _jakh_migrate_portal(self):
        """Move the partner-based client portal to memberships without anyone losing access.

        Each client company of a project (the project's customer and the customer on each of its
        contracts) becomes an Employer party that follows all of that client's contracts on the
        project, as the partner-based portal did. Every active portal user who works for that company
        (in Odoo 20 the commercial partner is the topmost parent) becomes a reviewer member, which
        keeps today's powers (acknowledge or dispute certificates, answer priced variations), with no
        end date and the project manager as inviter; the project's company is added to the user's
        companies, as the access wizard does. Archived sign-ins stay cut off. Projects without a legal
        entity hold no construction records and are skipped.

        Construction projects (a WBS, a location or a contract) stop using Odoo's own project
        sharing (/my/projects, /my/tasks): both portal settings become employees-only, and the
        collaborators Odoo removes are kept in the audit. Other projects keep their sharing.
        Runs once from the 20.0.2.0.0 migration; safe to rerun.
        """
        env = self.env(su=True)
        cr = env.cr
        cr.execute("""UPDATE jakh_client_response response SET project_id = contract.project_id
                        FROM jakh_payment_certificate certificate
                        JOIN jakh_project_contract contract ON contract.id = certificate.contract_id
                       WHERE response.certificate_id = certificate.id AND response.project_id IS NULL""")
        cr.execute("""UPDATE jakh_client_response response SET project_id = variation.project_id
                        FROM jakh_project_variation variation
                       WHERE response.variation_id = variation.id AND response.project_id IS NULL""")
        cr.execute("UPDATE jakh_client_response SET kind = 'decision' WHERE kind IS NULL")
        env['jakh.client.response'].invalidate_model()
        projects = env['project.project'].with_context(active_test=False).search([])
        Contract = env['jakh.project.contract']
        shared = projects.filtered(lambda project: project.privacy_visibility in ('portal', 'invited_users') and project.company_id
                                   and (project.jakh_wbs_ids or project.jakh_location_ids
                                        or Contract.search_count([('project_id', '=', project.id)], limit=1)))
        for project in shared:
            env['jakh.audit.event']._append(project.company_id, 'project.sharing_ended', project, {
                'privacy_visibility': project.privacy_visibility,
                'collaborators': [(row.partner_id.id, row.access_mode) for row in project.collaborator_ids]})
        shared.write({'privacy_visibility': 'employees'})
        for field, default in (('jakh_rfi_days', 7), ('jakh_submittal_days', 14), ('jakh_ncr_days', 7)):
            projects.filtered(lambda project: not project[field]).write({field: default})
        Party, Member = env['jakh.project.party'], env['jakh.project.party.member']
        Users = env['res.users']
        ours = env['res.company'].search([]).partner_id
        created = Party
        for project in projects.filtered('company_id'):
            contracts = Contract.search([('project_id', '=', project.id)])
            partners = (project.partner_id.commercial_partner_id | contracts.partner_id.commercial_partner_id)
            for partner in partners - ours:
                if Party.search_count([('project_id', '=', project.id), ('partner_id', '=', partner.id)]):
                    continue
                party = Party.create({'project_id': project.id, 'partner_id': partner.id, 'role': 'employer',
                                      'appointment_reference': _('Client of the project before the 20.0.2 portal')})
                super(ProjectParty, party).write({'state': 'active', 'origin': 'migration'})
                users = Users.search([('share', '=', True), ('partner_id', 'child_of', partner.id)])
                for user in users:
                    if Member.search_count([('project_id', '=', project.id), ('user_id', '=', user.id), ('state', '=', 'active')]):
                        continue
                    if project.company_id not in user.company_ids:
                        user.write({'company_ids': [Command.link(project.company_id.id)]})
                    Member.create({'party_id': party.id, 'partner_id': user.partner_id.id, 'user_id': user.id,
                                   'level': 'reviewer', 'show_amounts': True, 'invited_by': project.user_id.id,
                                   'function': user.partner_id.function})
                env['jakh.audit.event']._append(project.company_id, 'party.migrated', party, {
                    'partner_id': partner.id, 'members': party.member_ids.user_id.ids})
                created |= party
        return created


class PartyMember(models.Model):
    _name = 'jakh.project.party.member'
    _description = 'Project party portal contact'
    _check_company_auto = True
    _order = 'party_id, id'
    _rec_names_search = ['partner_id', 'user_id']

    party_id = fields.Many2one('jakh.project.party', required=True, ondelete='cascade', index=True, readonly=True)
    project_id = fields.Many2one(related='party_id.project_id', store=True, index=True)
    company_id = fields.Many2one(related='party_id.company_id', store=True, index=True)
    role = fields.Selection(related='party_id.role', store=True)
    partner_id = fields.Many2one('res.partner', string='Contact', required=True, readonly=True, ondelete='restrict')
    user_id = fields.Many2one('res.users', string='Portal user', readonly=True, ondelete='restrict', index=True)
    function = fields.Char(string='Job title')
    level = fields.Selection(LEVELS, required=True, default='viewer', readonly=True)
    show_amounts = fields.Boolean(string='Sees amounts', readonly=True,
                                  help="Employer contacts always see their own invoices in the standard portal pages, so amounts stay shown for them.")
    discipline_ids = fields.Many2many('jakh.discipline', 'jakh_party_member_discipline_rel', 'member_id', 'discipline_id',
                                      string='Disciplines', help='A sub-consultant sees only the RFIs and submittals of these disciplines.')
    date_from = fields.Date(string='Access from', readonly=True)
    date_to = fields.Date(string='Access until', readonly=True, help='Empty: no end date (migrated client contacts).')
    invited_by = fields.Many2one('res.users', readonly=True)
    signatory_approved_by = fields.Many2one('res.users', string='Signatory approved by', readonly=True)
    signatory_approved_at = fields.Datetime(readonly=True)
    revoked_at = fields.Datetime(readonly=True)
    revoked_by = fields.Many2one('res.users', readonly=True)
    revoke_reason = fields.Text(readonly=True)
    expiry_warned = fields.Boolean(readonly=True)
    state = fields.Selection([('active', 'Active'), ('expired', 'Expired'), ('revoked', 'Revoked')], default='active',
                             required=True, readonly=True, string='Status')
    last_seen = fields.Datetime(related='user_id.login_date', string='Last sign-in')

    _server_fields = {'party_id', 'partner_id', 'user_id', 'level', 'show_amounts', 'date_from', 'date_to', 'invited_by',
                      'signatory_approved_by', 'signatory_approved_at', 'revoked_at', 'revoked_by', 'revoke_reason',
                      'expiry_warned', 'state'}

    @api.depends('partner_id', 'role')
    def _compute_display_name(self):
        roles = dict(self.env['jakh.project.party']._fields['role']._description_selection(self.env))
        for member in self:
            member.display_name = '%s · %s' % (member.partner_id.name or '', roles.get(member.role, ''))

    @api.constrains('partner_id', 'user_id', 'party_id', 'state', 'discipline_ids')
    def _check_member(self):
        for member in self:
            if member.partner_id.commercial_partner_id != member.party_id.partner_id:
                raise ValidationError(_('A portal contact must work for the party\'s company.'))
            if member.discipline_ids.filtered(lambda discipline: discipline.company_id != member.company_id):
                raise ValidationError(_('The disciplines must belong to the project\'s company.'))
            if member.user_id and (not member.user_id.share or member.user_id.partner_id != member.partner_id):
                raise ValidationError(_('A portal contact signs in with a portal account of their own.'))
            if member.user_id and member.state == 'active' and self.sudo().search_count([
                    ('id', '!=', member.id), ('project_id', '=', member.project_id.id),
                    ('user_id', '=', member.user_id.id), ('state', '=', 'active')]):
                raise ValidationError(_('A portal user holds one role per project.'))

    @api.model_create_multi
    def create(self, values_list):
        if has_server_defaults(self.env, self._server_fields) or not self.env.su:
            raise AccessError(_('Portal contacts are added with Give portal access.'))
        members = super().create(values_list)
        for member in members:
            if member.role == 'employer':
                super(PartyMember, member).write({'show_amounts': True})
        return members

    def write(self, values):
        if set(values) & self._server_fields and not self.env.su:
            raise AccessError(_('Use Give portal access or Revoke to change what a portal contact can do.'))
        if not self.env.su:
            # Disciplines decide what a sub-consultant reads: the same people who give access change them.
            for member in self:
                require_inviter(self.env, member.project_id)
        before = {member.id: member.discipline_ids.ids for member in self} if 'discipline_ids' in values else {}
        result = super().write(values)
        if before:
            for member in self:
                self.env['jakh.audit.event']._append(member.company_id, 'external_access.disciplines', member, {
                    'before': before[member.id], 'after': member.discipline_ids.ids})
        return result

    def unlink(self):
        raise UserError(_('Portal contacts are kept as access history; revoke them instead.'))

    # ------------------------------------------------------------------ access checks

    @api.model
    def _jakh_live(self, user=None, project=None):
        """The live memberships of a portal user (sudo records: read them through read models only)."""
        user = user or self.env.user
        if not user.active or not user.share:
            return self.sudo().browse()
        today = fields.Date.context_today(user)
        domain = [('user_id', '=', user.id), ('state', '=', 'active'), ('party_id.state', '=', 'active'),
                  ('company_id', 'in', user.company_ids.ids),
                  '|', ('date_from', '=', False), ('date_from', '<=', today),
                  '|', ('date_to', '=', False), ('date_to', '>=', today),
                  '|', ('party_id.date_from', '=', False), ('party_id.date_from', '<=', today),
                  '|', ('party_id.date_to', '=', False), ('party_id.date_to', '>=', today)]
        if project is not None:
            domain.append(('project_id', '=', project.id))
        return self.sudo().search(domain)

    def _jakh_level(self):
        """A signatory acts as a reviewer until a second person approves the appointment."""
        self.ensure_one()
        if self.level == 'signatory' and not self.signatory_approved_at:
            return 'reviewer'
        return self.level

    def _jakh_can(self, tool, level='viewer'):
        self.ensure_one()
        return tool in ROLE_TOOLS.get(self.role, ()) and LEVEL_RANK[self._jakh_level()] >= LEVEL_RANK[level]

    def _jakh_amounts(self):
        """Employer contacts see the amounts on their own invoices anyway; others only when allowed."""
        self.ensure_one()
        return self.role in OWNER_ROLES and (self.role == 'employer' or self.show_amounts)

    # ------------------------------------------------------------------ actions

    def action_revoke(self):
        self.ensure_one()
        require_inviter(self.env, self.project_id)
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.member.revoke', 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new',
                'name': _('Revoke portal access'), 'context': {'default_member_id': self.id}}

    def action_approve_signatory(self):
        """The second, independent approval of a signatory: a director or commercial user, not the inviter."""
        for member in self:
            if not (self.env.user.has_group('jakh_core.group_manager') or self.env.user.has_group('jakh_core.group_commercial')):
                raise AccessError(_('A director or a commercial user approves signatories.'))
            if member.level != 'signatory' or member.signatory_approved_at or member.state != 'active':
                raise UserError(_('Only an active signatory waiting for approval can be approved.'))
            if member.invited_by == self.env.user:
                raise UserError(_('The person who invited this contact cannot also approve them as a signatory.'))
            party = member.party_id
            if not (party.appointment_reference and party.authority_letter):
                raise UserError(_('Record the appointment reference and upload the authority letter on the party first.'))
            member.check_access('read')
            member.sudo().write({'signatory_approved_by': self.env.uid, 'signatory_approved_at': fields.Datetime.now()})
            self.env['jakh.audit.event']._append(member.company_id, 'external_access.signatory_approved', member, {
                'user_id': member.user_id.id, 'party_id': party.id})
        return True

    @api.model
    def _cron_expire(self):
        """End lapsed access and warn the inviter two weeks before an end date."""
        today = fields.Date.context_today(self)
        Member = self.sudo()
        for member in Member.search([('state', '=', 'active'), ('date_to', '!=', False), ('date_to', '<', today)]):
            member.write({'state': 'expired'})
            self.env['jakh.audit.event'].sudo()._append(member.company_id, 'external_access.expired', member, {
                'user_id': member.user_id.id})
            if not member.party_id.member_ids.filtered(lambda row: row.state == 'active'):
                manager = member.project_id.user_id
                member.party_id.message_post(body=_('No portal contact of %(party)s has access any more.',
                                                    party=member.party_id.display_name),
                                             partner_ids=manager.partner_id.ids if manager and not manager.share else [])
        warn_until = today + relativedelta(days=EXPIRY_WARNING_DAYS)
        for member in Member.search([('state', '=', 'active'), ('expiry_warned', '=', False), ('date_to', '!=', False),
                                     ('date_to', '<=', warn_until)]):
            user = member.invited_by if member.invited_by and not member.invited_by.share else member.project_id.user_id
            if user:
                member.party_id.message_post(
                    body=_('Portal access of %(contact)s ends on %(date)s. Give portal access again to extend it.',
                           contact=member.partner_id.name, date=member.date_to),
                    partner_ids=user.partner_id.ids)
            member.write({'expiry_warned': True})
        return True
