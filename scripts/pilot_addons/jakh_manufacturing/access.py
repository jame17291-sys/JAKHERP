"""Who may do what in fabrication, expressed with the designations the ERP already has.

A person is checked first: role, record and project. The workflow then reads the stock and
production facts it needs on their behalf. No designation needs broad native production,
stock or accounting rights to do its own step, and none is granted here.
"""
from odoo import _, Command, api, models
from odoo.exceptions import UserError
from odoo.addons.jakh_core.models.access_setup import _APPLY_TOKEN
from odoo.addons.jakh_operations.models.procurement import refuse_read_only, require_role


PRODUCTION = 'jakh_manufacturing.group_production'
WORKSHOP = ('mrp.group_mrp_user', 'mrp.group_mrp_manager')
_CANCEL = object()  # An RPC context cannot supply these in-process capabilities.
_LINK = object()
_POST = object()  # Set by order completion.


def _posting(record):
    return record.env.context.get('_fabrication_posting') is _POST


def require_fabrication(env, names):
    """Like the ERP's own role check, with 'group_production' as one more role name."""
    if 'group_production' in names and env.user.has_group(PRODUCTION):
        return
    require_role(env, [name for name in names if name != 'group_production'])


def authorise(record, names, operation='write'):
    """Check the caller, then return the record for the workflow's own reading and writing."""
    record.ensure_one()
    if operation != 'read':
        refuse_read_only(record.env)
    require_fabrication(record.env, names)
    record.check_access(operation)
    return record.sudo()


def scope_order_permissions(env, *, restore=False):
    """Odoo's sales bridge lets every salesperson create and edit manufacturing orders. Several of the ERP's
    estimating and commercial roles carry sales rights. While the addon is installed they read orders only."""
    for name, model, native in (('salesman', 'mrp.production', 'cru'), ('workcenter_line_salesman', 'mrp.workorder', 'cr')):
        access = env.ref('sale_mrp.access_mrp_production_' + name)
        if (access.model_id.model != model or access.operation not in (native, 'r') or access.domain
                or access.group_id != env.ref('sales_team.group_sale_salesman')):
            raise UserError(_('Review the sales permissions on manufacturing orders before continuing.'))
        target = native if restore else 'r'
        if access.operation != target:
            access.write({'operation': target})


class OrderAccess(models.Model):
    _inherit = 'ir.access'

    @api.model
    def _scope_fabrication_orders(self):
        scope_order_permissions(self.env)


def withdraw_access(env):
    """Removing the addon deletes its designations. Take back the native production rights they gave,
    so nobody keeps a right that no designation explains. Rights given another way are left alone."""
    groups = env['res.groups'].union(env.ref(name) for name in WORKSHOP)
    unlink = [Command.unlink(group.id) for group in groups]
    users = env['res.users'].sudo().with_context(active_test=False, _jakh_access_apply=_APPLY_TOKEN, mail_notrack=True).search([
        ('jakh_access_managed', '=', True), ('jakh_preset_group_ids', 'in', groups.ids)])
    for user in users:
        before = sorted(user.group_ids.ids)
        user.write({'group_ids': unlink, 'jakh_preset_group_ids': unlink, 'jakh_extra_group_ids': unlink})
        env['jakh.audit.event']._append(user.company_id, 'access.applied', user, {
            'preset': user.jakh_access_preset_id.code, 'reason': 'Fabrication addon removed',
            'before': {'groups': before}, 'after': {'groups': sorted(user.group_ids.ids)}})
    # A designation the owner copied or extended must stay valid without the addon.
    for preset in env['jakh.access.preset'].sudo().with_context(active_test=False).search([('group_ids', 'in', groups.ids)]):
        preset.write({'group_ids': unlink})


class AccessPreset(models.Model):
    _inherit = 'jakh.access.preset'

    @api.model
    def _jakh_fabrication_groups(self):
        """The three workshop rights an administrator may give, only where this addon is installed."""
        return self.env['res.groups'].union(self.env.ref(name) for name in (PRODUCTION, *WORKSHOP))

    @api.model
    def _jakh_extra_business_groups(self):
        return super()._jakh_extra_business_groups() | self._jakh_fabrication_groups()

    @api.model
    def _fabrication_self_service(self):
        """New designations include employee self-service wherever the HR addon provides it."""
        if hasattr(self, '_jakh_self_service_groups'):
            for name in ('production_manager', 'production_operator'):
                preset = self.env.ref('jakh_manufacturing.access_preset_' + name, raise_if_not_found=False)
                missing = preset and self._jakh_self_service_groups() - preset.group_ids
                if missing:
                    preset.write({'group_ids': [Command.link(group.id) for group in missing]})
        return True

    def _compute_is_builtin(self):
        super()._compute_is_builtin()
        names = self._get_external_ids()
        for preset in self.filtered(lambda row: not row.is_builtin):
            preset.is_builtin = any(name.startswith('jakh_manufacturing.access_preset_') for name in names.get(preset.id, ()))
