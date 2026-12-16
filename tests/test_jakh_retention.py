"""The weekly retention rule (deploy/cleanup/jakh_retention.py): decisions on a synthetic copy of the 9 December
2026 server layout. Nothing here touches a server."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/cleanup'))

import jakh_retention as rule  # noqa: E402

NOW = 1_796_828_400  # 9 December 2026, 13:00 UTC
DAY = rule.DAY
LIVE = 'jakh-demo-r47-workspace-order-live'


def folder(kind, path, days):
    name = Path(path).name
    match = rule.DATED.match(name)
    c = {'kind': kind, 'key': path, 'name': name, 'time': NOW - days * DAY}
    if match:
        c.update(group=match['release'], order=match['date'] + match['suffix'])
    return c


def app(name, days):
    return {'kind': 'app', 'key': name, 'name': name, 'time': NOW - days * DAY}


def layout():
    return [
        folder('release', '/var/lib/jakh-workspace-order-20261208', 0.1),
        folder('release', '/var/lib/jakh-checked-fixes-20261202', 7),
        folder('release', '/var/lib/jakh-learning-library-20261118', 21),
        folder('package', '/opt/jakh-workspace-order-20261208', 1.2),
        folder('package', '/opt/jakh-workspace-order-20261209', 1.1),
        folder('package', '/opt/jakh-workspace-order-20261209b', 0.1),
        folder('package', '/opt/jakh-checked-fixes-20261202', 7),
        folder('package', '/opt/jakh-native-pdf-20261201', 8),
        folder('package', '/opt/jakh-designer-renderer-20261125', 14.5),
        folder('package', '/opt/jakh-onboarding-20261127', 12),
        folder('golden', '/var/lib/jakh-demo-reset/golden/workspace-order-2026-12-09T123700Z', 0.1),
        folder('golden', '/var/lib/jakh-demo-reset/golden/checked-fixes-2026-12-02T113007Z', 7),
        folder('golden', '/var/lib/jakh-demo-reset/golden/native-pdf-2026-12-02T055747Z', 7.3),
        folder('golden', '/var/lib/jakh-demo-reset/golden/2026-11-17T133621Z', 22),
        folder('pre-release', '/var/lib/jakh-demo-reset/pre-release', 12),
        app('jakh-demo-r47-checked-fixes-live', 0),
        app('jakh-demo-r47-native-pdf-live', 7),
        app('jakh-demo-r43-live', 22),
    ]


def decide(candidates=None, names=None, live=LIVE, now=NOW):
    return rule.decide(candidates or layout(), live, 'workspace-order-2026-12-09T123700Z', names or {}, now)


class RetentionRule(unittest.TestCase):
    def test_old_pointer_and_newest_two_are_kept_regardless_of_name(self):
        root = '/var/lib/jakh-demo-reset/golden/'
        copies = [folder('golden', root + name, age) for name, age in (
            ('2026-10-01T000000Z', 69), ('z-old-2026-10-02T000000Z', 68),
            ('b-second-2026-11-22T000000Z', 17), ('a-latest-2026-11-23T000000Z', 16))]
        out = rule.decide(copies, LIVE, copies[0]['name'], {}, NOW)
        self.assertEqual([out[c['key']][0] for c in copies], ['keep', 'go', 'keep', 'keep'])

    def going(self, out):
        return sorted(key for key, (verdict, _) in out.items() if verdict == 'go')

    def test_today(self):
        names = {'/opt/jakh-designer-renderer-20261125': ['/opt/jakh-workspace-order-20261209b/erp-rollout.py'],
                 'jakh-demo-r47-checked-fixes-live': ['/opt/jakh-workspace-order-20261209b/erp-rollout.py']}
        out = decide(names=names)
        self.assertEqual(self.going(out), [
            '/opt/jakh-workspace-order-20261208',  # superseded attempts of the live release
            '/opt/jakh-workspace-order-20261209',
            '/var/lib/jakh-demo-reset/golden/2026-11-17T133621Z',
            '/var/lib/jakh-demo-reset/golden/native-pdf-2026-12-02T055747Z',
            '/var/lib/jakh-learning-library-20261118',
            'jakh-demo-r43-live',
        ])
        self.assertIn('live release', out['/var/lib/jakh-workspace-order-20261208'][1])
        self.assertIn('rollback step', out['/opt/jakh-workspace-order-20261209b'][1])
        self.assertIn('named by /opt/jakh-workspace-order-20261209b', out['/opt/jakh-designer-renderer-20261125'][1])
        self.assertIn('golden.json', out['/var/lib/jakh-demo-reset/golden/workspace-order-2026-12-09T123700Z'][1])
        self.assertEqual(out['jakh-demo-r47-checked-fixes-live'][0], 'keep')
        self.assertIn('goes after 14 days', out['/var/lib/jakh-checked-fixes-20261202'][1])

    def test_a_week_later_the_previous_release_goes(self):
        out = decide(now=NOW + 8 * DAY)
        for key in ('/var/lib/jakh-checked-fixes-20261202', '/opt/jakh-checked-fixes-20261202',
                    '/opt/jakh-native-pdf-20261201', 'jakh-demo-r47-native-pdf-live'):
            self.assertEqual(out[key][0], 'go', key)
        self.assertEqual(out['jakh-demo-r47-checked-fixes-live'][0], 'keep')  # most recently stopped: rollback
        self.assertEqual(out['/var/lib/jakh-workspace-order-20261208'][0], 'keep')

    def test_named_by_a_kept_file_or_container_stays_and_chains(self):
        names = {'/var/lib/jakh-learning-library-20261118': ['/etc/systemd/system/jakh-learning.timer'],
                 '/opt/jakh-onboarding-20261127': ['/opt/jakh-designer-renderer-20261125/rollout.py'],
                 '/opt/jakh-designer-renderer-20261125': ['/opt/jakh-workspace-order-20261209b/erp-rollout.py'],
                 'jakh-demo-r43-live': ['container:jakh-public-gateway-1']}
        out = decide(names=names, now=NOW + 3 * DAY)
        self.assertIn('jakh-learning.timer', out['/var/lib/jakh-learning-library-20261118'][1])
        self.assertEqual(out['/opt/jakh-onboarding-20261127'][0], 'keep')  # via the kept designer-renderer
        self.assertEqual(out['jakh-demo-r43-live'][0], 'keep')

    def test_named_only_by_what_goes_does_not_keep(self):
        names = {'/var/lib/jakh-demo-reset/golden/2026-11-17T133621Z':
                 ['/var/lib/jakh-learning-library-20261118/prepared.json', 'container:jakh-demo-r43-live']}
        out = decide(names=names)
        self.assertEqual(out['/var/lib/jakh-demo-reset/golden/2026-11-17T133621Z'][0], 'go')

    def test_mounted_by_a_kept_app_stays_by_a_going_app_goes(self):
        out = decide(names={'/var/lib/jakh-learning-library-20261118': ['mount:jakh-demo-r47-checked-fixes-live']})
        self.assertEqual(out['/var/lib/jakh-learning-library-20261118'],
                         ('keep', 'mounted by jakh-demo-r47-checked-fixes-live'))
        out = decide(names={'/var/lib/jakh-learning-library-20261118': ['mount:jakh-demo-r43-live']})
        self.assertEqual(out['/var/lib/jakh-learning-library-20261118'][0], 'go')
        out = decide(names={'/var/lib/jakh-checked-fixes-20261202': ['mount:jakh-demo-r47-native-pdf-live']},
                     now=NOW + 8 * DAY)
        self.assertEqual(out['/var/lib/jakh-checked-fixes-20261202'][0], 'go')

    def test_documentation_and_source_copies_name_nothing(self):
        for where in ('/srv/jakh-releases/ops-update-8e1d/source/deploy/cleanup/server_cleanup_20261202.sh',
                      '/opt/jakh-x-20261125/README.md', '/opt/jakh-x-20261125/transport.patch',
                      '/var/lib/jakh-demo-reset/runs/a.log', '/opt/jakh-x/handover/y.py'):
            self.assertTrue(rule.DOCS.search(where), where)
        for where in ('/opt/jakh-workspace-order-20261209b/erp-rollout.py', '/etc/systemd/system/jakh.timer',
                      '/var/lib/jakh-workspace-order-20261208/prepared.json'):
            self.assertFalse(rule.DOCS.search(where), where)

    def test_unknown_live_app_judges_no_release_or_package_folder(self):
        out = decide(live='jakh-demo-r48-something-live', now=NOW + 60 * DAY)
        for c in layout():
            if c['kind'] in ('release', 'package'):
                self.assertEqual(out[c['key']][0], 'keep', c['key'])

    def test_dated_name_pattern(self):
        self.assertEqual(rule.DATED.match('jakh-workspace-order-20261209b')['release'], 'workspace-order')
        self.assertIsNone(rule.DATED.match('jakh-demo-reset'))
        self.assertIsNone(rule.DATED.match('jakh-runtime'))
        self.assertIn('jakh-r47-live-20261123', rule.NEVER)


if __name__ == '__main__':
    unittest.main()
