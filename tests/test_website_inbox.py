"""Inbox change for website enquiries and OPS notifications: one setting, same image, nothing else."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('website_inbox_test', ROOT / 'deploy/release/website_inbox.py')
INBOX = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(INBOX)

COMPOSE = """services:
  website:
    image: ${JAKH_WEBSITE_IMAGE}
    env_file:
      - ./mail.env
      - ./intake.env
      - ./brevo.env
    environment:
      NODE_ENV: production
"""


def service(folder, recipient, **extra):
    return {'image': 'sha256:x', 'env_file': [{'path': '%s/mail.env' % folder}],
            'environment': {'ENQUIRY_RECIPIENT': recipient, 'SMTP_FROM': 'sender@example.com', **extra},
            'volumes': [{'source': '%s/data' % folder}]}


class WebsiteInbox(unittest.TestCase):
    def test_the_inbox_file_is_the_last_settings_file(self):
        text = INBOX.with_inbox_file(COMPOSE)
        self.assertIn('      - ./brevo.env\n      - ./inbox.env\n    environment:', text)
        with self.assertRaisesRegex(ValueError, 'already listed'):
            INBOX.with_inbox_file(text)
        with self.assertRaisesRegex(ValueError, 'exactly one env_file'):
            INBOX.with_inbox_file('services:\n  website:\n    image: x\n')

    def test_only_the_recipient_may_change(self):
        old, new = Path('/r/old'), Path('/r/new')
        self.assertTrue(INBOX.only_recipient_differs(service(old, 'old@example.com'), service(new, 'new@example.com'), old, new, 'new@example.com'))
        self.assertFalse(INBOX.only_recipient_differs(service(old, 'old@example.com'), service(new, 'other@example.com'), old, new, 'new@example.com'))
        self.assertFalse(INBOX.only_recipient_differs(service(old, 'old@example.com'), service(new, 'new@example.com', SMTP_PASS='x'), old, new, 'new@example.com'))

    def test_the_address_is_never_shown_in_full(self):
        self.assertEqual(INBOX.masked('someone@example.com'), 'so…@example.com')

    def test_a_bad_address_changes_nothing(self):
        e = INBOX.engine()
        with patch.object(e, 'inspect') as inspect, patch.object(e, 'compose') as compose:
            with self.assertRaisesRegex(e.Stop, 'not an email address'):
                INBOX.stage_set(e, 'not-an-address')
            inspect.assert_not_called()
            compose.assert_not_called()

    def test_a_website_release_between_cutover_steps_stops_it(self):
        e = INBOX.engine()
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            releases = Path(tmp)
            (releases / 'website-20261203-r23').mkdir()
            (releases / 'website-20261203-r23' / 'cutover-intent.receipt.json').write_text('{}')
            e.RELEASES, e.RELEASE_ROOT = releases, releases / INBOX.FOLDER
            with patch.object(e, 'inspect') as inspect:
                with self.assertRaisesRegex(e.Stop, 'between its cut-over steps'):
                    INBOX.stage_set(e, 'new@example.com')
                inspect.assert_not_called()


if __name__ == '__main__':
    unittest.main()
