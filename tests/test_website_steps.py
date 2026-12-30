"""Verify the visitor step totals: fixed lines only, Dubai weeks, and no double count across releases."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('website_steps_test', ROOT / 'deploy/release/website_steps.py')
STEPS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STEPS)


def line(stamp, step):
    return '%sZ {"event":"visitor_step","step":"%s"}' % (stamp, step)


LOG = [line('2027-01-03T19:59:59.123456789', 'tour_opened'), line('2027-01-03T20:00:00.5', 'tour_opened'), line('2027-01-04T08:00:00.1', 'form_sent'),
       '2027-01-04T08:00:00.1Z JAKH landing server listening on 0.0.0.0:4173', '2027-01-04T08:00:01.1Z {"event":"chat_daily_limit"}',
       line('2027-01-04T09:00:00.1', 'another_step'), '2027-01-04T09:00:00Z {"event":"visitor_step","step":"form_sent","name":"x"}', 'visitor_step', '']


class WebsiteSteps(unittest.TestCase):
    def test_only_the_fixed_lines_count_on_their_dubai_day(self):
        self.assertEqual(STEPS.count(LOG), {'2027-01-03': {'tour_opened': 1}, '2027-01-04': {'tour_opened': 1, 'form_sent': 1}})

    def test_saving_twice_or_after_a_log_rotation_never_changes_a_total(self):
        first = STEPS.merged({'schema': 1, 'containers': {}}, 'a', STEPS.count(LOG))
        self.assertEqual(STEPS.merged(first, 'a', STEPS.count(LOG)), first)
        self.assertEqual(STEPS.merged(first, 'a', STEPS.count(LOG[2:])), first, 'the higher total stays')
        both = STEPS.merged(first, 'b', {'2027-01-05': {'form_sent': 2}})
        self.assertEqual(STEPS.totals_by_week(both), {'2026-12-28': {'tour_opened': 1}, '2027-01-04': {'tour_opened': 1, 'form_sent': 3}})
        self.assertEqual(STEPS.merged(first, 'c', {}), first, 'a container without steps leaves no trace')

    def test_save_keeps_the_totals_in_a_private_file_and_show_adds_the_running_log(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'website-steps.json'
            with patch.object(STEPS, 'docker', side_effect=['first\n', '\n'.join(LOG)]):
                STEPS.save(path)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with patch.object(STEPS, 'docker', side_effect=['second\n', line('2027-01-05T10:00:00', 'video_played')]):
                weeks = STEPS.totals_by_week(STEPS.current(path))
        self.assertEqual(weeks['2027-01-04'], {'tour_opened': 1, 'form_sent': 1, 'video_played': 1})
        shown = STEPS.table(weeks).splitlines()
        self.assertEqual(shown[0].split('  ')[0], 'Week from')
        self.assertEqual(shown[-1].split(), ['Total', '2', '1', '0', '1'])
        self.assertEqual(STEPS.table({}), 'No visitor steps counted yet.')

    def test_the_command_reads_only_and_never_names_the_server(self):
        script = (ROOT / 'deploy/release/website_steps.sh').read_text()
        self.assertIn("'sudo python3 -B - show'", script)
        self.assertIn('server.env', script)
        self.assertNotRegex(script, r'instance-\d|project-[0-9a-f]{8}|us-central|- save')


if __name__ == '__main__':
    unittest.main()
