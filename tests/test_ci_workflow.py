"""CI fetches the pinned vendor archive once per pin, verifies every copy and fails fast."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / '.github/workflows/quality.yml').read_text()
LINES = WORKFLOW.splitlines()
DOCS_ONLY = ["'deploy/**/*.md'", "'handover/**/*.md'", "'ROADMAP.md'", "'README.md'", "'docs/**'"]
CACHE_KEY = 'odoo-vendor-${{ steps.vendor.outputs.sha256 }}'
FAKE_CURL = '''#!/bin/sh
printf '%s\\n' "$@" > "$FAKE_CURL_ARGS"
while [ $# -gt 1 ]; do
  if [ "$1" = --output ]; then cp "$FAKE_CURL_PAYLOAD" "$2"; fi
  shift
done
exit "${FAKE_CURL_EXIT:-0}"
'''


def step(name):
    """One native-regression step's YAML, from its name to the next step or job."""
    start = LINES.index('      - name: ' + name)
    end = next((index for index in range(start + 1, len(LINES))
                if LINES[index].startswith('      - name: ') or re.fullmatch(r'  [a-z-]+:', LINES[index])), len(LINES))
    return '\n'.join(LINES[start:end])


def heredoc(text):
    return textwrap.dedent(text.split("<<'PY'", 1)[1].split('\n', 1)[1].split('\n          PY', 1)[0])


class WorkflowShapeTests(unittest.TestCase):
    def test_documentation_only_changes_start_no_job_for_push_or_pull_request(self):
        triggers = WORKFLOW.split('\npermissions:', 1)[0]
        for event in ('push', 'pull_request'):
            block = re.search(r'^  %s:\n((?:    .*\n)*)' % event, triggers, re.M).group(1)
            self.assertEqual(block.splitlines()[0], '    paths-ignore:', event)
            self.assertEqual(re.findall(r'^      - (.+)$', block, re.M), DOCS_ONLY, event)
        self.assertNotIn('\n    paths:', triggers)
        self.assertIn('\n  workflow_dispatch:', triggers)

    def test_every_job_and_the_vendor_download_have_short_time_limits(self):
        jobs = dict(re.findall(r'^  ([a-z-]+):\n((?:(?:    .*)?\n)*)', WORKFLOW.split('\njobs:\n', 1)[1], re.M))
        self.assertLessEqual({'source-checks', 'website-and-gateway', 'crm', 'pdf-service', 'native-regression'}, set(jobs))
        for name, block in jobs.items():
            self.assertRegex(block, r'(?m)^    timeout-minutes: \d+$', name)
        obtain = step('Obtain and verify the exact vendor source')
        self.assertLessEqual(int(re.search(r'\n        timeout-minutes: (\d+)\n', obtain).group(1)), 15)
        for flag in ('--connect-timeout', '--max-time', '--retry', '--speed-limit', '--max-filesize'):
            self.assertIn("'%s'" % flag, obtain)
        self.assertNotIn('urlopen', obtain)

    def test_actions_are_pinned_to_commits_and_the_cache_is_keyed_on_the_vendor_digest(self):
        uses = re.findall(r'uses: (\S+)', WORKFLOW)
        self.assertTrue(uses)
        for action in uses:
            self.assertRegex(action, r'^[a-z-]+/[a-z-]+(?:/[a-z-]+)?@[0-9a-f]{40}$')
        restore = step('Restore the vendor archive cached for this pin')
        save = step('Cache the verified vendor archive for later runs of this pin')
        commits = {re.search(r'uses: actions/cache/(?:restore|save)@([0-9a-f]{40})', text).group(1) for text in (restore, save)}
        self.assertEqual(len(commits), 1)
        for text in (restore, save):
            self.assertIn('\n          key: ' + CACHE_KEY + '\n', text + '\n')
            self.assertIn('\n          path: work/ci-vendor.tar.gz\n', text)
        self.assertIn("if: steps.vendor-cache.outputs.cache-hit != 'true'", save)
        self.assertIn('VENDOR_CACHE_HIT: ${{ steps.vendor-cache.outputs.cache-hit }}', step('Obtain and verify the exact vendor source'))
        order = [LINES.index('      - name: ' + name) for name in (
            'Read the pinned vendor archive digest', 'Restore the vendor archive cached for this pin',
            'Obtain and verify the exact vendor source', 'Cache the verified vendor archive for later runs of this pin',
            'Install reviewed runtime and offline RTL compiler')]
        self.assertEqual(order, sorted(order))

    def test_cache_key_digest_is_the_locked_archive_digest(self):
        script = heredoc(step('Read the pinned vendor archive digest'))
        result = subprocess.run([sys.executable, '-B', '-'], input=script, cwd=ROOT, capture_output=True, text=True, check=True)
        locked = json.loads((ROOT / 'vendor.lock.json').read_text())['odoo']['sha256']
        self.assertEqual(result.stdout, 'sha256=%s\n' % locked)
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, 'vendor.lock.json').write_text(json.dumps({'odoo': {'sha256': locked.upper()}}))
            result = subprocess.run([sys.executable, '-B', '-'], input=script, cwd=directory, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, '')

    def test_jobs_that_run_the_release_controller_tests_check_out_full_history(self):
        # actions/checkout fetches one commit by default; the release tests then fail with git
        # exit status 128 (the first run after the November 2026 billing pause failed 45 of them).
        jobs = dict(re.findall(r'^  ([a-z-]+):\n((?:(?:    .*)?\n)*)', WORKFLOW.split('\njobs:\n', 1)[1], re.M))
        running = [name for name, block in jobs.items() if "python -B -m unittest discover -s tests -p 'test_*.py'" in block]
        self.assertEqual(sorted(running), ['native-regression', 'source-checks'])
        for name in running:
            checkout = jobs[name].split('      - name: Check out exact source\n', 1)[1].split('\n      - name: ', 1)[0]
            self.assertIn('\n          fetch-depth: 0', checkout, name)

    def test_this_checkout_has_the_history_the_release_controller_tests_read(self):
        shallow = subprocess.run(['git', 'rev-parse', '--is-shallow-repository'], cwd=ROOT, capture_output=True, text=True)
        if shallow.returncode:
            self.skipTest('Not a Git checkout')
        self.assertEqual(shallow.stdout.strip(), 'false',
                         'Shallow checkout: release-controller tests compare with historical commits and fail with '
                         'git exit status 128. Run git fetch --unshallow (CI: fetch-depth: 0).')


class VendorDownloadTests(unittest.TestCase):
    """Run the workflow's own download/verify script against a synthetic pin and a stand-in curl."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='jakh-ci-vendor-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.payload = b'synthetic vendor archive bytes\n' * 64
        (self.root / 'vendor.lock.json').write_text(json.dumps({'odoo': {
            'url': 'https://nightly.odoo.com/20.0/nightly/src/synthetic.tar.gz',
            'sha256': sha256(self.payload).hexdigest(), 'bytes': len(self.payload)}}))
        tools = self.root / 'bin'
        tools.mkdir()
        (tools / 'curl').write_text(FAKE_CURL)
        (tools / 'curl').chmod(0o755)
        self.served = self.root / 'served'
        self.served.write_bytes(self.payload)
        self.calls = self.root / 'curl-args'
        self.archive = self.root / 'work/ci-vendor.tar.gz'
        self.script = heredoc(step('Obtain and verify the exact vendor source'))

    def run_step(self, cache_hit, curl_exit=0):
        env = dict(os.environ, PATH=str(self.root / 'bin') + os.pathsep + os.environ['PATH'], VENDOR_CACHE_HIT=cache_hit,
                   FAKE_CURL_ARGS=str(self.calls), FAKE_CURL_PAYLOAD=str(self.served), FAKE_CURL_EXIT=str(curl_exit))
        return subprocess.run([sys.executable, '-B', '-'], input=self.script, cwd=self.root, env=env, capture_output=True, text=True)

    def test_cache_hit_is_verified_without_downloading(self):
        self.archive.parent.mkdir()
        self.archive.write_bytes(self.payload)
        result = self.run_step('true')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.calls.exists())

    def test_tampered_truncated_or_oversized_cache_hit_fails_without_downloading(self):
        self.archive.parent.mkdir()
        for bad, message in ((self.payload[:-1] + b'X', 'Vendor integrity mismatch in the cached archive'),
                             (self.payload[:-1], 'Vendor integrity mismatch in the cached archive'),
                             (self.payload + b'X', 'Vendor archive exceeds pinned size')):
            self.archive.write_bytes(bad)
            result = self.run_step('true')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(message, result.stderr)
            self.assertFalse(self.calls.exists())

    def test_cache_miss_downloads_with_bounded_retries_and_verifies(self):
        self.archive.parent.mkdir()
        self.archive.write_bytes(b'partial restore')
        result = self.run_step('')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.archive.read_bytes(), self.payload)
        args = self.calls.read_text().splitlines()
        self.assertEqual(args[-1], 'https://nightly.odoo.com/20.0/nightly/src/synthetic.tar.gz')
        for flag, value in (('--proto', '=https'), ('--connect-timeout', '20'), ('--max-time', '240'),
                            ('--retry', '2'), ('--max-filesize', str(len(self.payload)))):
            self.assertEqual(args[args.index(flag) + 1], value, flag)
        self.assertIn('--fail', args)

    def test_failed_or_wrong_download_fails_the_step(self):
        result = self.run_step('false', curl_exit=28)
        self.assertNotEqual(result.returncode, 0)
        self.served.write_bytes(self.payload[:-1] + b'X')
        result = self.run_step('false')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Vendor integrity mismatch', result.stderr)
        self.assertNotIn('cached archive', result.stderr)


if __name__ == '__main__':
    unittest.main()
