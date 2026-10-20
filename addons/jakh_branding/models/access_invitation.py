"""Optional email invitation from the reviewed employee access setup.

Access setup never emails anyone by default. Ticking the invitation sends the
native sign-up email after the reviewed access is applied, so the employee
chooses their own password. Mail failure never undoes the applied access.
"""
from odoo import fields, models
from odoo.exceptions import UserError


class AccessSetupInvitation(models.TransientModel):
    _inherit = 'jakh.access.setup'

    send_invitation = fields.Boolean(
        string='Email an invitation',
        help='After the access is applied, email the employee a link to choose their own password. '
             'They sign in with the login above. Only for users who have never signed in.')

    def action_preview(self):
        if self.send_invitation and not (self.email or '').strip():
            raise UserError(self.env._('Add the employee’s email address to send an invitation.'))
        return super().action_preview()

    def action_apply(self):
        self.ensure_one()
        invite = self.send_invitation
        if invite and not (self.email or '').strip():
            raise UserError(self.env._('Add the employee’s email address to send an invitation.'))
        action = super().action_apply()
        if not invite:
            return action
        user = self.target_user_id
        if user.state != 'new':
            message = self.env._('Access applied. %(name)s has signed in before, so no invitation was sent; '
                                 'use Send Password Reset on the user if needed.', name=user.name)
            kind = 'warning'
        else:
            try:
                with self.env.cr.savepoint():
                    user.with_context(create_user=1).action_reset_password()
                message = self.env._('Access applied and an invitation was emailed to %(email)s. '
                                     'They choose their own password and sign in as %(login)s.',
                                     email=user.email, login=user.login)
                kind = 'success'
            except UserError as error:
                message = self.env._('Access applied, but the invitation email could not be sent: %(reason)s '
                                     'Check the outgoing mail server, then use Send an Invitation Email on the user.',
                                     reason=error.args[0] if error.args else '')
                kind = 'warning'
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'message': message, 'type': kind, 'sticky': kind != 'success', 'next': action}}
