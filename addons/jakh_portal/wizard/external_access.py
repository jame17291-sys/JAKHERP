"""Give a client or consultant contact portal access to one project, or take it away.

This is the only way a portal membership is created or changed. It never touches the reviewed
employee access setup (which refuses portal groups) and never changes the login or email of an
existing account: it reuses a portal account, or creates one with the portal group only, and adds
the project's company to it. The native sign-up email is sent only to an account that has never
signed in. Everything is audited with the values before and after.
"""
from dateutil.relativedelta import relativedelta

from odoo import _, api, Command, fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import clean_context

from ..models.parties import INVITATION_MONTHS, LEVELS, OWNER_ROLES, ROLE_TOOLS, ROLES, require_inviter

class ExternalAccess(models.TransientModel):
    _name = 'jakh.external.access'
    _description = 'Give portal access'

    project_id = fields.Many2one('project.project', required=True)
    party_id = fields.Many2one('jakh.project.party', string='Party', domain="[('project_id', '=', project_id), ('state', '=', 'active')]")
    new_partner_id = fields.Many2one('res.partner', string='New party company', domain=[('parent_id', '=', False)])
    new_role = fields.Selection(ROLES, string='Its role')
    new_contract_id = fields.Many2one('jakh.project.contract', string='Contract', domain="[('project_id', '=', project_id)]")
    contact_id = fields.Many2one('res.partner', string='Existing contact')
    contact_name = fields.Char(string='New contact name')
    contact_email = fields.Char(string='Email (sign-in)')
    contact_lang = fields.Selection([('en_US', 'English'), ('ar_001', 'Arabic')], string='Language', default='en_US')
    level = fields.Selection(LEVELS, required=True, default='viewer')
    show_amounts = fields.Boolean(string='Sees amounts', help='Owner-side contacts only. Employer contacts always see amounts.')
    discipline_ids = fields.Many2many('jakh.discipline', string='Disciplines')
    date_to = fields.Date(string='Access until', required=True,
                          default=lambda self: fields.Date.context_today(self) + relativedelta(months=INVITATION_MONTHS))
    send_invitation = fields.Boolean(string='Email an invitation', default=True,
                                     help='Sends the sign-up link to a new account. Accounts that signed in before get no email.')
    preview = fields.Text(compute='_compute_preview', string='What this contact will see')

    def _tool_labels(self):
        return {
            'overview': _('Project overview: progress, milestones and photos'),
            'money': _('Certificates, variations, invoices, retention, advance and guarantees'),
            'rfi': _('RFIs'),
            'submittal': _('Submittals'),
            'ncr': _('Non-conformance reports shared with the Engineer'),
            'changes': _('Change events shared with the parties'),
            'court': _('My court: items waiting for the Engineer'),
        }

    @api.depends('party_id', 'new_role', 'level')
    def _compute_preview(self):
        labels = self._tool_labels()
        for wizard in self:
            role = wizard.party_id.role or wizard.new_role
            lines = [labels[tool] for tool in sorted(ROLE_TOOLS.get(role, ())) if tool in labels]
            if wizard.level == 'viewer':
                lines.append(_('Reads only: cannot answer.'))
            elif wizard.level == 'signatory':
                lines.append(_('Signatory: acts as a reviewer until a director or commercial user approves the appointment.'))
            wizard.preview = '\n'.join(lines)

    def _party(self):
        """The chosen party, or a new one appointed now."""
        self.ensure_one()
        if self.party_id:
            if self.party_id.project_id != self.project_id or self.party_id.state != 'active':
                raise UserError(_('Choose an appointed party of this project.'))
            return self.party_id
        if not (self.new_partner_id and self.new_role):
            raise UserError(_('Choose the party, or the company and role of a new party.'))
        party = self.env['jakh.project.party'].create({
            'project_id': self.project_id.id, 'partner_id': self.new_partner_id.commercial_partner_id.id,
            'role': self.new_role, 'contract_id': self.new_contract_id.id})
        party.action_activate()
        return party

    def _contact(self, party):
        self.ensure_one()
        Partner = self.env['res.partner'].sudo()
        if self.contact_id:
            contact = self.contact_id.sudo()
        else:
            if not (self.contact_name or '').strip() or not (self.contact_email or '').strip():
                raise UserError(_('Choose an existing contact or enter the new contact\'s name and email.'))
            contact = Partner.create({'name': self.contact_name.strip(), 'email': self.contact_email.strip(),
                                      'parent_id': party.partner_id.id, 'type': 'contact', 'lang': self.contact_lang,
                                      'company_id': False})
        if contact.commercial_partner_id != party.partner_id:
            raise UserError(_('The contact must work for %s.', party.partner_id.name))
        return contact

    def _portal_user(self, contact):
        """Reuse the contact's portal account or create one with the portal group only."""
        self.ensure_one()
        Users = self.env['res.users'].sudo().with_context(active_test=False)
        company = self.project_id.company_id
        user = Users.search([('partner_id', '=', contact.id)], limit=1)
        if user and not user.share:
            raise UserError(_('%s already has an internal account; employees use Manage Employee Access.', contact.name))
        if not user:
            login = (contact.email or self.contact_email or '').strip().lower()
            if not login:
                raise UserError(_('The contact needs an email address to sign in.'))
            if Users.search_count([('login', '=ilike', login)]):
                raise UserError(_('The sign-in %s already belongs to another account; it is never taken over.', login))
            user = Users.with_context(no_reset_password=True).create({
                'name': contact.name, 'login': login, 'partner_id': contact.id,
                'group_ids': [Command.set(self.env.ref('base.group_portal').ids)],
                'company_id': company.id, 'company_ids': [Command.set(company.ids)]})
            if not user.share or user._is_internal():
                raise UserError(_('A portal account must not carry internal access.'))
            self.env['jakh.audit.event']._append(company, 'external_access.user_created', user, {'partner_id': contact.id})
        elif company not in user.company_ids:
            user.write({'company_ids': [Command.link(company.id)]})
        if not user.active:
            # An archived sign-in was cut off on purpose: bringing it back gives only the access granted
            # now, never the memberships it held before it was archived.
            stale = self.env['jakh.project.party.member'].sudo().search([('user_id', '=', user.id), ('state', '=', 'active')])
            if stale:
                stale.write({'state': 'revoked', 'revoked_at': fields.Datetime.now(), 'revoked_by': self.env.uid,
                             'revoke_reason': _('The portal sign-in had been archived; access is given again project by project.')})
                for member in stale:
                    self.env['jakh.audit.event']._append(member.company_id, 'external_access.revoked', member, {
                        'user_id': user.id, 'reason': 'archived sign-in reactivated', 'archived_user': False})
            user.active = True
            self.env['jakh.audit.event']._append(company, 'external_access.user_reactivated', user, {
                'partner_id': contact.id, 'revoked_members': stale.ids})
        return user

    def action_apply(self):
        self.ensure_one()
        # The form's default_* keys must not reach the records created here.
        self = self.with_context(clean_context(self.env.context))
        require_inviter(self.env, self.project_id)
        party = self._party()
        if self.level == 'signatory' and not (party.appointment_reference and party.authority_letter):
            raise UserError(_('A signatory needs the party\'s appointment reference and authority letter first.'))
        if self.date_to < fields.Date.context_today(self):
            raise UserError(_('Choose an access end date in the future.'))
        contact = self._contact(party)
        user = self._portal_user(contact)
        Member = self.env['jakh.project.party.member'].sudo()
        member = Member.search([('party_id', '=', party.id), ('partner_id', '=', contact.id)], limit=1)
        values = {'user_id': user.id, 'level': self.level,
                  'show_amounts': party.role == 'employer' or (party.role in OWNER_ROLES and self.show_amounts),
                  'date_from': fields.Date.context_today(self), 'date_to': self.date_to, 'state': 'active',
                  'invited_by': self.env.uid, 'revoked_at': False, 'revoked_by': False, 'revoke_reason': False,
                  'expiry_warned': False}
        before = {}
        if member:
            before = {'level': member.level, 'show_amounts': member.show_amounts, 'date_to': str(member.date_to or ''),
                      'state': member.state}
            if member.level != 'signatory' or self.level != 'signatory':
                values.update(signatory_approved_by=False, signatory_approved_at=False)
            member.write(values)
        else:
            member = Member.create({**values, 'party_id': party.id, 'partner_id': contact.id, 'function': contact.function})
        if self.discipline_ids or member.discipline_ids:
            member.write({'discipline_ids': [Command.set(self.discipline_ids.ids)]})
        self.env['jakh.audit.event']._append(party.company_id, 'external_access.granted', member, {
            'user_id': user.id, 'role': party.role, 'project_id': party.project_id.id, 'before': before,
            'after': {'level': member.level, 'show_amounts': member.show_amounts, 'date_to': str(member.date_to),
                      'state': member.state}})
        message, kind = _('Portal access given to %(name)s (%(login)s).', name=contact.name, login=user.login), 'success'
        if self.send_invitation and user.state == 'new':
            try:
                with self.env.cr.savepoint():
                    user.with_context(create_user=1).action_reset_password()
                message = _('Portal access given and an invitation emailed to %(email)s.', email=user.email or user.login)
            except UserError as error:
                message = _('Portal access given, but the invitation email could not be sent: %(reason)s',
                            reason=error.args[0] if error.args else '')
                kind = 'warning'
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'message': message, 'type': kind, 'sticky': kind != 'success',
                           'next': {'type': 'ir.actions.act_window_close'}}}


class MemberRevoke(models.TransientModel):
    _name = 'jakh.member.revoke'
    _description = 'Revoke portal access'

    member_id = fields.Many2one('jakh.project.party.member', string='Portal contact', required=True, readonly=True)
    reason = fields.Text(required=True)
    archive_user = fields.Boolean(string='Also remove the portal sign-in',
                                  help="Only when the contact has no other project or subcontract. Without it, Odoo's own "
                                       "portal pages (such as their company's invoices) stay open to them.")

    def action_apply(self):
        self.ensure_one()
        member = self.member_id
        require_inviter(self.env, member.project_id)
        member.check_access('read')
        if member.state == 'revoked':
            raise UserError(_('This access is already revoked.'))
        if not (self.reason or '').strip():
            raise UserError(_('Give the reason for revoking.'))
        member.sudo().write({'state': 'revoked', 'revoked_at': fields.Datetime.now(), 'revoked_by': self.env.uid,
                             'revoke_reason': self.reason.strip()})
        archived = False
        user = member.user_id.sudo()
        if self.archive_user and user:
            others = self.env['jakh.project.party.member'].sudo().search_count([
                ('user_id', '=', user.id), ('state', '=', 'active')])
            agreements = self.env['jakh.subcontract.finance.agreement'].sudo().search_count([
                ('partner_id', 'child_of', user.partner_id.commercial_partner_id.id)])
            if others or agreements:
                raise UserError(_('This contact still uses the portal for another project or a subcontract; '
                                  'revoke without removing the sign-in.'))
            user.active = False
            archived = True
        self.env['jakh.audit.event']._append(member.company_id, 'external_access.revoked', member, {
            'user_id': user.id, 'reason': self.reason.strip(), 'archived_user': archived})
        return {'type': 'ir.actions.act_window_close'}
