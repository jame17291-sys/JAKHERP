"""Every designation sees what waits for it in fabrication, and only what it may open."""
from odoo import Command, fields
from odoo.tests import tagged
from .test_custody import CustodyCase
from .test_designations import DesignationCase
from .test_sharing import SharingCase


class WorkboardCase(CustodyCase, DesignationCase):

    def centre(self, user, period='month', **values):
        self.env.flush_all()
        self.env.invalidate_all()
        return self.env['jakh.dashboard'].with_user(user).with_context(lang=self.language).get_role_centre(period=period, **values)

    def waiting(self, user):
        """{model: count} of the fabrication reminders, each compared with the records it opens."""
        found = {}
        for row in self.centre(user)['reminders']:
            action = self.env['ir.actions.actions']._for_xml_id(row['action']) if row['action'].startswith('jakh_manufacturing.') else None
            if action:
                rows = self.env[action['res_model']].with_user(user)
                self.assertEqual(rows.search_count(row['domain']), row['count'], row['label'])
                found[row['label']] = row['count']
        return found

    def label(self, key):
        return self.env['jakh.dashboard'].with_context(lang=self.language)._fabrication_rows(key)[0][0]


@tagged('post_install', '-at_install', 'jakh')
class TestWorkboard(WorkboardCase):

    def test_each_role_sees_its_next_step(self):
        self.supply(20, 10)
        people = {code: self.staff(code) for code in (
            'production_manager', 'production_operator', 'quality_hse', 'storekeeper', 'accountant', 'project_manager', 'director',
            'auditor', 'procurement', 'site_engineer', 'cfo')}
        quality, maker = people['quality_hse'], people['production_manager']
        self.assertEqual(self.waiting(quality), {self.label('components'): 1})
        self.order.action_assign()
        self.checker.check_reference = 'IN-01'
        self.checker.action_check()
        self.evidence(self.checker)
        operator = self.centre(people['production_operator'])
        self.assertEqual((operator['family'], [row['value'] for row in operator['kpis']][0] >= 1), ('production', True))
        self.assertFalse(operator['gauges'])
        lot = self.new_lot('PC-LOT-1')
        self.produce(self.order, lot, 10)
        self.assertEqual(self.waiting(quality), {self.label('to_inspect'): 1})
        self.assertEqual(self.waiting(maker)[self.label('to_inspect')], 1)
        self.time_passes()
        bad = self.split(lot, [('PC-CHIP', 1)])
        self.decide(lot, 'pass', 'QC-1')
        self.decide(bad, 'reject', 'NCR-1')
        self.assertEqual(self.waiting(maker).get(self.label('to_replace')), 1)
        centre = self.centre(maker)
        figures = {row['key']: row for row in centre['kpis']}
        self.assertEqual((figures['passed']['value'], figures['rejected']['value'], figures['batches']['value']), (9, 1, 1))
        self.assertEqual({row['key']: row['value'] for row in centre['gauges']}, {'first_pass': 50, 'on_schedule': None})
        for row in (*centre['kpis'], *centre['gauges']):
            action = self.env['ir.actions.actions']._for_xml_id(row['action'])
            self.env[action['res_model']].with_user(maker).search_count(row['domain'] or [])
        # Scrap waits for Finance, goods outside wait for the store, a recall concerns everybody who holds stock.
        self.env['jakh.fabrication.scrap'].with_user(self.inspector).create(dict(
            release_id=self.release.id, kind='reject', inspection_id=self.release.inspections.filtered(lambda row: row.result == 'reject').id,
            quantity=1, cause='handling', note='Chipped'))
        away = self.send(self.panel, 2, lot)
        away.due_on = fields.Date.subtract(fields.Date.today(), days=1)
        self.env['jakh.fabrication.notice'].with_user(self.inspector).create(dict(
            supplier_id=self.supplier.id, reference='SR-1', reason='Weak bars', lot_ids=[Command.set(self.heat.ids)])).action_raise()
        for code in ('accountant', 'cfo'):
            self.assertEqual(self.waiting(people[code]), {self.label('scrap'): 1}, code)
        self.assertEqual(self.waiting(people['storekeeper']), {self.label(key): 1 for key in ('scrap', 'away', 'notices')})
        self.assertEqual(self.waiting(people['procurement']), {self.label(key): 1 for key in ('notices', 'away')})
        self.assertIn(self.label('notices'), self.waiting(people['auditor']))
        self.assertIn(self.label('notices'), self.waiting(people['director']))
        self.assertEqual(self.waiting(people['site_engineer']), {})

    def test_the_layout_and_the_administrator_view(self):
        maker = self.staff('production_manager')
        self.assertTrue(self.env['jakh.dashboard'].with_user(maker).set_role_centre_layout('production', dict(order=['reminders', 'kpis'], hidden=[])))
        self.assertEqual(self.centre(maker)['layout']['order'], ['reminders', 'kpis'])
        boards = self.env['jakh.dashboard'].with_user(self.administrator).with_context(lang=self.language)
        label = {row['family']: row['label'] for row in boards._jakh_role_choices()}['production']
        self.assertEqual(label, 'ورشة التصنيع' if self.language == 'ar_001' else 'Fabrication workshop')
        seen = self.centre(self.administrator, role_family='production')
        self.assertEqual((seen['family'], seen['title']), ('production', label))
        for period in ('month', 'quarter', 'year', 'twelve_months'):
            self.assertEqual(self.centre(maker, period)['period']['key'], period)

    def test_help_and_reports_follow_access(self):
        maker, money = self.staff('production_manager'), self.staff('accountant')
        arabic = self.language == 'ar_001'
        index = self.env['jakh.documentation'].with_user(maker).with_context(lang=self.language).get_index()
        articles = {row['key']: row for row in index['articles']}
        for key in ('manufacturing', 'planning-board', 'material-plan', 'fabrication', 'fabrication-lots', 'fabrication-losses', 'fabrication-cost', 'fabrication-capacity',
                    'workshop-methods', 'workshop-quality', 'workshop-tools', 'workshop-curing', 'workshop-screen', 'workshop-cutting'):
            for part in ('title', 'purpose', 'steps', 'checks', 'terms'):
                text = articles[key][part]
                for line in [text] if isinstance(text, str) else text:
                    self.assertEqual(any('\u0600' <= char <= '\u06ff' for char in line), arabic, line)
            self.assertGreaterEqual(len(articles[key]['steps']), 5, key)
            self.assertTrue(articles[key]['pictures'], key)
        screens = {row['article'] for row in index['screens']}
        self.assertLessEqual({'fabrication', 'fabrication-lots', 'fabrication-losses', 'fabrication-capacity', 'manufacturing', 'planning-board',
                              'material-plan'}, screens)
        self.assertNotIn('fabrication-cost', screens)  # Costs stay with Finance and audit.

        # A report and a shortcut carry the name of the menu they open, in the reader's language.
        for entry in self.env['jakh.report.catalogue'].search([('code', '=like', 'W0_')]).with_context(lang=self.language):
            self.assertEqual(entry.name, entry.home_menu_id.name)
        Menu = self.env['ir.ui.menu'].with_context(lang=self.language)
        for row in self.centre(maker)['reports']:
            action = self.env.ref(row['action'])
            menus = Menu.search([('action', '=', '%s,%d' % (action._name, action.id))]).filtered(
                lambda menu: menu.get_external_id()[menu.id].startswith('jakh_'))
            self.assertTrue(not menus or row['label'] in menus.mapped('name'), row['label'])

        def codes(user):
            return {entry['code'] for section in self.env['jakh.report.catalogue'].with_user(user).get_catalogue() for entry in section['entries']}
        self.assertEqual(codes(maker) & {'W01', 'W02', 'W03', 'W04', 'W05'}, {'W01', 'W03', 'W04', 'W05'})
        self.assertEqual(codes(money) & {'W01', 'W02', 'W03', 'W04', 'W05'}, {'W01', 'W02', 'W03', 'W05'})


@tagged('post_install', '-at_install', 'jakh')
class TestGrowth(SharingCase):

    def test_more_batches_do_not_mean_more_questions(self):
        """Lists and dashboards read every batch together. A question for each row would slow them down with the years."""
        user = self.staff('production_manager')
        shown = {name: {} for name in ('display_name', 'project_id', 'state', 'completed', 'cleared', 'rejected', 'pending', 'late', 'to_replace', 'to_rework')}

        def asked():
            self.env.flush_all()
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            self.env['jakh.fabrication.release'].with_user(user).web_search_read([], shown)
            listed = self.env.cr.sql_log_count
            self.env['jakh.dashboard'].with_user(user).get_role_centre(period='month')
            return listed - before, self.env.cr.sql_log_count - listed
        self.supply(60, 30)
        self.run_batch(6, 4)
        asked()  # Fills what is read once for the whole service.
        small = asked()
        for index in range(3):
            batch = self.new_batch('Tower %s' % index, 4)
            self.work_on(batch)
            self.make(self.start(), 'G-%s' % index, 4)
        large = asked()
        self.assertLessEqual(large[0], small[0] + 3, (small, large))
        self.assertLessEqual(large[1], small[1] + 3, (small, large))


@tagged('post_install', '-at_install', 'jakh')
class TestWorkboardArabic(TestWorkboard):
    language = 'ar_001'
    allow_inherited_tests_method = True
