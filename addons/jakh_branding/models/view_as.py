"""View as: on a demonstration database, an administrator switches into a
demonstration user for one designation and back. A lead with a demo account
(models/demo_access.py) may too, but only into demonstration users an
administrator has already prepared; a lead never creates or changes one.

Demonstration users are ordinary internal accounts created and updated only
through the reviewed Manage Employee Access path (same permissions, record
rules and audit as real staff). They have no password, so nobody can sign in
as them directly. The switch itself lives in controllers/view_as.py.
"""
from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError

DEMONSTRATION_PARAMETER = 'jakh_branding.demonstration_database'
LOGIN_PREFIX = 'view-as.'
# Portal personas: a demonstration owner (client), consultant or subcontractor contact with portal
# access only. What the owner and consultant see follows their project memberships (jakh_portal).
# code -> (login, landing page)
PORTAL_PERSONAS = {'portal.client': ('view-as.portal-client', '/my/jakh/projects'),
                   'portal.consultant': ('view-as.portal-consultant', '/my/jakh/court'),
                   'portal.subcontractor': ('view-as.portal-subcontractor', '/my/jakh/subcontracts'),
                   'portal.supplier': ('view-as.portal-supplier', '/my/jakh/supply')}


class Users(models.Model):
    _inherit = 'res.users'

    jakh_view_as_demo = fields.Boolean(string='View-as demonstration user', readonly=True, copy=False)


class Settings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_demonstration_database = fields.Boolean(
        string='Demonstration database', config_parameter=DEMONSTRATION_PARAMETER,
        help='Allows administrators to use View as: switch into a demonstration user for a designation. '
             'Leave off for databases with real customer data.')


class ViewAs(models.AbstractModel):
    _name = 'jakh.view.as'
    _description = 'View as a designation on a demonstration database'

    @api.model
    def _allowed(self):
        if not self.env['ir.config_parameter'].sudo().get_bool(DEMONSTRATION_PARAMETER):
            return False
        return self.env.user.has_group('base.group_system') or self._lead()

    @api.model
    def _lead(self):
        """The current user is a lead whose demo account is valid (prepared designations only)."""
        user = self.env.user
        return bool(user.jakh_demo_lead and user._jakh_demo_valid())

    @api.model
    def _prepared_user(self, preset):
        """The demonstration user already prepared for this preset's current version, if any."""
        user = self.env['res.users'].sudo().search([('login', '=', LOGIN_PREFIX + preset.code)], limit=1)
        if (user.jakh_view_as_demo and user.jakh_access_preset_id == preset
                and user.jakh_access_preset_version == preset.version):
            return user
        return self.env['res.users']

    @api.model
    def get_options(self):
        if not self._allowed():
            return {'enabled': False, 'presets': []}
        presets = self.env['jakh.access.preset'].sudo().search([('available', '=', True)])
        if not self.env.user.has_group('base.group_system'):
            presets = presets.filtered(lambda preset: self._prepared_user(preset))
        options = [{'code': preset.code, 'name': preset.name} for preset in presets]
        labels = self._portal_labels()
        for code, (login, _path) in PORTAL_PERSONAS.items():
            if self._portal_user(login):
                options.append({'code': code, 'name': labels[code], 'portal': True})
        return {'enabled': True, 'presets': options}

    @api.model
    def _portal_labels(self):
        return {'portal.client': self.env._('Owner (client) portal'), 'portal.consultant': self.env._('Consultant portal'),
                'portal.subcontractor': self.env._('Subcontractor portal'),
                'portal.supplier': self.env._('Supplier portal')}

    @api.model
    def _viewing_label(self, viewing):
        """The persona's name in the language of the page being shown: the label stored when View as
        started is in the administrator's language (31 October 2026)."""
        return self._portal_labels().get(viewing.get('portal_code')) or viewing.get('preset')

    @api.model
    def _portal_user(self, login):
        user = self.env['res.users'].sudo().search([('login', '=', login)], limit=1)
        return user if user.jakh_view_as_demo and user.share else self.env['res.users']

    @api.model
    def _portal_demonstration_user(self, code):
        """The demonstration portal user for a persona; the demonstration data creates it."""
        if not self._allowed():
            raise AccessError(self.env._('View as is available to administrators on demonstration databases only.'))
        if code not in PORTAL_PERSONAS:
            raise UserError(self.env._('That designation is not available.'))
        user = self._portal_user(PORTAL_PERSONAS[code][0])
        if not user:
            raise UserError(self.env._('Load the demonstration data first: it creates the portal contacts.'))
        return user

    @api.model
    def _prepare_portal_persona(self, code, partner):
        """Give a demonstration contact portal access for View as: portal group only, no password."""
        if not self._allowed():
            raise AccessError(self.env._('View as is available to administrators on demonstration databases only.'))
        login = PORTAL_PERSONAS[code][0]
        user = self.env['res.users'].with_context(active_test=False).search([('login', '=', login)], limit=1)
        if user and not (user.jakh_view_as_demo and user.share):
            raise UserError(self.env._('The login %s belongs to a real account; View as will not use it.', login))
        if not user:
            user = self.env['res.users'].with_context(no_reset_password=True).create({
                'name': partner.name, 'login': login, 'partner_id': partner.id,
                'group_ids': [Command.set(self.env.ref('base.group_portal').ids)]})
            user.jakh_view_as_demo = True
            self.env['jakh.audit.event']._append(self.env.company, 'view_as.portal_persona', user, {'persona': code})
        user.active = True
        return user

    @api.model
    def _demonstration_user(self, preset):
        """The demonstration user for a preset, created or refreshed through the access review."""
        if not self._allowed():
            raise AccessError(self.env._('View as is available to administrators on demonstration databases only.'))
        if not self.env.user.has_group('base.group_system'):
            user = self._prepared_user(preset)
            if not user:
                raise UserError(self.env._('This designation is not prepared for demo visitors yet.'))
            return user
        login = LOGIN_PREFIX + preset.code
        user = self.env['res.users'].with_context(active_test=False).search([('login', '=', login)], limit=1)
        if user and not user.jakh_view_as_demo:
            raise UserError(self.env._('The login %s belongs to a real account; View as will not use it.', login))
        if (user.active and user.jakh_access_preset_id == preset
                and user.jakh_access_preset_version == preset.version):
            return user
        if user and not user.active:
            user.active = True
        setup = self.env['jakh.access.setup'].create({
            'target_user_id': user.id or False,
            'name': self.env._('Demo · %s', preset.name), 'login': login, 'email': False,
            'designation': preset.name, 'preset_id': preset.id, 'lang': self.env.user.lang or 'en_US',
            'project_scope': 'company', 'project_ids': [Command.clear()],
            'company_ids': [Command.set(self.env.user.company_ids.ids)], 'company_id': self.env.company.id,
            'extra_group_ids': [Command.clear()],
            'reason': self.env._('View as demonstration user for %s', preset.name)})
        setup.action_preview()
        setup.action_apply()
        user = setup.target_user_id
        user.jakh_view_as_demo = True
        return user
