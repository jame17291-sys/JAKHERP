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

    def test_guides_show_real_control_names_in_both_languages(self):
        data=ROOT/'addons/jakh_core/data/documentation'
        tasks,roles=json.loads((data/'tasks.json').read_text()),{row['code'] for row in json.loads((data/'roles.json').read_text())}
        articles=json.loads((data/'handbook.json').read_text())['articles']+json.loads((ROOT/'addons/jakh_manufacturing/guide.json').read_text())
        topics={row['key'] for row in articles}
        self.assertGreaterEqual(len(tasks),70)
        self.assertEqual(len({row['key'] for row in tasks}),len(tasks))
        for row in tasks:
            with self.subTest(guide=row['key']):
                self.assertIn(row['topic'],topics)
                self.assertTrue(row['roles'])
                self.assertLessEqual(set(row['roles']),roles|{'everyone'})
                self.assertEqual([len(shot['steps']) for shot in row['en']['shots']],[len(shot['steps']) for shot in row['ar']['shots']])
                for lang in ('en','ar'):
                    text,steps=row[lang],[step for shot in row[lang]['shots'] for step in shot['steps']]
                    self.assertTrue(text['path'] and text['result'] and text['when'])
                    self.assertEqual([step['number'] for step in steps],list(range(1,len(steps)+1)))
                    self.assertNotRegex(json.dumps(text),r'[{]field:|[{][}]')
                    self.assertTrue(all(step['text'].count('**')%2==0 for step in steps))
                    for shot in text['shots']:
                        self.assertTrue((ROOT/'addons/jakh_core/static/documentation/guides'/shot['picture']).is_file(),shot['picture'])
                self.assertRegex(row['ar']['title'],'[\u0600-\u06ff]')

    def test_every_picture_has_a_caption_and_a_menu_in_both_languages(self):
        screens=json.loads((ROOT/'docs/walkthrough/screens.json').read_text())
        self.assertGreater(len(screens),120)
        self.assertEqual(len({row['name'] for row in screens}),len(screens))
        for row in screens:
            for part in ('caption','menu'):
                self.assertTrue(row[part]['en'],row['name'])
                self.assertRegex(row[part]['ar'],'[\u0600-\u06ff]',row['name'])


if __name__=='__main__':unittest.main()
