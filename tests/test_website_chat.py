"""Turning the website assistant on: one private key setting, same image, nothing else, never printed."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('website_chat_test', ROOT / 'deploy/release/website_chat.py')
CHAT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHAT)
# Built from parts so the publish check never sees a key-shaped literal.
SAMPLE_KEY = 'test-only-' + 'x' * 40


def service(folder, **environment):
    return {'image': 'sha256:x', 'env_file': [{'path': '%s/mail.env' % folder}],
            'environment': {'ENQUIRY_RECIPIENT': 'inbox@example.com', **environment}, 'volumes': [{'source': '%s/data' % folder}]}


class WebsiteChat(unittest.TestCase):
    def test_only_the_chat_settings_may_change(self):
        old, new = Path('/r/old'), Path('/r/new')
        values = {'CLOUDFLARE_AI_TOKEN': SAMPLE_KEY, 'CHAT_DAILY_LIMIT': '400'}
        self.assertTrue(CHAT.only_chat_settings_differ(service(old), service(new, **values), old, new, values))
        self.assertFalse(CHAT.only_chat_settings_differ(service(old), service(new, CLOUDFLARE_AI_TOKEN='other', CHAT_DAILY_LIMIT='400'), old, new, values))
        self.assertFalse(CHAT.only_chat_settings_differ(service(old), service(new, **values, SMTP_PASS='x'), old, new, values))

    def test_the_settings_file_comes_last(self):
        compose = 'services:\n  website:\n    env_file:\n      - ./mail.env\n      - ./inbox.env\n    environment:\n      A: b\n'
        self.assertIn('      - ./inbox.env\n      - ./chat.env\n', CHAT.inbox_module().with_inbox_file(compose, CHAT.CHAT_FILE))

    def test_a_bad_key_or_limit_changes_nothing(self):
        e = CHAT.engine()
        with patch.object(e, 'inspect') as inspect, patch.object(e, 'compose') as compose:
            for key, limit in (('not-a-key', 30), ('short', 30), (SAMPLE_KEY, 0), (SAMPLE_KEY, 31)):
                with self.assertRaises(e.Stop):
                    CHAT.stage_set(e, key, limit, 'a' * 32, True)
            inspect.assert_not_called()
            compose.assert_not_called()

    def test_free_plan_verification_is_mandatory(self):
        e = CHAT.engine()
        with patch.object(e, 'inspect') as inspect:
            with self.assertRaisesRegex(e.Stop, 'Verify Workers Free'):
                CHAT.stage_set(e, SAMPLE_KEY, 30, 'a' * 32, False)
            inspect.assert_not_called()

    def test_it_waits_for_website_r23(self):
        e = CHAT.engine()
        with tempfile.TemporaryDirectory() as tmp:
            e.RELEASES, e.RELEASE_ROOT = Path(tmp), Path(tmp) / CHAT.FOLDER
            with patch.object(e, 'inspect') as inspect:
                with self.assertRaisesRegex(e.Stop, 'R23 .* is not live yet'):
                    CHAT.stage_set(e, SAMPLE_KEY, 30, 'a' * 32, True)
                inspect.assert_not_called()
            (Path(tmp) / 'website-20261203-r23').mkdir()
            (Path(tmp) / 'website-20261203-r23' / 'cutover-intent.receipt.json').write_text('{}')
            with self.assertRaisesRegex(e.Stop, 'between its cut-over steps'):
                CHAT.stage_set(e, SAMPLE_KEY, 30, 'a' * 32, True)

    def test_the_key_is_never_in_a_receipt_or_the_owner_command(self):
        source = (ROOT / 'deploy/release/website_chat.py').read_text()
        self.assertNotIn("'key':", source)
        script = (ROOT / 'deploy/release/run_website_chat_key.sh').read_text()
        self.assertIn('read -rsp', script)
        self.assertIn('unset JAKH_CHAT_KEY', script)
        self.assertNotIn('echo "$JAKH_CHAT_KEY"', script)


if __name__ == '__main__':
    unittest.main()
