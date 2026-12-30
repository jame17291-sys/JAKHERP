"""The measuring tool behind server_size.py: only the synthetic system, and figures counted as described."""
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


measure = load('jakh_measure_server_size', 'scripts/measure_server_size.py')
records = load('jakh_records_for_sizing', 'deploy/release/tenant_records.py')
server_size = load('jakh_server_size_for_sizing', 'deploy/release/server_size.py')


class MeasureServerSize(unittest.TestCase):
    def test_the_synthetic_record_is_valid_and_not_in_the_repository(self):
        self.assertFalse((ROOT / 'deploy/tenants/sizing.json').exists())
        with tempfile.TemporaryDirectory(prefix='jakh-sizing-') as folder:
            for path in (ROOT / 'deploy/tenants').glob('*.json'):
                shutil.copy(path, folder)
            (Path(folder) / 'sizing.json').write_text(json.dumps(measure.record()))
            loaded = records.load_all(Path(folder))
        mine = next(record for record in loaded if record['name'] == 'sizing')
        self.assertEqual([record['name'] for record in loaded if record['host'] == mine['host']], ['sizing'], 'alone on its server')
        self.assertTrue(mine['hostname'].endswith('.test') and mine['owner_login'].endswith('.test'))

    def test_every_row_of_the_table_can_be_measured_by_name(self):
        tenant = SimpleNamespace(server_size=server_size)
        self.assertIsNone(measure.settings_of(tenant, 'default'))
        for row in server_size.SIZES:
            self.assertIs(measure.settings_of(tenant, '%dx%d' % (row['cpus'], row['memory_gib'])), row)
        with self.assertRaises(SystemExit):
            measure.settings_of(tenant, '64x256')
        workflow = (ROOT / '.github/workflows/server-size.yml').read_text()
        for size, line in re.findall(r'- size: (\S+)\n(?:.*\n)*?\s+configurations: (.*)', workflow):
            row = measure.settings_of(tenant, size)
            self.assertIn('%d:%s' % (row['workers'], size), line.split(), 'the chosen worker count is one of those measured')

    def test_the_launchers_worker_choices_can_be_widened_for_measuring(self):
        text = (ROOT / 'deploy/release/customer_launcher.py').read_text()
        self.assertEqual(len(re.findall(r'(?m)^WORKER_CHOICES=.*$', text)), 1)

    def test_only_actions_inside_the_window_count_and_failures_are_kept(self):
        def works(_client, _pick, _ids):
            measure.time.sleep(0.01)

        def fails(_client, _pick, _ids):
            measure.time.sleep(0.01)
            raise measure.Failed('no such field')
        with mock.patch.object(measure, 'ACTIONS', ((works, 1), (fails, 1))):
            result = measure.drive([None], {}, threads=2, seconds=0.5, think=0, seed=1, warm=0.2)
        self.assertGreater(result['actions'], 10)
        self.assertLess(result['actions_per_s'], 2 / 0.01 + 1)
        self.assertGreaterEqual(result['p95_ms'], 10)
        self.assertEqual(list(result['failures']), ['fails: no such field'])

    def test_slow_users_go_on_until_the_load_ends_and_their_failures_are_kept(self):
        done = []

        def slow(value):
            measure.time.sleep(0.01)
            done.append(value)
            if len(done) > 3:
                raise measure.Failed('refused')
        user = measure.Again(0, slow, 'export')
        self.assertEqual(measure.during([user], lambda: measure.time.sleep(0.3) or 'loaded'), 'loaded')
        self.assertFalse(user.is_alive())
        self.assertEqual((len(user.times), user.failed, set(done)), (3, 'refused', {'export'}))

    def test_the_table_shows_the_median_of_the_rounds_and_every_failure(self):
        def phase(rate, connections, failures):
            return {'actions_per_s': rate, 'p50_ms': 50, 'p95_ms': 200, 'memory_mb': {'app': 1500, 'db': 900},
                    'connections_max': connections, 'failures': failures}
        rounds = [{'configuration': '8:4x16', 'pace': phase(10, 20, {}), 'exports': phase(9, 21, {}),
                   'capacity': phase(40, 30, {'home: x': 2})},
                  {'configuration': '8:4x16', 'pace': phase(12, 25, {}), 'exports': phase(9, 21, {}),
                   'capacity': phase(44, 22, {})}]
        self.assertEqual(measure.table({'rounds': rounds}).splitlines()[-1],
                         '| 8:4x16 | 11.0 | 50.0 / 200.0 | 50.0 / 200.0 | 42.0 | 200.0 | 1500.0 / 900.0 | 30 | 2 |')
        self.assertEqual(measure.percentile([5, 1, 3, 2, 4], 0.5), 3)
        self.assertIsNone(measure.percentile([], 0.5))


if __name__ == '__main__':
    unittest.main()
