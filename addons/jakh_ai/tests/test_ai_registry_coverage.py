"""Every JAKH window action and client action has a route: a family with data, or help without data.
A new action that collects with an error fails here (like the Excel coverage test)."""
from pathlib import Path
import re

from odoo.tests import tagged

from ..lib.registry import TAG_FAMILY, resolve
from ..models.collect import Refused, Rollback
from .common import AiCase

ADDONS = Path(__file__).resolve().parents[2]
TAG = re.compile(r'''registry\.category\(["']actions["']\)\.add\(\s*["']([\w.]+)["']''')


@tagged('post_install', '-at_install', 'jakh')
class TestAiRegistryCoverage(AiCase):
    def jakh_actions(self):
        data = self.env['ir.model.data'].sudo().search([('model', '=', 'ir.actions.act_window'), ('module', '=like', 'jakh_%')])
        return self.env['ir.actions.act_window'].sudo().browse(data.mapped('res_id')).exists()

    def test_every_jakh_window_action_resolves_and_collects(self):
        actions = self.jakh_actions()
        self.assertGreater(len(actions), 50)
        families = {}
        for action in actions:
            model = action.res_model
            family = resolve(self.env, 'window', model=model)
            families.setdefault(family, set()).add(model)
            view_type = next((mode for mode in (action.view_mode or 'list').split(',') if mode != 'form'), 'list')
            if family == 'help' or view_type not in ('list', 'kanban', 'pivot', 'graph', 'calendar', 'hierarchy', 'activity'):
                continue
            for user in (self.manager, self.technical):
                screen = {'v': 1, 'kind': 'window', 'view_type': view_type, 'model': model, 'action_id': action.id,
                          'domain': [], 'context': {'allowed_company_ids': self.company.ids}, 'title': action.name}
                with self.subTest(action=action.name, model=model, user=user.login):
                    Collector = self.env['jakh.ai.pack'].with_user(user)
                    try:
                        clean = Collector._jakh_ai_screen(screen)
                        with self.env.cr.savepoint():
                            holder = Collector.with_context(allowed_company_ids=self.company.ids)._jakh_ai_collect(clean)
                            self.assertIn('checks', holder)
                            raise Rollback()
                    except Rollback:
                        pass
                    except Refused as error:
                        # Only access refusals are acceptable: the person cannot open this screen.
                        self.assertIn(error.code, ('screen_refused', 'record_refused'), action.name)
        self.assertIn('generic', families)
        for family in ('ipc', 'claim', 'change', 'variation', 'pr', 'po', 'wbs', 'project', 'assurance', 'site', 'schedule'):
            self.assertIn(family, families, family)

    def test_every_client_action_tag_maps_to_a_family_or_help(self):
        tags = set()
        for source in ADDONS.glob('jakh_*/static/src/*.js'):
            tags.update(TAG.findall(source.read_text()))
        self.assertTrue({'jakh_dashboard', 'jakh_approvals', 'jakh_guides', 'jakh_ai_set_key'} <= tags)
        for tag in tags:
            family = resolve(self.env, 'client', client_tag=tag)
            self.assertIn(family, ('project', 'approvals', 'help'), tag)
            self.assertEqual(family, TAG_FAMILY.get(tag, 'help'), tag)
