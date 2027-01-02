"""Reviewed, designation-based access assignment using native groups and rules.

The job title is descriptive. Only the explicit review/apply action changes
security. The in-process token below is deliberately not an RPC context flag.
"""
import hashlib
import json
import re
import uuid

from odoo import api, Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


_APPLY_TOKEN = object()
_POLICY_FIELDS = frozenset({
    'jakh_access_managed', 'jakh_access_preset_id', 'jakh_preset_group_ids',
    'jakh_access_readonly', 'jakh_project_scope', 'jakh_allowed_project_ids',
    'jakh_finance_scope', 'jakh_extra_group_ids', 'jakh_access_preset_version',
})
_GROUP_MEMBERSHIP_FIELDS = frozenset({'user_ids', 'all_user_ids', 'implied_ids', 'implied_by_ids'})
# Explicitly reviewed business capabilities, never arbitrary installed groups.
# Closure is checked again at preview/apply, in case a group was customized.
_BUSINESS_GROUPS = (
    'jakh_core.group_technical', 'jakh_core.group_quality',
    'jakh_core.group_estimator', 'jakh_core.group_project_manager',
    'jakh_core.group_procurement', 'jakh_core.group_finance',
    'jakh_core.group_manager', 'jakh_core.group_commercial',
    'jakh_core.group_commercial_reviewer', 'jakh_core.group_planner',
    'jakh_core.group_storekeeper', 'jakh_core.group_document_controller', 'jakh_core.group_plant',
    'jakh_core.group_auditor', 'jakh_core.group_ap_clerk',
    'jakh_core.group_ar_clerk', 'purchase.group_purchase_manager',
    'stock.group_stock_manager', 'account.group_account_manager',
    'jakh_core.group_product_editor', 'jakh_core.group_service_recorder',
    'jakh_core.group_material_requester', 'jakh_core.group_supplier_editor',
)


def _administrator(env):
    if not env.user.has_group('base.group_system'):
        raise AccessError(env._('Only a system administrator can manage access presets.'))


def _core_business_groups(env):
    return env['res.groups'].union((
        group for xid in _BUSINESS_GROUPS
        if (group := env.ref(xid, raise_if_not_found=False))
    ))


def _allowed_groups(env):
    # Installed JAKH addons add their reviewed groups through the preset hook, so
    # each registry offers only the groups of the addons it actually loads.
    return _core_business_groups(env) | env['jakh.access.preset']._jakh_extra_business_groups()


def _validate_groups(env, groups):
    if groups - _allowed_groups(env):
        raise ValidationError(env._('Choose only the supported business capabilities. System administration is managed separately.'))
    forbidden = env['res.groups'].union((
        env.ref(xid) for xid in ('base.group_system', 'base.group_erp_manager', 'jakh_core.group_platform_owner',
                                 'base.group_portal', 'base.group_public')
    ))
    if groups.all_implied_ids & forbidden:
        raise ValidationError(env._('A business preset cannot grant system administration, ownership or external-user privileges.'))


class AccessPreset(models.Model):
    _name = 'jakh.access.preset'
    _description = 'Employee Access Preset'
    _order = 'name, id'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True, default=lambda self: 'custom_' + uuid.uuid4().hex[:12], copy=False)
    description = fields.Text(required=True, translate=True)
    active = fields.Boolean(default=True)
    group_ids = fields.Many2many('res.groups', 'jakh_access_preset_group_rel', 'preset_id', 'group_id',
                                 string='Business capabilities', domain=lambda self: [('id', 'in', _allowed_groups(self.env).ids)])
    scope_default = fields.Selection([('company', 'Allowed companies'), ('assigned', 'Selected projects')],
                                     default='assigned', required=True)
    readonly_business = fields.Boolean(string='Read-only business records')
    finance_scope = fields.Selection([('all', 'Both customer and supplier documents'),
                                     ('payable', 'Supplier bills only'), ('receivable', 'Customer invoices only')],
                                    default='all', required=True)
    version = fields.Integer(default=1, readonly=True, copy=False)
    required_module = fields.Char(string='Required module', help='Unavailable roles are listed for planning; no permissions are granted.')
    available = fields.Boolean(compute='_compute_available', store=True)
    availability_note = fields.Text(compute='_compute_availability_note')
    is_builtin = fields.Boolean(compute='_compute_is_builtin')

    _code_unique = models.Constraint('UNIQUE(code)', 'An access preset code must be unique.')

    @api.depends('group_ids', 'required_module', 'active')
    def _compute_available(self):
        for preset in self:
            preset.available = bool(preset.active and preset.group_ids and not preset.required_module)

    @api.depends('available')
    def _compute_availability_note(self):
        for preset in self:
            preset.availability_note = (self.env._('Ready to assign. Review effective permissions before applying.') if preset.available
                else self.env._('Unavailable: the required employee or payroll integration has not been enabled and validated. No access will be granted.'))

    def _compute_is_builtin(self):
        xids = self._get_external_ids()
        for preset in self:
            preset.is_builtin = any(xid.startswith('jakh_core.access_preset_') for xid in xids.get(preset.id, ()))

    @api.model
    def _jakh_extra_business_groups(self):
        """Reviewed groups that other installed JAKH addons offer as capabilities.

        Addons extend this method (calling super) instead of replacing the
        module-level list. _validate_groups still rejects any group that implies
        system administration, ownership or external users."""
        return self.env['res.groups']

    @api.constrains('code', 'group_ids', 'finance_scope', 'readonly_business')
    def _check_capabilities(self):
        for preset in self:
            if not re.fullmatch(r'[a-z][a-z0-9_]{1,63}', preset.code or ''):
                raise ValidationError(self.env._('Use a short lowercase code containing letters, numbers and underscores.'))
            _validate_groups(self.env, preset.group_ids)
            closure = preset.group_ids.all_implied_ids
            ap = self.env.ref('jakh_core.group_ap_clerk', raise_if_not_found=False)
            ar = self.env.ref('jakh_core.group_ar_clerk', raise_if_not_found=False)
            if ap and ar and ap in closure and ar in closure:
                raise ValidationError(self.env._('Accounts payable and receivable must be separate presets. Use Finance for combined responsibility.'))
            expected = 'payable' if ap and ap in closure else 'receivable' if ar and ar in closure else 'all'
            if preset.finance_scope != expected:
                raise ValidationError(self.env._('The finance document scope must match the selected AP or AR capability.'))

    @api.model_create_multi
    def create(self, vals_list):
        _administrator(self.env)
        if any(vals.get('version', 1) != 1 for vals in vals_list):
            raise ValidationError(self.env._('Preset versions are maintained by the system.'))
        return super().create(vals_list)

    def write(self, vals):
        _administrator(self.env)
        if 'version' in vals or ('code' in vals and any(preset.code != vals['code'] for preset in self)):
            raise AccessError(self.env._('Preset codes and versions cannot be edited. Create a new preset instead.'))
        if {'group_ids', 'scope_default', 'readonly_business', 'finance_scope', 'required_module', 'active'} & vals.keys():
            for preset in self:
                super(AccessPreset, preset).write(dict(vals, version=preset.version + 1))
            return True
        return super().write(vals)


class Users(models.Model):
    _inherit = 'res.users'

    jakh_designation = fields.Char(string='Employee designation', help='A job title does not grant access. Apply an access preset separately.')
    jakh_access_managed = fields.Boolean(string='Access set by a preset', readonly=True, copy=False)
    jakh_access_preset_id = fields.Many2one('jakh.access.preset', string='Applied access preset', readonly=True, copy=False)
    jakh_access_preset_version = fields.Integer(string='Applied preset version', readonly=True, copy=False)
    jakh_preset_group_ids = fields.Many2many('res.groups', 'jakh_user_preset_group_rel', 'user_id', 'group_id', string='Preset access groups', readonly=True, copy=False)
    jakh_extra_group_ids = fields.Many2many('res.groups', 'jakh_user_extra_group_rel', 'user_id', 'group_id',
                                          string='Applied individual additions', readonly=True, copy=False)
    jakh_access_readonly = fields.Boolean(string='Read-only business records', readonly=True, copy=False)
    jakh_project_scope = fields.Selection([('company', 'Allowed companies'), ('assigned', 'Selected projects')], string='Project access',
                                         default='company', readonly=True, copy=False)
    jakh_allowed_project_ids = fields.Many2many('project.project', 'jakh_user_project_scope_rel', 'user_id', 'project_id',
                                              string='Allowed projects', readonly=True, copy=False)
    jakh_finance_scope = fields.Selection([('all', 'Both customer and supplier documents'),
                                          ('payable', 'Supplier bills only'), ('receivable', 'Customer invoices only')], string='Finance access',
                                         default='all', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('_jakh_access_apply') is not _APPLY_TOKEN:
            if any(_POLICY_FIELDS & vals.keys() for vals in vals_list) or any(
                    'default_' + field in self.env.context for field in _POLICY_FIELDS):
                raise AccessError(self.env._('Use Users & Access to apply an access policy.'))
        users = super().create(vals_list)
        users._jakh_validate_policy()
        return users

    def write(self, vals):
        if _POLICY_FIELDS & vals.keys() and self.env.context.get('_jakh_access_apply') is not _APPLY_TOKEN:
            raise AccessError(self.env._('Use Users & Access to apply an access policy.'))
        result = super().write(vals)
        if _POLICY_FIELDS & vals.keys():
            self.env.transaction.invalidate_access_cache()
            self.env.transaction.invalidate_ormcache()
        if (_POLICY_FIELDS | {'group_ids', 'company_ids'}) & vals.keys():
            self._jakh_validate_policy()
        return result

    def _jakh_validate_policy(self):
        auditor = self.env.ref('jakh_core.group_auditor', raise_if_not_found=False)
        # While modules load, jakh_core's data runs before jakh_operations' models
        # exist, so ask the module state, not the registry, whether it is enabled.
        operations = 'jakh.project.contract' in self.env or bool(self.env['ir.module.module'].sudo().search_count(
            [('name', '=', 'jakh_operations'), ('state', 'in', ('installed', 'to upgrade'))]))
        for user in self.sudo():
            if auditor and auditor in user.all_group_ids and not (user.jakh_access_managed and user.jakh_access_readonly):
                raise ValidationError(self.env._('Assign the auditor through Users & Access so its read-only policy is enforced.'))
            ap = self.env.ref('jakh_core.group_ap_clerk', raise_if_not_found=False)
            ar = self.env.ref('jakh_core.group_ar_clerk', raise_if_not_found=False)
            has_ap = bool(ap and ap in user.all_group_ids)
            has_ar = bool(ar and ar in user.all_group_ids)
            if (has_ap or has_ar) and (not user.jakh_access_managed or not operations):
                raise ValidationError(self.env._('Assign AP and AR clerks through Users & Access with the construction operations module enabled.'))
            if (has_ap or has_ar) and self.env.ref('account.group_account_user') in user.all_group_ids:
                raise ValidationError(self.env._('AP or AR clerk access cannot be combined with unrestricted accounting access.'))
            if user.jakh_access_managed:
                if user.jakh_allowed_project_ids.filtered(lambda p: p.company_id not in user.company_ids):
                    raise ValidationError(self.env._('Every selected project must belong to an allowed company.'))
                expected = 'payable' if ap and ap in user.all_group_ids else 'receivable' if ar and ar in user.all_group_ids else 'all'
                if ap and ar and ap in user.all_group_ids and ar in user.all_group_ids:
                    raise ValidationError(self.env._('Do not combine AP and AR capabilities.'))
                if user.jakh_finance_scope != expected:
                    raise ValidationError(self.env._('Apply the matching finance scope through Users & Access.'))

    def action_jakh_access_setup(self):
        self.ensure_one()
        _administrator(self.env)
        self.check_access('read')
        wizard = self.env['jakh.access.setup'].create({'target_user_id': self.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Manage Employee Access'),
                'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new',
                'context': {'jakh_manage_user': True}}


class AccessGroups(models.Model):
    _inherit = 'res.groups'

    def _jakh_policy_candidates(self):
        """Include direct and inherited members without validating every employee."""
        critical = self.env['res.groups'].union((
            group for xid in ('jakh_core.group_auditor', 'jakh_core.group_ap_clerk', 'jakh_core.group_ar_clerk')
            if (group := self.env.ref(xid, raise_if_not_found=False))
        ))
        if not critical:
            return self.env['res.users']
        return self.env['res.users'].sudo().with_context(active_test=False).search([
            ('group_ids', 'in', self.sudo().all_implied_by_ids.ids),
            '|', ('jakh_access_managed', '=', True), ('all_group_ids', 'in', critical.ids),
        ])

    @api.model_create_multi
    def create(self, vals_list):
        # The native inverse M2M path does not call res.users.write. Validate it
        # too, and roll back its relation changes if a caller catches the error.
        with self.env.cr.savepoint():
            groups = super().create(vals_list)
            # Validate actual membership, including relation values supplied by
            # native defaults, rather than only explicit create arguments.
            groups._jakh_policy_candidates()._jakh_validate_policy()
        return groups

    def write(self, vals):
        if not _GROUP_MEMBERSHIP_FIELDS & vals.keys():
            return super().write(vals)
        before = self._jakh_policy_candidates()
        with self.env.cr.savepoint():
            result = super().write(vals)
            (before | self._jakh_policy_candidates())._jakh_validate_policy()
        return result


class AccessSetup(models.TransientModel):
    _name = 'jakh.access.setup'
    _description = 'Review Employee Access'

    target_user_id = fields.Many2one('res.users', string='Existing user', domain=[('share', '=', False)])
    name = fields.Char(string='Employee name', required=True)
    login = fields.Char(required=True)
    email = fields.Char(string='Email')
    designation = fields.Char(string='Employee designation')
    lang = fields.Selection(selection=lambda self: self.env['res.lang'].get_installed(), default='en_US', required=True, string='Language')
    preset_id = fields.Many2one('jakh.access.preset', string='Access preset',
                               domain=[('active', '=', True), ('required_module', '=', False)])
    company_ids = fields.Many2many('res.company', 'jakh_access_setup_company_rel', 'setup_id', 'company_id',
                                   string='Allowed companies', required=True, default=lambda self: self.env.companies)
    company_id = fields.Many2one('res.company', string='Default company', required=True, default=lambda self: self.env.company)
    project_scope = fields.Selection([('company', 'Allowed companies'), ('assigned', 'Selected projects')], default='assigned', required=True)
    project_ids = fields.Many2many('project.project', 'jakh_access_setup_project_rel', 'setup_id', 'project_id', string='Selected projects')
    extra_group_ids = fields.Many2many('res.groups', 'jakh_access_setup_extra_rel', 'setup_id', 'group_id',
                                     string='Additional capabilities', domain=lambda self: [('id', 'in', _allowed_groups(self.env).ids)])
    reason = fields.Text(string='Reason for access change')
    preview = fields.Text(string='Effective access review', readonly=True)
    review_token = fields.Char(readonly=True)
    state = fields.Selection([('draft', 'Draft'), ('review', 'Review'), ('done', 'Applied')], default='draft', readonly=True, required=True, string='Status')

    def _target_defaults(self, target):
        return {'name': target.name, 'login': target.login, 'email': target.email,
                'designation': target.jakh_designation, 'lang': target.lang or 'en_US',
                'preset_id': target.jakh_access_preset_id.id,
                'extra_group_ids': [Command.set(target.jakh_extra_group_ids.ids)],
                'company_ids': [Command.set(target.company_ids.ids)], 'company_id': target.company_id.id,
                'project_scope': target.jakh_project_scope or 'company',
                'project_ids': [Command.set(target.jakh_allowed_project_ids.ids)]}

    @api.model_create_multi
    def create(self, vals_list):
        _administrator(self.env)
        values = []
        for vals in vals_list:
            if any(k in vals for k in ('preview', 'review_token')) or vals.get('state', 'draft') != 'draft':
                raise AccessError(self.env._('Review must be generated by the server.'))
            if self.env.context.get('default_state', 'draft') != 'draft':
                raise AccessError(self.env._('Create a draft access review.'))
            target = self.env['res.users'].browse(vals.get('target_user_id')).exists()
            values.append((self._target_defaults(target) if target else {}) | vals)
        return super().create(values)

    def write(self, vals):
        _administrator(self.env)
        if self.env.context.get('_jakh_access_apply') is not _APPLY_TOKEN:
            if {'preview', 'review_token', 'state'} & vals.keys():
                raise AccessError(self.env._('Review must be generated by the server.'))
            if any(row.state == 'done' for row in self):
                raise UserError(self.env._('This access review has already been applied. Open a new review.'))
            vals = dict(vals, state='draft', review_token=False, preview=False)
        return super().write(vals)

    @api.onchange('target_user_id')
    def _onchange_target(self):
        if self.target_user_id:
            self.update(self._target_defaults(self.target_user_id))

    @api.onchange('preset_id')
    def _onchange_preset(self):
        if self.preset_id:
            self.project_scope = (self.target_user_id.jakh_project_scope
                if self.target_user_id.jakh_access_managed and self.preset_id == self.target_user_id.jakh_access_preset_id
                else self.preset_id.scope_default)

    def _plan(self):
        self.ensure_one()
        _administrator(self.env)
        self.check_access('write')
        if not self.preset_id.available:
            raise ValidationError(self.env._('Select an available, validated access preset.'))
        if not self.name or not (self.login or '').strip():
            raise ValidationError(self.env._('Employee name and login are required.'))
        if self.lang not in dict(self.env['res.lang'].get_installed()):
            raise ValidationError(self.env._('Select an active language.'))
        if not self.company_ids or self.company_id not in self.company_ids:
            raise ValidationError(self.env._('The default company must be one of the allowed companies.'))
        if self.company_ids - self.env.user.company_ids:
            raise AccessError(self.env._('You can assign only companies you are allowed to administer.'))
        if self.project_scope == 'assigned':
            if self.project_ids.filtered(lambda p: not p.company_id or p.company_id not in self.company_ids):
                raise ValidationError(self.env._('Every selected project must belong to an allowed company.'))
            self.project_ids.check_access('read')
        if self.project_scope == 'assigned' and not self.project_ids:
            raise ValidationError(self.env._('Select at least one project for a project-restricted user.'))
        target = self.target_user_id
        collision = self.env['res.users'].with_context(active_test=False).search([
            ('login', '=', self.login.strip()), ('id', '!=', target.id or 0)], limit=1)
        if collision:
            raise ValidationError(self.env._('That login already belongs to another user. Choose a different login.'))
        if target:
            target.check_access('write')
            if target.company_ids - self.env.user.company_ids:
                raise AccessError(self.env._('This user also belongs to companies outside your administration scope. Ask an administrator with access to all of those companies.'))
            forbidden = self.env['res.groups'].union((self.env.ref(xid) for xid in (
                'base.group_system', 'base.group_erp_manager', 'jakh_core.group_platform_owner')))
            if target == self.env.user or target.all_group_ids & forbidden:
                raise AccessError(self.env._('Use Advanced User Settings for your own account or a system administrator.'))
            if target.share or not target.active:
                raise ValidationError(self.env._('Select an active internal user.'))
            if not (self.reason or '').strip():
                raise ValidationError(self.env._('Give a reason when changing an existing user’s access.'))
        groups = self.preset_id.group_ids | self.extra_group_ids
        _validate_groups(self.env, groups)
        retained = (target.group_ids - target.jakh_preset_group_ids) if target else self.env['res.groups']
        desired = retained | groups | self.env.ref('base.group_user')
        closure = desired.all_implied_ids
        # Revalidate residual privileges, not just the checked additions.
        forbidden = self.env['res.groups'].union((self.env.ref(xid) for xid in (
            'base.group_system', 'base.group_erp_manager', 'jakh_core.group_platform_owner', 'base.group_portal', 'base.group_public')))
        if closure & forbidden:
            raise ValidationError(self.env._('Existing permissions include administration or an external-user role. Review them in Advanced User Settings first.'))
        auditor = self.env.ref('jakh_core.group_auditor') in closure
        readonly = self.preset_id.readonly_business or auditor
        if readonly:
            neutral = self.env['res.groups'].union((self.env.ref(xid) for xid in (
                'base.group_user', 'base.group_multi_company')))
            if retained - neutral:
                raise ValidationError(self.env._('Read-only presets require a clean business-role assignment. Remove unrelated legacy groups in Advanced User Settings, then review again.'))
            if groups - self.env.ref('jakh_core.group_auditor'):
                raise ValidationError(self.env._('Do not combine a read-only preset with business preparation or approval capabilities.'))
        ap = self.env.ref('jakh_core.group_ap_clerk') in closure
        ar = self.env.ref('jakh_core.group_ar_clerk') in closure
        if ap and ar:
            raise ValidationError(self.env._('Do not combine AP and AR capabilities.'))
        finance_scope = 'payable' if ap else 'receivable' if ar else 'all'
        if (ap or ar) and closure & self.env['res.groups'].union((
                self.env.ref('jakh_core.group_finance'), self.env.ref('account.group_account_user'))):
            raise ValidationError(self.env._('AP or AR clerk access cannot be combined with unrestricted accounting access.'))
        return target, groups, retained, desired, readonly, finance_scope

    def _fingerprint(self, plan):
        target, groups, retained, desired, readonly, finance_scope = plan
        content = {
            'target': target.id, 'target_groups': sorted(target.group_ids.ids),
            'target_write_date': str(target.write_date), 'target_companies': sorted(target.company_ids.ids),
            'target_policy': [target.jakh_access_managed, target.jakh_access_readonly,
                              target.jakh_project_scope, sorted(target.jakh_allowed_project_ids.ids),
                              sorted(target.jakh_preset_group_ids.ids), target.jakh_finance_scope],
            'target_extras': sorted(target.jakh_extra_group_ids.ids),
            'applied_preset_version': target.jakh_access_preset_version,
            'preset': self.preset_id.id, 'version': self.preset_id.version,
            'preset_write_date': str(self.preset_id.write_date),
            'desired': sorted(desired.ids), 'closure': sorted(desired.all_implied_ids.ids),
            'name': self.name, 'login': self.login, 'email': self.email, 'designation': self.designation,
            'lang': self.lang, 'companies': sorted(self.company_ids.ids), 'default_company': self.company_id.id,
            'project_scope': self.project_scope, 'projects': sorted(self.project_ids.ids),
            'readonly': readonly, 'finance_scope': finance_scope, 'reason': self.reason,
        }
        return hashlib.sha256(json.dumps(content, sort_keys=True, default=str).encode()).hexdigest()

    def action_preview(self):
        self.ensure_one()
        if self.state == 'done':
            raise UserError(self.env._('This access review has already been applied. Open a new review.'))
        plan = self._plan()
        target, groups, retained, desired, readonly, finance_scope = plan
        before = target.group_ids
        names = lambda records: ', '.join(records.sorted('name').mapped('display_name')) or self.env._('None')
        lines = [self.env._('Employee: %(name)s (%(login)s)', name=self.name, login=self.login),
                 self.env._('Preset: %(name)s — version %(version)s', name=self.preset_id.name, version=self.preset_id.version),
                 self.preset_id.description,
                 self.env._('Add direct groups: %(groups)s', groups=names(desired - before)),
                 self.env._('Remove previously assigned preset groups: %(groups)s', groups=names(before - desired)),
                 self.env._('Retain other direct groups: %(groups)s', groups=names(retained)),
                 self.env._('Effective groups, including inherited permissions: %(groups)s', groups=names(desired.all_implied_ids)),
                 self.env._('Allowed companies: %(companies)s; default: %(company)s', companies=names(self.company_ids), company=self.company_id.name),
                 self.env._('Project scope: %(scope)s', scope=names(self.project_ids) if self.project_scope == 'assigned' else self.env._('All accessible projects in allowed companies')),
                 self.env._('Selected-project restrictions cover projects and linked construction records. Unlinked purchasing, stock and finance records remain subject to native company permissions.'),
                 self.env._('Read-only business records: %(value)s', value=self.env._('Yes') if readonly else self.env._('No')),
                 self.env._('Finance document scope: %(scope)s', scope=dict(self.env['res.users']._fields['jakh_finance_scope']._description_selection(self.env))[finance_scope]),
                 self.env._('Group permissions are additive. Retained or additional groups can provide more access than the preset alone.'),
                 self.env._('No invitation or email is sent. Use the native password or invitation controls separately.')]
        self.with_context(_jakh_access_apply=_APPLY_TOKEN).write({
            'preview': '\n\n'.join(lines), 'review_token': self._fingerprint(plan), 'state': 'review'})
        return self._reopen()

    def action_edit(self):
        self.ensure_one()
        _administrator(self.env)
        self.check_access('write')
        if self.state == 'done':
            raise UserError(self.env._('This access review has already been applied. Open a new review.'))
        self.with_context(_jakh_access_apply=_APPLY_TOKEN).write({'state': 'draft', 'preview': False, 'review_token': False})
        return self._reopen()

    def _reopen(self):
        mode = {key: True for key in ('jakh_add_user', 'jakh_manage_user') if self.env.context.get(key)}
        return {'type': 'ir.actions.act_window', 'name': self.env._('Manage Employee Access'),
                'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'views': [(False, 'form')],
                'target': 'new', 'context': mode}

    def action_apply(self):
        self.ensure_one()
        _administrator(self.env)
        self.check_access('write')
        if self.state != 'review' or not self.review_token:
            raise UserError(self.env._('Review the effective access before applying changes.'))
        # Lock only this reviewed user/preset/wizard, never a tenant-wide table.
        self.env.cr.execute('SELECT id FROM jakh_access_setup WHERE id = %s FOR UPDATE', [self.id])
        self.invalidate_recordset()
        self.env.cr.execute('SELECT id FROM jakh_access_preset WHERE id = %s FOR UPDATE', [self.preset_id.id])
        self.preset_id.invalidate_recordset()
        if self.target_user_id:
            self.env.cr.execute('SELECT id FROM res_users WHERE id = %s FOR UPDATE', [self.target_user_id.id])
            self.target_user_id.invalidate_recordset()
        if self.state != 'review':
            raise UserError(self.env._('This access review is no longer pending.'))
        plan = self._plan()
        if self.review_token != self._fingerprint(plan):
            raise UserError(self.env._('Permissions or preset settings changed after review. Review the effective access again.'))
        target, groups, retained, desired, readonly, finance_scope = plan
        before = {'groups': sorted(target.group_ids.ids), 'companies': sorted(target.company_ids.ids),
                  'effective_groups': sorted(target.all_group_ids.ids),
                  'projects': sorted(target.jakh_allowed_project_ids.ids), 'preset': target.jakh_access_preset_id.id,
                  'preset_version': target.jakh_access_preset_version, 'individual_additions': sorted(target.jakh_extra_group_ids.ids),
                  'scope': target.jakh_project_scope, 'readonly': target.jakh_access_readonly,
                  'finance_scope': target.jakh_finance_scope}
        values = {'name': self.name, 'login': self.login.strip(), 'email': self.email, 'lang': self.lang,
                  'jakh_designation': self.designation, 'company_id': self.company_id.id,
                  'company_ids': [Command.set(self.company_ids.ids)], 'group_ids': [Command.set(desired.ids)],
                  'jakh_access_managed': True, 'jakh_access_preset_id': self.preset_id.id,
                  'jakh_access_preset_version': self.preset_id.version,
                  'jakh_preset_group_ids': [Command.set(groups.ids)], 'jakh_access_readonly': readonly,
                  'jakh_extra_group_ids': [Command.set(self.extra_group_ids.ids)],
                  'jakh_project_scope': self.project_scope,
                  'jakh_allowed_project_ids': [Command.set(self.project_ids.ids if self.project_scope == 'assigned' else [])],
                  'jakh_finance_scope': finance_scope}
        Users = self.env['res.users'].with_context(
            _jakh_access_apply=_APPLY_TOKEN, no_reset_password=True, mail_create_nolog=True,
            mail_create_nosubscribe=True, mail_notrack=True)
        if target:
            target.with_env(Users.env).write(values)
        else:
            # Explicit groups bypass the configurable native default-user grants.
            target = Users.create(values)
        self.env['jakh.audit.event']._append(self.company_id, 'access.applied', target, {
            'preset': self.preset_id.code, 'preset_version': self.preset_id.version,
            'reason': self.reason or self.env._('New employee setup'), 'before': before,
            'after': {'groups': sorted(target.group_ids.ids), 'companies': sorted(target.company_ids.ids),
                      'effective_groups': sorted(target.all_group_ids.ids),
                      'preset_version': target.jakh_access_preset_version, 'individual_additions': sorted(target.jakh_extra_group_ids.ids),
                      'projects': sorted(target.jakh_allowed_project_ids.ids), 'scope': target.jakh_project_scope,
                      'readonly': target.jakh_access_readonly, 'finance_scope': target.jakh_finance_scope},
        })
        self.with_context(_jakh_access_apply=_APPLY_TOKEN).write({'target_user_id': target.id, 'state': 'done', 'review_token': False})
        user_form = self.env.ref('base.view_users_form')
        return {'type': 'ir.actions.act_window', 'name': self.env._('Employee Access'),
                'res_model': 'res.users', 'res_id': target.id, 'view_mode': 'form',
                'view_id': user_form.id, 'views': [(user_form.id, 'form')]}
