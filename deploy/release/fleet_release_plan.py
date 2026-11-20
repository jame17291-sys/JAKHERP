"""Compare approved quarterly targets with customer host observations."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from tenant_records import NAME

IMAGE_ID = re.compile(r'sha256:[0-9a-f]{64}')
RELEASE = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}')
CAMPAIGN = re.compile(r'20[0-9]{2}-q[1-4]')
TARGET_KEYS = {'tenant', 'release', 'image_id', 'wave'}
OBSERVATION_KEYS = {'tenant', 'observed_at', 'release', 'recorded_image_id', 'running_image_id', 'services_running'}
OBSERVATION_PATTERNS = {'release': RELEASE, 'recorded_image_id': IMAGE_ID, 'running_image_id': IMAGE_ID}


def matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def validate_target(row):
    if (not matches(NAME, row['tenant']) or not matches(RELEASE, row['release'])
            or not matches(IMAGE_ID, row['image_id']) or type(row['wave']) is not int or row['wave'] < 1):
        raise ValueError('Each target needs a tenant, release, exact image ID and valid wave')


def read_selected_target(path):
    row = json.loads(path.read_text())
    if not isinstance(row, dict) or set(row) != TARGET_KEYS | {'campaign'} or not matches(CAMPAIGN, row['campaign']):
        raise ValueError('Invalid selected quarterly target')
    validate_target(row)
    return row


def select_host_target(plan, tenant):
    for row in plan['targets']:
        if row['tenant'] == tenant:
            if (row['wave'] == plan['next_wave'] and row['status'] == 'rehearsal_needed'
                    and plan['next_wave_can_start_rehearsals']):
                return {'campaign': plan['campaign'], **{field: row[field] for field in sorted(TARGET_KEYS)}}
            break
    raise ValueError('The requested tenant is not eligible for rehearsal in the current wave')


def index(rows, fields, label):
    if not isinstance(rows, list):
        raise ValueError(f'{label} must be a list')
    indexed = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != fields or not matches(NAME, row['tenant']):
            raise ValueError(f'Invalid {label} entry')
        if row['tenant'] in indexed:
            raise ValueError(f'Duplicate tenant in {label}')
        indexed[row['tenant']] = row
    return indexed


def classify(target, observation, now, max_age_seconds):
    if observation is None:
        return 'no_observation'
    observed_at = observation['observed_at']
    if (not isinstance(observed_at, str) or type(observation['services_running']) is not bool
            or any(observation[field] is not None and not matches(pattern, observation[field])
                   for field, pattern in OBSERVATION_PATTERNS.items())):
        raise ValueError('Invalid tenant release observation')
    seen = datetime.fromisoformat(observed_at)
    if seen.utcoffset() is None or seen > now:
        raise ValueError('Observations need an earlier timestamp with a timezone')
    if (now - seen).total_seconds() > max_age_seconds:
        return 'stale_observation'
    if not observation['services_running'] or not observation['running_image_id']:
        return 'services_unavailable'
    if (not observation['release'] or observation['running_image_id'] != observation['recorded_image_id']
            or (target['release'] == observation['release']) != (target['image_id'] == observation['running_image_id'])):
        return 'release_or_image_disagrees'
    if target['release'] == observation['release']:
        return 'on_selected_release'
    return 'rehearsal_needed'


def build_plan(selection, observations, *, now, max_age_seconds):
    if not isinstance(selection, dict) or set(selection) != {'campaign', 'targets'}:
        raise ValueError('Selection needs a campaign and targets')
    campaign = selection['campaign']
    if not matches(CAMPAIGN, campaign) or max_age_seconds <= 0:
        raise ValueError('Use a YYYY-qN campaign and a positive observation age')
    targets = index(selection['targets'], TARGET_KEYS, 'release targets')
    observed = index(observations, OBSERVATION_KEYS, 'host observations')
    if not targets or observed.keys() - targets.keys():
        raise ValueError('Choose at least one target and provide observations only for selected tenants')
    for target in targets.values():
        validate_target(target)
        if target['wave'] > len(targets):
            raise ValueError('Each target needs a release, exact image ID and valid wave')
    waves = sorted({target['wave'] for target in targets.values()})
    if waves != list(range(1, len(waves) + 1)):
        raise ValueError('Waves must be consecutive, beginning at 1')
    rows = []
    for name, target in sorted(targets.items(), key=lambda item: (item[1]['wave'], item[0])):
        row = {**target, 'status': classify(target, observed.get(name), now, max_age_seconds)}
        if name in observed:
            row['observed_release'] = observed[name]['release']
            row['observed_image_id'] = observed[name]['running_image_id']
            row['observed_at'] = observed[name]['observed_at']
        rows.append(row)
    next_wave = next((row['wave'] for row in rows if row['status'] != 'on_selected_release'), None)
    status_for_wave = {row['status'] for row in rows if row['wave'] == next_wave}
    return {'campaign': campaign, 'targets': rows, 'next_wave': next_wave,
            'next_wave_can_start_rehearsals': next_wave is not None and status_for_wave <= {'rehearsal_needed', 'on_selected_release'}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection', type=Path, required=True)
    parser.add_argument('--observations', type=Path, action='append', required=True,
                        help='A host observation or a list of observations. Repeat for separate host files.')
    parser.add_argument('--max-observation-hours', type=int, required=True)
    parser.add_argument('--target-for', metavar='TENANT', help='Output just this tenant’s eligible target')
    args = parser.parse_args()
    try:
        observations = []
        for path in args.observations:
            rows = json.loads(path.read_text())
            observations.extend(rows if isinstance(rows, list) else [rows])
        result = build_plan(json.loads(args.selection.read_text()), observations,
                            now=datetime.now(timezone.utc), max_age_seconds=args.max_observation_hours * 3600)
        if args.target_for is not None:
            result = select_host_target(result, args.target_for)
    except (ValueError, OSError) as error:
        parser.exit(1, f'{error}\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
