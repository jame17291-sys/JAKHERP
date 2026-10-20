"""Known product metadata changes without touching fields, values or providers."""
import ast
import copy
from functools import lru_cache
import io
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import polib


ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / 'addons/jakh_branding'
SOURCE = ADDON / 'models/metadata_identity.py'
NATIVE = Path(os.environ['JAKH_NATIVE_SOURCE']) if os.environ.get('JAKH_NATIVE_SOURCE') else None
CATALOG = {entry.msgid: entry for entry in polib.pofile(ADDON / 'i18n/ar.po')}


class NativeFields:
    def fields_get(self, allfields=None, attributes=None):
        self.native_arguments = (allfields, attributes)
        return self.descriptions


def load_adapter(native=False):
    namespace = {
        'api': SimpleNamespace(model=lambda function: function),
        'models': SimpleNamespace(AbstractModel=NativeFields),
        'lru_cache': lru_cache,
        'field_xmlid': lambda module, model, field: f'{module}.field_{model.replace(".", "_")}__{field}',
        'selection_xmlid': lambda module, model, field, key: f'{module}.selection__{model.replace(".", "_")}__{field}__{key}',
        'get_po_paths': lambda module, language: (),
        'get_translations_for_references': lambda path, references: {},
    }
    if native:
        sys.path.insert(0, str(NATIVE))
        from odoo.addons.base.models.ir_model import field_xmlid, selection_xmlid
        from odoo.tools.translate import get_po_paths, get_translations_for_references
        namespace.update(field_xmlid=field_xmlid, selection_xmlid=selection_xmlid,
                         get_po_paths=get_po_paths, get_translations_for_references=get_translations_for_references)
    tree = ast.parse(SOURCE.read_text())
    tree.body = [node for node in tree.body if not isinstance(node, (ast.Import, ast.ImportFrom))]
    exec(compile(tree, str(SOURCE), 'exec'), namespace)
    return namespace


def environment(language):
    def translate(source):
        return CATALOG[source].msgstr if language.startswith('ar') else source
    return SimpleNamespace(lang=language, _=translate)


class TestMetadataBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter = load_adapter()

    def test_exact_product_fields_change_only_the_requested_metadata(self):
        for language in ('en_US', 'ar_001'):
            for (model, field, attribute), (_module, source, replacement) in self.adapter['FIELD_PRESENTATION'].items():
                with self.subTest(model=model, field=field, language=language):
                    instance = self.adapter['Base']()
                    instance._name = model
                    instance.env = environment(language)
                    target = {'help': 'Keep other help', 'string': 'Keep other label',
                              'type': 'many2one', 'domain': "[('name', '=', 'Odoo')]", 'readonly': True,
                              'relation': 'native.model', attribute: source}
                    extra = {'help': 'Customer references Odoo', 'default': 'Odoo'}
                    instance.descriptions = {field: target, 'x_customer_field': extra}
                    before = copy.deepcopy(instance.descriptions)
                    fields = [field, 'x_customer_field']
                    attributes = ['help', 'string', 'domain']
                    result = instance.fields_get(fields, attributes)
                    self.assertEqual(instance.native_arguments, (fields, attributes))
                    self.assertEqual(result[field][attribute], self.adapter['PRODUCT_TEXT'][replacement](instance.env))
                    self.assertIs(result['x_customer_field'], extra)
                    result[field][attribute] = source
                    self.assertEqual(result, before)
                    self.assertEqual(instance.descriptions, before, 'Native metadata is not mutated')

    def test_unknown_models_custom_prose_and_omitted_attributes_stay_native(self):
        model, field, attribute = next(iter(self.adapter['FIELD_PRESENTATION']))
        for actual_model, description in (
            ('x_customer_model', {attribute: 'Customer uses Odoo'}),
            (model, {attribute: 'Customer uses Odoo'}),
            (model, {attribute: 'نص مخصص عن أودو'}),
            (model, {'type': 'char'}),
        ):
            instance = self.adapter['Base']()
            instance._name = actual_model
            instance.env = environment('ar_001')
            instance.descriptions = {field: description}
            self.assertIs(instance.fields_get(), instance.descriptions)

    def test_provider_facts_and_unrelated_overrides_are_outside_this_adapter(self):
        scopes = {(model, field) for model, field, attribute in self.adapter['FIELD_PRESENTATION']}
        for provider_field in (('ir.module.module', 'total_lines_of_code'), ('payment.provider', 'module_to_buy')):
            self.assertNotIn(provider_field, scopes)
        self.assertNotIn(('res.users', 'notification_type'), scopes)
        self.assertEqual(len(scopes), 31)
        self.assertEqual(set(self.adapter['DURABLE_REPLACEMENT_SOURCES']), {
            ('ir.sequence', 'padding', 'help'), ('ir.ui.menu', 'group_ids', 'help'),
            ('ir.mail_server', 'from_filter', 'help'),
        })

    def test_existing_branded_english_help_uses_current_language_and_preserves_custom_copy(self):
        for scope, branded_source in self.adapter['DURABLE_REPLACEMENT_SOURCES'].items():
            model, field, attribute = scope
            token = self.adapter['FIELD_PRESENTATION'][scope][2]
            self.assertEqual(branded_source, self.adapter['PRODUCT_TEXT'][token](environment('en_US')))
            for language in ('en_US', 'ar_001'):
                instance = self.adapter['Base']()
                instance._name = model
                instance.env = environment(language)
                instance.descriptions = {field: {attribute: branded_source, 'type': 'native-type', 'required': True}}
                original = copy.deepcopy(instance.descriptions)
                result = instance.fields_get()
                self.assertEqual(result[field][attribute], self.adapter['PRODUCT_TEXT'][token](instance.env))
                self.assertEqual(result[field]['type'], 'native-type')
                self.assertIs(result[field]['required'], True)
                self.assertEqual(instance.descriptions, original)
                for custom in ('Customer help mentioning Odoo', 'مساعدة مخصصة تذكر أودو', branded_source + ' — نص مخصص'):
                    instance.descriptions[field][attribute] = custom
                    self.assertIs(instance.fields_get(), instance.descriptions)

    def test_domain_engine_label_keeps_values_custom_labels_and_container_types(self):
        for choices in ([('domain', 'Odoo Domain'), ('custom', 'Odoo customer label')],
                        (('domain', 'Odoo Domain'), ('custom', 'Odoo customer label')),
                        [['domain', 'Odoo Domain'], ['custom', 'Odoo customer label']]):
            for language in ('en_US', 'ar_001'):
                instance = self.adapter['Base']()
                instance._name = 'account.report.expression'
                instance.env = environment(language)
                instance.descriptions = {'engine': {'selection': choices, 'default': 'domain'}}
                before = copy.deepcopy(instance.descriptions)
                result = instance.fields_get()
                self.assertIs(type(result['engine']['selection']), type(choices))
                self.assertIs(type(result['engine']['selection'][0]), type(choices[0]))
                self.assertEqual([value for value, label in result['engine']['selection']], ['domain', 'custom'])
                self.assertEqual(result['engine']['selection'][0][1], instance.env._('JAKH ERP Domain'))
                self.assertIs(result['engine']['selection'][1], choices[1])
                self.assertEqual(result['engine']['default'], 'domain')
                self.assertEqual(instance.descriptions, before)
        for choices in (None, [('domain', 'Customer Odoo Domain')], [('domain', {'custom': True})]):
            instance.descriptions = {'engine': {'selection': choices}}
            self.assertIs(instance.fields_get(), instance.descriptions)


@unittest.skipUnless(NATIVE, 'Set JAKH_NATIVE_SOURCE for native metadata catalogs and declarations')
class TestPinnedMetadata(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter = load_adapter(native=True)

    def test_every_scope_and_source_matches_the_pinned_native_field_declaration(self):
        declarations = {}
        modules = {module for module, source, replacement in self.adapter['FIELD_PRESENTATION'].values()}
        for module in modules:
            for directory in ('models', 'wizard'):
                for path in (NATIVE / 'odoo/addons' / module / directory).glob('*.py'):
                    self._read_fields(path, declarations)
        for key, (module, source, replacement) in self.adapter['FIELD_PRESENTATION'].items():
            self.assertEqual(declarations[key], (module, source), key)
        self.assertEqual(declarations[('account.report.expression', 'engine', 'domain')], ('account', 'Odoo Domain'))

    @staticmethod
    def _read_fields(path, output):
        for cls in ast.parse(path.read_text()).body:
            if not isinstance(cls, ast.ClassDef):
                continue
            model = None
            for node in cls.body:
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
                    targets = [target.id for target in node.targets if isinstance(target, ast.Name)]
                    if '_name' in targets or ('_inherit' in targets and model is None):
                        model = node.value.value
            for node in cls.body:
                if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Call):
                    continue
                for keyword in node.value.keywords:
                    try:
                        value = ast.literal_eval(keyword.value)
                    except (ValueError, TypeError, SyntaxError):
                        continue
                    if keyword.arg in ('help', 'string') and isinstance(value, str):
                        output[model, node.targets[0].id, keyword.arg] = (path.parts[-3], value)
                    elif (keyword.arg == 'selection' and isinstance(value, list)
                          and model == 'account.report.expression' and node.targets[0].id == 'engine'):
                        for key, label in value:
                            output[model, node.targets[0].id, key] = (path.parts[-3], label)

    def test_actual_native_arabic_sources_match_and_replacement_catalogs_load(self):
        from babel.messages import extract
        import odoo.addons
        from odoo.tools.translate import CodeTranslations
        with (ADDON / 'i18n/ar.po').open('rb') as fileobj:
            translated = CodeTranslations._read_code_translations_file(fileobj, lambda row: 'odoo-python' in row['comments'])
        extracted = {message for _line, message, *_rest in extract.extract(
            'odoo.tools.babel:extract_python', io.BytesIO(SOURCE.read_bytes()),
            keywords={'_': None, '_lt': None}, options={'encoding': 'UTF-8'})}
        expected = {replacement(SimpleNamespace(_=lambda text: text))
                    for replacement in self.adapter['PRODUCT_TEXT'].values()}
        self.assertEqual(extracted, expected)
        native_arabic_matches = 0
        with patch.object(odoo.addons, '__path__', [*odoo.addons.__path__, str(NATIVE / 'odoo/addons')]):
            for (model, field, attribute), (module, source, replacement) in self.adapter['FIELD_PRESENTATION'].items():
                with self.subTest(model=model, field=field):
                    allowed = self.adapter['_native_sources'](module, model, field, attribute, source, 'ar_001')
                    original = next((value for value in allowed if value != source), source)
                    native_arabic_matches += original != source
                    instance = self.adapter['Base']()
                    instance._name = model
                    instance.env = environment('ar_001')
                    instance.descriptions = {field: {attribute: original}}
                    result = instance.fields_get()
                    english = self.adapter['PRODUCT_TEXT'][replacement](SimpleNamespace(_=lambda text: text))
                    self.assertEqual(result[field][attribute], translated[english])
                    self.assertRegex(result[field][attribute], '[\u0600-\u06ff]')
                    self.assertNotRegex(result[field][attribute], r'Odoo|أودو|اودو')
                    # A translated customer amendment does not match the
                    # official native catalog and must survive unchanged.
                    instance.descriptions[field][attribute] = original + ' — نص مخصص'
                    self.assertIs(instance.fields_get(), instance.descriptions)
            self.assertGreaterEqual(native_arabic_matches, 20)
            original_labels = self.adapter['_native_sources']('account', 'account.report.expression', 'engine',
                                                               'selection', 'Odoo Domain', 'ar_001', 'domain')
            self.assertGreater(len(original_labels), 1)
            for label in original_labels:
                instance._name = 'account.report.expression'
                instance.descriptions = {'engine': {'selection': [('domain', label)]}}
                self.assertEqual(instance.fields_get()['engine']['selection'], [('domain', translated['JAKH ERP Domain'])])

    def test_arabic_installed_after_english_deployment_uses_exact_native_and_jakh_aliases(self):
        import odoo.addons
        from odoo.tools.translate import CodeTranslations
        with (ADDON / 'i18n/ar.po').open('rb') as fileobj:
            translated = CodeTranslations._read_code_translations_file(fileobj, lambda row: 'odoo-python' in row['comments'])
        helper = self.adapter['_native_sources']
        helper.cache_clear()
        try:
            with patch.object(odoo.addons, '__path__', [*odoo.addons.__path__, str(NATIVE / 'odoo/addons'), str(ROOT / 'addons')]):
                for scope, branded_source in self.adapter['DURABLE_REPLACEMENT_SOURCES'].items():
                    model, field, attribute = scope
                    module, native_source, token = self.adapter['FIELD_PRESENTATION'][scope]
                    native_values = helper(module, model, field, attribute, native_source, 'ar_001')
                    branded_values = helper('jakh_branding', model, field, attribute, branded_source, 'ar_001')
                    self.assertGreater(len(native_values), 1, 'Read the real native Arabic field reference')
                    self.assertEqual(branded_values, frozenset((branded_source, translated[branded_source])),
                                     'Read the real JAKH field alias and canonical Arabic help')
                    # Deployment happened with English only. The later native
                    # wizard can seed its own Arabic help without altering the
                    # source declaration or importing the JAKH alias first.
                    instance = self.adapter['Base']()
                    instance._name = model
                    instance.env = environment('en_US')
                    instance.descriptions = {field: {attribute: branded_source, 'type': 'native-type'}}
                    self.assertEqual(instance.fields_get()[field][attribute], branded_source)
                    instance.env = environment('ar_001')
                    for current in native_values | branded_values:
                        instance.descriptions[field][attribute] = current
                        snapshot = copy.deepcopy(instance.descriptions)
                        self.assertEqual(instance.fields_get()[field][attribute], translated[branded_source])
                        self.assertEqual(instance.descriptions, snapshot, 'No metadata writes during fields_get')
                        instance.descriptions[field][attribute] = current + ' — مساعدة مخصصة'
                        self.assertIs(instance.fields_get(), instance.descriptions)
                    instance.descriptions[field][attribute] = 'مساعدة عربية مخصصة عن أودو'
                    self.assertIs(instance.fields_get(), instance.descriptions)
        finally:
            helper.cache_clear()


if __name__ == '__main__':
    unittest.main()
