"""Retrieve one reviewed P6 EPPM project as a JAKH schedule import file."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from xml.etree import ElementTree as ET

from runtime_config import secret_file

MAX_BYTES = 20 * 1024 * 1024
MAX_ACTIVITIES = 20000
PROJECT_FIELDS = ('ObjectId', 'Id', 'DataDate', 'LastUpdateDate')
WBS_FIELDS = ('ObjectId', 'ProjectObjectId', 'ParentObjectId', 'Code', 'Name')
ACTIVITY_DATES = ('PlannedStartDate', 'PlannedFinishDate', 'StartDate', 'FinishDate', 'ActualStartDate', 'ActualFinishDate')
ACTIVITY_FIELDS = ('ObjectId', 'ProjectObjectId', 'WBSObjectId', 'Id', 'Name', 'Status', 'Type',
                   'PercentComplete', 'PlannedDuration', 'TotalFloat', *ACTIVITY_DATES)
RELATIONSHIP_FIELDS = ('ObjectId', 'PredecessorProjectObjectId', 'PredecessorActivityObjectId',
                       'SuccessorProjectObjectId', 'SuccessorActivityObjectId', 'Type', 'Lag')
LINK_TYPES = {'Finish to Start', 'Finish to Finish', 'Start to Start', 'Start to Finish'}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_resource(base_url, token, opener, resource, fields, condition):
    url = base_url + '/' + resource + '?' + urlencode({'Fields': ','.join(fields), 'Filter': condition})
    request = Request(url, headers={'Authorization': 'Bearer ' + token, 'Accept': 'application/json'})
    try:
        with opener.open(request, timeout=30) as response:
            if response.status != 200 or response.headers.get_content_type() != 'application/json':
                raise ValueError(f'P6 {resource} did not return a complete JSON response')
            data = response.read(MAX_BYTES + 1)
    except HTTPError as error:
        error.close()
        raise ValueError(f'P6 {resource} returned HTTP {error.code}') from None
    except (URLError, OSError):
        raise ValueError(f'P6 {resource} could not be reached securely') from None
    if len(data) > MAX_BYTES:
        raise ValueError(f'P6 {resource} response exceeded the snapshot size limit')
    try:
        rows = json.loads(data)
    except (ValueError, RecursionError):
        raise ValueError(f'P6 {resource} returned invalid JSON') from None
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError(f'P6 {resource} did not return a list of records')
    return rows


def object_id(value):
    if type(value) is not int or not 0 < value <= 2_147_483_647:
        raise ValueError('Expected a positive P6 ObjectId')
    return value


def unique_records(rows, key):
    index = {object_id(row.get('ObjectId')): row for row in rows}
    if len(index) != len(rows):
        raise ValueError(f'P6 returned repeated {key} ObjectIds')
    return index


def text_field(row, field, limit):
    value = row.get(field)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ValueError(f'P6 returned a missing or invalid {field}')
    return value.strip()


def number_field(row, field):
    value = row.get(field)
    if type(value) not in (int, float) or not -1e12 <= value <= 1e12:
        raise ValueError(f'P6 returned a missing or invalid {field}')
    return value


def date_field(row, field):
    value = text_field(row, field, 64)
    try:
        datetime.fromisoformat(value)
    except ValueError:
        raise ValueError(f'P6 returned an invalid {field} date') from None
    return value


def xml_record(parent, tag, values):
    node = ET.SubElement(parent, tag)
    for name, value in values.items():
        ET.SubElement(node, name).text = str(value)
    return node


def build_snapshot(project, wbs_rows, activity_rows, relationship_rows):
    project_id = object_id(project.get('ObjectId'))
    wbs = unique_records(wbs_rows, 'WBS')
    activities = unique_records(activity_rows, 'activity')
    relationships = unique_records(relationship_rows, 'relationship')
    if not wbs or not activities or len(activities) > MAX_ACTIVITIES:
        raise ValueError('P6 snapshot must contain WBS and a supported number of activities')
    if any(object_id(row.get('ProjectObjectId')) != project_id for row in (*wbs.values(), *activities.values())):
        raise ValueError('P6 returned WBS or activities from a different project')

    document = ET.Element('APIBusinessObjects')
    node = xml_record(document, 'Project', {'ObjectId': project_id, 'Id': text_field(project, 'Id', 64),
                                            'DataDate': date_field(project, 'DataDate')})
    parents = {key: row.get('ParentObjectId') for key, row in wbs.items()}
    for parent in parents.values():
        if parent is not None and (type(parent) is not int or not 0 <= parent <= 2_147_483_647):
            raise ValueError('P6 returned an invalid parent WBS ObjectId')
    paths = set()
    for key, row in sorted(wbs.items()):
        chain, seen = [], set()
        current = key
        while current in wbs:
            if current in seen or len(chain) >= 64:
                raise ValueError('P6 returned a cyclic or unsupported WBS hierarchy')
            seen.add(current)
            chain.append(text_field(wbs[current], 'Code', 64))
            parent = parents[current]
            if parent is None or parent == 0 or (current == project_id and parent not in wbs):
                break
            current = object_id(parent)
        else:
            if current != project_id:
                raise ValueError('P6 response is missing a parent WBS')
        path = '.'.join(reversed(chain)).casefold()
        if len(path) > 64 or path in paths:
            raise ValueError('P6 returned a duplicate or overlong WBS path')
        paths.add(path)
        fields = {'ObjectId': key, 'Code': chain[0], 'Name': text_field(row, 'Name', 255)}
        if parents[key] in wbs:
            fields['ParentObjectId'] = parents[key]
        xml_record(node, 'WBS', fields)

    codes = set()
    for key, row in sorted(activities.items()):
        wbs_id = object_id(row.get('WBSObjectId'))
        code = text_field(row, 'Id', 64)
        if wbs_id not in wbs or code in codes:
            raise ValueError('P6 returned a duplicate activity code or an activity without its WBS')
        codes.add(code)
        percent = number_field(row, 'PercentComplete')
        duration = number_field(row, 'PlannedDuration')
        if not 0 <= percent <= 100 or duration < 0:
            raise ValueError('P6 returned an out-of-range activity percent or duration')
        fields = {'ObjectId': key, 'Id': code, 'Name': text_field(row, 'Name', 255), 'WBSObjectId': wbs_id,
                  'Status': text_field(row, 'Status', 32), 'Type': text_field(row, 'Type', 32),
                  'PercentComplete': percent / 100, 'PlannedDuration': duration}
        fields.update({name: date_field(row, name) for name in ACTIVITY_DATES if row.get(name) is not None})
        if row.get('TotalFloat') is not None:
            fields['TotalFloat'] = number_field(row, 'TotalFloat')
        xml_record(node, 'Activity', fields)

    for row in relationships.values():
        if any(object_id(row.get(field)) != project_id for field in ('PredecessorProjectObjectId', 'SuccessorProjectObjectId')):
            raise ValueError('A cross-project relationship needs review in P6 before exporting this snapshot')
        endpoints = {field: object_id(row.get(field)) for field in ('PredecessorActivityObjectId', 'SuccessorActivityObjectId')}
        kind = text_field(row, 'Type', 32)
        if kind not in LINK_TYPES or not all(value in activities for value in endpoints.values()):
            raise ValueError('P6 returned a relationship with a missing activity or unsupported type')
        xml_record(node, 'Relationship', {**endpoints, 'Type': kind, 'Lag': number_field(row, 'Lag')})

    result = ET.tostring(document, encoding='utf-8', xml_declaration=True)
    if len(result) > MAX_BYTES:
        raise ValueError('P6 snapshot exceeded the JAKH schedule import size limit')
    try:
        ET.fromstring(result)
    except ET.ParseError:
        raise ValueError('P6 source text cannot be represented in schedule XML') from None
    return result


def authorized_reader(base_url, token):
    origin = urlsplit(base_url)
    if (origin.scheme != 'https' or not origin.hostname or origin.username or origin.password
            or origin.query or origin.fragment or any(ch.isspace() for ch in base_url)
            or origin.path.rstrip('/') != '/p6ws/restapi'):
        raise ValueError('Enter the authorized HTTPS P6 EPPM base URL ending in /p6ws/restapi')
    if not re.fullmatch(r'[A-Za-z0-9._~+/=-]+', token):
        raise ValueError('P6 access token is not in the expected bearer-token format')
    opener = build_opener(ProxyHandler({}), NoRedirect())

    def read(resource, fields, condition):
        return read_resource(base_url.rstrip('/'), token, opener, resource, fields, condition)

    return read


def fetch_snapshot(base_url, token, project_object_id, project_code, expected_counts):
    project_object_id = object_id(project_object_id)
    read = authorized_reader(base_url, token)
    project_filter = f'ObjectId:eq:{project_object_id}'
    project_scope = f'ProjectObjectId:eq:{project_object_id}'
    projects = read('project', PROJECT_FIELDS, project_filter)
    if len(projects) != 1 or object_id(projects[0].get('ObjectId')) != project_object_id or projects[0].get('Id') != project_code:
        raise ValueError('P6 did not return the expected project')
    date_field(projects[0], 'LastUpdateDate')
    wbs = read('wbs', WBS_FIELDS, project_scope)
    activities = read('activity', ACTIVITY_FIELDS, project_scope)
    relations = read('relationship', RELATIONSHIP_FIELDS, f'SuccessorProjectObjectId:eq:{project_object_id}')
    if (len(wbs), len(activities), len(relations)) != expected_counts:
        raise ValueError('P6 counts differ from the reviewed inventory. No snapshot was written')
    if read('project', PROJECT_FIELDS, project_filter) != projects:
        raise ValueError('P6 project changed during retrieval. Review and try again')
    return build_snapshot(projects[0], wbs, activities, relations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--token-file', type=Path, required=True, help='Private file containing a short-lived read-only P6 token')
    parser.add_argument('--project-object-id', type=int, required=True)
    parser.add_argument('--project-code', required=True)
    parser.add_argument('--expected-wbs', type=int, required=True)
    parser.add_argument('--expected-activities', type=int, required=True)
    parser.add_argument('--expected-relationships', type=int, required=True)
    parser.add_argument('--output', type=Path, required=True, help='New XML file in a private directory')
    args = parser.parse_args()
    counts = (args.expected_wbs, args.expected_activities, args.expected_relationships)
    if args.output.suffix.lower() != '.xml' or args.output.exists() or args.output.is_symlink():
        parser.error('Choose a new .xml output file')
    if counts[0] < 1 or not 1 <= counts[1] <= MAX_ACTIVITIES or counts[2] < 0:
        parser.error('Provide the reviewed source WBS, activity and incoming relationship counts')
    try:
        snapshot = fetch_snapshot(args.base_url, secret_file(args.token_file), args.project_object_id, args.project_code, counts)
        with tempfile.TemporaryDirectory(prefix='.p6-snapshot-', dir=args.output.parent) as folder:
            staged = Path(folder) / 'snapshot.xml'
            staged.write_bytes(snapshot)
            staged.chmod(0o600)
            os.link(staged, args.output)
    except ValueError as error:
        parser.exit(1, f'{error}\n')
    except OSError:
        parser.exit(1, 'The private token or output file could not be accessed.\n')
    print('P6 snapshot prepared for review and manual import.')


if __name__ == '__main__':
    main()
