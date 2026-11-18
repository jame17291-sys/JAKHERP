"""R44 acceptance: only the ERP administrator deletes (feature key ``delete``).

Run in the release's ERP shell after the upgrade with a superuser ``env`` (``json`` and ``api`` in scope). Every
attempt happens inside a savepoint that is rolled back, and the check ends with ``env.cr.rollback()``: nothing it
tries is kept. It needs no demo data of its own and passes before and after the R44 demo phases: the sample contact,
note, activity and file each person tries to delete are made inside the savepoint, and the draft line each designation
removes is one it may already change in the demonstration data.

As the named colleagues / View-as accounts of four internal designations and a portal account: an activity, a
message, an attachment and a business record cannot be deleted, a posted note cannot be edited; the internal ones
can mark an activity done and remove a line of a draft document. The platform owner (an administrator) can delete.
"""

CHECK = r'''
# R44 delete rule: only the ERP administrator deletes. Everything below is rolled back.
r44del_feature = 'R44 delete rule'
r44del_owner_group = env.ref('jakh_core.group_platform_owner')
r44del_system = env.ref('base.group_system')
assert r44del_system in r44del_owner_group.all_implied_ids, r44del_feature + ': the platform owner must imply Settings'
assert r44del_system not in env.ref('jakh_core.group_manager').all_implied_ids, r44del_feature + ': Construction Director is no administrator'
r44del_summary = env['ir.ui.view']._jakh_delete_guard_models()
assert 'ir.attachment' in r44del_summary['history'] and 'mail.activity' in r44del_summary['history'], r44del_feature + ': history models'
r44del_Users = env['res.users'].with_context(active_test=False)
r44del_codes = ('project_manager', 'quantity_surveyor', 'storekeeper', 'hr_manager')
r44del_internal = []
for r44del_code in r44del_codes:
    for r44del_login in ('staff.' + r44del_code, 'view-as.' + r44del_code):
        r44del_user = r44del_Users.search([('login', '=', r44del_login), ('active', '=', True), ('share', '=', False)])
        if r44del_user:
            r44del_internal.append(r44del_user)
r44del_portal = r44del_Users.search([('login', 'in', ['view-as.portal-supplier', 'view-as.portal-client', 'view-as.portal-consultant',
                                                       'view-as.portal-subcontractor']), ('active', '=', True), ('share', '=', True)], limit=1)
if not r44del_portal:
    r44del_portal = r44del_Users.search([('share', '=', True), ('active', '=', True), ('id', '!=', env.ref('base.public_user').id)], limit=1)
assert len({r44del_user.login.split('.', 1)[1] for r44del_user in r44del_internal}) >= 3, r44del_feature + ': designation accounts missing: %r' % ([r44del_user.login for r44del_user in r44del_internal],)
assert r44del_portal, r44del_feature + ': no portal account'
r44del_admin = env['res.users'].search([('group_ids', 'in', r44del_owner_group.ids), ('active', '=', True), ('share', '=', False)], limit=1)
assert r44del_admin and r44del_admin._is_system(), r44del_feature + ': no platform owner'


def r44del_outcome(r44del_operation):
    """'refused' (the delete rule's AccessError), 'done', or the other error's class; always rolled back."""
    r44del_result = 'done'
    try:
        with env.cr.savepoint() as r44del_savepoint:
            r44del_operation()
            r44del_savepoint.rollback()
    except Exception as r44del_error:  # noqa: BLE001
        r44del_text = str(r44del_error)
        r44del_ours = ('ask an administrator' in r44del_text.lower() or 'only an administrator can delete it' in r44del_text
                       or 'المسؤول' in r44del_text)
        if type(r44del_error).__name__ == 'AccessError' and r44del_ours:
            r44del_result = 'refused'
        elif type(r44del_error).__name__ in ('AccessError', 'UserError'):
            r44del_result = 'denied'  # the person's access rights refused it first; nothing was deleted either
        else:
            r44del_result = type(r44del_error).__name__
    env.invalidate_all()
    return r44del_result


def r44del_samples(r44del_user):
    """A contact with the person's own note, an activity and a file on it, made now (rolled back with the savepoint)."""
    # A new contact for internal people; a portal contact's own card (the only contact they can open).
    r44del_record = r44del_user.partner_id if r44del_user.share else env['res.partner'].create({'name': 'R44 delete-rule sample contact'})
    r44del_note = r44del_record.message_post(body='R44 delete-rule note', message_type='comment', subtype_xmlid='mail.mt_note',
                                             author_id=r44del_user.partner_id.id)
    r44del_activity = r44del_record.activity_schedule('mail.mail_activity_data_todo', summary='R44 delete-rule activity',
                                                      user_id=(r44del_admin if r44del_user.share else r44del_user).id)
    r44del_file = env['ir.attachment'].create({'name': 'r44-delete-rule.txt', 'raw': b'R44', 'res_model': 'res.partner', 'res_id': r44del_record.id})
    return r44del_record, r44del_note.with_user(r44del_user), r44del_activity.with_user(r44del_user), r44del_file.with_user(r44del_user)


def r44del_line_removed(r44del_user):
    """Removes, as the person, a line of a draft document they may change (rolled back); the model used, or None."""
    r44del_models = ['account.analytic.line', 'sale.order.line', 'purchase.order.line', 'stock.move', 'account.move.line']
    r44del_models += sorted(r44del_name for r44del_name in env.registry if r44del_name not in r44del_models
                            and not env[r44del_name]._transient and not env[r44del_name]._abstract and env[r44del_name]._jakh_line_parents())
    for r44del_name in r44del_models:
        if r44del_name not in env or not env[r44del_name].with_user(r44del_user).has_access('unlink'):
            continue
        r44del_parents = env[r44del_name]._jakh_line_parents()
        if r44del_name == 'account.analytic.line' and 'jakh_actual_feed_id' in env[r44del_name]._fields:
            r44del_domain = [('project_id', '!=', False), ('jakh_actual_feed_id', '=', False), ('user_id', '=', r44del_user.id)]
        elif r44del_parents:
            r44del_domain = [(r44del_parents[0][0] + '.state', 'in', list(r44del_parents[0][1]))]
        else:
            continue
        try:
            with env.cr.savepoint():
                r44del_found = env[r44del_name].with_user(r44del_user).search(r44del_domain, limit=3)
        except Exception:  # noqa: BLE001 - documents this person may not search
            env.invalidate_all()
            continue
        for r44del_line in r44del_found:
            if r44del_line._jakh_draft_lines() != r44del_line:
                continue
            if r44del_outcome(lambda: r44del_line.unlink()) == 'done':
                return r44del_name
    return None


r44del_people = {}
for r44del_user in r44del_internal + [r44del_portal]:
    env.invalidate_all()
    r44del_portal_user = r44del_user.share
    assert not r44del_user._is_system(), r44del_feature + ': %s must not be an administrator' % r44del_user.login
    with env.cr.savepoint() as r44del_outer:
        r44del_record, r44del_note, r44del_activity, r44del_file = r44del_samples(r44del_user)
        r44del_seen = {
            'record': r44del_outcome(lambda: env['res.partner'].create({'name': 'R44 delete-rule spare contact'}).with_user(r44del_user).unlink()),
            'message': r44del_outcome(lambda: r44del_note.unlink()),
            'activity': r44del_outcome(lambda: r44del_activity.unlink()),
            'activity_cancel': r44del_outcome(lambda: r44del_activity.action_archive()),
            'attachment': r44del_outcome(lambda: r44del_file.unlink()),
            'note_edit': r44del_outcome(lambda: env[r44del_note.sudo().model].with_user(r44del_user).browse(r44del_note.sudo().res_id)._message_update_content(r44del_note.sudo(), body='R44 changed')),
            'note_write': r44del_outcome(lambda: r44del_note.write({'body': 'R44 changed'})),
        }
        # Internal people meet the delete rule itself; a portal contact may meet their access rights first.
        r44del_accepted = ('refused', 'denied') if r44del_portal_user else ('refused',)
        r44del_wrong = {r44del_key: r44del_value for r44del_key, r44del_value in r44del_seen.items() if r44del_value not in r44del_accepted}
        assert not r44del_wrong, r44del_feature + ': %s was not refused: %r' % (r44del_user.login, r44del_wrong)
        r44del_view = env['res.partner'].with_user(r44del_user).get_view(view_type='form')['arch'] if not r44del_portal_user else ''
        assert r44del_portal_user or 'delete="False"' in r44del_view, r44del_feature + ': %s still sees Delete on a contact' % r44del_user.login
        if not r44del_portal_user:
            # Mark done stays: their own activity is archived with the done message.
            r44del_before = len(r44del_record.message_ids)
            r44del_activity.action_feedback(feedback='R44 done')
            r44del_record.invalidate_recordset(['message_ids'])
            assert not r44del_activity.sudo().active and len(r44del_record.message_ids) > r44del_before, r44del_feature + ': %s cannot mark an activity done' % r44del_user.login
            r44del_seen['mark_done'] = 'done'
            r44del_seen['draft_line'] = r44del_line_removed(r44del_user)
        r44del_outer.rollback()
    r44del_people[r44del_user.login] = r44del_seen
    env.invalidate_all()
r44del_lines = {r44del_login: r44del_seen['draft_line'] for r44del_login, r44del_seen in r44del_people.items() if 'draft_line' in r44del_seen}
assert any(r44del_lines.values()), r44del_feature + ': no designation could remove a line of a draft document: %r' % (r44del_lines,)
# The rule itself accepts a draft quotation line for every designation, whatever their sales rights.
with env.cr.savepoint() as r44del_outer:
    r44del_order = env['sale.order'].create({'partner_id': r44del_admin.partner_id.id, 'order_line': [(0, 0, {'name': 'R44 line', 'product_uom_qty': 1, 'price_unit': 1})]})
    for r44del_user in r44del_internal:
        assert r44del_order.order_line.with_user(r44del_user)._jakh_draft_lines() == r44del_order.order_line, r44del_feature + ': draft line refused to %s' % r44del_user.login
    r44del_outer.rollback()
env.invalidate_all()
# The administrator deletes.
with env.cr.savepoint() as r44del_outer:
    r44del_record, r44del_note, r44del_activity, r44del_file = r44del_samples(r44del_admin)
    r44del_admin_seen = {
        'record': r44del_outcome(lambda: env['res.partner'].create({'name': 'R44 spare contact'}).with_user(r44del_admin).unlink()),
        'message': r44del_outcome(lambda: r44del_note.with_user(r44del_admin).unlink()),
        'activity': r44del_outcome(lambda: r44del_activity.with_user(r44del_admin).unlink()),
        'attachment': r44del_outcome(lambda: r44del_file.with_user(r44del_admin).unlink()),
    }
    r44del_outer.rollback()
assert set(r44del_admin_seen.values()) == {'done'}, r44del_feature + ': the administrator could not delete: %r' % (r44del_admin_seen,)
env.invalidate_all()
env.cr.rollback()
r44_delete = {'administrator_group': 'base.group_system', 'platform_owner_is_administrator': True, 'director_is_administrator': False,
              'people': r44del_people, 'administrator': {'login': r44del_admin.login, **r44del_admin_seen},
              'technical': r44del_summary['technical'], 'history': r44del_summary['history']}
'''
