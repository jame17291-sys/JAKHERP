import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import fabrication_rehearsal as rehearsal


class RehearsalGuardTests(unittest.TestCase):
    """The runner may only write to its own disposable databases on a marked private socket."""

    def test_only_disposable_names_are_writable(self):
        self.assertEqual(rehearsal.writable('mfg_run_en'), 'mfg_run_en')
        for name in ('', None, 'postgres', 'jakh_live', 'mfg_candidate', 'mfg_run_', 'mfg_run_A', 'mfg_run_x;drop', 'mfg_run_en\n'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                rehearsal.writable(name)

    def test_only_the_marked_private_socket(self):
        for host in ('', 'localhost', '/tmp', '/private/tmp', '/private/tmp/other.abc', '/private/tmp/jakh-mfg.missing'):
            with self.subTest(host=host), self.assertRaises(ValueError):
                rehearsal.private_socket({'PGHOST': host})

    def test_every_database_command_checks_the_name_first(self):
        run = object.__new__(rehearsal.Rehearsal)
        run.home = Path('/nonexistent')
        with mock.patch.object(rehearsal.Rehearsal, 'execute') as execute, \
                mock.patch.object(rehearsal.subprocess, 'run') as process, \
                mock.patch.object(rehearsal.shutil, 'rmtree') as remove:
            for action in (lambda: run.drop('mfg_candidate'), lambda: run.odoo('mfg_candidate', '-u', 'base'),
                           lambda: run.clone('mfg_candidate', 'other', '/')):
                with self.assertRaises(ValueError):
                    action()
        execute.assert_not_called()
        process.assert_not_called()
        remove.assert_not_called()

    def test_files_stay_outside_the_checkout(self):
        with mock.patch.object(rehearsal, 'private_socket', return_value=Path('/private/tmp/jakh-mfg.x')), \
                mock.patch.dict(rehearsal.os.environ, PGPORT='1'), self.assertRaises(ValueError):
            rehearsal.Rehearsal(rehearsal.ROOT, 'integrated', 1)

    def test_summary_must_be_complete_and_for_this_database(self):
        line = "2026-01-01 00:00:00,000 1 INFO db odoo.tests.result: 0 failed, 0 error(s) of 5 tests when loading database '%s'\n"
        self.assertEqual(rehearsal.read_summary(line % 'mfg_run_en', 'mfg_run_en')['tests'], 5)
        for text in ('', line % 'other', line % 'mfg_run_en' * 2):
            with self.subTest(text=text), self.assertRaises(ValueError):
                rehearsal.read_summary(text, 'mfg_run_en')
        broken = "x ERROR: syntax error in catalog i18n/ar.po:12\n" + line % 'mfg_run_en'
        self.assertEqual(rehearsal.read_summary(broken, 'mfg_run_en')['catalog_errors'], 1)

    def test_groups_cover_every_jakh_module_once(self):
        named = [module for modules in rehearsal.GROUPS.values() for module in modules]
        self.assertEqual(sorted(named), sorted((*rehearsal.JAKH_MODULES, rehearsal.ADDON)))
        shipped = {path.parent.name for path in (rehearsal.ROOT / 'addons').glob('jakh_*/__manifest__.py')}
        self.assertEqual(shipped, set(rehearsal.JAKH_MODULES))


if __name__ == '__main__':
    unittest.main()
