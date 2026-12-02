"""Quarterly selection and canary gating for 15 synthetic customers."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'deploy/release'))
import fleet_release_plan as fleet

NOW = datetime(2026, 11, 20, 13, tzinfo=timezone.utc)
OLD = 'sha256:' + 'a' * 64
SELECTED = 'sha256:' + 'b' * 64


class FleetReleasePlan(unittest.TestCase):
    def setUp(self):
        self.targets = [{'tenant': f'client-{number:02}', 'release': 'r45', 'image_id': SELECTED,
                         'wave': 1 if number == 1 else 2 if number <= 4 else 3}
                        for number in range(1, 16)]
        self.observations = [{'tenant': row['tenant'], 'observed_at': NOW.isoformat(), 'release': 'r44',
                              'recorded_image_id': OLD, 'running_image_id': OLD, 'services_running': True}
                             for row in self.targets]

    def plan(self):
        return fleet.build_plan({'campaign': '2026-q4', 'targets': self.targets}, self.observations,
                                now=NOW, max_age_seconds=3600)

    def mark_current(self, index):
        self.observations[index].update(release='r45', recorded_image_id=SELECTED, running_image_id=SELECTED)

    def test_one_then_three_then_eleven_require_readback(self):
        self.assertEqual(self.plan()['next_wave'], 1)
        self.assertTrue(self.plan()['next_wave_can_start_rehearsals'])
        self.mark_current(0)
        self.assertEqual(self.plan()['next_wave'], 2)
        self.mark_current(1)
        self.mark_current(2)
        self.assertEqual(self.plan()['next_wave'], 2)
        self.mark_current(3)
        self.assertEqual(self.plan()['next_wave'], 3)
        for index in range(4, 15):
            self.mark_current(index)
        self.assertIsNone(self.plan()['next_wave'])

    def test_same_release_with_wrong_image_stops_the_wave(self):
        self.observations[0].update(release='r45')
        plan = self.plan()
        self.assertEqual(plan['targets'][0]['status'], 'release_or_image_disagrees')
        self.assertFalse(plan['next_wave_can_start_rehearsals'])

    def test_unavailable_stale_and_unobserved_customers_stay_visible(self):
        self.observations[0]['services_running'] = False
        self.observations[1]['observed_at'] = (NOW - timedelta(hours=2)).isoformat()
        self.observations.pop(2)
        self.assertEqual([row['status'] for row in self.plan()['targets'][:3]],
                         ['services_unavailable', 'stale_observation', 'no_observation'])
        self.assertFalse(self.plan()['next_wave_can_start_rehearsals'])

    def test_duplicate_tenants_and_nonconsecutive_waves_are_rejected(self):
        self.targets[1]['wave'] = 4
        self.targets[2]['wave'] = self.targets[3]['wave'] = 4
        with self.assertRaisesRegex(ValueError, 'consecutive'):
            self.plan()
        self.targets.append(self.targets[0])
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            self.plan()

    def test_host_target_switches_waves_only_after_confirmed_readback(self):
        issued = fleet.select_host_target(self.plan(), 'client-01')
        self.assertEqual(issued, {'campaign': '2026-q4', **self.targets[0]})
        with self.assertRaisesRegex(ValueError, 'not eligible'):
            fleet.select_host_target(self.plan(), 'client-02')
        self.mark_current(0)
        self.assertEqual(fleet.select_host_target(self.plan(), 'client-02')['wave'], 2)
        self.observations[3]['services_running'] = False
        with self.assertRaisesRegex(ValueError, 'not eligible'):
            fleet.select_host_target(self.plan(), 'client-02')

    def test_cli_collects_host_observations_and_emits_only_the_selected_tenant(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selection, pilot, other, ticket = (root / name for name in ('selection', 'pilot', 'others', 'target'))
            selection.write_text(json.dumps({'campaign': '2026-q4', 'targets': self.targets}))
            for observation in self.observations:
                observation['observed_at'] = datetime.now(timezone.utc).isoformat()
            pilot.write_text(json.dumps(self.observations[0]))
            other.write_text(json.dumps(self.observations[1:]))
            args = ['fleet_release_plan.py', '--selection', str(selection), '--observations', str(pilot),
                    '--observations', str(other), '--max-observation-hours', '1', '--target-for', 'client-01']
            with patch.object(sys, 'argv', args), redirect_stdout(StringIO()) as output:
                fleet.main()
            ticket.write_text(output.getvalue())
            self.assertEqual(fleet.read_selected_target(ticket), {'campaign': '2026-q4', **self.targets[0]})
            self.assertNotIn('client-02', output.getvalue())
