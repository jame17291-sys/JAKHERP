"""Technical-screen identity stays within explicit presentation boundaries."""
import ast
import copy
import io
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import polib


ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / 'addons/jakh_branding'
NATIVE = Path(os.environ['JAKH_NATIVE_SOURCE']) if os.environ.get('JAKH_NATIVE_SOURCE') else None
ACTIONS = {'base.action_ui_view', 'base.grant_menu_access', 'base.act_ir_actions_todo_form'}


class TestAdminPresentationBoundary(unittest.TestCase):
    def test_only_named_help_records_and_view_inheritance_are_changed(self):
        root = ET.parse(ADDON / 'views/admin_identity_views.xml').getroot()
        actions = [record for record in root if record.get('model') == 'ir.actions.act_window']
        self.assertEqual({record.get('id') for record in actions}, ACTIONS)
        for record in actions:
            self.assertEqual(len(record), 1)
            self.assertEqual(record[0].attrib, {'name': 'help', 'type': 'html'})
            self.assertIn('JAKH ERP', ''.join(record.itertext()))
        self.assertFalse(root.findall('.//function'))
        self.assertFalse(root.findall('.//button'))
        self.assertFalse(root.findall('.//delete'))

    def test_model_extensions_only_override_field_help_metadata(self):
        path = ADDON / 'models/admin_identity.py'
        tree = ast.parse(path.read_text())
        tree.body = [node for node in tree.body if not isinstance(node, (ast.Import, ast.ImportFrom))]
        constructors = SimpleNamespace(**{
            name: (lambda *args, _kind=name, **kwargs: (_kind, args, kwargs))
            for name in ('Integer', 'Many2many', 'Char')
        })
        namespace = {'models': SimpleNamespace(Model=object), 'fields': constructors}
        exec(compile(tree, str(path), 'exec'), namespace)
        expected = {
            'IrSequence': ('ir.sequence', 'padding', 'Integer'),
            'IrUiMenu': ('ir.ui.menu', 'group_ids', 'Many2many'),
            'IrMailServer': ('ir.mail_server', 'from_filter', 'Char'),
        }
        for class_name, (model, field, kind) in expected.items():
            cls = namespace[class_name]
            self.assertEqual(cls._inherit, model)
            self.assertEqual({key for key in cls.__dict__ if not key.startswith('__')}, {'_inherit', field})
            actual_kind, args, kwargs = getattr(cls, field)
            self.assertEqual(actual_kind, kind)
            self.assertEqual(args, ())
            self.assertEqual(set(kwargs), {'help'})
            self.assertNotIn('Odoo', kwargs['help'])


@unittest.skipUnless(NATIVE, 'Set JAKH_NATIVE_SOURCE for pinned technical-screen inheritance')
class TestPinnedAdminInheritance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(NATIVE))
        from lxml import etree
        from odoo.tools.template_inheritance import apply_inheritance_specs
        from odoo.addons.base.models.ir_ui_view import _hasclass  # noqa: F401
        cls.etree = etree
        cls.apply_specs = staticmethod(apply_inheritance_specs)
        cls.records = {}
        cls.templates = {}
        for module in ('base', 'base_import', 'html_editor'):
            addon = NATIVE / 'odoo/addons' / module
            for path in addon.glob('static/src/**/*.xml'):
                for template in etree.parse(str(path)).xpath('//*[@t-name]'):
                    cls.templates[template.get('t-name')] = template
            for path in (addon / 'views').glob('*.xml'):
                for record in etree.parse(str(path)).xpath('//record[@id]'):
                    key = record.get('id')
                    cls.records[key if '.' in key else f'{module}.{key}'] = record

    @staticmethod
    def controls(tree):
        """Capture fields, callbacks, conditions and iterator identity."""
        return [(node.tag, {key: value for key, value in node.attrib.items() if key != 'placeholder'})
                for node in tree.iter() if isinstance(node.tag, str) and (
                    node.tag in {'field', 'button', 'input', 'SelectMenu'} or
                    any(key.startswith(('t-on-', 't-model', 't-foreach', 't-if', 't-att-'))
                        or key in {'invisible', 'groups', 'readonly', 'required'}
                        for key in node.attrib))]

    def test_backend_views_preserve_native_editing_controls(self):
        root = self.etree.parse(str(ADDON / 'views/admin_identity_views.xml'))
        for extension in root.xpath("//record[@model='ir.ui.view']"):
            parent_id = extension.find("field[@name='inherit_id']").get('ref')
            with self.subTest(view=parent_id):
                parent = copy.deepcopy(self.records[parent_id].find("field[@name='arch']")[0])
                before = self.controls(parent)
                result = self.apply_specs(parent, copy.deepcopy(list(extension.find("field[@name='arch']"))))
                self.assertEqual(self.controls(result), before)
                self.assertNotIn('Odoo', ''.join(result.itertext()))
                self.assertNotIn('Odoo', ' '.join(result.xpath('.//@placeholder')))

    def test_help_updates_target_existing_native_actions(self):
        for external_id in ACTIONS:
            self.assertEqual(self.records[external_id].get('model'), 'ir.actions.act_window')

    def test_import_and_lazy_editor_template_extensions_preserve_behavior(self):
        for filename in ('admin_identity.xml', 'admin_editor_identity.xml'):
            root = self.etree.parse(str(ADDON / 'static/src' / filename))
            for extension in root.xpath('//*[@t-inherit]'):
                name = extension.get('t-inherit')
                with self.subTest(template=name):
                    parent = copy.deepcopy(self.templates[name])
                    before = self.controls(parent)
                    result = self.apply_specs(parent, copy.deepcopy(list(extension)))
                    self.assertEqual(self.controls(result), before)
                    self.assertNotIn('Odoo', ''.join(result.itertext()))
                    self.assertNotIn('odoo.com', ' '.join(result.xpath('.//@placeholder')))

    def test_native_extractors_and_catalog_readers_resolve_admin_and_server_arabic(self):
        from babel.messages import extract
        import odoo.addons
        from odoo.addons.base.models.ir_model import field_xmlid
        from odoo.tools.translate import CodeTranslations, get_translations_for_references, html_translate, xml_translate
        terms = []
        for filename in ('admin_identity_views.xml', 'server_identity_templates.xml'):
            root = self.etree.parse(str(ADDON / 'views' / filename)).getroot()
            for record in root:
                if record.tag not in ('record', 'template'):
                    continue
                external_id = record.get('id')
                if '.' not in external_id:
                    external_id = 'jakh_branding.' + external_id
                fields = record.findall('field') if record.tag == 'record' else [record]
                for field in fields:
                    kind = field.get('name') if record.tag == 'record' else 'arch'
                    if kind not in ('arch', 'help'):
                        continue
                    value = ''.join(self.etree.tostring(child, encoding='unicode') for child in field)
                    extracted = []
                    translator = xml_translate if kind == 'arch' else html_translate
                    translator(lambda text: extracted.append(text),
                               '<data>' + value + '</data>' if kind == 'arch' else value)
                    reference = (f'model_terms:ir.ui.view,arch_db:{external_id}' if kind == 'arch'
                                 else f'model_terms:ir.actions.act_window,help:{external_id}')
                    terms.extend((message, reference, '') for message in extracted)
        for suffix in ('js', 'xml'):
            for path in sorted((ADDON / 'static/src').glob('admin*identity.' + suffix)):
                method = ('odoo.tools.babel:extract_javascript' if suffix == 'js'
                          else 'odoo.tools.translate:babel_extract_qweb')
                for _line, message, *_rest in extract.extract(method, io.BytesIO(path.read_bytes()), keywords={'_t': None}):
                    terms.append((message, 'code:addons/jakh_branding/static/src/' + path.name, 'odoo-javascript'))
        source = ADDON / 'models/server_identity.py'
        for _line, message, *_rest in extract.extract('odoo.tools.babel:extract_python', io.BytesIO(source.read_bytes()),
                                                     keywords={'_': None, '_lt': None}, options={'encoding': 'UTF-8'}):
            terms.append((message, 'code:addons/jakh_branding/models/server_identity.py', 'odoo-python'))
        for cls in ast.parse((ADDON / 'models/admin_identity.py').read_text()).body:
            if not isinstance(cls, ast.ClassDef):
                continue
            model = next(ast.literal_eval(node.value) for node in cls.body if isinstance(node, ast.Assign)
                         and any(isinstance(target, ast.Name) and target.id == '_inherit' for target in node.targets))
            for node in cls.body:
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                    help_text = next(ast.literal_eval(keyword.value) for keyword in node.value.keywords if keyword.arg == 'help')
                    reference = 'model:ir.model.fields,help:' + field_xmlid('jakh_branding', model, node.targets[0].id)
                    terms.append((help_text, reference, ''))

        catalog_path = ADDON / 'i18n/ar.po'
        catalog = {entry.msgid: entry for entry in polib.pofile(catalog_path)}
        references = [reference for _source, reference, marker in terms if not marker]
        # Native file_open intentionally accepts only registered addon roots.
        with patch.object(odoo.addons, '__path__', [*odoo.addons.__path__, str(ROOT / 'addons')]):
            stored = get_translations_for_references(str(catalog_path), references)
        code = {}
        for marker in ('odoo-python', 'odoo-javascript'):
            with catalog_path.open('rb') as fileobj:
                code[marker] = CodeTranslations._read_code_translations_file(
                    fileobj, lambda row, marker=marker: marker in row['comments'])
        self.assertGreaterEqual(len({message for message, _reference, _marker in terms}), 19)
        for message, reference, marker in terms:
            with self.subTest(message=message, reference=reference):
                entry = catalog[message]
                self.assertFalse(entry.obsolete)
                self.assertNotIn('fuzzy', entry.flags)
                self.assertIn((reference, '0' if marker else ''), entry.occurrences)
                # The English source stays native; the actual native PO reader
                # must expose the Arabic value to the relevant runtime loader.
                self.assertNotIn('Odoo', message)
                translated = code[marker][message] if marker else stored[reference][message]
                self.assertEqual(translated, entry.msgstr)
                if message != 'JAKH ERP':
                    self.assertRegex(translated, '[\u0600-\u06ff]')
                if '%(invoice_name)s' in message:
                    self.assertIn('INV/2026/0042', translated % {'invoice_name': 'INV/2026/0042'})
        example = catalog['e.g. "Project integration"']
        self.assertIn(('model_terms:ir.ui.view,arch_db:jakh_branding.identity_base_form_res_users_key_description', ''), example.occurrences)
        self.assertIn(('code:addons/jakh_branding/static/src/public_identity.xml', '0'), example.occurrences)


if __name__ == '__main__':
    unittest.main()
