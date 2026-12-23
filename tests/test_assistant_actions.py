"""Owl 3 rejects static prop declarations when mounting a client action."""
from pathlib import Path
import unittest

SRC = Path(__file__).resolve().parents[1] / 'addons/jakh_assistant/static/src'


class AssistantActionTests(unittest.TestCase):
    def test_client_actions_use_owl3_action_props(self):
        for action in ('jobs', 'site_notes', 'watches'):
            with self.subTest(action=action):
                js = (SRC / f'{action}.js').read_text()
                self.assertNotRegex(js, r'\bstatic\s+(?:props|defaultProps)\b')
                self.assertRegex(js, r'import\s*\{[^}]*\buseProps\b[^}]*\}\s*from "@odoo/owl"')
                self.assertIn('import { standardActionServiceProps } from "@web/webclient/actions/action_plugin"', js)
                self.assertIn('props = useProps(standardActionServiceProps)', js)
