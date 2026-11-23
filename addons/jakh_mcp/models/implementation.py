from odoo.tools.translate import LazyTranslate
_lt = LazyTranslate('jakh_mcp')

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_branding.models.view_as import DEMONSTRATION_PARAMETER

from ..access import DRAFTS_DISABLED_PARAMETER, access_state


class McpImplementation(models.Model):
    _name = 'jakh.mcp.implementation'
    _description = 'MCP Form Draft Assignment'
    _order = 'id desc'
    _rec_name = 'target_model'

    grant_id = fields.Many2one('jakh.mcp.grant', string='AI connection', ondelete='set null', index=True)
    implementor_id = fields.Many2one('res.users', readonly=True, required=True)
    company_id = fields.Many2one('res.company', readonly=True, required=True)
    target_model = fields.Selection([('jakh.wbs', 'WBS and budgets'), ('project.project', 'Projects')], required=True)
    expires_at = fields.Datetime(required=True)
    base_version = fields.Integer(readonly=True)
    base_layout = fields.Json(readonly=True)
    proposed_layout = fields.Json(readonly=True)
    state = fields.Selection([('open', 'Open'), ('submitted', 'Submitted'), ('staged', 'In Form Designer'),
                              ('revoked', 'Revoked')], string='Status', default='open', required=True, readonly=True)

    def _guard_admin(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._(_lt('A Settings administrator must manage form draft assignments.')))

    def _designer(self):
        if 'jakh.designer.design' not in self.env:
            raise UserError(self.env._(_lt('Form Designer is not installed.')))
        return self.env['jakh.designer.design']

    def _audit(self, action):
        self.env['jakh.audit.event']._append(self.company_id, 'mcp.implementation.' + action, self,
                                            {'model': self.target_model, 'base_version': self.base_version})

    @api.model_create_multi
    def create(self, vals_list):
        self._guard_admin()
        if self.env['ir.config_parameter'].sudo().get_bool(DEMONSTRATION_PARAMETER):
            raise UserError(self.env._(_lt('Form draft assignments are for customer databases.')))
        Design = self._designer()
        values = []
        for vals in vals_list:
            if set(vals) - {'grant_id', 'target_model', 'expires_at'}:
                raise ValidationError(self.env._(_lt('Choose only the connection, form and expiry.')))
            grant_id = vals.get('grant_id')
            grant = self.env['jakh.mcp.grant'].browse(grant_id if type(grant_id) is int else []).exists()
            expires = fields.Datetime.to_datetime(vals.get('expires_at'))
            if not grant or grant.state != 'active' or not grant._jakh_can_draft() or not grant.user_id.active:
                raise ValidationError(self.env._(_lt('Choose a connected account that allowed MCP drafts.')))
            if not expires or expires <= fields.Datetime.now():
                raise ValidationError(self.env._(_lt('Choose an expiry in the future.')))
            target = vals.get('target_model')
            if target not in dict(self._fields['target_model'].selection):
                raise ValidationError(self.env._(_lt('Choose a supported implementation form.')))
            self.env[target].with_user(grant.user_id).check_access('read')
            design = Design.search([('target_model', '=', target)], limit=1)
            values.append({**vals, 'implementor_id': grant.user_id.id, 'company_id': self.env.company.id,
                           'base_version': design.version or 0, 'base_layout': design.draft_layout or False,
                           'state': 'open', 'proposed_layout': False})
        records = super().create(values)
        for record in records:
            record._audit('assigned')
        return records

    def _lock(self):
        self.ensure_one()
        self.env.cr.execute('SELECT id FROM jakh_mcp_implementation WHERE id = %s FOR UPDATE', [self.id])
        if not self.env.cr.fetchone():
            raise AccessError(self.env._(_lt('This form draft assignment is unavailable.')))
        self.invalidate_recordset()

    def _assignments(self, grant):
        """Private MCP entry point. The controller supplies the authenticated OAuth grant."""
        parameters = self.env['ir.config_parameter'].sudo()
        if (not grant or grant.user_id.id != self.env.uid or grant.state != 'active'
                or not grant._jakh_can_draft() or not access_state(self.env, grant.user_id)[0]
                or parameters.get_bool(DRAFTS_DISABLED_PARAMETER)
                or parameters.get_bool(DEMONSTRATION_PARAMETER)
                or 'jakh.designer.design' not in self.env):
            return self.browse()
        rows = self.sudo().search([('grant_id', '=', grant.id), ('implementor_id', '=', self.env.uid),
                                   ('expires_at', '>', fields.Datetime.now()), ('state', 'in', ('open', 'submitted'))])
        return rows.filtered(lambda row: self.env[row.target_model].has_access('read'))

    def _available_drafts(self, grant):
        return [{'assignment_id': row.id, 'model': row.target_model, 'expires_at': row.expires_at.isoformat() + 'Z',
                 'base_version': row.base_version, 'base_layout': row.base_layout, 'state': row.state}
                for row in self._assignments(grant)]

    def _submit(self, grant, assignment_id, layout):
        if type(assignment_id) is not int:
            raise ValidationError(self.env._(_lt('Choose an assignment from your form draft list.')))
        row = self._assignments(grant).filtered_domain([('id', '=', assignment_id)])
        if not row:
            raise AccessError(self.env._(_lt('This form draft assignment is unavailable.')))
        row._lock()
        if row not in self._assignments(grant):
            raise AccessError(self.env._(_lt('This form draft assignment is unavailable.')))
        canonical = self._designer()._validate(layout)
        if row.state == 'submitted':
            if row.proposed_layout != canonical:
                raise UserError(self.env._(_lt('This proposal is already submitted. Ask the owner for a new assignment.')))
        else:
            super(McpImplementation, row).write({'proposed_layout': canonical, 'state': 'submitted'})
            row._audit('submitted')
        return {'assignment_id': row.id, 'state': row.state, 'base_version': row.base_version,
                'proposed_layout': canonical}

    def action_revoke(self):
        self._guard_admin()
        self._lock()
        if self.state in ('open', 'submitted'):
            super(McpImplementation, self.sudo()).write({'state': 'revoked'})
            self._audit('revoked')
        return True

    def action_stage(self):
        self._guard_admin()
        self._lock()
        if self.state == 'staged':
            return True
        if self.state != 'submitted':
            raise UserError(self.env._(_lt('A submitted form proposal is required.')))
        Design = self._designer()
        design = Design.search([('target_model', '=', self.target_model)], limit=1)
        if (design.version or 0) != self.base_version:
            raise UserError(self.env._(_lt('The Form Designer draft changed. Review it and make a new assignment.')))
        if not design:
            created = Design.create_design(self.target_model)
            design = Design.browse(created['id'])
        Design.save_draft(design.id, self.base_version or 1, self.proposed_layout)
        super(McpImplementation, self.sudo()).write({'state': 'staged'})
        self._audit('staged')
        return True
