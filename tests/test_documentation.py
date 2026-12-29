"""The handbook is bilingual, substantial and linked to the live reference contract."""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path
import unittest
from lxml import etree

ROOT=Path(__file__).resolve().parents[1]


class TestDocumentationContent(unittest.TestCase):
    def test_bilingual_workflows_have_real_content_and_unique_model_ownership(self):
        data=json.loads((ROOT/'addons/jakh_core/data/documentation/handbook.json').read_text())
        self.assertGreaterEqual(len(data['articles']),39)
        self.assertEqual(len({r['key'] for r in data['articles']}),len(data['articles']))
        seen=set()
        for row in data['articles']:
            for model in row['models']:
                self.assertNotIn(model,seen,model);seen.add(model)
            for lang in ['en','ar']:
                with self.subTest(article=row['key'],lang=lang):
                    self.assertGreater(len(row['purpose'][lang]),75)
                    self.assertGreaterEqual(len(row['steps'][lang]),5)
                    self.assertGreaterEqual(len(row['checks'][lang]),3)
                    self.assertGreaterEqual(len(row['terms'][lang]),4)
                    self.assertTrue(all(len(v)>25 for v in row['steps'][lang]))
        self.assertIn('jakh.training.assignment',seen)
        self.assertIn('jakh.returnable.writedown',seen)
        self.assertIn('jakh.project.cash.forecast',seen)
        self.assertIn('jakh.mcp.grant',seen)

    def test_ui_templates_are_xml_and_every_reference_section_is_rendered(self):
        root=etree.parse(str(ROOT/'addons/jakh_core/static/src/guides.xml'))
        self.assertTrue(root.xpath('//input[@type="search"]'))
        source=etree.tostring(root).decode()
        for name in ['tabs','columns','filters','buttons','warnings','children','required','readonly','conditional','choices']:
            self.assertIn(name,source)
        self.assertNotIn('t-out="field.name"',source,'Use human field labels in the product')

    def test_no_write_rpc_or_business_values_in_reference(self):
        tree=ast.parse((ROOT/'addons/jakh_core/models/documentation.py').read_text())
        calls=[n.func.attr for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)]
        for forbidden in ['write','create','unlink','default_get','read_group','search_read','web_read']:
            self.assertNotIn(forbidden,calls)
        self.assertIn('fields_get',calls)
        self.assertIn('get_view',calls)
        self.assertIn('load_menus',calls)
        self.assertIn('check_access',calls)

    def test_walkthrough_pages_and_pictures_follow_the_articles(self):
        result=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/build_walkthrough.py'),'--check'],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        for page in (ROOT/'docs/walkthrough').glob('*/*.md'):
            text=page.read_text()
            for name,anchor in re.findall(r'\]\(([\w.-]*\.md)?(?:#([\w-]+))?\)',text):
                target=page.parent/name if name else page
                self.assertTrue(target.is_file(),(page.name,name))
                if anchor:self.assertIn('id="%s"'%anchor,target.read_text(),(page.name,anchor))
            for source in re.findall(r'<img src="([^"]+)"',text):
                self.assertTrue((page.parent/source).resolve().is_file(),(page.name,source))

    def test_every_picture_has_a_caption_and_a_menu_in_both_languages(self):
        screens=json.loads((ROOT/'docs/walkthrough/screens.json').read_text())
        self.assertGreater(len(screens),120)
        self.assertEqual(len({row['name'] for row in screens}),len(screens))
        for row in screens:
            for part in ('caption','menu'):
                self.assertTrue(row[part]['en'],row['name'])
                self.assertRegex(row[part]['ar'],'[\u0600-\u06ff]',row['name'])


if __name__=='__main__':unittest.main()
