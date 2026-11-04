"""The handbook is bilingual, substantial and linked to the live reference contract."""
import ast
import json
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


if __name__=='__main__':unittest.main()
