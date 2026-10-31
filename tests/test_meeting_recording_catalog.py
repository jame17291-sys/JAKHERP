"""Meeting recording: Arabic coverage of the native call strings and source boundaries.

The bundled mail catalog leaves many call and recording strings empty. The web
client falls back to its global translation table for JavaScript strings only,
so jakh_meeting's catalog carries those, marked odoo-javascript. The list is
generated from the pinned native catalog here, never a hard-coded count.
"""
import ast
import os
from pathlib import Path
import re
import unittest

import polib

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / 'addons/jakh_meeting'
NATIVE = Path(os.environ['JAKH_NATIVE_SOURCE']) if os.environ.get('JAKH_NATIVE_SOURCE') else None
CALL_PATH = re.compile(r'^code:addons/mail/static/src/(discuss/call/|views/fields/(call_debrief|discuss_call_history))')
PLACEHOLDER = re.compile(r'%(?:\([^)]+\))?[#0+\-]*\d*(?:\.\d+)?[a-zA-Z%]')


def native_call_entries(native):
    """Empty JavaScript entries of mail's Arabic catalog on call and recording paths."""
    for entry in polib.pofile(str(native / 'odoo/addons/mail/i18n/ar.po')):
        if entry.obsolete or entry.msgstr or 'odoo-javascript' not in entry.comment:
            continue
        if any(CALL_PATH.match(o) for o, _ in entry.occurrences) or re.search(r'\brecordings?\b', entry.msgid, re.I):
            yield entry


class MeetingRecordingCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = {entry.msgid: entry for entry in polib.pofile(str(ADDON / 'i18n/ar.po'))}

    @unittest.skipUnless(NATIVE, 'Set JAKH_NATIVE_SOURCE for the pinned mail catalog')
    def test_empty_native_call_strings_are_covered_for_the_web_client(self):
        entries = list(native_call_entries(NATIVE))
        self.assertTrue(entries, 'The rule must select the empty native call strings')
        for native in entries:
            with self.subTest(msgid=native.msgid):
                ours = self.catalog.get(native.msgid)
                self.assertIsNotNone(ours, 'Missing Arabic for a native call string')
                self.assertTrue(ours.msgstr)
                self.assertIn('odoo-javascript', ours.comment, 'Only JavaScript has the global fallback')
                self.assertEqual(sorted(PLACEHOLDER.findall(native.msgid)), sorted(PLACEHOLDER.findall(ours.msgstr)))

    @unittest.skipUnless(NATIVE, 'Set JAKH_NATIVE_SOURCE for the pinned calendar templates')
    def test_invitation_anchor_exists_in_the_four_native_templates(self):
        spec = ast.parse((ADDON / 'models/mail_template.py').read_text())
        pattern = next(node.value.args[0].value for node in ast.walk(spec)
                       if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'VIDEO_LINK')
        source = (NATIVE / 'odoo/addons/calendar/data/mail_template_data.xml').read_text()
        records = re.findall(r'<record id="(calendar_template_meeting_\w+)" model="mail.template">(.*?)</record>',
                             source, re.S)
        found = {name for name, body in records if re.search(pattern, body, re.S)}
        self.assertEqual(found, {'calendar_template_meeting_invitation', 'calendar_template_meeting_changedate',
                                 'calendar_template_meeting_reminder', 'calendar_template_meeting_update'})

    def test_recording_data_stays_out_of_ai_connections(self):
        tree = ast.parse((ROOT / 'addons/jakh_mcp/models/tools.py').read_text())
        models = next(ast.literal_eval(node.value) for node in ast.walk(tree)
                      if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'MODELS')
        for model in ('mail.call.artifact', 'discuss.call.history', 'jakh.meeting.recording.consent',
                      'jakh.meeting.recording.notice', 'jakh.meeting.recording.notice.version', 'jakh.audit.event',
                      'ir.attachment'):
            self.assertNotIn(model, models)

    def test_manifest_boundaries(self):
        manifest = ast.literal_eval((ADDON / '__manifest__.py').read_text())
        self.assertNotIn('excludes', manifest, 'cloud_storage stays possible for another destination module')
        self.assertNotIn('portal_discuss', manifest['depends'])
        for bundle in ('web.assets_backend', 'mail.assets_public'):
            self.assertIn('jakh_meeting/static/src/**/*', manifest['assets'][bundle])
        runtime = (ROOT / 'deploy/runtime-modules.json').read_text()
        self.assertIn('"jakh_meeting"', runtime)

    def test_notice_and_consent_strings_in_both_languages(self):
        for msgid in ('I agree to be recorded', 'Stay without microphone and camera', 'Leave the meeting',
                      'Record meetings', 'Meeting recording administrator', 'Recording may be requested'):
            with self.subTest(msgid=msgid):
                self.assertTrue(self.catalog[msgid].msgstr)
        self.assertEqual(self.catalog['I agree to be recorded'].msgstr, 'أوافق على تسجيلي')
        self.assertEqual(self.catalog['Leave the meeting'].msgstr, 'مغادرة الاجتماع')


if __name__ == '__main__':
    unittest.main()
