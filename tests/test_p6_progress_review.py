"""Verify the P6 review boundary with synthetic HTTP responses."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import p6_progress_review as review
import p6_schedule_snapshot as snapshot
from test_p6_schedule_snapshot import BASE, TOKEN, JsonResponse

LAST_UPDATE = '2026-11-20T09:00:00'
PROJECT = {'ObjectId': 7, 'Id': 'QA-PROJECT', 'ActivityPercentCompleteBasedOnActivitySteps': False,
           'LastUpdateDate': LAST_UPDATE}
ACTIVITY = {'ObjectId': 42, 'Id': 'A42', 'ProjectObjectId': 7, 'Type': 'Task Dependent', 'Status': 'In Progress',
            'PercentCompleteType': 'Physical', 'PhysicalPercentComplete': 25, 'LastUpdateDate': LAST_UPDATE,
            'AutoComputeActuals': False, 'ReviewRequired': False}
CHANGE = {'activity_object_id': 42, 'activity_code': 'A42', 'expected_percent': 25,
          'expected_last_update': LAST_UPDATE, 'reviewed_percent': 40}
PROPOSAL = {'project_object_id': 7, 'project_code': PROJECT['Id'], 'changes': [CHANGE]}


class P6ProgressReview(unittest.TestCase):
    def fetch(self, *responses, **kwargs):
        opener = Mock()
        opener.open.side_effect = [JsonResponse(rows) for rows in responses]
        self.addCleanup(lambda: self.assertTrue(all(call.args[0].get_method() == 'GET'
                                                    for call in opener.open.call_args_list)))
        with patch.object(snapshot, 'build_opener', return_value=opener):
            result = review.fetch_review(BASE, TOKEN, PROPOSAL, **kwargs)
        return result, opener

    def test_previews_only_the_exact_field_and_reads_only_the_assigned_ids(self):
        result, opener = self.fetch([PROJECT], [ACTIVITY], [PROJECT])
        self.assertTrue(result['review_only'])
        self.assertEqual(result['request_preview'],
                         {'method': 'PUT', 'resource': '/activity',
                          'body': [{'ObjectId': 42, 'PhysicalPercentComplete': 40}]})
        filters = [parse_qs(urlsplit(call.args[0].full_url).query)['Filter'][0] for call in opener.open.call_args_list]
        self.assertEqual(filters, ['ObjectId:eq:7', 'ObjectId:eq:42', 'ObjectId:eq:7'])

    def test_project_and_activity_guards_refuse_unsupported_cases(self):
        with self.assertRaisesRegex(ValueError, 'step-based progress'):
            self.fetch([{**PROJECT, 'ActivityPercentCompleteBasedOnActivitySteps': True}])
        for patch_data in ({'Type': 'Start Milestone'}, {'Status': 'Not Started'}, {'PercentCompleteType': 'Units'},
                           {'ReviewRequired': True}, {'AutoComputeActuals': True}):
            with self.subTest(patch_data=patch_data), self.assertRaisesRegex(ValueError, 'started task'):
                self.fetch([PROJECT], [{**ACTIVITY, **patch_data}])
        with self.assertRaisesRegex(ValueError, 'unexpected activity'):
            self.fetch([PROJECT], [{**ACTIVITY, 'ProjectObjectId': 8}])
        with self.assertRaisesRegex(ValueError, 'did not return the reviewed activity'):
            self.fetch([PROJECT], [])

    def test_revision_or_progress_conflict_blocks_the_proposal(self):
        for patch_data in ({'LastUpdateDate': '2026-11-20T10:00:00'}, {'PhysicalPercentComplete': 28}):
            with self.subTest(patch_data=patch_data), self.assertRaisesRegex(ValueError, 'activity changed'):
                self.fetch([PROJECT], [{**ACTIVITY, **patch_data}])
        with self.assertRaisesRegex(ValueError, 'project changed'):
            self.fetch([PROJECT], [ACTIVITY], [{**PROJECT, 'LastUpdateDate': '2026-11-20T10:00:00'}])

    def test_readback_requires_the_reviewed_value(self):
        applied = {**ACTIVITY, 'PhysicalPercentComplete': 40, 'LastUpdateDate': '2026-11-20T10:00:00'}
        result, _opener = self.fetch([PROJECT], [applied], [PROJECT], verify=True)
        self.assertTrue(result['readback_verified'])
        self.assertEqual(result['activities'][0]['physical_percent'], 40)
        with self.assertRaisesRegex(ValueError, 'readback does not match'):
            self.fetch([PROJECT], [ACTIVITY], verify=True)

    def test_duplicate_decreasing_and_completion_updates_are_refused_before_connection(self):
        with self.assertRaisesRegex(ValueError, 'only once'), patch.object(snapshot, 'build_opener') as opener:
            review.fetch_review(BASE, TOKEN, {**PROPOSAL, 'changes': [CHANGE, CHANGE]})
        opener.assert_not_called()
        for value in (0, 20, 100, float('nan')):
            with self.subTest(value=value), self.assertRaises(ValueError):
                review.validate_proposal({**PROPOSAL, 'changes': [{**CHANGE, 'reviewed_percent': value}]})
