"""Data files load in manifest order: a record may only refer to records of its own module that
earlier files define. A later definition passes on a database that already has the record and
fails on a fresh install or an upgrade from a release without it (r15's rehearsal, 30 October
2026: Excel buttons on change-event lists loaded before the lists)."""
import ast
from pathlib import Path
import re
import unittest

from lxml import etree

ADDONS = Path(__file__).resolve().parents[1] / 'addons'
ACTION = re.compile(r'%\(([\w.]+)\)d')


def forward_references(module_dir):
    module = module_dir.name
    data = ast.literal_eval((module_dir / '__manifest__.py').read_text()).get('data', [])
    defined, trees = {}, []
    for index, name in enumerate(data):
        if not name.endswith('.xml'):
            continue
        tree = etree.parse(str(module_dir / name))
        for element in tree.iter():
            if isinstance(element.tag, str) and element.get('id'):
                xmlid = element.get('id')
                defined.setdefault(xmlid[len(module) + 1:] if xmlid.startswith(module + '.') else xmlid, index)
        trees.append((index, name, tree))
    found = []
    for index, name, tree in trees:
        for element in tree.iter():
            if not isinstance(element.tag, str):
                continue
            references = [element.get(attribute) for attribute in ('ref', 'parent', 'action', 'inherit_id') if element.get(attribute)]
            for attribute in ('name', 'context'):
                references += ACTION.findall(element.get(attribute) or '')
            for reference in references:
                local = reference[len(module) + 1:] if reference.startswith(module + '.') else (reference if '.' not in reference else None)
                if local and defined.get(local, -1) > index:
                    found.append('%s: %s refers to %s, defined later in %s' % (module, name, reference, data[defined[local]]))
    return found


def duplicate_definitions(module_dir):
    """Own records defined more than once: the later file silently wins (the Projects menu showed
    "Progress updates" while another file named the same menu "P6 schedule progress")."""
    module = module_dir.name
    data = ast.literal_eval((module_dir / '__manifest__.py').read_text()).get('data', [])
    seen, found = {}, []
    for name in data:
        if not name.endswith('.xml'):
            continue
        for element in etree.parse(str(module_dir / name)).iter():
            if not isinstance(element.tag, str) or element.tag not in ('record', 'menuitem', 'template') or not element.get('id'):
                continue
            xmlid = element.get('id')
            if '.' in xmlid and not xmlid.startswith(module + '.'):
                continue  # extending another addon's record is not a second definition
            local = xmlid.split('.', 1)[-1]
            if local in seen:
                found.append('%s.%s: defined in %s and again in %s' % (module, local, seen[local], name))
            seen.setdefault(local, name)
    return found


class TestDataLoadOrder(unittest.TestCase):
    def test_no_record_refers_to_one_a_later_file_defines(self):
        modules = sorted(path.parent for path in ADDONS.glob('jakh_*/__manifest__.py'))
        self.assertTrue(modules)
        self.assertEqual([problem for module in modules for problem in forward_references(module)], [])

    def test_no_record_is_defined_twice(self):
        modules = sorted(path.parent for path in ADDONS.glob('jakh_*/__manifest__.py'))
        self.assertEqual([problem for module in modules for problem in duplicate_definitions(module)], [])
