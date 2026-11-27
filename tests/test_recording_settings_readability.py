"""Recording readiness describes actual states without claiming recording is enabled."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from lxml import etree
from markupsafe import Markup,escape
import polib
ROOT=Path(__file__).resolve().parents[1]
KEYS=('sfu_url','sfu_key','sfu_key_database','notice','upload_base','filestore','not_demonstration')

class RecordingSettingsReadability(unittest.TestCase):
    def render(self,checks,translate=lambda value:value):
        tree=ast.parse((ROOT/'addons/jakh_meeting/models/res_config_settings.py').read_text())
        fn=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='_compute_jakh_meeting_readiness')
        fn.decorator_list=[];scope={'Markup':Markup,'escape':escape,'readiness':lambda env:[{'key':key,'ok':checks[key],'label':'private.example.invalid'} for key in KEYS]}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),'settings','exec'),scope)
        class Records(list):pass
        record=SimpleNamespace();records=Records([record]);records.env=SimpleNamespace(_=translate)
        scope[fn.name](records);return str(record.jakh_meeting_readiness)
    def test_demo_explains_intentional_disable_without_false_claims(self):
        html=self.render(dict.fromkeys(KEYS,False))
        self.assertIn('Live recording is disabled in this demo',html)
        self.assertIn('does not capture or upload recordings',html)
        self.assertNotIn('Missing',html);self.assertNotIn('private.example.invalid',html)
        self.assertNotIn('Recording setup is ready',html)
        self.assertEqual(len(etree.HTML(html).xpath('//dl/div')),6)
    def test_customer_has_clear_tasks_not_demo_warning(self):
        checks=dict.fromkeys(KEYS,True);checks['notice']=False
        html=self.render(checks)
        self.assertIn('Review and approve the recording notice.',html)
        self.assertIn('Recording setup is incomplete',html)
        self.assertNotIn('disabled in this demo',html)
    def test_ready_customer_is_not_claimed_to_be_recording(self):
        html=self.render(dict.fromkeys(KEYS,True))
        self.assertIn('Recording can be enabled.',html)
        self.assertIn('after participant consent',html)
        self.assertNotIn('jakh-recording-check-pending',html)
    def test_translated_text_is_escaped(self):
        html=self.render(dict.fromkeys(KEYS,True),lambda value:'<script>'+value+'</script>')
        self.assertNotIn('<script>',html);self.assertIn('&lt;script&gt;',html)
    def test_new_server_messages_have_arabic(self):
        tree=ast.parse((ROOT/'addons/jakh_meeting/models/res_config_settings.py').read_text())
        fn=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='_compute_jakh_meeting_readiness')
        po=polib.pofile(str(ROOT/'addons/jakh_meeting/i18n/ar.po'))
        for n in ast.walk(fn):
            if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='_' and n.args and isinstance(n.args[0],ast.Constant):
                entry=po.find(n.args[0].value);self.assertIsNotNone(entry);self.assertTrue(entry.msgstr)
    def test_checkbox_and_advanced_hosting_layout_keep_native_bindings(self):
        xml=etree.parse(str(ROOT/'addons/jakh_meeting/views/settings_views.xml'))
        self.assertEqual(len(xml.xpath('//field[@name="jakh_meeting_require_event_flag"]/../label')),1)
        self.assertTrue(xml.xpath('//details[@groups="base.group_system"]//field[@name="jakh_meeting_upload_base_url"]'))
        self.assertEqual(len(xml.xpath('//button[@type="action"]')),3)
        self.assertTrue(xml.xpath('//setting[@id="jakh_meeting_recording"]/field[@name="jakh_meeting_recording_enabled"]'))
    def test_readiness_and_consent_enforcement_unchanged(self):
        source=(ROOT/'addons/jakh_meeting/models/res_config_settings.py').read_text()
        self.assertIn("not all(line['ok'] for line in readiness(self.env))",source)
        self.assertIn("'ok': not params.get_bool(DEMONSTRATION_PARAMETER)",(ROOT/'addons/jakh_meeting/models/policy.py').read_text())

if __name__=='__main__':unittest.main()
