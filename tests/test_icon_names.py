"""Every icon JAKH names is one the engine's icon font draws (R44, 18 November 2026).

The engine draws icons by name from a subset of Material Symbols (web/icons.py lists the names it carries). A name
outside it, such as a former FontAwesome name ("fa-download") or a Material name the subset leaves out
("construction"), shows as stray letters or dashes: the Settings page's AI arrows showed "--". One shared map
(jakh_branding/static/src/icon_names.scss) draws each such name with the closest icon the subset carries. These
checks keep every name JAKH uses either in the subset or in the map, and every replacement in the subset.
"""
import ast
import os
from pathlib import Path
import re
import unittest

from test_label_layout import compiled_rules, sass

ROOT = Path(__file__).resolve().parents[1]
ADDONS = ROOT / 'addons'
STYLES = ADDONS / 'jakh_branding/static/src/icon_names.scss'
NATIVE = Path(os.environ['JAKH_NATIVE_SOURCE']) if os.environ.get('JAKH_NATIVE_SOURCE') else None
ATTRIBUTE = re.compile(r'(?<![-\w])(?:data-icon|icon)="([\w-]+)"')
SCRIPT_ICON = re.compile(r'''(?<![-\w])['"]?icon['"]?\s*:\s*['"]([\w-]+)['"]''')
LEGACY = re.compile(r'(?<![-\w])(?:fa|oi)-[a-z][a-z0-9-]*')
SIZES_AND_HELPERS = re.compile(r'oi-(?:fw|lg|sm|[2-9]x|10x|spin|pulse|filled|stack(?:-[12]x)?|rotate-\d+|flip-\w+)$')


def icon_map():
    pairs = re.findall(r"^\s*'([\w-]+)': '([\w-]+)',", STYLES.read_text(), re.M)
    mapping = dict(pairs)
    assert len(mapping) == len(pairs), 'Each name once'
    return mapping


def mirrored():
    block = re.search(r'\$jakh-icon-mirrored: \(([^)]*)\);', STYLES.read_text()).group(1)
    return re.findall(r"'([\w-]+)'", block)


def sources():
    for path in sorted(ADDONS.rglob('*')):
        if path.suffix in ('.xml', '.js', '.py') and '/tests/' not in path.as_posix() and '/i18n/' not in path.as_posix():
            yield path, path.read_text(errors='ignore')


def names_used():
    """{icon name: [files]} for every literal icon name in JAKH's views, templates and scripts."""
    used = {}
    for path, text in sources():
        found = set(ATTRIBUTE.findall(text)) if path.suffix == '.xml' else set()
        if path.suffix in ('.js', '.py'):
            found |= set(SCRIPT_ICON.findall(text))
        found |= {name for name in LEGACY.findall(text) if not SIZES_AND_HELPERS.match(name)}
        for name in found:
            used.setdefault(name, []).append(path.relative_to(ROOT).as_posix())
    return used


def engine_icons():
    for candidate in (NATIVE / 'odoo/addons/web/icons.py', NATIVE / 'addons/web/icons.py'):
        if candidate.is_file():
            tree = ast.parse(candidate.read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'ICONS':
                    return {key.value for key in node.value.args[0].keys}
    return None


class TestIconNamesMap(unittest.TestCase):
    def test_the_map_ships_in_the_back_office(self):
        manifest = ast.literal_eval((ADDONS / 'jakh_branding/__manifest__.py').read_text())
        self.assertIn('jakh_branding/static/src/icon_names.scss', manifest['assets']['web.assets_backend'])

    def test_every_former_icon_name_jakh_uses_is_mapped(self):
        mapping = icon_map()
        legacy = {name: files for name, files in names_used().items() if LEGACY.fullmatch(name)}
        self.assertTrue(legacy, 'The scan finds the former names')
        self.assertEqual({name: files for name, files in legacy.items() if name not in mapping}, {})

    def test_nothing_uses_the_former_icon_class(self):
        # The engine no longer styles class="fa ...": such an icon draws nothing. Templates name icons with class="oi".
        pattern = re.compile(r'''class="[^"]*(?<![-\w])fa(?![-\w])|['"]fa (?:me-|ms-|fa-)''')
        self.assertEqual([path.relative_to(ROOT).as_posix() for path, text in sources() if pattern.search(text)], [])

    def test_forward_arrows_mirror_in_arabic(self):
        mapping = icon_map()
        self.assertEqual(set(mirrored()), {'fa-arrow-right', 'oi-arrow-right'})
        self.assertEqual({mapping[name] for name in mirrored()}, {'east'})


@unittest.skipUnless(NATIVE, 'Set JAKH_NATIVE_SOURCE to check names against the engine icon list')
class TestIconNamesAgainstTheEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.icons = engine_icons()
        if cls.icons is None:
            raise unittest.SkipTest('The engine icon list (web/icons.py) is not in this source')

    def test_every_replacement_is_in_the_engine_subset(self):
        self.assertGreater(len(self.icons), 400)
        self.assertEqual({name: glyph for name, glyph in icon_map().items() if glyph not in self.icons}, {})

    def test_the_map_names_only_icons_the_subset_lacks(self):
        self.assertEqual([name for name in icon_map() if name in self.icons], [])

    def test_every_icon_name_jakh_uses_is_drawn(self):
        mapping = icon_map()
        undrawn = {name: files for name, files in names_used().items()
                   if name not in self.icons and name not in mapping and not name.startswith('oi_')}
        self.assertEqual(undrawn, {})


@unittest.skipUnless(sass is not None, 'Optional libsass compiler is not installed')
class TestIconNamesStylesheet(unittest.TestCase):
    def test_each_name_draws_its_replacement_and_arrows_turn_in_arabic(self):
        rules = tuple(compiled_rules(sass.compile(filename=str(STYLES), output_style='expanded')))
        drawn = {}
        turned = set()
        for rule in rules:
            self.assertEqual(rule.media, ())
            declarations = rule.declarations
            for selector in rule.selectors:
                match = re.fullmatch(r'\.oi\[data-icon="([\w-]+)"\]::before', selector)
                if match:
                    drawn[match.group(1)] = declarations.get('content')
                match = re.fullmatch(r'\.o_rtl \.oi\[data-icon="([\w-]+)"\]', selector)
                if match:
                    self.assertEqual(declarations, {'transform': ('scaleX(-1)', False)})
                    turned.add(match.group(1))
        self.assertEqual(drawn, {name: (f'"{glyph}"', False) for name, glyph in icon_map().items()})
        self.assertEqual(turned, set(mirrored()))


if __name__ == '__main__':
    unittest.main()
