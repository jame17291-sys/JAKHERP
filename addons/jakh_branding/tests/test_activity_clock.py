"""The activity clock reads every screen (R44, 18 November 2026).

My activities first (the badge counts my late and today ones), then the others' activities on records I may
read, both in every company I have; every activity counts; a record I may not read never shows in the others'
part; names are the screens' own, in English and Arabic. The demo phase's helpers (scripts/demo_r44_clock.py)
run here on synthetic records.
"""
import os
from datetime import timedelta
import importlib
import json
from pathlib import Path
import re
import sys

from odoo import Command
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user

from ..models.view_as import COLLEAGUES_PARAMETER, DEMONSTRATION_PARAMETER

# Native tests run from the clean runtime, which has no scripts/ folder: native_staging.py names the
# repository's scripts in JAKH_SOURCE_SCRIPTS; a source checkout still finds them beside addons/.
SCRIPTS = Path(os.environ.get('JAKH_SOURCE_SCRIPTS') or Path(__file__).resolve().parents[3] / 'scripts')
ARABIC = re.compile('[؀-ۿ]')


def phase():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module('demo_r44_clock')


@tagged('post_install', '-at_install', 'jakh')
class TestActivityClock(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Existing demonstration reminders would change the exact clock totals.
        # Archive them only inside this class's rolled-back test transaction.
        cls.env['mail.activity'].search([('active', '=', True)]).write({'active': False})
        Company = cls.env['res.company']
        cls.company_a = cls.env.company
        cls.company_b = Company.create({'name': 'QA Clock Sandstone B'})
        cls.company_c = Company.create({'name': 'QA Clock Sandstone C'})
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        cls.reader = new_test_user(cls.env, login='qa.clock.reader', password='qa.clock.reader.pass', groups='base.group_user',
                                   tz='Asia/Dubai', context=context, company_id=cls.company_a.id,
                                   company_ids=[Command.set([cls.company_a.id, cls.company_b.id])])
        cls.colleague = new_test_user(cls.env, login='qa.clock.colleague', groups='base.group_user', tz='Asia/Dubai', context=context,
                                      company_id=cls.company_a.id,
                                      company_ids=[Command.set([cls.company_a.id, cls.company_b.id, cls.company_c.id])])
        Partner = cls.env['res.partner']
        cls.partner_a = Partner.create({'name': 'QA clock contact A', 'company_id': cls.company_a.id})
        cls.partner_b = Partner.create({'name': 'QA clock contact B', 'company_id': cls.company_b.id})
        cls.partner_c = Partner.create({'name': 'QA clock contact C', 'company_id': cls.company_c.id})
        cls.lead = cls.env['crm.lead'].create({'name': 'QA clock lead', 'company_id': cls.company_a.id})
        cls.today = cls.env['res.users'].with_user(cls.reader)._jakh_activity_today()

    @classmethod
    def activity(cls, record, user, days, summary):
        values = {'activity_type_id': cls.env.ref('mail.mail_activity_data_todo').id, 'summary': summary,
                  'date_deadline': cls.today + timedelta(days=days), 'user_id': user.id if user else False}
        if record:
            values.update(res_model_id=cls.env['ir.model']._get_id(record._name), res_id=record.id)
        activity = cls.env['mail.activity'].with_context(mail_activity_quick_update=True).create(values)
        if not user:
            activity.user_id = False
        return activity

    def scenario(self):
        """Mine: two late on one contact, one today in my other company, one on a contact I may not read, one
        without a document. Others': late, future and unassigned-today on contacts I may read; late on a
        contact of a company I do not have and on a lead (no access at all) that I must never see."""
        mine = (self.activity(self.partner_a, self.reader, -2, 'Mine late 1') | self.activity(self.partner_a, self.reader, -1, 'Mine late 2')
                | self.activity(self.partner_b, self.reader, 0, 'Mine today, other company')
                | self.activity(self.partner_c, self.reader, 3, 'Mine on an unreadable contact')
                | self.activity(False, self.reader, 4, 'Mine without document'))
        others = (self.activity(self.partner_a, self.colleague, -3, 'Colleague late') | self.activity(self.partner_b, self.colleague, 5, 'Colleague future')
                  | self.activity(self.partner_a, False, 0, 'Unassigned today'))
        hidden = self.activity(self.partner_c, self.colleague, -4, 'Colleague late, company C') | self.activity(self.lead, self.colleague, -4, 'Lead late')
        return mine, others, hidden

    def as_reader(self, lang='en_US'):
        # As the company switcher leaves it: company A only.
        return self.env['res.users'].with_user(self.reader).with_context(allowed_company_ids=self.company_a.ids, lang=lang, tz='Asia/Dubai')

    def test_mine_and_others_in_every_company_each_activity_counted(self):
        self.scenario()
        mine, others = self.as_reader()._jakh_activity_clock()
        groups = {group['model']: group for group in mine}
        self.assertEqual(set(groups), {'res.partner', 'mail.activity'})
        contact = groups['res.partner']
        self.assertEqual((contact['overdue_count'], contact['today_count'], contact['planned_count']), (2, 1, 0),
                         'two late activities on one contact count twice; the contact of my other company counts')
        self.assertEqual(contact['name'], 'Contact')
        other = groups['mail.activity']
        self.assertEqual((other['planned_count'], other['name']), (2, 'Other activities'),
                         'a contact I may not read and no document: still mine, under Other activities')
        self.assertEqual(self.as_reader()._jakh_activity_clock_totals(),
                         {'mine': {'overdue': 2, 'today': 1, 'planned': 2}, 'others': {'overdue': 1, 'today': 1, 'planned': 1}, 'badge': 3})
        self.assertEqual([(g['model'], g['name'], g['overdue_count'], g['today_count'], g['planned_count']) for g in others['groups']],
                         [('res.partner', 'Contact', 1, 1, 1)], 'never the contact of company C nor the lead')
        self.assertEqual(sorted(others['company_ids']), sorted((self.company_a | self.company_b).ids))
        self.assertTrue(all(others['views'].values()))

    def test_totals_equal_the_activities_the_user_can_read(self):
        self.scenario()
        Activity = self.env['mail.activity'].with_user(self.reader).with_context(
            allowed_company_ids=self.reader.company_ids.ids, tz='Asia/Dubai')
        totals = self.as_reader()._jakh_activity_clock_totals()
        for timing, operator in (('overdue', '<'), ('today', '='), ('planned', '>')):
            with self.subTest(timing=timing):
                domain = [('date_deadline', operator, self.today)]
                self.assertEqual(totals['mine'][timing], Activity.search_count(domain + [('user_id', '=', self.reader.id)]))
                self.assertEqual(totals['mine'][timing] + totals['others'][timing], Activity.search_count(domain))

    def test_others_part_never_widens_access(self):
        _mine, _others, hidden = self.scenario()
        self.assertFalse(self.env['mail.activity'].with_user(self.reader).with_context(
            allowed_company_ids=self.reader.company_ids.ids).search_count([('id', 'in', hidden.ids)]),
            'the contact of company C and the lead are not readable by the reader')
        # The colleague has company C but no sales access: the reader's activities on every contact count
        # (company C included), the unassigned one too; its own lead activity is its own, never the others'.
        mine, others = self.env['res.users'].with_user(self.colleague).with_context(tz='Asia/Dubai')._jakh_activity_clock()
        self.assertEqual([(g['model'], g['overdue_count'], g['today_count'], g['planned_count']) for g in others['groups']],
                         [('res.partner', 2, 2, 1)])
        groups = {group['model']: group for group in mine}
        self.assertEqual((groups['res.partner']['overdue_count'], groups['res.partner']['planned_count']), (2, 1))
        self.assertEqual(groups['mail.activity']['overdue_count'], 1, 'the lead it may not read: Other activities')

    def test_names_are_screen_names_in_english_and_arabic(self):
        self.scenario()
        en = self.as_reader('en_US')
        ar = self.as_reader('ar_001')
        self.assertEqual(en._jakh_activity_screen_name('jakh.project.threshold.alert'), 'Project exceptions')
        self.assertEqual(ar._jakh_activity_screen_name('jakh.project.threshold.alert'), 'استثناءات المشاريع')
        self.assertEqual(en._jakh_activity_screen_name('jakh.supplier.submission'), 'Supplier responses')
        self.assertEqual(en._jakh_activity_screen_name('hr.leave'), 'Time Off')
        self.assertEqual(ar._jakh_activity_clock()[1]['groups'][0]['name'], 'جهة الاتصال')
        self.assertEqual({group['model']: group['name'] for group in ar._jakh_activity_clock()[0]}['mail.activity'], 'أنشطة أخرى')
        for name in sorted(self.env.registry):
            Model = self.env[name]
            if Model._abstract or Model._transient or 'activity_ids' not in Model._fields:
                continue
            with self.subTest(model=name):
                english, arabic = en._jakh_activity_screen_name(name), ar._jakh_activity_screen_name(name)
                self.assertTrue(english and english != name and not re.search(r'\w\.\w', english), english)
                self.assertRegex(arabic, ARABIC)

    def test_one_grouped_query_per_part_whatever_the_number_of_records(self):
        self.activity(self.partner_a, self.colleague, -1, 'One')
        Users = self.as_reader()
        Users._jakh_activity_clock_others()  # warm the menu and access caches
        self.env.invalidate_all()
        before = self.env.cr.sql_log_count
        Users._jakh_activity_clock_others()
        few = self.env.cr.sql_log_count - before
        partners = self.env['res.partner'].create([{'name': 'QA clock bulk %d' % n, 'company_id': self.company_a.id} for n in range(40)])
        for partner in partners:
            self.activity(partner, self.colleague, -1, 'Bulk')
        self.env.invalidate_all()
        before = self.env.cr.sql_log_count
        self.assertEqual(Users._jakh_activity_clock_others()['overdue_count'], 41)
        self.assertEqual(self.env.cr.sql_log_count - before, few, 'the count does not grow with the records')

    def test_systray_reads_every_company_and_adds_the_others(self):
        self.scenario()
        self.authenticate('qa.clock.reader', 'qa.clock.reader.pass')
        store = self.make_jsonrpc_request('/mail/store', {
            'fetch_params': ['systray_get_activities'], 'context': {'allowed_company_ids': self.company_a.ids}}).get('Store', {})
        self.assertEqual(store['activityCounter'], 3, 'mine: late + today, in every company I have')
        clock = store['jakh_activity_clock']
        self.assertEqual((clock['overdue_count'], clock['today_count'], clock['planned_count']), (1, 1, 1))
        self.assertEqual({group['model'] for group in store['activity_groups']}, {'res.partner', 'mail.activity'})

    def test_demo_phase_moves_view_as_activities_to_the_colleague(self):
        demo = phase()
        self.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, True)
        admin = new_test_user(self.env, login='qa.clock.admin', groups='base.group_system,jakh_core.group_manager',
                              context={'no_reset_password': True}, company_ids=[Command.set(self.company_a.ids)])
        preset = self.env.ref('jakh_core.access_preset_cfo')
        account = self.env['jakh.view.as'].with_user(admin)._demonstration_user(preset)
        self.assertEqual(account.login, 'view-as.cfo')
        setup = self.env['jakh.access.setup'].create({
            'name': 'Sara Haddad', 'login': 'staff.cfo', 'email': False, 'designation': preset.name, 'preset_id': preset.id,
            'project_scope': 'company', 'company_ids': [Command.set(self.company_a.ids)], 'company_id': self.company_a.id,
            'lang': 'en_US', 'reason': 'Synthetic named demo colleague'})
        setup.action_preview()
        setup.action_apply()
        colleague = setup.target_user_id
        self.assertFalse(demo.pairs(self.env), 'no recorded colleague: nothing to move')
        self.env['ir.config_parameter'].sudo().set_str(COLLEAGUES_PARAMETER, json.dumps({'cfo': colleague.id}))
        found = demo.pairs(self.env)
        self.assertEqual({code: (a.login, c.login) for code, (a, c) in found.items()}, {'cfo': ('view-as.cfo', 'staff.cfo')})
        stranded = self.activity(self.partner_a, account, -2, 'Approve the budget revision') | self.activity(self.partner_a, account, 3, 'Review')
        stranded[0].note = '<p>Keep this note</p>'
        theirs = self.activity(self.partner_a, self.colleague, -2, 'Not a View-as activity')
        done = self.activity(self.partner_a, account, -5, 'Done long ago')
        done.active = False
        self.env.flush_all()
        before = {activity.id: (activity.date_deadline, str(activity.note), activity.summary) for activity in stranded}
        mail = self.env['mail.mail'].search_count([])
        followers = self.env['mail.followers'].search_count([])
        self.assertEqual(demo.stranded(self.env, found), stranded)
        moved = demo.move(self.env, found)
        self.assertEqual(moved, {'cfo': {'from': 'view-as.cfo', 'to': 'staff.cfo', 'activities': 2, 'ids': stranded.ids}})
        self.assertEqual(stranded.user_id, colleague)
        self.assertEqual({activity.id: (activity.date_deadline, str(activity.note), activity.summary) for activity in stranded}, before)
        self.assertEqual(theirs.user_id, self.colleague, 'never an activity of another user')
        self.assertEqual(done.with_context(active_test=False).user_id, account, 'a done activity stays as it was')
        self.assertFalse(demo.stranded(self.env, found))
        self.assertEqual((self.env['mail.mail'].search_count([]), self.env['mail.followers'].search_count([])), (mail, followers),
                         'no notification, no follower')
        row = demo.clock(self.env, colleague)
        self.assertTrue(row['equal_to_readable'], row)
        self.assertEqual((row['mine']['overdue'], row['mine']['planned'], row['badge']), (1, 1, 1))
        self.assertEqual(demo.move(self.env, found)['cfo']['activities'], 0, 'a second pass finds nothing to move')
