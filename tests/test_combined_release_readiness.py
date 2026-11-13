"""Read-only capacity inventory must include stopped-container references."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('combined_readiness', Path(__file__).resolve().parents[1] /
    'deploy/release/inspect_combined_release_readiness.py')
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class CombinedReadiness(unittest.TestCase):
    def test_stopped_container_mount_and_control_reference(self):
        path = Path('/synthetic/releases/failed/sandbox')
        self.assertTrue(M.referenced(path, [{'State': {'Running': False},
            'Mounts': [{'Source': str(path / 'data')}]}]))
        self.assertTrue(M.referenced(path, [{'Mounts': [], 'Config': {'Cmd': [str(path / 'config')]}}]))
        self.assertFalse(M.referenced(path, [{'Mounts': [{'Source': str(path) + '-other'}]}]))

    def test_ancestor_mount_is_also_protected(self):
        self.assertTrue(M.referenced(Path('/synthetic/releases/failed/sandbox'),
            [{'Mounts': [{'Source': '/synthetic/releases'}]}]))

    def test_raw_command_error_is_not_exposed(self):
        with patch.object(M.subprocess, 'run') as run:
            run.return_value.returncode = 1
            run.return_value.stderr = b'PRIVATE RECORD CONTENT'
            with self.assertRaisesRegex(RuntimeError, 'raw output withheld') as error:
                M.run('docker', 'inspect', 'synthetic')
            self.assertNotIn('PRIVATE', str(error.exception))

    def test_inventory_refuses_other_host_before_commands(self):
        with patch.object(M.os, 'getuid', return_value=0), \
                patch.object(M.socket, 'gethostname', return_value='other'), \
                patch.object(M.subprocess, 'run') as run:
            with self.assertRaisesRegex(RuntimeError, 'Exact owner-operated VM'):
                M.inspect()
            run.assert_not_called()
