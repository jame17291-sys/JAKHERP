"""P6 EPPM response validation and reviewable XML without an Oracle connection."""
import io
import json
from email.message import Message
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import p6_schedule_snapshot as snapshot

BASE = 'https://planner.example.invalid/p6ws/restapi'
TOKEN = 'synthetic-token-for-offline-test-only'
PROJECT = {'ObjectId': 7, 'Id': 'QA-PROJECT', 'DataDate': '2026-11-20T08:00:00', 'LastUpdateDate': '2026-11-20T09:00:00'}
WBS = {'ObjectId': 101, 'ProjectObjectId': 7, 'ParentObjectId': 7, 'Code': 'WBS-1', 'Name': 'Substructure'}
FIRST = {'ObjectId': 1, 'ProjectObjectId': 7, 'WBSObjectId': 101, 'Id': 'A001', 'Name': 'Excavation & backfill',
         'Type': 'Task Dependent', 'Status': 'In Progress', 'PercentComplete': 0.5, 'PlannedDuration': 8,
         'StartDate': '2026-11-20T08:00:00+04:00', 'TotalFloat': -8}
SECOND = {**FIRST, 'ObjectId': 2, 'Id': 'A002', 'Name': 'Pour concrete', 'PercentComplete': 50}
LINK = {'ObjectId': 301, 'PredecessorProjectObjectId': 7, 'PredecessorActivityObjectId': 1,
        'SuccessorProjectObjectId': 7, 'SuccessorActivityObjectId': 2, 'Type': 'Finish to Start', 'Lag': 8}


class JsonResponse(io.BytesIO):
    def __init__(self, value):
        super().__init__(json.dumps(value).encode())
        self.status = 200
        self.headers = Message()
        self.headers['Content-Type'] = 'application/json'


class P6Snapshot(unittest.TestCase):
    def test_xml_preserves_scope_percent_scale_dates_and_links(self):
        document = ET.fromstring(snapshot.build_snapshot(PROJECT, [WBS], [SECOND, FIRST], [LINK]))
        project = document.find('Project')
        self.assertEqual(project.findtext('DataDate'), PROJECT['DataDate'])
        self.assertEqual(project.findtext('WBS/Code'), 'WBS-1')
        self.assertEqual([row.findtext('PercentComplete') for row in project.findall('Activity')], ['0.005', '0.5'])
        self.assertEqual(project.findtext('Activity/Name'), 'Excavation & backfill')
        self.assertEqual(project.findtext('Activity/StartDate'), FIRST['StartDate'])
        self.assertEqual(project.findtext('Relationship/Type'), 'Finish to Start')

    def test_rejects_mixed_projects_missing_hierarchy_and_nonfinite_values(self):
        for wbs, first, link, reason in (
            (WBS, {**FIRST, 'ProjectObjectId': 99}, LINK, 'different project'),
            ({**WBS, 'ParentObjectId': 99}, FIRST, LINK, 'missing a parent'),
            ({**WBS, 'ParentObjectId': 101}, FIRST, LINK, 'cyclic'),
            (WBS, {**FIRST, 'PercentComplete': float('inf')}, LINK, 'PercentComplete'),
            (WBS, FIRST, {**LINK, 'PredecessorProjectObjectId': 99}, 'cross-project'),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                snapshot.build_snapshot(PROJECT, [wbs], [first, SECOND], [link])

    def test_reads_only_expected_project_and_rechecks_its_revision(self):
        opener = Mock()
        opener.open.side_effect = [JsonResponse(rows) for rows in ([PROJECT], [WBS], [FIRST, SECOND], [LINK], [PROJECT])]
        with unittest.mock.patch.object(snapshot, 'build_opener', return_value=opener):
            self.assertIn(b'<APIBusinessObjects>', snapshot.fetch_snapshot(BASE, TOKEN, 7, PROJECT['Id'], (1, 2, 1)))
        filters = []
        for call in opener.open.call_args_list:
            request = call.args[0]
            self.assertEqual(request.get_method(), 'GET')
            self.assertEqual(request.get_header('Authorization'), 'Bearer ' + TOKEN)
            filters.append(parse_qs(urlsplit(request.full_url).query)['Filter'][0])
        self.assertEqual(filters, ['ObjectId:eq:7', 'ProjectObjectId:eq:7', 'ProjectObjectId:eq:7',
                                   'SuccessorProjectObjectId:eq:7', 'ObjectId:eq:7'])

    def test_partial_or_changed_snapshot_fails(self):
        cases = (
            ((1, 3, 1), None, 'counts differ'),
            ((1, 2, 1), {**PROJECT, 'LastUpdateDate': '2026-11-21'}, 'project changed'),
        )
        for counts, revision, reason in cases:
            payloads = ([PROJECT], [WBS], [FIRST, SECOND], [LINK], [revision])
            opener = Mock()
            opener.open.side_effect = [JsonResponse(rows) for rows in payloads]
            with self.subTest(reason=reason), unittest.mock.patch.object(snapshot, 'build_opener', return_value=opener):
                with self.assertRaisesRegex(ValueError, reason):
                    snapshot.fetch_snapshot(BASE, TOKEN, 7, PROJECT['Id'], counts)

    def test_refuses_insecure_url_and_sanitizes_redirect_error(self):
        for url in (BASE.replace('https:', 'http:'), BASE + '?other=1', BASE.replace('planner', 'user@planner')):
            with self.assertRaisesRegex(ValueError, 'HTTPS'):
                snapshot.fetch_snapshot(url, TOKEN, 7, PROJECT['Id'], (1, 2, 1))
        opener = Mock()
        opener.open.side_effect = HTTPError(BASE, 302, 'private provider detail', {}, io.BytesIO())
        with self.assertRaisesRegex(ValueError, '^P6 project returned HTTP 302$'):
            snapshot.read_resource(BASE, TOKEN, opener, 'project', snapshot.PROJECT_FIELDS, 'ObjectId:eq:7')
        self.assertIsNone(snapshot.NoRedirect().redirect_request(None, None, 302, '', {}, 'https://other.example.invalid'))
