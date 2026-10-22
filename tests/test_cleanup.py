"""VM clean-up: protected objects are never planned, and removal needs the reviewed plan and a full archive."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cleanup = load('jakh_cleanup', 'deploy/cleanup/cleanup.py')
inventory = load('jakh_inventory', 'deploy/cleanup/inventory.py')


def container(name, image, volumes=(), running=False):
    return {'Name': '/' + name, 'Image': image, 'State': {'Running': running},
            'Mounts': [{'Type': 'volume', 'Name': volume} for volume in volumes]}


LIVE = [container('jakh-maintenance-r4-live', 'sha256:r4', ['jakh-access-presets-r1-a4-working-data'], True),
        container('jakh-maintenance-r3-live', 'sha256:r3'),
        container('jakh-access-presets-r1-a4-working-db', 'sha256:pg', ['live-pg'], True),
        container('jakh-public-website-1', 'sha256:web', running=True),
        container('jakh-public-gateway-1', 'sha256:nginx', running=True)]
OLD = [container('deploy-db-1', 'sha256:pg', ['deploy_database'], True),
       container('jakh-login-r4-rehearsal-a2-db', 'sha256:old', ['jakh-login-r4-rehearsal-a2-pg', 'live-pg'])]
VOLUMES = [{'Name': name, 'Mountpoint': '/v/' + name} for name in
           ('jakh-access-presets-r1-a4-working-data', 'live-pg', 'deploy_database', 'jakh-login-r4-rehearsal-a2-pg', 'loose')]
IMAGES = [{'Id': image} for image in ('sha256:r4', 'sha256:r3', 'sha256:pg', 'sha256:web', 'sha256:nginx', 'sha256:old', 'sha256:unused')]


class Cleanup(unittest.TestCase):
    def test_both_scripts_protect_the_same_live_and_rollback_objects(self):
        self.assertEqual(cleanup.PROTECTED_CONTAINERS, inventory.PROTECTED_CONTAINERS)
        self.assertEqual(cleanup.PROTECTED_VOLUMES, inventory.PROTECTED_VOLUMES)

    def test_plan_keeps_everything_the_live_and_rollback_containers_use(self):
        plan, mounts = cleanup.classify(LIVE + OLD, VOLUMES, IMAGES)
        self.assertEqual(plan['containers'], ['deploy-db-1', 'jakh-login-r4-rehearsal-a2-db'])
        # live-pg is also mounted by an old container, but the live database uses it: kept.
        self.assertEqual(plan['volumes'], ['deploy_database', 'jakh-login-r4-rehearsal-a2-pg', 'loose'])
        self.assertEqual(plan['images'], ['sha256:old', 'sha256:unused'])
        self.assertEqual(mounts['loose'], '/v/loose')
        self.assertEqual(plan['sha256'], cleanup.classify(list(reversed(LIVE + OLD)), VOLUMES, IMAGES)[0]['sha256'])

    def test_plan_refuses_when_a_live_service_is_missing(self):
        with self.assertRaises(cleanup.Stop):
            cleanup.classify(LIVE[1:] + OLD, VOLUMES, IMAGES)

    def test_remove_needs_the_reviewed_plan_and_a_complete_archive(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(cleanup, 'STATE', Path(folder)), \
                mock.patch.object(cleanup, 'collect', return_value=(LIVE + OLD, VOLUMES, IMAGES)), \
                mock.patch.object(cleanup, 'run') as run:
            plan, _ = cleanup.classify(LIVE + OLD, VOLUMES, IMAGES)
            cleanup.save('plan', plan)
            with self.assertRaises(cleanup.Stop):
                cleanup.stage_remove(mock.Mock(plan=plan['sha256']))  # no archive yet
            cleanup.save('archive', {'plan_sha256': plan['sha256'], 'complete': True,
                                     'volumes': {name: {'bytes': 1} for name in plan['volumes'][:-1]}})
            with self.assertRaises(cleanup.Stop):
                cleanup.stage_remove(mock.Mock(plan=plan['sha256']))  # one volume not archived
            cleanup.save('archive', {'plan_sha256': plan['sha256'], 'complete': True,
                                     'volumes': {name: {'bytes': 1} for name in plan['volumes']}})
            with self.assertRaises(cleanup.Stop):
                cleanup.stage_remove(mock.Mock(plan='0' * 64))  # not the reviewed plan
            run.assert_not_called()
            run.return_value = ''
            with mock.patch('builtins.print'):
                cleanup.stage_remove(mock.Mock(plan=plan['sha256']))
            removed = [call.args[-1] for call in run.call_args_list if call.args[1] == 'rm' or call.args[1:3] == ('volume', 'rm')]
            self.assertEqual(removed, plan['containers'] + plan['volumes'])
            self.assertFalse({'jakh-maintenance-r4-live', 'live-pg', 'jakh-access-presets-r1-a4-working-data'}
                             & {call.args[-1] for call in run.call_args_list})


if __name__ == '__main__':
    unittest.main()
