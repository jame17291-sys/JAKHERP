"""Check one synthetic native test run without printing its private log contents."""
import argparse
import json
from pathlib import Path
import re

ADDONS = frozenset({'jakh_core', 'jakh_estimate', 'jakh_operations', 'jakh_assurance',
                    'jakh_migration', 'jakh_workflow', 'jakh_branding', 'jakh_designer',
                    'jakh_resources', 'jakh_portal', 'jakh_mcp', 'jakh_meeting', 'jakh_health',
                    'jakh_ai', 'jakh_assistant', 'jakh_manufacturing', 'jakh_einvoice', 'jakh_steel'})
# Every maintained addon now ships its own native test package (jakh_workflow:
# guided project set-up), so a silently unloaded addon cannot pass.
TEST_PACKAGES = ADDONS
SUMMARY = re.compile(r"(\d+) failed, (\d+) error\(s\) of (\d+) tests when loading database '([^']+)'")


def check_log(text, *, database='jakh_staging_a', minimum_tests=520):
    summaries = SUMMARY.findall(text)
    if len(summaries) != 1:
        raise ValueError('Exactly one completed native database test summary is required')
    failures, errors, count, selected = summaries[0]
    if selected != database or int(failures) or int(errors) or int(count) < minimum_tests:
        raise ValueError('Native database identity, test count or failure/error summary differs')
    loaded = set(re.findall(r'\bModule (jakh_\w+) loaded in ', text))
    started = set(re.findall(r'(?:odoo|jakh_erp)\.addons\.(jakh_\w+)\.tests\.[^\s:]+: Starting ', text))
    if not ADDONS.issubset(loaded) or not TEST_PACKAGES.issubset(started):
        raise ValueError('All %d addons must load and all their native test packages must run' % len(ADDONS))
    return {'scope': 'synthetic native engineering regression; not customer acceptance',
            'database': database, 'tests': int(count), 'failures': 0, 'errors': 0,
            'loaded_addons': sorted(ADDONS), 'started_test_packages': sorted(TEST_PACKAGES),
            'skip_notices': len(re.findall(r'\b(?:skipped|SKIP)\b', text)),
            'workflow_coverage': 'operations end-to-end, estimate, guided set-up, portal and portable handover tests'}


RECORD = re.compile(r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d+ \d+ (DEBUG|INFO|WARNING|ERROR|CRITICAL) ')


def failure_excerpt(text, secrets=(), *, max_records=25, max_record_lines=40, max_lines=500):
    """Return only ERROR/CRITICAL records (failing test names and tracebacks), bounded and redacted.

    Used when a synthetic CI run fails so the cause is visible without
    publishing the whole private log. Known synthetic secret values are removed.
    """
    records, current = [], None
    for line in text.splitlines():
        match = RECORD.match(line)
        if match:
            current = [line] if match.group(1) in ('ERROR', 'CRITICAL') else None
            if current is not None:
                records.append(current)
        elif current is not None and len(current) < max_record_lines:
            current.append(line)
    output = []
    for record in records[:max_records]:
        output.extend(record)
        output.append('')
        if len(output) >= max_lines:
            break
    if len(records) > max_records:
        output.append(f'... {len(records) - max_records} further error records omitted')
    excerpt = '\n'.join(output[:max_lines]) or 'No ERROR or CRITICAL records were found in this log.'
    for secret in sorted({value for value in secrets if len(value) >= 8}, key=len, reverse=True):
        excerpt = excerpt.replace(secret, '[redacted]')
    return excerpt


def _secret_values(directory):
    values = []
    if directory and directory.is_dir() and not directory.is_symlink():
        for path in sorted(directory.iterdir()):
            if path.is_file() and not path.is_symlink() and path.stat().st_size <= 4096:
                values.append(path.read_text(errors='ignore').strip())
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log', required=True, type=Path)
    parser.add_argument('--database', default='jakh_staging_a')
    parser.add_argument('--minimum-tests', type=int, default=233)
    parser.add_argument('--failures', action='store_true',
                        help='Print only bounded ERROR/CRITICAL records after a failed run')
    parser.add_argument('--redact-dir', type=Path, help='Directory of synthetic secret files to redact')
    args = parser.parse_args()
    if (args.minimum_tests < 1 or args.log.is_symlink() or not args.log.is_file()
            or args.log.stat().st_size > 64 * 1024 * 1024):
        raise ValueError('A bounded ordinary native log and positive minimum count are required')
    if args.failures:
        print(failure_excerpt(args.log.read_text(errors='replace'), _secret_values(args.redact_dir)))
        return
    print(json.dumps(check_log(args.log.read_text(), database=args.database,
                               minimum_tests=args.minimum_tests), sort_keys=True))


if __name__ == '__main__':
    main()
