"""Task label and default task stages in both languages; project names keep their own direction on cards.

R40 browser check, 16 November 2026: Arabic project cards showed "3 Tasks" and the stages "New", "In Progress",
"Done" and "Cancelled" in English, and long English names were cut at their start. Synthetic database only.
"""
import importlib.util
from pathlib import Path

from lxml import etree

from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from ..models.project_language import fill_all

ARABIC_STAGES = {'New': 'جديد', 'In Progress': 'قيد التنفيذ', 'Done': 'منجز', 'Cancelled': 'تم الإلغاء'}


@tagged('post_install', '-at_install', 'jakh')
class TestProjectLanguage(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('ar_001')
        cls.Project = cls.env['project.project'].with_context(lang='en_US', mail_create_nolog=True, tracking_disable=True)

    def wording(self, record, field_name):
        return {lang: record.with_context(lang=lang)[field_name] for lang in ('en_US', 'ar_001')}

    def stage_names(self, project):
        return [self.wording(stage, 'name') for stage in project.type_ids.sorted('sequence')]

    def test_a_new_project_gets_both_languages_for_its_defaults(self):
        project = self.Project.create({'name': 'Synthetic villa'})
        self.assertEqual(self.wording(project, 'label_tasks'), {'en_US': 'Tasks', 'ar_001': 'مهام'})
        self.assertEqual(self.stage_names(project),
                         [{'en_US': english, 'ar_001': arabic} for english, arabic in ARABIC_STAGES.items()])

    def test_a_project_created_on_an_arabic_screen_reads_english_in_english(self):
        project = self.env['project.project'].with_context(lang='ar_001').create({'name': 'مشروع تجريبي'})
        self.assertEqual(self.wording(project, 'label_tasks'), {'en_US': 'Tasks', 'ar_001': 'مهام'})
        self.assertEqual([names['en_US'] for names in self.stage_names(project)], list(ARABIC_STAGES))
        self.assertEqual([names['ar_001'] for names in self.stage_names(project)], list(ARABIC_STAGES.values()))

    def test_typed_labels_and_stages_are_never_renamed(self):
        typed_stage = self.env['project.task.type'].with_context(lang='en_US').create({'name': 'Snagging'})
        project = self.Project.create({'name': 'Typed labels', 'label_tasks': 'Activities', 'type_ids': [(6, 0, typed_stage.ids)]})
        self.assertEqual(self.wording(project, 'label_tasks'), {'en_US': 'Activities', 'ar_001': 'Activities'})
        self.assertEqual(self.wording(typed_stage, 'name'), {'en_US': 'Snagging', 'ar_001': 'Snagging'})
        fill_all(self.env)
        self.assertEqual(self.wording(project, 'label_tasks'), {'en_US': 'Activities', 'ar_001': 'Activities'})
        self.assertEqual(self.wording(typed_stage, 'name'), {'en_US': 'Snagging', 'ar_001': 'Snagging'})

    def test_existing_english_only_defaults_are_filled_by_the_upgrade(self):
        project = self.Project.create({'name': 'Before the fix'})
        sample = self.env['project.task.type'].create({'name': 'To plan', 'project_ids': [(4, project.id)]})
        # The state the engine left before this version: English only, whatever the reader's language.
        self.env.flush_all()
        self.env.cr.execute("UPDATE project_project SET label_tasks = '{\"en_US\": \"Tasks\"}'::jsonb WHERE id = %s", [project.id])
        self.env.cr.execute("UPDATE project_task_type SET name = jsonb_build_object('en_US', name->>'en_US') WHERE id IN %s",
                            [tuple(project.type_ids.ids)])
        self.env.invalidate_all()
        self.assertEqual(project.with_context(lang='ar_001').label_tasks, 'Tasks')
        script = Path(__file__).resolve().parents[1] / 'migrations/20.0.2.31.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('jakh_core_post_migrate_20_0_2_31_0', script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.migrate(self.env.cr, '20.0.2.30.4')
        self.env.invalidate_all()
        self.assertEqual(self.wording(project, 'label_tasks'), {'en_US': 'Tasks', 'ar_001': 'مهام'})
        self.assertEqual(self.wording(sample, 'name'), {'en_US': 'To plan', 'ar_001': 'بانتظار التخطيط'})
        arabic = {names['en_US']: names['ar_001'] for names in self.stage_names(project)}
        self.assertEqual(arabic, {**ARABIC_STAGES, 'To plan': 'بانتظار التخطيط'})
        self.assertEqual(fill_all(self.env), {'projects': 0, 'stages': 0}, 'a second run changes nothing')

    def test_a_persons_own_stages_read_both_languages_and_the_upgrade_fills_older_ones(self):
        """The engine's personal stages for someone who gets a task (18 November 2026)."""
        person = new_test_user(self.env, login='qa.personal.stages', lang='en_US', groups='project.group_project_user',
                               context={'no_reset_password': True, 'mail_create_nolog': True})
        project = self.Project.create({'name': 'Personal stages'})
        self.env['project.task'].with_context(mail_create_nolog=True, tracking_disable=True).create(
            {'name': 'Synthetic facade task', 'project_id': project.id, 'user_ids': [(6, 0, person.ids)]})
        stages = self.env['project.task.type'].with_context(lang='en_US').search([('user_id', '=', person.id)])
        named = {stage.name: stage for stage in stages}
        self.assertEqual(self.wording(named['Done'], 'name'), {'en_US': 'Done', 'ar_001': 'منجز'})
        self.assertEqual(self.wording(named['Cancelled'], 'name'), {'en_US': 'Cancelled', 'ar_001': 'تم الإلغاء'})
        # Stages made before this version: English only. The 20.0.2.33.0 upgrade fills them; a project's label is left alone.
        self.env.flush_all()
        self.env.cr.execute("UPDATE project_task_type SET name = jsonb_build_object('en_US', name->>'en_US') WHERE id IN %s", [tuple(stages.ids)])
        self.env.cr.execute("UPDATE project_project SET label_tasks = '{\"en_US\": \"Tasks\"}'::jsonb WHERE id = %s", [project.id])
        self.env.invalidate_all()
        script = Path(__file__).resolve().parents[1] / 'migrations/20.0.2.33.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('jakh_core_post_migrate_20_0_2_33_0', script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.migrate(self.env.cr, '20.0.2.32.0')
        self.env.invalidate_all()
        self.assertEqual(self.wording(named['Done'], 'name'), {'en_US': 'Done', 'ar_001': 'منجز'})
        self.assertEqual(self.wording(named['Inbox'], 'name'), {'en_US': 'Inbox', 'ar_001': 'صندوق الوارد'})
        self.assertEqual(self.wording(named['This Week'], 'name'), {'en_US': 'This Week', 'ar_001': 'هذا الأسبوع'})
        self.assertEqual(self.wording(project, 'label_tasks'), {'en_US': 'Tasks', 'ar_001': 'Tasks'}, 'project labels are not written')

    def test_personal_stages_for_arabic_user(self):
        person = new_test_user(self.env, login='qa.personal.arabic', lang='ar_001',
                               groups='project.group_project_user', context={'no_reset_password': True})
        project = self.Project.create({'name': 'Arabic personal stages'})
        self.env['project.task'].with_context(mail_create_nolog=True, tracking_disable=True).create(
            {'name': 'Synthetic task', 'project_id': project.id, 'user_ids': [(6, 0, person.ids)]})
        stages = self.env['project.task.type'].with_context(lang='en_US').search([('user_id', '=', person.id)])
        named = {stage.name: stage for stage in stages}
        self.assertEqual(self.wording(named['Done'], 'name'), {'en_US': 'Done', 'ar_001': 'منجز'})
        self.assertEqual(self.wording(named['Cancelled'], 'name'), {'en_US': 'Cancelled', 'ar_001': 'تم الإلغاء'})

    def test_switching_arabic_on_later_fills_projects_created_before(self):
        if (self.env['res.users'].with_context(active_test=False).search_count([('lang', '=', 'ar_001')])
                or self.env['res.partner'].search_count([('lang', '=', 'ar_001')])):
            self.skipTest('Arabic is in use in this database, so it cannot be switched off for the test')
        self.env.ref('base.lang_ar').write({'active': False})
        project = self.Project.create({'name': 'English only at first'})
        self.assertEqual(project._get_stored_translations('label_tasks'), {'en_US': 'Tasks'})
        self.env['res.lang']._activate_lang('ar_001')
        self.env.invalidate_all()
        self.assertEqual(self.wording(project, 'label_tasks'), {'en_US': 'Tasks', 'ar_001': 'مهام'})
        self.assertEqual(self.stage_names(project)[0], {'en_US': 'New', 'ar_001': 'جديد'})

    def test_project_card_names_take_their_own_direction(self):
        for xmlid in ('project.view_project_card', 'project.view_project_card_group_stage'):
            view = self.env.ref(xmlid, raise_if_not_found=False)
            if not view:
                continue
            with self.subTest(view=xmlid):
                arch = etree.fromstring(view.get_combined_arch())
                spans = arch.xpath("//span[field[@name='display_name']]")
                self.assertEqual(len(spans), 1)
                self.assertEqual(spans[0].get('dir'), 'auto')
                self.assertIn('text-truncate', spans[0].get('class'), 'the name is still shortened, now at its own end')

    def test_the_card_count_has_its_singular_and_arabic_forms(self):
        """Demo walkthrough, 17 November 2026: "1 Tasks" / "1 مهام"."""
        project = self.Project.create({'name': 'Synthetic tower'})
        Task = self.env['project.task'].with_context(mail_create_nolog=True, tracking_disable=True)
        expected = {0: ('0 Tasks', '0 مهمة'), 1: ('1 Task', 'مهمة واحدة'), 2: ('2 Tasks', 'مهمتان'),
                    3: ('3 Tasks', '3 مهام'), 11: ('11 Tasks', '11 مهمة')}
        made = 0
        for count, (english, arabic) in expected.items():
            if count > made:
                Task.create([{'name': 'Task %d' % index, 'project_id': project.id} for index in range(made, count)])
                made = count
            project.invalidate_recordset()
            with self.subTest(count=count):
                self.assertEqual(project.with_context(lang='en_US').jakh_open_task_text, english)
                self.assertEqual(project.with_context(lang='ar_001').jakh_open_task_text, arabic)
        typed = self.Project.create({'name': 'Synthetic typed', 'label_tasks': 'Activities'})
        Task.create({'name': 'One activity', 'project_id': typed.id})
        self.assertEqual(typed.jakh_open_task_text, '1 Activities', 'a typed label is shown as typed')
        arch = etree.fromstring(self.env.ref('project.view_project_card').get_combined_arch())
        self.assertTrue(arch.xpath("//field[@name='jakh_open_task_text']"))
        self.assertFalse(arch.xpath("//span[field[@name='open_task_count'] and field[@name='label_tasks' and not(@invisible)]]"))

    def test_window_titles_without_arabic_are_shown_in_arabic(self):
        action = self.env['ir.actions.act_window'].create({'name': 'Job tags', 'res_model': 'res.partner'})
        self.env['ir.model.data'].create({
            'module': 'hr_recruitment', 'name': 'hr_job_tag_action_test', 'model': action._name, 'res_id': action.id})
        from unittest.mock import patch
        from odoo.addons.jakh_core.models import workspace
        with patch.dict(workspace._ARABIC_WINDOW_DEFAULTS, {
                'hr_recruitment.hr_job_tag_action_test': ('Job tags', 'وسوم الوظائف')}):
            self.assertEqual(action.with_context(lang='ar_001')._get_action_dict()['name'], 'وسوم الوظائف')
            self.assertEqual(action.with_context(lang='en_US')._get_action_dict()['name'], 'Job tags')
            action.with_context(lang='ar_001').name = 'تسمية الشركة'
            self.assertEqual(action.with_context(lang='ar_001')._get_action_dict()['name'], 'تسمية الشركة')

    def test_record_without_a_name_has_a_readable_title(self):
        model = self.env['jakh.lock.dates']
        title = self.env['ir.model']._get(model._name).name
        self.assertEqual(model.new({}).display_name, title)
        self.assertNotIn('jakh.', title)
