"""Run only the isolated synthetic security suite and save sanitized evidence.

This is not a hardware-attestation simulator that can issue production keys.
Tests substitute an in-memory signing authority for Google's JWKS response.
"""
import argparse
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import unittest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if args.report.exists():
        raise SystemExit('Use a new report path; existing evidence is not overwritten')
    suite = unittest.defaultTestLoader.discover(str(Path(__file__).parent / 'tests'),
        pattern='test_*.py', top_level_dir=str(Path(__file__).resolve().parents[2]))
    # Test output stays private in process; the saved report contains identities/counts only.
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    report = {'schema': 1, 'observed_at_utc': datetime.now(timezone.utc).isoformat(),
        'scope': 'Synthetic local cryptography/policy/image-preflight tests only',
        'tests_run': result.testsRun, 'failures': [t.id() for t, _ in result.failures],
        'errors': [t.id() for t, _ in result.errors], 'skipped': [t.id() for t, _ in result.skipped],
        'passed': result.wasSuccessful() and not result.skipped,
        'google_jwks_substituted_by_local_test_authority': True,
        'real_google_attestation_validated': False, 'confidential_hardware_tested': False,
        'actual_jakh_application_packaged': False, 'production_accepted': False,
        'keys_or_tokens_saved': False, 'customer_data_used': False}
    with args.report.open('x') as stream:
        json.dump(report, stream, indent=2); stream.write('\n')
    print(json.dumps(report, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
