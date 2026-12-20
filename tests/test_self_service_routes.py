"""HR-14: every worker phone route signs in, finds the worker first and passes no records to its page (static)."""
import ast
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / 'addons/jakh_resources'


def routes():
    tree = ast.parse((ADDON / 'controllers/self_service.py').read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            for decorator in node.decorator_list:
                if isinstance(decorator, ast.Call) and getattr(decorator.func, 'attr', '') == 'route':
                    yield node, decorator


class WorkerRoutes(unittest.TestCase):
    def test_every_route_needs_a_sign_in_and_finds_the_worker_first(self):
        found = list(routes())
        self.assertEqual({decorator.args[0].value for _node, decorator in found},
                         {'/my/hr', '/my/hr/payslip/<int:slip_id>', '/my/hr/payslips', '/my/hr/leave'})
        for node, decorator in found:
            with self.subTest(route=node.name):
                keywords = {keyword.arg: keyword.value for keyword in decorator.keywords}
                self.assertEqual(keywords['auth'].value, 'user')
                self.assertNotIn('csrf', keywords)
                first = node.body[0]
                self.assertIsInstance(first, ast.Assign)
                self.assertEqual(ast.unparse(first.value), '_worker()')

    def test_pages_get_plain_values(self):
        source = (ADDON / 'controllers/self_service.py').read_text()
        self.assertNotIn("'employee': employee", source)
        self.assertNotIn('sudo()', source)
        root = ET.parse(ADDON / 'views/self_service_views.xml').getroot()
        for template in root.iter('template'):
            for node in template.iter():
                for key, value in node.attrib.items():
                    if key.startswith('t-'):
                        with self.subTest(template=template.get('id'), attribute=key):
                            self.assertNotIn('sudo', value)
                            if 'hr.employee' in value:
                                # Only the portal home link asks, and it gets a yes or no.
                                self.assertEqual(value, "request.env['hr.employee']._jakh_has_self()")
                            self.assertNotIn('employee_', value)


if __name__ == '__main__':
    unittest.main()
