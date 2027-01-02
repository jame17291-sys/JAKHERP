"""Project set-up checklist (R44, 18 November 2026).

The form is one card per step (number, title, status pill, one line, the step's button) with a summary at the
top; the statuses, buttons and access stay the model's. A View-as demonstration account is never a member of a
project team: the picker does not offer one, a team line refuses one, and Apply team refuses a team that still
names one (on the public demo it would have made "Demo · Project Manager" the project's manager again). The demo
phase's helpers (scripts/demo_r44_setup.py) run here on synthetic records.
"""
import os
import importlib
import json
from pathlib import Path
import sys
import unittest

from lxml import etree

from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

# Native tests run from the clean runtime, which has no scripts/ folder: native_staging.py names the
# repository's scripts in JAKH_SOURCE_SCRIPTS; a source checkout still finds them beside addons/.
SCRIPTS = Path(os.environ.get('JAKH_SOURCE_SCRIPTS') or Path(__file__).resolve().parents[3] / 'scripts')
BUTTONS = {'action_step_project', 'action_step_boq', 'action_step_budget', 'action_apply_team', 'action_step_activate',
           'action_step_mobilise', 'action_mobilisation_not_needed'}
FIELDS = {'name', 'progress', 'progress_summary', 'start_summary', 'path', 'estimate_id', 'new_project_name', 'client_id',
          'project_id', 'team_line_ids'} | {'step_%s%s' % (step, suffix) for step in
                                             ('project', 'boq', 'budget', 'team', 'activate', 'mobilise') for suffix in ('', '_note')}


def phase():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module('demo_r44_setup')


@tagged('post_install', '-at_install', 'jakh')
class TestSetupChecklist(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        if 'jakh_view_as_demo' not in cls.env['res.users']._fields:
            raise unittest.SkipTest('View-as accounts exist with jakh_branding only')
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.director = new_test_user(cls.env, login='qa.setup.director', groups='jakh_core.group_manager', context=context)
        cls.engineer = new_test_user(cls.env, login='qa.setup.engineer', groups='jakh_core.group_technical', context=context)
        Preset = cls.env['jakh.access.preset']
        cls.pm_preset = Preset.search([('code', '=', 'project_manager')])
        cls.store_preset = Preset.search([('code', '=', 'storekeeper')])
        cls.planner_preset = Preset.search([('code', '=', 'planner')])

        def persona(login, preset, groups):
            user = new_test_user(cls.env, login=login, groups=groups, context=context, name='Demo · ' + preset.name)
            # A View-as account of that designation, as View as makes it (its preset is applied only through Users & Access).
            cls.env.flush_all()
            cls.env.cr.execute('UPDATE res_users SET jakh_view_as_demo = true, jakh_access_preset_id = %s WHERE id = %s', [preset.id, user.id])
            cls.env.invalidate_all()
            return user

        cls.persona_pm = persona('qa.view-as.project_manager', cls.pm_preset, 'jakh_core.group_project_manager')
        cls.persona_store = persona('qa.view-as.storekeeper', cls.store_preset, 'jakh_core.group_storekeeper')
        cls.persona_planner = persona('qa.view-as.planner', cls.planner_preset, 'jakh_core.group_planner')
        Users = cls.env['res.users'].with_context(active_test=False)
        cls.colleague_pm = Users.search([('login', '=', 'staff.project_manager')]) or new_test_user(
            cls.env, login='staff.project_manager', name='QA Omar Colleague', groups='jakh_core.group_project_manager', context=context)
        cls.colleague_store = Users.search([('login', '=', 'staff.storekeeper')]) or new_test_user(
            cls.env, login='staff.storekeeper', name='QA Joseph Colleague', groups='jakh_core.group_storekeeper', context=context)
        cls.setup = cls.env['jakh.project.onboarding'].with_user(cls.director).create({
            'path': 'direct', 'new_project_name': 'QA set-up checklist tower', 'company_id': cls.company.id})
        cls.setup.action_step_project()
        cls.project = cls.setup.project_id

    def legacy_line(self, setup, role, user):
        """A team line as the demo seed wrote it before R44 (no check ran on it)."""
        self.env.flush_all()
        self.env.cr.execute('INSERT INTO jakh_project_onboarding_team (onboarding_id, role, user_id) VALUES (%s, %s, %s) RETURNING id',
                            [setup.id, role, user.id])
        line = self.env['jakh.project.onboarding.team'].browse(self.env.cr.fetchone()[0])
        self.env.invalidate_all()
        return line

    def test_view_as_account_is_never_a_team_member(self):
        setup = self.setup.with_user(self.director)
        with self.assertRaisesRegex(ValidationError, ('العرض بصفة' if self.env.lang == 'ar_001' else 'View-as')), self.cr.savepoint():
            setup.write({'team_line_ids': [Command.create({'role': 'project_manager', 'user_id': self.persona_pm.id})]})
        setup.write({'team_line_ids': [Command.create({'role': 'site_engineer', 'user_id': self.engineer.id})]})
        line = setup.team_line_ids
        with self.assertRaisesRegex(ValidationError, ('Demo · أمين المخزن' if self.env.lang == 'ar_001' else 'Demo · Storekeeper')), self.cr.savepoint():
            line.write({'user_id': self.persona_store.id})
        # The picker never offers one.
        domain = self.env['jakh.project.onboarding.team'].fields_get(['user_id'])['user_id']['domain']
        self.assertIn(('jakh_view_as_demo', '=', False), [tuple(term) for term in domain])
        offered = self.env['res.users'].search(domain)
        self.assertNotIn(self.persona_pm, offered)
        self.assertIn(self.colleague_pm, offered)
        # A team written before R44 that still names one is refused when applied: the project keeps its manager.
        self.legacy_line(setup, 'project_manager', self.persona_pm)
        with self.assertRaisesRegex(ValidationError, ('Demo · مدير المشروع' if self.env.lang == 'ar_001' else 'Demo · Project Manager')), self.cr.savepoint():
            setup.action_apply_team()
        self.project.invalidate_recordset()
        self.assertEqual(self.project.user_id, self.director)
        self.assertNotIn(self.persona_pm.partner_id, self.project.message_partner_ids)
        self.assertFalse(setup.team_applied)
        self.env['jakh.project.onboarding.team']._jakh_refuse_view_as(self.colleague_pm | self.engineer)  # people pass
        self.env['res.lang']._activate_lang('ar_001')
        with self.assertRaisesRegex(ValidationError, 'العرض بصفة'):
            self.env['jakh.project.onboarding.team'].with_context(lang='ar_001')._jakh_refuse_view_as(self.persona_pm)

    def test_summary_and_starting_point(self):
        setup = self.setup.with_user(self.director)
        self.assertEqual((setup.step_project, setup.step_mobilise, setup.progress), ('done', 'todo', 17))
        self.assertEqual(setup.progress_summary, ('أُنجزت 1 من 6 خطوات' if self.env.lang == 'ar_001' else '1 of 6 steps done'))
        self.assertEqual(setup.start_summary, (
            'بدأ كمشروع قائم أو مباشر'
            if self.env.lang == 'ar_001' else
            'Started as an existing or direct project'))
        self.env['res.lang']._activate_lang('ar_001')
        self.assertEqual(setup.with_context(lang='ar_001').progress_summary, 'أُنجزت 1 من 6 خطوات')
        setup.action_mobilisation_not_needed()
        setup.invalidate_recordset()
        self.assertEqual((setup.step_mobilise, setup.progress), ('na', 20))
        self.assertEqual(setup.progress_summary, (
            'أُنجزت 1 من 5 خطوات، و1 لا تنطبق'
            if self.env.lang == 'ar_001' else
            '1 of 5 steps done, 1 not applicable'))
        client = self.env['res.partner'].create({'name': 'QA set-up client'})
        estimate = self.env['jakh.estimate'].with_user(self.director).create({
            'title': 'QA set-up tender study', 'partner_id': client.id, 'company_id': self.company.id})
        tender = self.env['jakh.project.onboarding'].with_user(self.director).create({'path': 'tender', 'estimate_id': estimate.id})
        self.assertEqual(tender.start_summary, (
            'بدأ من مناقصة فائزة: %s'
            if self.env.lang == 'ar_001' else
            'Started from a won tender: %s') % estimate.name)
        self.assertEqual(tender.with_context(lang='ar_001').start_summary, 'بدأ من مناقصة فائزة: %s' % estimate.name)
        self.assertEqual(self.env['jakh.project.onboarding'].with_user(self.director).create({'path': 'tender'}).start_summary,
                         ('بدأ من مناقصة فائزة' if self.env.lang == 'ar_001' else 'Started from a won tender'))

    def test_form_compiles_in_both_languages_with_every_control(self):
        self.env['res.lang']._activate_lang('ar_001')
        self.env['ir.module.module']._load_module_terms(['jakh_workflow'], ['ar_001'], overwrite=True)
        self.director.sudo().write({'group_ids': [Command.link(self.env.ref('base.group_multi_company').id)]})
        for lang in ('en_US', 'ar_001'):
            with self.subTest(lang=lang):
                Setup = self.env['jakh.project.onboarding'].with_user(self.director).with_context(lang=lang)
                arch = Setup.get_views([(False, 'form')])['views']['form']['arch']
                form = etree.fromstring(arch)
                self.assertIn('jakh-setup-form', form.get('class'))
                self.assertLessEqual(FIELDS | {'company_id'}, {node.get('name') for node in form.iter('field')})
                self.assertEqual({node.get('name') for node in form.iter('button')}, BUTTONS)
                steps = form.xpath("//li[contains(@class, 'jakh-setup-step')]")
                self.assertEqual(len(steps), 6)
                for step in steps:
                    self.assertEqual(len(step.xpath(".//field[@widget='badge']")), 1)
                    self.assertEqual(len(step.xpath(".//field[contains(@class, 'jakh-setup-step-note')]")), 1)
                    self.assertEqual(len(step.xpath(".//h2[contains(@class, 'jakh-setup-step-title')]")), 1)
                team = steps[3]
                self.assertTrue(team.xpath("./field[@name='team_line_ids']"), 'the team table is inside the Team card')
                apply, reapply = team.xpath(".//button[@name='action_apply_team']")
                self.assertIn('btn-primary', apply.get('class'))
                self.assertIn('btn-secondary', reapply.get('class'))
                self.assertTrue(reapply.get('confirm'))
                self.assertFalse(form.xpath('//group[@string]'), 'no step is a labelled group any more')
                self.assertFalse(form.xpath("//field[@name='path' and @widget='radio' and not(ancestor::group[@invisible])]"))
                titles = [node.text for node in form.xpath("//h2[contains(@class, 'jakh-setup-step-title')]")]
                if lang == 'ar_001':
                    self.assertEqual(titles, ['المشروع', 'جدول الكميات', 'الميزانية', 'الفريق', 'المراجعة والتفعيل', 'التعبئة والحشد'])
                    self.assertIn('إعادة تطبيق الفريق', reapply.get('string'))
                    self.assertNotIn('Odoo', arch)
                else:
                    self.assertEqual(titles, ['Project', 'BOQ', 'Budget', 'Team', 'Review & activate', 'Mobilise'])
        # The checklist's layout is in the backend bundle.
        paths = [path for path, *_rest in self.env['ir.asset']._get_asset_paths('web.assets_backend', {})]
        self.assertTrue(any(path.endswith('jakh_workflow/static/src/onboarding.scss') for path in paths))

    def test_demo_phase_aligns_team_lines_with_the_named_colleagues(self):
        F = phase()
        setup = self.setup
        # As on the live demo after R43: the project's manager is the named colleague, the team was applied with
        # the View-as accounts, and the set-up still names them.
        self.project.sudo().write({'user_id': self.colleague_pm.id})
        pm_line = self.legacy_line(setup, 'project_manager', self.persona_pm)
        store_line = self.legacy_line(setup, 'storekeeper', self.persona_store)
        kept = setup.team_line_ids.create({'onboarding_id': setup.id, 'role': 'site_engineer', 'user_id': self.engineer.id})
        self.env.cr.execute('UPDATE jakh_project_onboarding SET team_applied = true WHERE id = %s', [setup.id])
        self.env.invalidate_all()
        self.assertEqual(setup.step_team, 'done')
        self.env['ir.config_parameter'].sudo().set_str(F.COLLEAGUES, json.dumps({'storekeeper': self.colleague_store.id,
                                                                                  'project_manager': self.persona_pm.id}))
        self.assertEqual(F.view_as_lines(self.env, self.company), pm_line | store_line)
        project_written = self.project.write_date
        changes = F.align(self.env, self.company)
        self.assertEqual({change['line']: change['to'] for change in changes},
                         {pm_line.id: 'staff.project_manager', store_line.id: 'staff.storekeeper'})
        self.assertEqual((pm_line.user_id, store_line.user_id, kept.user_id), (self.colleague_pm, self.colleague_store, self.engineer))
        self.assertFalse(F.view_as_lines(self.env, self.company))
        self.assertEqual((setup.team_applied, setup.step_team, self.project.user_id), (True, 'done', self.colleague_pm),
                         'the set-up stays applied and the project is not written')
        self.assertEqual(self.project.write_date, project_written)
        # A recorded colleague that is not a plain account (here a View-as one) is never used: login staff.<code> is.
        self.assertEqual(F.colleague(self.env, 'project_manager', {'project_manager': self.persona_pm.id}), self.colleague_pm)
        self.assertFalse(F.colleague(self.env, 'planner', {}))
        # A project-manager line follows the project's actual manager.
        self.project.sudo().write({'user_id': self.director.id})
        line = self.legacy_line(setup, 'project_manager', self.persona_pm)
        self.assertEqual(F.person_for(self.env, line, {}), self.director)
        # Without a colleague for the designation, nothing is changed.
        planner = self.legacy_line(setup, 'planner', self.persona_planner)
        with self.assertRaisesRegex(UserError, 'no named colleague'):
            F.person_for(self.env, planner, {})
        self.assertTrue(F.refusal_in_place(self.env, self.persona_planner))
        self.assertFalse(F.refusal_in_place(self.env, self.engineer))
