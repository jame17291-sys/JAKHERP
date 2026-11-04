"""The operator inventory identifies one demo and refuses unknown hosts/scopes."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('observed_demo_inventory_test', ROOT / 'deploy/release/observed_demo_inventory.py')
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class ObservedInventory(unittest.TestCase):
    def test_wrong_host_cannot_reach_docker_or_database(self):
        with patch.object(M.socket, 'gethostname', return_value='another-server'), patch.object(M, 'run') as run:
            with self.assertRaisesRegex(RuntimeError, 'Wrong host'):
                M.collect()
            run.assert_not_called()

    def test_only_one_running_alias_and_matching_data_volume_is_accepted(self):
        record = {'app_network': 'private', 'app_alias': 'app', 'data_volume': 'retained-data'}
        row = {'running': True, 'networks': {'private': {'aliases': ['app']}}, 'mounts': [{'Name': 'retained-data'}]}
        self.assertIs(M.select_demo([row], record), row)
        for rows in ([], [row, row], [{**row, 'running': False}], [{**row, 'mounts': [{'Name': 'other-data'}]}]):
            with self.assertRaises(RuntimeError):
                M.select_demo(rows, record)

    def test_inspection_excludes_environment_and_arbitrary_labels(self):
        self.assertNotIn('.Config.Env', M.INSPECT)
        self.assertNotIn('{{json .Config}}', M.INSPECT)
        self.assertNotIn('{{json .Config.Labels}}', M.INSPECT)
        self.assertIn('.Mounts', M.INSPECT)
