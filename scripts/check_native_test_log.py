"""Check one synthetic native test run without printing its private log contents."""
import argparse
import json
from pathlib import Path
import re

ADDONS = frozenset({'jakh_core', 'jakh_estimate', 'jakh_operations', 'jakh_assurance',
                    'jakh_migration', 'jakh_workflow', 'jakh_branding', 'jakh_designer'})
# Handover has no separate native test package: its journey is exercised by
# operations.test_end_to_end and estimate tests, alongside portable workflow tests.
TEST_PACKAGES = ADDONS - {'jakh_workflow'}
SUMMARY = re.compile(r"(\d+) failed, (\d+) error\(s\) of (\d+) tests when loading database '([^']+)'")


def check_log(text, *, database='jakh_staging_a', minimum_tests=208):
    summaries = SUMMARY.findall(text)
    if len(summaries) != 1:
        raise ValueError('Exactly one completed native database test summary is required')
    failures, errors, count, selected = summaries[0]
    if selected != database or int(failures) or int(errors) or int(count) < minimum_tests:
        raise ValueError('Native database identity, test count or failure/error summary differs')
    loaded = set(re.findall(r'\bModule (jakh_\w+) loaded in ', text))
    started = set(re.findall(r'(?:odoo|jakh_erp)\.addons\.(jakh_\w+)\.tests\.[^\s:]+: Starting ', text))
    if not ADDONS.issubset(loaded) or not TEST_PACKAGES.issubset(started):
        raise ValueError('All eight addons must load and all seven native test packages must run')
    return {'scope': 'synthetic native engineering regression; not customer acceptance',
            'database': database, 'tests': int(count), 'failures': 0, 'errors': 0,
            'loaded_addons': sorted(ADDONS), 'started_test_packages': sorted(TEST_PACKAGES),
            'skip_notices': len(re.findall(r'\b(?:skipped|SKIP)\b', text)),
            'workflow_coverage': 'operations end-to-end, estimate and portable handover tests'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log', required=True, type=Path)
    parser.add_argument('--database', default='jakh_staging_a')
    parser.add_argument('--minimum-tests', type=int, default=208)
    args = parser.parse_args()
    if (args.minimum_tests < 1 or args.log.is_symlink() or not args.log.is_file()
            or args.log.stat().st_size > 64 * 1024 * 1024):
        raise ValueError('A bounded ordinary native log and positive minimum count are required')
    print(json.dumps(check_log(args.log.read_text(), database=args.database,
                               minimum_tests=args.minimum_tests), sort_keys=True))


if __name__ == '__main__':
    main()
