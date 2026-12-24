"""Company-scoped access findings."""
from datetime import timedelta

from odoo import fields, models
from odoo.tools.translate import LazyTranslate

from ..lib import registry as R

_lt = LazyTranslate(__name__)


class HealthAccessChecks(models.AbstractModel):
    _inherit = 'jakh.health.check'

    def _jakh_health_checks(self):
        return super()._jakh_health_checks() + [
            R.Check('A1', 'access', 'high', _lt('No active Construction Director'), '_check_no_director'),
            R.Check('A2', 'access', 'medium', _lt('Too many system administrators'), '_check_admin_count',
                    thresholds={'most': 3}),
            R.Check('A3', 'access', 'medium', _lt('Dormant internal accounts'), '_check_dormant_users',
                    thresholds={'days': 90}),
            R.Check('A4', 'access', 'low', _lt('Internal accounts that have never signed in'), '_check_never_signed_in'),
            R.Check('A5', 'access', 'high', _lt('Portal accounts with internal JAKH roles'), '_check_portal_roles'),
            R.Check('A6', 'access', 'high', _lt('Auditors with additional write roles'), '_check_auditor_roles'),
            R.Check('A7', 'access', 'medium', _lt('Privileged users with multi-company access'), '_check_multi_company'),
        ]

    def _company_user_domain(self, company):
        return [('active', '=', True), ('company_ids', 'in', company.ids)]

    def _internal_users(self, company, groups=None):
        domain = self._company_user_domain(company) + [('share', '=', False)]
        if groups is not None:
            domain.append(('all_group_ids', 'in', groups.ids))
        return self.env['res.users'].search(domain, order='id')

    def _check_no_director(self, context):
        directors = self._internal_users(context.company, self.env.ref('jakh_core.group_manager'))
        return R.found([] if directors else [R.Item('res.company', context.company.id)])

    def _check_admin_count(self, context):
        users = self._internal_users(context.company, self.env.ref('base.group_system'))
        maximum = context.limits['most']
        if len(users) <= maximum:
            return R.found([])
        return R.found([R.Item('res.users', user.id, facts={'administrators': len(users), 'maximum': maximum})
                        for user in users[:R.MAX_ITEMS]], total=len(users))

    def _check_dormant_users(self, context):
        days = context.limits['days']
        cutoff = fields.Datetime.now() - timedelta(days=days)
        users = self._internal_users(context.company).filtered(lambda user: user.login_date and user.login_date < cutoff)
        return R.found(R.Item('res.users', user.id, facts={'last_sign_in': fields.Datetime.to_string(user.login_date),
                                                         'threshold_days': days})
                       for user in users.sorted('login_date'))

    def _check_never_signed_in(self, context):
        users = self._internal_users(context.company).filtered(lambda user: not user.login_date)
        return R.found(R.Item('res.users', user.id) for user in users)

    def _check_portal_roles(self, context):
        portal = self.env.ref('base.group_portal')
        internal = self.env.ref('base.group_user')
        users = self.env['res.users'].search(self._company_user_domain(context.company)
                                             + [('all_group_ids', 'in', portal.ids)], order='id')
        assigned_groups = users.all_group_ids
        roles = self.env['ir.model.data'].search([
            ('model', '=', 'res.groups'), ('module', '=like', 'jakh\\_%'), ('res_id', 'in', assigned_groups.ids),
        ])
        internal_roles = assigned_groups.browse(roles.mapped('res_id')).filtered(
            lambda group: internal in group.all_implied_ids)
        return R.found(R.Item('res.users', user.id, facts={'internal_role_count': len(user.all_group_ids & internal_roles)})
                       for user in users if user.all_group_ids & internal_roles)

    def _check_auditor_roles(self, context):
        auditor = self.env.ref('jakh_core.group_auditor')
        users = self._internal_users(context.company, auditor)
        additional_groups = users.all_group_ids - (auditor | auditor.all_implied_ids)
        write_groups = self.env['ir.access'].search([
            ('active', '=', True), ('group_id', 'in', additional_groups.ids),
            ('operation', '!=', 'r'),
        ]).group_id
        return R.found(R.Item('res.users', user.id, facts={'additional_write_roles': len(user.all_group_ids & write_groups)})
                       for user in users if user.all_group_ids & write_groups)

    def _check_multi_company(self, context):
        privileged = (self.env.ref('base.group_system') | self.env.ref('jakh_core.group_manager')
                      | self.env.ref('jakh_core.group_finance'))
        users = self._internal_users(context.company, privileged)
        return R.found(R.Item('res.users', user.id, facts={'company_count': len(user.company_ids)})
                       for user in users if len(user.company_ids) > 1)
