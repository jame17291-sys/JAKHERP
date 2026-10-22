"""The report browser keeps its sandbox and survives Odoo's inherited memory cap."""
import ast
import importlib.util
from pathlib import Path
import platform
import shutil
import sys
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_browser_launch_test', ROOT / 'addons/jakh_operations/browser_launch.py')
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)
sys.path.insert(0, str(ROOT / 'scripts'))
import check_pdf_browser  # noqa: E402


class BrowserLaunch(unittest.TestCase):
    def test_arguments_stay_offline_and_sandboxed(self):
        args = launch.browser_arguments('/opt/browser', Path('/tmp/profile'))
        self.assertEqual(args[0], '/opt/browser')
        self.assertNotIn('--no-sandbox', args)
        self.assertIn('--user-data-dir=/tmp/profile', args)
        self.assertIn('--remote-debugging-address=127.0.0.1', args)
        self.assertIn('--host-resolver-rules=MAP * ~NOTFOUND', args)

    def test_cap_is_lifted_only_to_the_existing_hard_limit(self):
        calls = []
        original = launch.resource
        launch.resource = SimpleNamespace(RLIMIT_AS='AS', getrlimit=lambda kind: (2560 * 1024 * 1024, 'hard-limit'),
                                          setrlimit=lambda kind, limits: calls.append((kind, limits)))
        try:
            launch.lift_address_space_limit()
        finally:
            launch.resource = original
        self.assertEqual(calls, [('AS', ('hard-limit', 'hard-limit'))])

    def test_cap_lifting_applies_on_linux_only(self):
        expected = launch.lift_address_space_limit if platform.system() == 'Linux' else None
        self.assertIs(launch.BROWSER_PREEXEC, expected)

    def test_renderer_uses_the_shared_arguments_and_cap_lifting(self):
        # The ERP (local mode) and the PDF service both launch through pdf_browser only.
        source = (ROOT / 'addons/jakh_operations/pdf_browser.py').read_text()
        tree = ast.parse(source)
        popen = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                 and getattr(node.func, 'attr', None) == 'Popen']
        self.assertEqual(len(popen), 1)
        keywords = {keyword.arg: ast.unparse(keyword.value) for keyword in popen[0].keywords}
        self.assertEqual(keywords.get('preexec_fn'), 'BROWSER_PREEXEC')
        self.assertIn("args = browser_arguments(binary, directory / 'profile')", source)
        for path in ('addons/jakh_operations/pdf_browser.py', 'addons/jakh_operations/models/pdf_renderer.py',
                     'addons/jakh_operations/pdf_service.py'):
            text = (ROOT / path).read_text()
            # A flag would be a string literal of its own; comments may name it.
            flags = {node.value.strip() for node in ast.walk(ast.parse(text))
                     if isinstance(node, ast.Constant) and isinstance(node.value, str)}
            self.assertNotIn("'--headless=new'", text, path)
            self.assertNotIn('--no-sandbox', flags, path)
            if path != 'addons/jakh_operations/pdf_browser.py':
                self.assertNotIn('Popen', text, path)

    def test_checker_reports_a_browser_that_does_not_start(self):
        started, _tail = check_pdf_browser.start_browser(shutil.which('true') or '/usr/bin/true', preexec=None, timeout=5)
        self.assertFalse(started)


if __name__ == '__main__':
    unittest.main()
