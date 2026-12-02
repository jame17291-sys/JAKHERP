"""Read P6 EPPM and prepare a review-only activity progress proposal."""
import argparse
import json
from pathlib import Path

from p6_schedule_snapshot import authorized_reader, date_field, number_field, object_id, text_field, unique_records
from runtime_config import secret_file

PROJECT_FIELDS = ('ObjectId', 'Id', 'LastUpdateDate', 'ActivityPercentCompleteBasedOnActivitySteps')
ACTIVITY_FIELDS = ('ObjectId', 'Id', 'ProjectObjectId', 'Type', 'Status', 'PercentCompleteType',
                   'PhysicalPercentComplete', 'LastUpdateDate', 'AutoComputeActuals', 'ReviewRequired')
INPUT_FIELDS = {'project_object_id', 'project_code', 'changes'}
CHANGE_FIELDS = {'activity_object_id', 'activity_code', 'expected_last_update', 'expected_percent', 'reviewed_percent'}
ACTIVITY_TYPES = ('Task Dependent', 'Resource Dependent')
MAX_CHANGES = 20


def validate_proposal(proposal):
    if not isinstance(proposal, dict) or set(proposal) != INPUT_FIELDS:
        raise ValueError('Expected a single P6 project and its reviewed changes')
    object_id(proposal['project_object_id'])
    text_field(proposal, 'project_code', 64)
    changes = proposal['changes']
    if not isinstance(changes, list) or not 1 <= len(changes) <= MAX_CHANGES:
        raise ValueError(f'Choose between 1 and {MAX_CHANGES} activity changes')
    ids, codes = set(), set()
    for change in changes:
        if not isinstance(change, dict) or set(change) != CHANGE_FIELDS:
            raise ValueError('Each change needs the activity identity, reviewed percentage and P6 baseline')
        activity_id = object_id(change['activity_object_id'])
        code = text_field(change, 'activity_code', 64)
        date_field(change, 'expected_last_update')
        current, reviewed = (number_field(change, key) for key in ('expected_percent', 'reviewed_percent'))
        if not 0 <= current < reviewed < 100:
            raise ValueError('Choose increasing physical progress below 100 percent')
        ids.add(activity_id)
        codes.add(code)
    if len(ids) != len(changes) or len(codes) != len(changes):
        raise ValueError('Each P6 activity can be reviewed only once per proposal')


def compare_activity(activity, project_id, change, verify):
    if (activity.get('Id'), object_id(activity.get('ProjectObjectId'))) != (change['activity_code'], project_id):
        raise ValueError('P6 returned an unexpected activity identity or project')
    if (activity.get('Type') not in ACTIVITY_TYPES or activity.get('Status') != 'In Progress'
            or activity.get('PercentCompleteType') != 'Physical' or activity.get('AutoComputeActuals') is not False
            or activity.get('ReviewRequired') is not False):
        raise ValueError('Use a started task with manually entered physical progress and no separate P6 status review')
    prior = number_field(activity, 'PhysicalPercentComplete')
    baseline = date_field(activity, 'LastUpdateDate')
    if verify:
        if prior != change['reviewed_percent']:
            raise ValueError('P6 readback does not match the reviewed physical progress')
        return {'activity_object_id': change['activity_object_id'], 'physical_percent': prior, 'last_update': baseline}
    if (prior, baseline) != (change['expected_percent'], change['expected_last_update']):
        raise ValueError('P6 activity changed since review. Refresh the baseline before preparing a new proposal')
    return {'ObjectId': change['activity_object_id'], 'PhysicalPercentComplete': change['reviewed_percent']}


def fetch_review(base_url, token, proposal, *, verify=False):
    validate_proposal(proposal)
    read = authorized_reader(base_url, token)
    project_id, code = proposal['project_object_id'], proposal['project_code']
    project_filter = f'ObjectId:eq:{project_id}'
    project = read('project', PROJECT_FIELDS, project_filter)
    if len(project) != 1 or (object_id(project[0].get('ObjectId')), project[0].get('Id')) != (project_id, code):
        raise ValueError('P6 did not return the reviewed project')
    if project[0].get('ActivityPercentCompleteBasedOnActivitySteps') is not False:
        raise ValueError('Manual physical progress requires the P6 project to have step-based progress turned off')
    date_field(project[0], 'LastUpdateDate')
    preview = []
    for change in proposal['changes']:
        activity_id = change['activity_object_id']
        rows = unique_records(read('activity', ACTIVITY_FIELDS, f'ObjectId:eq:{activity_id}'), 'activity')
        if set(rows) != {activity_id}:
            raise ValueError('P6 did not return the reviewed activity')
        preview.append(compare_activity(rows[activity_id], project_id, change, verify))
    if read('project', PROJECT_FIELDS, project_filter) != project:
        raise ValueError('P6 project changed during review. Refresh the baseline and try again')
    result = {'review_only': True, 'project_object_id': project_id, 'project_code': code}
    if verify:
        return {**result, 'readback_verified': True, 'activities': preview}
    return {**result, 'request_preview': {'method': 'PUT', 'resource': '/activity', 'body': preview}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--token-file', type=Path, required=True, help='Private file containing a read-only P6 access token')
    parser.add_argument('--reviewed-proposal', type=Path, required=True)
    parser.add_argument('--verify-reviewed', action='store_true', help='Only verify the reviewed progress in P6')
    args = parser.parse_args()
    try:
        proposal = json.loads(args.reviewed_proposal.read_text())
        result = fetch_review(args.base_url, secret_file(args.token_file), proposal, verify=args.verify_reviewed)
    except ValueError as error:
        parser.exit(1, f'{error}\n')
    except OSError:
        parser.exit(1, 'The private review or token file could not be accessed.\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
