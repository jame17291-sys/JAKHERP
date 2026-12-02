"""Ordering and failure checks for the combined R45 data rehearsal."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'deploy/release'))
import r45_demo_plan as plan

APPLIED = {'mail_queued': False, 'invitations_sent': False, 'accounting_and_project_facts_unchanged': True}
VERIFIED = {'read_only_transaction': True, 'new_rows_created': 0, 'dashboards_without_figures': 0}
VERSIONS = {'jakh_core': '20.0.2.34.0'}


class R45DemoPlan(unittest.TestCase):
    def test_all_new_phases_are_applied_verified_and_rechecked_with_inherited_phases(self):
        calls = []

        def shell(code, marker):
            self.assertEqual(marker, plan.RESULT_MARKER)
            self.assertIn('with offline_only():', code)
            self.assertIn('env.cr.rollback()', code)
            self.assertIn('The copy is missing an inherited R43 or R44 demo phase', code)
            compile(code, 'erp-shell', 'exec')
            name = next(phase for phase in plan.R45_PHASES + plan.INHERITED_PHASES
                        if f'module = importlib.import_module({phase!r})' in code)
            apply = 'module.run(normal, commit=True)' in code
            calls.append((name, apply))
            return APPLIED if apply else VERIFIED

        receipt = plan.rehearsal(shell, '/candidate/scripts', VERSIONS)
        self.assertEqual(calls[:12], [(name, apply) for name in plan.R45_PHASES for apply in (True, False)])
        self.assertEqual(calls[12:], [(name, False) for name in plan.INHERITED_PHASES + plan.R45_PHASES])
        self.assertEqual(tuple(receipt['r45_phases']), plan.R45_PHASES)

    def test_first_failed_verification_stops_before_next_write(self):
        calls = []

        def shell(code, _marker):
            calls.append(code)
            return APPLIED if len(calls) == 1 else {**VERIFIED, 'new_rows_created': 1}

        with self.assertRaisesRegex(RuntimeError, 'demo_r45_partners'):
            plan.rehearsal(shell, '/candidate/scripts', VERSIONS)
        self.assertEqual(len(calls), 2)

    def test_rejects_applying_an_inherited_phase(self):
        with self.assertRaisesRegex(ValueError, 'Unknown'):
            plan.phase_code('/candidate/scripts', plan.INHERITED_PHASES[0], apply=True, expected_versions=VERSIONS)
