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


class TestDataLoadOrder(unittest.TestCase):
    def test_no_record_refers_to_one_a_later_file_defines(self):
        modules = sorted(path.parent for path in ADDONS.glob('jakh_*/__manifest__.py'))
        self.assertTrue(modules)
        self.assertEqual([problem for module in modules for problem in forward_references(module)], [])
