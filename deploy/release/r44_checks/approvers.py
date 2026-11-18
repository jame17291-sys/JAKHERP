"""R44 approvers: approval steps can name the named colleagues (read-only; passes before and after the demo phase)."""
CHECK = r'''
r44appr_Step = env['jakh.approval.step'].sudo().with_context(active_test=False)
assert 'user_ids' in r44appr_Step._fields and r44appr_Step._fields['user_ids'].comodel_name == 'res.users', 'R44 approvers: approval steps name users'
r44appr_view_as = env['res.users'].sudo().with_context(active_test=False).search([('jakh_view_as_demo', '=', True), ('share', '=', False)])
r44appr_naming = r44appr_Step.search_count([('user_ids', 'in', r44appr_view_as.ids)]) if r44appr_view_as else 0
r44appr_steps = r44appr_Step.search_count([])
env.cr.rollback()
r44_approvers = {'steps': r44appr_steps, 'steps_naming_view_as_accounts': r44appr_naming, 'read_only': True}
'''
