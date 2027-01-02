"""The engine's cleaning of messages holds the official correction of CVE-2026-130029 (vendor.lock.json, corrections)."""
from odoo.tests import TransactionCase, tagged
from odoo.tools import html_sanitize


@tagged('post_install', '-at_install', 'jakh')
class TestMessageSafety(TransactionCase):
    def test_a_message_cannot_choose_how_it_is_read_again(self):
        """Cleaned text stays the text that was cleaned, whatever encoding the message names."""
        for name in ('utf-7', 'utf-16', 'iso-2022-jp'):
            for meta in ('<meta charset="%s">', '<meta charset=%s>', "<META Charset = '%s'>",
                         '<meta http-equiv="Content-Type" content="text/html; charset=%s">'):
                with self.subTest(meta=meta % name):
                    self.assertEqual(str(html_sanitize(meta % name + '<p>Price +ADw-b+AD4- 5 €, عربي</p>')),
                                     '<p>Price +ADw-b+AD4- 5 €, عربي</p>')
