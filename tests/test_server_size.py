"""The settings a customer's own server gets for its size: which row, and that ERP and PostgreSQL fit each other."""
import importlib.util
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


server_size = load('jakh_server_size_under_test', 'deploy/release/server_size.py')
launcher = load('jakh_customer_launcher_for_size', 'deploy/release/customer_launcher.py')
release = load('jakh_release_for_size', 'deploy/release/release.py')
GIB = 1024 * 1024   # in kB, as /proc/meminfo counts
# What the ERP can hold open. A worker answers one request at a time and was never seen with more than a few;
# the notifications process serves every open browser and may fill its whole pool (the engine's 64).
WORKER_CONNECTIONS, CRON_CONNECTIONS, EVENTED_POOL = 8, 8, 64
# Kept for PostgreSQL's own superuser slots, the nightly backup, and an operator's checks during the day.
SPARE_CONNECTIONS = 20


def kib(value):
    number, unit = re.fullmatch(r'(\d+)(MB|GB)', value).groups()
    return int(number) * (GIB if unit == 'GB' else 1024)


class ServerSize(unittest.TestCase):
    def name(self, cpus, memory_kib):
        size = server_size.for_server(cpus, memory_kib)
        return size and size['name']

    def test_a_server_gets_the_largest_row_it_has_both_cpus_and_memory_for(self):
        # A machine sold as 8 or 16 GB reports a few hundred MB less.
        self.assertEqual(self.name(2, 8 * GIB - 300 * 1024), '2 vCPU / 8 GB')
        self.assertEqual(self.name(4, 16 * GIB - 400 * 1024), '4 vCPU / 16 GB')
        self.assertEqual(self.name(8, 32 * GIB), '4 vCPU / 16 GB', 'larger than the table: the largest measured row')
        self.assertEqual(self.name(4, 8 * GIB), '2 vCPU / 8 GB', 'more CPUs do not make room in memory')
        self.assertEqual(self.name(2, 16 * GIB), '2 vCPU / 8 GB', 'more memory does not add CPUs')

    def test_a_server_below_the_smallest_row_gets_none(self):
        self.assertIsNone(self.name(2, 4 * GIB))
        self.assertIsNone(self.name(1, 8 * GIB))

    def test_rows_grow_and_the_launcher_accepts_their_workers(self):
        for smaller, larger in zip(server_size.SIZES, server_size.SIZES[1:]):
            for key in ('cpus', 'memory_gib', 'workers'):
                self.assertLess(smaller[key], larger[key], key)
            self.assertEqual(smaller['postgres'].keys(), larger['postgres'].keys())
        for size in server_size.SIZES:
            self.assertIn(size['workers'], launcher.WORKER_CHOICES)
        # 2 to 4 are jakh.net's (demo_release.py accepts those); nothing else is allowed without a measured row.
        self.assertEqual(set(launcher.WORKER_CHOICES), {0, 2, 3, 4, *(size['workers'] for size in server_size.SIZES)})

    def test_the_erps_connections_fit_postgresql_with_room_to_spare(self):
        for size in server_size.SIZES:
            with self.subTest(size=size['name']):
                most = size['workers'] * WORKER_CONNECTIONS + CRON_CONNECTIONS + EVENTED_POOL
                self.assertLessEqual(most + SPARE_CONNECTIONS, int(size['postgres']['max_connections']))

    def test_postgresql_memory_leaves_the_erp_its_share(self):
        for size in server_size.SIZES:
            with self.subTest(size=size['name']):
                memory, postgres = size['memory_gib'] * GIB, size['postgres']
                self.assertLessEqual(kib(postgres['shared_buffers']), memory // 4, "PostgreSQL's documented starting point")
                self.assertLessEqual(kib(postgres['effective_cache_size']), memory // 2)
                self.assertLessEqual(3 * kib(postgres['autovacuum_work_mem']), memory // 16, 'its three autovacuum workers')

    def test_the_sizes_page_and_the_runbook_state_the_settings_in_use(self):
        page = (ROOT / 'deploy/CUSTOMER-SERVER-SIZES.md').read_text()
        for size in server_size.SIZES:
            postgres = size['postgres']
            self.assertRegex(page, r'\| %s \(`e2-standard-%d`\) \| %d \| %s \| %s \|\n' % (
                re.escape(size['name']), size['cpus'], size['workers'], postgres['shared_buffers'].replace('GB', ' GB'),
                postgres['max_connections']))
        runbook = ' '.join((ROOT / 'deploy/CUSTOMER-SERVER-RUNBOOK.md').read_text().split())
        start = next(size for size in server_size.SIZES if size['name'] == '4 vCPU / 16 GB')
        self.assertIn('starting size, 4 vCPU / 16 GB, that is %d ERP workers, %s of PostgreSQL memory (`shared_buffers`) and %s database '
                      'connections' % (start['workers'], start['postgres']['shared_buffers'].replace('GB', ' GB'),
                                       start['postgres']['max_connections']), runbook)

    def test_jakh_nets_own_server_keeps_its_launcher_and_worker_count(self):
        promoted = (ROOT / 'deploy/release/promoted_launcher.py').read_text()
        self.assertEqual(release.WORKERS, 3)
        self.assertIn('WORKER_CHOICES=(0,2,3,4)', promoted)
        self.assertNotIn('server_size', promoted + (ROOT / 'deploy/release/demo_release.py').read_text())


if __name__ == '__main__':
    unittest.main()
