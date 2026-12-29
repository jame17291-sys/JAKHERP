"""R44: only the ERP administrator deletes (the owner's rule of 18 November 2026). Synthetic records only.

"users do not have the right to delete an activity, or notes, or attachments, or email history, or anything else,
except admin of the ERP of course". Mark done stays, lines of a draft document can still be removed, and the engine's
own deletes keep working.
"""
from datetime import timedelta

from lxml import etree

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tests.common import JsonRpcException, new_test_user

from ..models import delete_guard

FEATURE = 'R44 delete rule'


class DeleteGuardCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        groups = 'base.group_user,sales_team.group_sale_salesman_all_leads,project.group_project_user'
        cls.user = new_test_user(cls.env, login='r44.delete.user', groups=groups, context=context)
        cls.director = new_test_user(cls.env, login='r44.delete.director', groups='jakh_core.group_manager', context=context)
        cls.admin = new_test_user(cls.env, login='r44.delete.admin', context=context,
                                  groups='base.group_user,base.group_system,sales_team.group_sale_manager,project.group_project_manager')
        cls.portal = new_test_user(cls.env, login='r44.delete.portal', groups='base.group_portal', context=context)
        cls.customer = cls.env['res.partner'].create({'name': 'R44 synthetic customer'})
        cls.order = cls.env['sale.order'].create({
            'partner_id': cls.customer.id, 'user_id': cls.user.id,
            'order_line': [Command.create({'name': 'R44 line %s' % index, 'product_uom_qty': 1, 'price_unit': 10})
                           for index in (1, 2, 3)]})

    def assertRefused(self, operation, message=None):
        with self.assertRaises(AccessError, msg=FEATURE) as caught, self.env.cr.savepoint():
            operation()
        if message:
            self.assertIn(message, str(caught.exception), FEATURE)
        return caught.exception

    def assertAllowed(self, operation):
        with self.env.cr.savepoint() as savepoint:
            result = operation()
            savepoint.rollback()
        return result

    def activity(self, user=None):
        return self.order.activity_schedule('mail.mail_activity_data_todo', user_id=(user or self.user).id,
                                            summary='R44 review supplier response')

    def note(self, author=None):
        return self.order.with_user(author or self.user).message_post(
            body='R44 synthetic note', message_type='comment', subtype_xmlid='mail.mt_note')


@tagged('post_install', '-at_install', 'jakh')
class TestDeleteGuard(DeleteGuardCase):

    def test_the_erp_administrator_is_settings_and_the_director_is_not(self):
        owner_group = self.env.ref('jakh_core.group_platform_owner')
        self.assertIn(self.env.ref('base.group_system'), owner_group.all_implied_ids, FEATURE)
        self.assertNotIn(self.env.ref('base.group_system'), self.env.ref('jakh_core.group_manager').all_implied_ids, FEATURE)
        for user in (self.user, self.director, self.portal):
            self.assertFalse(delete_guard.trusted(self.env(user=user)), FEATURE + ': %s is no administrator' % user.login)
        self.assertTrue(delete_guard.trusted(self.env(user=self.admin)), FEATURE)
        self.assertTrue(delete_guard.trusted(self.env(user=self.user, su=True)), FEATURE + ': sudo() is the engine')
        self.assertTrue(delete_guard.trusted(self.env), FEATURE + ': the superuser is the engine')

    def test_business_records_are_refused_to_users_and_deleted_by_the_administrator(self):
        for user in (self.user, self.director):
            partner = self.env['res.partner'].create({'name': 'R44 spare contact'})
            self.assertRefused(lambda: partner.with_user(user).unlink(), (
            'أرشفه، أو اطلب ذلك من المسؤول.'
            if self.env.lang == 'ar_001' else
            'Archive it, or ask an administrator.'))
            self.assertRefused(lambda: partner.with_user(user).web_unlink())
            self.assertTrue(partner.exists(), FEATURE)
            partner.with_user(self.admin).unlink()
            self.assertFalse(partner.exists(), FEATURE + ': the administrator deletes')
        # A draft document itself is a business record: it is cancelled, not deleted.
        self.assertRefused(lambda: self.order.with_user(self.user).unlink(), self.order.name)

    def test_lines_of_a_draft_document_are_removable_until_it_is_confirmed(self):
        first, second, third = self.order.order_line
        self.assertEqual(delete_guard.line_parents(self.env['sale.order.line']), (('order_id', ('draft', 'sent')),), FEATURE)
        self.assertEqual(first.with_user(self.user)._jakh_draft_lines(), first, FEATURE)
        self.assertAllowed(lambda: first.with_user(self.user).unlink())
        self.assertAllowed(lambda: self.order.with_user(self.user).write({'order_line': [Command.delete(second.id)]}))
        self.assertAllowed(lambda: self.order.with_user(self.user).web_save({'order_line': [Command.delete(third.id)]}, {}))
        self.order.action_confirm()
        self.assertFalse(first.with_user(self.user)._jakh_draft_lines(), FEATURE)
        message = (
            'مسودة، لذا لا يمكن إزالة بنوده'
            if self.env.lang == 'ar_001' else
            'is no longer a draft')
        self.assertRefused(lambda: first.with_user(self.user).unlink(), message)
        self.assertRefused(lambda: self.order.with_user(self.user).write({'order_line': [Command.delete(second.id)]}), message)
        self.assertRefused(lambda: self.order.with_user(self.user).web_save({'order_line': [Command.delete(third.id)]}, {}), message)
        self.assertEqual(len(self.order.order_line), 3, FEATURE)

    def test_each_refusal_says_what_to_do_instead(self):
        advice = {model: self.env[model]._jakh_delete_advice() for model in (
            'stock.move.line', 'stock.move', 'sale.order', 'res.partner', 'project.milestone')}
        self.assertEqual(advice, {'stock.move.line': 'quantity', 'stock.move': 'quantity', 'sale.order': 'cancel',
                                  'res.partner': 'archive', 'project.milestone': 'administrator'}, FEATURE)
        # A detailed operation of a confirmed transfer: set its quantity to 0.
        storekeeper = new_test_user(self.env, login='r44.delete.stores', groups='stock.group_stock_user',
                                    context={'no_reset_password': True})
        product = self.env['product.product'].create({'name': 'R44 cement bag', 'type': 'consu', 'is_storable': True})
        # On a restored multi-company database the stock XML IDs belong to
        # the original company, not necessarily this test's active company.
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
        self.assertTrue(warehouse.in_type_id and warehouse.lot_stock_id)
        receipt = self.env['stock.picking'].create({
            'picking_type_id': warehouse.in_type_id.id, 'partner_id': self.customer.id,
            'location_id': self.env.ref('stock.stock_location_suppliers').id,
            'location_dest_id': warehouse.lot_stock_id.id,
            'move_ids': [Command.create({'product_id': product.id, 'product_uom_qty': 5,
                                         'location_id': self.env.ref('stock.stock_location_suppliers').id,
                                         'location_dest_id': warehouse.lot_stock_id.id})]})
        receipt.action_confirm()
        receipt.action_assign()
        self.assertTrue(receipt.move_line_ids, FEATURE)
        quantity = (
            'مسودة، لذا لا يمكن إزالة بنوده. اجعل الكمية صفراً، أو اطلب ذلك من المسؤول.'
            if self.env.lang == 'ar_001' else
            "is no longer a draft, so its lines can't be removed. Set the quantity to 0, or ask an administrator.")
        self.assertRefused(lambda: receipt.move_line_ids.with_user(storekeeper).unlink(), receipt.name + ('» ' if self.env.lang == 'ar_001' else '” ') + quantity)
        self.assertRefused(lambda: receipt.move_ids.with_user(storekeeper).unlink(), quantity)
        # A record with no cancel or archive step: an administrator removes it.
        milestone = self.env['project.milestone'].create({'name': 'R44 handover', 'project_id': self.env['project.project'].create(
            {'name': 'R44 milestone project'}).id})
        self.assertRefused(lambda: milestone.with_user(self.director).unlink(), (
            'اطلب من المسؤول إزالته.'
            if self.env.lang == 'ar_001' else
            'Ask an administrator to remove it.'))
        # A document that can be cancelled.
        self.assertRefused(lambda: self.order.with_user(self.user).unlink(), (
            'ألغِه، أو اطلب ذلك من المسؤول.'
            if self.env.lang == 'ar_001' else
            'Cancel it, or ask an administrator.'))
        # And in Arabic.
        self.env['res.lang']._activate_lang('ar_001')
        self.assertRefused(lambda: self.order.with_user(self.user).with_context(lang='ar_001').unlink(), 'ألغِه، أو اطلب ذلك من المسؤول.')

    def test_documents_with_their_own_chatter_are_never_lines(self):
        for model in ('sale.order', 'project.task', 'account.move'):
            self.assertTrue(delete_guard.is_document(self.env[model]), FEATURE + ': ' + model)
            self.assertEqual(delete_guard.line_parents(self.env[model]), (), FEATURE + ': %s is no line' % model)
        self.assertEqual(delete_guard.line_parents(self.env['account.move.line'])[0], ('move_id', ('draft',)), FEATURE)
        self.assertTrue(delete_guard.line_capable(self.env['sale.order.line']), FEATURE)
        self.assertFalse(delete_guard.line_capable(self.env['mail.message']), FEATURE + ': history is never a line')

    def test_an_activity_is_marked_done_never_deleted_or_cancelled(self):
        activity = self.activity()
        mine = activity.with_user(self.user)
        refused = (
            'لا يمكن حذف النشاط أو إلغاؤه.'
            if self.env.lang == 'ar_001' else
            "An activity can't be deleted or cancelled.")
        self.assertRefused(lambda: mine.unlink(), refused)
        self.assertRefused(lambda: mine.web_unlink(), refused)
        self.assertRefused(lambda: mine.action_archive(), refused)
        self.assertRefused(lambda: mine.write({'active': False}), refused)
        self.assertRefused(lambda: activity.with_user(self.director).unlink(), refused)
        # Rescheduling and editing the date and the note stay allowed.
        mine.action_reschedule_tomorrow()
        mine.write({'date_deadline': fields.Date.today() + timedelta(days=3), 'note': 'R44 new note'})
        self.assertTrue(activity.active, FEATURE)
        # Mark done: the engine archives it and posts the done message, as the person.
        messages = self.order.message_ids
        mine.action_feedback(feedback='R44 checked the response')
        self.assertFalse(activity.active, FEATURE + ': marked done')
        self.order.invalidate_recordset(['message_ids'])
        done = self.order.message_ids - messages
        self.assertTrue(done and done.author_id == self.user.partner_id, FEATURE + ': the done message is posted')
        other = self.activity()
        self.assertAllowed(lambda: other.with_user(self.admin).unlink())

    def test_messages_notes_and_email_history_are_kept_and_never_edited(self):
        note = self.note()
        for user in (self.user, self.director):
            self.assertRefused(lambda: note.with_user(user).unlink(), (
            'تُحفظ الرسائل والملاحظات وسجل البريد الإلكتروني'
            if self.env.lang == 'ar_001' else
            'Messages, notes and email history are kept'))
            self.assertRefused(lambda: note.with_user(user).write({'body': 'R44 rewritten'}), 'لا يمكن تغيير رسالة أو ملاحظة منشورة' if self.env.lang == 'ar_001' else "can't be changed")
            self.assertRefused(lambda: self.order.with_user(user)._message_update_content(note, body='R44 rewritten'),
                               'لا يمكن تغيير رسالة أو ملاحظة منشورة' if self.env.lang == 'ar_001' else "can't be changed")
            self.assertRefused(lambda: self.order.with_user(user)._message_update_content(note, body=''))  # the chatter's delete
        self.assertIn('R44 synthetic note', str(note.body), FEATURE)
        # A correction is a new note; the administrator still edits and deletes.
        self.note()
        self.assertAllowed(lambda: self.order.with_user(self.admin)._message_update_content(note, body='R44 corrected'))
        self.assertAllowed(lambda: note.with_user(self.admin).unlink())
        # The engine's own updates (strict=False: a rating, a removed attachment) keep working.
        self.assertAllowed(lambda: self.order.with_user(self.user)._message_update_content(note, body=note.body, strict=False))

    def test_attachments_upload_but_never_delete(self):
        upload = self.env['ir.attachment'].with_user(self.user).create({
            'name': 'r44.txt', 'raw': b'R44', 'res_model': 'sale.order', 'res_id': self.order.id})
        self.assertRefused(lambda: upload.with_user(self.user).unlink(), (
            'تُحفظ المرفقات ولا يمكن حذفها.'
            if self.env.lang == 'ar_001' else
            "Attachments are kept and can't be deleted."))
        self.assertRefused(lambda: upload.with_user(self.director).unlink())
        self.assertFalse(delete_guard.line_capable(self.env['ir.attachment']), FEATURE + ': history is never a draft line')
        self.assertAllowed(lambda: upload.with_user(self.admin).unlink())

    def test_the_portal_user_deletes_nothing(self):
        note = self.note(author=self.admin)
        self.assertRefused(lambda: note.with_user(self.portal).unlink())
        self.assertRefused(lambda: self.order.with_user(self.portal)._message_update_content(note, body='R44'))
        self.assertRefused(lambda: self.customer.with_user(self.portal).unlink())

    def test_engine_deletes_keep_working(self):
        user = self.env(user=self.user)
        # Transient wizards are never under the rule (their access rights and the engine's vacuum decide).
        wizard = user['mail.compose.message'].with_context(default_model='sale.order', default_res_ids=self.order.ids).create(
            {'body': 'R44'})
        self.assertFalse(delete_guard.guarded(wizard), FEATURE)
        # An unsent scheduled message is still a draft: its author cancels it.
        later = user['mail.scheduled.message'].create({
            'model': 'sale.order', 'res_id': self.order.id, 'body': 'R44 later', 'author_id': self.user.partner_id.id,
            'scheduled_date': fields.Datetime.now() + timedelta(days=1)})
        self.assertAllowed(lambda: later.unlink())
        # Unfollowing removes the follower record.
        self.order.message_subscribe(partner_ids=self.user.partner_id.ids)
        self.order.with_user(self.user).message_unsubscribe(partner_ids=self.user.partner_id.ids)
        self.assertNotIn(self.user.partner_id, self.order.message_partner_ids, FEATURE)
        # Personal technical records: a saved filter.
        favourite = user['ir.filters'].create({'name': 'R44 mine', 'model_id': 'res.partner', 'user_ids': [Command.set(self.user.ids)]})
        self.assertAllowed(lambda: favourite.unlink())
        # Superuser and sudo() code, as the nightly demo reset and the release tooling run.
        spare = self.env['res.partner'].create({'name': 'R44 engine contact'})
        self.assertAllowed(lambda: spare.with_user(self.user).sudo().unlink())
        self.assertAllowed(lambda: spare.unlink())
        # Cron-like engine code run as the person: the old overdue activity clean-up deletes activities.
        old = self.activity()
        old.date_deadline = fields.Date.today() - timedelta(days=800)
        self.env['ir.config_parameter'].set_int('mail.activity.gc.delete_overdue_years', 1)
        user['mail.activity']._gc_delete_old_overdue_activities()
        self.assertFalse(old.exists(), FEATURE + ': an engine clean-up still deletes')
        # A server action configured by the administrator is engine code too.
        doomed = self.activity()
        action = self.env['ir.actions.server'].create({
            'name': 'R44 clean-up', 'model_id': self.env['ir.model']._get_id('mail.activity'), 'state': 'code',
            'code': 'records.unlink()'})
        action.with_user(self.user).with_context(active_model='mail.activity', active_ids=doomed.ids).run()
        self.assertFalse(doomed.exists(), FEATURE + ': server actions are engine code')

    def test_origin_reads_who_asked(self):
        line = self.order.order_line[:1]

        class Probe:
            def direct(self, records):
                return delete_guard.origin(records, 'unlink')

        # From a test (no model method on the way): the person's own request.
        self.assertEqual(Probe().direct(line), delete_guard.USER, FEATURE)
        self.assertTrue(delete_guard.delete_action('web_unlink') and delete_guard.delete_action('action_unlink'), FEATURE)
        for name in ('unlink', '_action_done', 'action_feedback', 'message_unsubscribe', '_unlink_except_draft'):
            self.assertFalse(delete_guard.delete_action(name), FEATURE + ': %s is no delete action' % name)
        for model, expected in (('res.partner', True), ('mail.activity', True), ('ir.attachment', True),
                                ('ir.filters', False), ('mail.followers', False), ('mail.compose.message', False),
                                ('res.users.settings', False)):
            self.assertEqual(delete_guard.guarded(self.env[model]), expected, FEATURE + ': ' + model)


@tagged('post_install', '-at_install', 'jakh')
class TestDeleteGuardViews(DeleteGuardCase):

    def arch(self, user, model, view_type, view=None):
        view_id = self.env.ref(view).id if view else None
        return etree.fromstring(self.env[model].with_user(user).get_view(view_id, view_type)['arch'])

    def test_non_administrators_do_not_see_delete(self):
        for user in (self.user, self.director):
            form = self.arch(user, 'sale.order', 'form')
            self.assertEqual(form.get('delete'), 'False', FEATURE + ': no Delete in the form menu')
            lines = form.xpath("//field[@name='order_line']/list")
            self.assertTrue(lines and lines[0].get('delete') != 'False', FEATURE + ': draft lines stay removable in the form')
            self.assertEqual(self.arch(user, 'sale.order', 'list').get('delete'), 'False', FEATURE)
            kanban = self.arch(user, 'project.task', 'kanban')
            self.assertEqual((kanban.get('delete'), kanban.get('group_delete')), ('False', 'False'), FEATURE)
            for view_type in ('list', 'kanban'):
                self.assertEqual(self.arch(user, 'mail.activity', view_type).get('delete'), 'False', FEATURE + ': My Activities')
            popup = self.arch(user, 'mail.activity', 'form', 'mail.mail_activity_view_form_popup')
            self.assertEqual([button.get('invisible') for button in popup.xpath("//button[@name='unlink']")], ['True'],
                             FEATURE + ': the activity Delete (cancel) button is hidden')
        form = self.arch(self.admin, 'sale.order', 'form')
        self.assertNotEqual(form.get('delete'), 'False', FEATURE + ': the administrator keeps Delete')
        popup = self.arch(self.admin, 'mail.activity', 'form', 'mail.mail_activity_view_form_popup')
        self.assertEqual([button.get('invisible') for button in popup.xpath("//button[@name='unlink']")], ['not id'], FEATURE)
        # Personal technical records keep their delete.
        self.assertNotEqual(self.arch(self.user, 'ir.filters', 'list').get('delete'), 'False', FEATURE)


@tagged('post_install', '-at_install', 'jakh')
class TestDeleteGuardHttp(HttpCase):
    """The web client's own calls, through the real routes."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        cls.user = new_test_user(cls.env, login='r44.delete.http', groups='base.group_user,sales_team.group_sale_salesman_all_leads',
                                 context=context)
        cls.customer = cls.env['res.partner'].create({'name': 'R44 web customer'})
        cls.order = cls.env['sale.order'].create({
            'partner_id': cls.customer.id, 'user_id': cls.user.id,
            'order_line': [Command.create({'name': 'R44 web line %s' % index, 'product_uom_qty': 1, 'price_unit': 10})
                           for index in (1, 2, 3)]})

    def call(self, model, method, args, kwargs=None):
        return self.make_jsonrpc_request('/web/dataset/call_kw/%s/%s' % (model, method),
                                         {'model': model, 'method': method, 'args': args, 'kwargs': kwargs or {}})

    def assertRpcRefused(self, request, *args, **kwargs):
        with self.assertRaises(JsonRpcException, msg=FEATURE) as caught:
            request(*args, **kwargs)
        self.assertIn('AccessError', str(caught.exception), FEATURE)

    def test_web_client_delete_save_chatter_and_attachment_box(self):
        self.authenticate(self.user.login, self.user.login)
        spare = self.env['res.partner'].create({'name': 'R44 web spare'})
        self.assertRpcRefused(self.call, 'res.partner', 'web_unlink', [spare.ids])
        self.assertRpcRefused(self.call, 'res.partner', 'unlink', [spare.ids])
        self.assertTrue(spare.exists(), FEATURE)
        first, second, third = self.order.order_line
        self.call('sale.order', 'web_save', [self.order.ids, {'order_line': [[2, first.id, 0]]}], {'specification': {}})
        self.assertFalse(first.exists(), FEATURE + ': a draft line is removed from the form')
        self.order.action_confirm()
        self.assertRpcRefused(self.call, 'sale.order', 'web_save', [self.order.ids, {'order_line': [[2, second.id, 0]]}],
                              {'specification': {}})
        self.assertTrue(second.exists(), FEATURE)
        # Chatter: a note is neither edited nor deleted (the chatter deletes by emptying it).
        note = self.order.with_user(self.user).message_post(body='R44 web note', message_type='comment',
                                                            subtype_xmlid='mail.mt_note')
        for body in ('R44 rewritten', ''):
            self.assertRpcRefused(self.make_jsonrpc_request, '/mail/message/update_content',
                                  {'message_id': note.id, 'update_data': {'body': body, 'attachment_ids': []}})
        self.assertIn('R44 web note', str(note.body), FEATURE)
        # Attachment box: a file on the record stays; a file pending in the composer can be removed.
        posted = self.env['ir.attachment'].create({'name': 'r44-posted.txt', 'raw': b'R44', 'res_model': 'sale.order',
                                                   'res_id': self.order.id})
        self.assertRpcRefused(self.make_jsonrpc_request, '/mail/attachment/delete',
                              {'access_token_by_attachment_id': {str(posted.id): posted._get_ownership_token()}})
        self.assertTrue(posted.exists(), FEATURE)
        pending = self.env['ir.attachment'].with_user(self.user).create({
            'name': 'r44-pending.txt', 'raw': b'R44', 'res_model': 'mail.compose.message', 'res_id': 0})
        self.make_jsonrpc_request('/mail/attachment/delete',
                                  {'access_token_by_attachment_id': {str(pending.id): pending.sudo()._get_ownership_token()}})
        self.assertFalse(pending.exists(), FEATURE + ': a pending upload is removed before posting')

    def test_engine_commands_added_while_saving_are_not_the_persons(self):
        """A meeting's attendees are deleted by the engine when its participants change: still allowed."""
        if 'calendar.event' not in self.env:
            self.skipTest('calendar is not installed')
        self.authenticate(self.user.login, self.user.login)
        guest = self.env['res.partner'].create({'name': 'R44 meeting guest'})
        meeting = self.env['calendar.event'].with_user(self.user).create({
            'name': 'R44 meeting', 'start': '2026-11-20 08:00:00', 'stop': '2026-11-20 09:00:00',
            'partner_ids': [Command.set((self.user.partner_id | guest).ids)]})
        self.assertEqual(len(meeting.attendee_ids), 2, FEATURE)
        self.call('calendar.event', 'web_save', [meeting.ids, {'partner_ids': [[3, guest.id, 0]]}], {'specification': {}})
        self.assertEqual(meeting.attendee_ids.partner_id, self.user.partner_id, FEATURE)
