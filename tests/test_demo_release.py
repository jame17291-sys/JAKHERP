"""The demo release tool: its rules, checked without a server (deploy/release/demo_release.py)."""
import ast
import datetime as dt
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / 'deploy/release'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tool = load('jakh_demo_release', RELEASE / 'demo_release.py')
launcher = load('jakh_customer_launcher_for_demo', RELEASE / 'customer_launcher.py')
UTC = dt.timezone.utc
RUN = '261222-0123abc-r1'


def source_addons():
    found = {}
    for folder in sorted((ROOT / 'addons').iterdir()):
        if folder.name.startswith('jakh_') and (folder / '__manifest__.py').is_file():
            values = ast.literal_eval((folder / '__manifest__.py').read_text())
            found[folder.name] = {'version': values['version'], 'depends': sorted(values.get('depends') or [])}
    return found


# The live demo's launcher facts as the 17 December release wrote them (schema 3, older keys).
LIVE_FACTS = {
    'schema': 3, 'release': 'jakh-demo-main-amd64-20261217-c7d6f177', 'candidate_image_id': 'sha256:' + 'b' * 64,
    'source_commit': 'c' * 40, 'installed_versions_sha256': 'd' * 64, 'runtime_root': '/opt/jakh-runtime',
    'python_executable': '/usr/local/bin/python', 'import_aliases': [['jakh_erp', 'odoo']],
    'data_destination': '/var/lib/jakh-odoo', 'marker_sha256': 'e' * 64, 'config_sha256': 'f' * 64,
    'database': 'jakh_zero', 'db_role': 'jakh_zero_app', 'db_ip': '10.74.0.66', 'owner_uid': 2,
    'owner_login': 'owner@example.test', 'company_id': 1, 'company_name': 'Zero Contracting Test', 'currency': 'AED',
    'addons_paths': ['/opt/jakh-runtime/vendor/jakh_erp/addons', '/opt/jakh-runtime/addons'],
    'launcher_sha256': '1' * 64, 'required_modules': ['base'], 'runtime_manifest_sha256': '3' * 64,
    'module_versions': {'jakh_core': '20.0.2.36.3'},
}


class Names(unittest.TestCase):
    def test_one_run_uses_its_own_names(self):
        n = tool.names(RUN)
        self.assertEqual(n['app'], 'jakh-demo-261222-0123abc-r1-live')
        self.assertEqual((n['old_db'], n['new_db']), ('jakh_before_261222_0123abc_r1', 'jakh_next_261222_0123abc_r1'))
        for key in ('old_db', 'new_db'):
            self.assertRegex(n[key], r'^jakh_[a-z0-9_]+$')
        self.assertEqual(n['work'], tool.ROOT / RUN)

    def test_other_run_names_are_refused(self):
        for bad in ('', 'r1', '261222-0123abc', '261222-0123ABC-r1', '261222-0123abc-r1; rm', '../x', None):
            with self.assertRaises(tool.Hold):
                tool.names(bad)


class SampleRecords(unittest.TestCase):
    """The step that adds the sample records of new screens to the upgraded copy (29 December 2026)."""
    BEFORE = {'tables': {'moves': 'm', 'business': [4, 9]},
              'accounts': {'users': {'1': 'a', '2': 'b'}, 'companies': [('1', 'c')], 'groups': [('1', 'g'), ('2', 'g')]}}

    def after(self, **changes):
        return {'earlier_moves': 'm', 'tables': {'moves': 'x', 'business': [5, 12]},
                'accounts': {'users': {'1': 'a', '2': 'b', '3': 'new'}, 'companies': [('1', 'c'), ('3', 'c')],
                             'groups': [('1', 'g'), ('2', 'g'), ('3', 'g')]}, **changes}

    def test_records_and_people_may_be_added(self):
        self.assertTrue(tool.examples_ok(self.BEFORE, self.after()))

    def test_nothing_earlier_may_change(self):
        accounts = self.after()['accounts']
        for changes in ({'earlier_moves': 'other'}, {'tables': {'moves': 'x', 'business': [3, 12]}},
                        {'accounts': {**accounts, 'users': {'1': 'a', '2': 'changed', '3': 'new'}}},
                        {'accounts': {**accounts, 'users': {'1': 'a', '3': 'new'}}},
                        {'accounts': {**accounts, 'companies': [('1', 'c'), ('2', 'c')]}},
                        {'accounts': {**accounts, 'groups': [('1', 'g')]}}):
            self.assertFalse(tool.examples_ok(self.BEFORE, self.after(**changes)), changes)

    def test_the_clean_up_may_archive_the_test_accounts_and_nothing_more(self):
        """The leftovers of old tests stayed on the demo because no release could archive an account (2 January 2027)."""
        line = lambda *values: hashlib.sha256('|'.join(values).encode()).hexdigest()
        archived, asked = line('2', 'jd2@invalid.test', 'x', 'f', '9', '1'), []
        def query(sql):
            asked.append(sql)
            return '2|jd2@invalid.test|x|f|9|1' if 'false' in sql else ''
        changes = tool.account_changes(query, 'tidy')
        self.assertEqual(changes, {2: archived})
        self.assertEqual(tool.account_changes(query, 'people'), {})
        self.assertIn('user_admin', asked[0])
        groups = {'companies': [(1, 7), (2, 7)], 'groups': [(1, 5), (2, 5)]}
        before = {**self.BEFORE, 'accounts': {'users': {1: 'a', 2: 'b'}, **groups}}
        after = lambda users: self.after(accounts={'users': users, **groups})
        self.assertTrue(tool.examples_ok(before, after({1: 'a', 2: archived}), changes))
        self.assertTrue(tool.examples_ok(before, after({1: 'a', 2: 'b'}), changes))
        self.assertFalse(tool.examples_ok(before, after({1: 'a', 2: archived}), {}), 'another step may not archive it')
        self.assertFalse(tool.examples_ok(before, after({1: archived, 2: 'b'}), changes))
        self.assertFalse(tool.examples_ok(before, after({1: 'a', 2: 'another password'}), changes))

    def test_the_scripts_compile_and_their_last_line_is_what_the_tool_waits_for(self):
        self.assertEqual(list(tool.EXAMPLES), [name + step for name in tool.SAMPLES for step in ('', '-verify')])
        for step, source in tool.EXAMPLES.items():
            compile(source, step, 'exec')
            self.assertNotIn(tool.EXAMPLES_DONE % step, source, 'an echo of the script must not look like its success')
            # Every script refuses a database with another connection, and the one before leaves one open: a process each.
            self.assertEqual(source.count('commit=True'), not step.endswith('-verify'), step)
            self.assertEqual('commit' in source, not step.endswith('-verify'), step)

    def test_a_step_that_a_sample_script_skipped_is_shown(self):
        said, name = [], 'people'

        def start(_command, input, stdout, **_options):
            step = name + '-verify' if b'-verify DONE' in input else name
            stdout.write(b"PEOPLE documents\nJAKH SKIPPED people.letters: UserError in letters: nobody\n" if step == name else b'')
            stdout.write(('\n' + tool.EXAMPLES_DONE % step + '\n').encode())
            return mock.Mock(returncode=0)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(tool, 'log', said.append), \
                mock.patch.object(tool, 'query_readonly', lambda *_: lambda _sql: '0'), mock.patch.object(tool, 'dc', lambda *_, **__: 'id'), \
                mock.patch.object(tool, 'table_facts', lambda *_: {'moves': ''}), mock.patch.object(tool, 'account_facts', lambda *_: {}), \
                mock.patch.object(tool, 'module_states', lambda *_: {}), mock.patch.object(tool, 'account_changes', lambda *_: {}), \
                mock.patch.object(tool, 'examples_ok', lambda *_: True), \
                mock.patch.object(tool, 'inspect', lambda *_: {'State': {'ExitCode': 0, 'Running': False}}), \
                mock.patch.object(tool.subprocess, 'run', start):
            tool.add_examples('pg', RUN, 'upgrader', 'image', [], 'demo', Path(folder), name)
        self.assertEqual(said, ['SKIPPED people.letters: UserError in letters: nobody'])

    def leave_out_or_keep(self, add):
        """add_or_leave_out on a folder and a list of databases."""
        databases, said = {'demo': ['earlier']}, []
        def sql(_db, _user, _database, statement, timeout=0):
            words = statement.rstrip(';').split()
            if words[0] == 'CREATE':
                databases[words[2]] = list(databases[words[6]])
            elif words[0] == 'DROP':
                del databases[words[2]]
            else:
                self.assertNotIn(words[5], databases)
                databases[words[5]] = databases.pop(words[2])
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(tool, 'SQL', sql), mock.patch.object(tool, 'log', said.append):
            store = Path(folder)
            (store / 'ab').mkdir()
            (store / 'ab/earlier').write_text('kept')
            kept = tool.add_or_leave_out('pg', 'erp', 'demo', store, 'people', lambda sample: add(sample, databases, store))
            return kept, databases, sorted(tool.files_at(store)), said

    def test_samples_that_can_be_added_stay(self):
        def add(sample, databases, store):
            databases['demo'].append(sample)
            (store / 'ab/new').write_text('picture')
        kept, databases, files, said = self.leave_out_or_keep(add)
        self.assertTrue(kept)
        self.assertEqual(databases, {'demo': ['earlier', 'people']})
        self.assertEqual(files, ['ab/earlier', 'ab/new'])
        self.assertIn('PASS', said[-1])

    def test_samples_that_fail_are_left_out_and_the_copy_is_as_it_was(self):
        """On 30 December 2026 the sample records stopped the release of the documentation three times."""
        def add(sample, databases, store):
            databases['demo'].append('half of ' + sample)
            (store / 'ab/new').write_text('picture')
            raise tool.Hold('UserError: an employee is missing')
        kept, databases, files, said = self.leave_out_or_keep(add)
        self.assertFalse(kept)
        self.assertEqual(databases, {'demo': ['earlier']})
        self.assertEqual(files, ['ab/earlier'])
        self.assertEqual(said[-1], 'LEFT OUT the people sample records: UserError: an employee is missing')

    def test_a_copy_that_cannot_be_put_back_stops_the_release(self):
        def add(_sample, _databases, store):
            (store / 'ab/earlier').write_text('changed')
            raise tool.Hold('failed')
        with self.assertRaisesRegex(tool.Hold, 'could not be put back'):
            self.leave_out_or_keep(add)


class Window(unittest.TestCase):
    def at(self, hour, minute=0):
        return dt.datetime(2026, 12, 22, hour, minute, tzinfo=UTC)

    def test_daytime_window_is_accepted(self):
        tool.check_window(self.at(6), self.at(6, 55))
        tool.check_window(self.at(23, 5), self.at(23, 50))

    def test_dubai_midnight_to_three_and_odd_lengths_are_refused(self):
        for start, end in ((self.at(19, 30), self.at(20, 20)), (self.at(22, 0), self.at(22, 40)),
                           (self.at(20, 0), self.at(20, 45)), (self.at(6), self.at(6, 20)), (self.at(6), self.at(7, 5))):
            with self.assertRaises(tool.Hold):
                tool.check_window(start, end)


class ModulePlan(unittest.TestCase):
    def test_bilingual_upgrade_from_recorded_december_23_demo(self):
        # The controller schedules upgrades by version, including for XML and catalogs.
        previous = {
            'jakh_assistant': '20.0.4.0.3', 'jakh_branding': '20.0.1.22.5',
            'jakh_core': '20.0.2.36.12', 'jakh_operations': '20.0.6.29.8',
            'jakh_resources': '20.0.1.53.0',
        }
        addons = source_addons()
        installed = {dep: '20.0.1.0' for details in addons.values() for dep in details['depends']}
        installed.update({key: value['version'] for key, value in addons.items()})
        installed.update(previous)
        plan = tool.module_plan(installed, addons, set(installed))
        self.assertEqual(set(plan['upgrades']), set(previous))
        self.assertEqual(plan['installs'], [])
        for old, new in plan['upgrades'].values():
            self.assertGreater(tuple(map(int, new.split('.'))), tuple(map(int, old.split('.'))))

    def test_main_installs_the_assistant_and_recruitment_and_upgrades_the_rest(self):
        addons = source_addons()
        new = {'jakh_assistant', 'jakh_einvoice', 'jakh_health'}
        self.assertLessEqual(new, set(addons))
        dependencies = {dep for details in addons.values() for dep in details['depends']} - set(addons)
        installed = {dep: '20.0.1.0' for dep in dependencies - {'hr_recruitment'}}
        installed.update({name: '20.0.1.0.0' for name in addons if name not in new})
        included = sorted(set(installed) | set(addons) | {'hr_recruitment'})
        plan = tool.module_plan(installed, addons, included)
        self.assertEqual(plan['installs'], ['jakh_assistant', 'jakh_einvoice', 'jakh_health', 'hr_recruitment'])
        self.assertEqual(set(plan['upgrades']), set(addons) - new)
        self.assertEqual(plan['upgrades']['jakh_core'], ['20.0.1.0.0', addons['jakh_core']['version']])

    def test_missing_stale_and_empty_plans_are_refused(self):
        addons = {'jakh_core': {'version': '20.0.2.36.12', 'depends': ['base', 'hr_recruitment']}}
        with self.assertRaisesRegex(tool.Hold, 'lacks modules'):
            tool.module_plan({'base': '1', 'jakh_core': '20.0.2.36.3'}, addons, ['base', 'jakh_core'])
        with self.assertRaisesRegex(tool.Hold, 'missing from the candidate'):
            tool.module_plan({'base': '1', 'hr_recruitment': '1', 'jakh_core': '20.0.2.36.3', 'jakh_old': '1'},
                             addons, ['base', 'hr_recruitment', 'jakh_core'])
        with self.assertRaisesRegex(tool.Hold, 'nothing to release'):
            tool.module_plan({'base': '1', 'hr_recruitment': '1', 'jakh_core': '20.0.2.36.12'},
                             addons, ['base', 'hr_recruitment', 'jakh_core'])


class Upgraded(unittest.TestCase):
    before = {'base': '20.0.1.3', 'jakh_core': '20.0.2.36.3'}
    plan = {'upgrades': {'jakh_core': ['20.0.2.36.3', '20.0.2.36.12']}, 'installs': ['hr_recruitment']}
    addons = {'jakh_core': {'version': '20.0.2.36.12', 'depends': []}}

    def after(self, **changes):
        states = {'base': ('20.0.1.3', 'installed'), 'jakh_core': ('20.0.2.36.12', 'installed'),
                  'hr_recruitment': ('20.0.1.1', 'installed'), 'hr_recruitment_sms': ('20.0.1.0', 'installed')}
        states.update(changes)
        return {k: v for k, v in states.items() if v is not None}

    def test_a_complete_upgrade_passes_with_automatic_bridges(self):
        versions = tool.check_upgraded(self.before, self.after(), self.plan, self.addons)
        self.assertEqual(versions['hr_recruitment_sms'], '20.0.1.0')

    def test_half_done_lost_or_wrong_versions_are_refused(self):
        for changes in ({'hr_recruitment': ('20.0.1.1', 'to install')}, {'base': None},
                        {'base': ('20.0.1.4', 'installed')}, {'jakh_core': ('20.0.2.36.3', 'installed')},
                        {'hr_recruitment': None, 'hr_recruitment_sms': None}):
            with self.assertRaises(tool.Hold):
                tool.check_upgraded(self.before, self.after(**changes), self.plan, self.addons)

    def test_only_new_apps_may_add_users_and_memberships(self):
        before = {'users': {2: 'a', 5: 'b'}, 'companies': [[2, 1], [5, 1]], 'groups': [[2, 10], [5, 11]]}

        def after(**changes):
            value = {'users': dict(before['users']), 'companies': list(before['companies']), 'groups': list(before['groups'])}
            for key, extra in changes.items():
                if key == 'users':
                    value['users'].update(extra)
                else:
                    value[key] = value[key] + extra
            return value

        # The Assistant's nightly-run user (id 40), its company and base group; the admin gets a new app group.
        assistant = after(users={40: 'n'}, companies=[[40, 1]], groups=[[40, 1], [2, 90]])
        self.assertTrue(tool.accounts_ok(before, assistant, {40}, {90}))
        self.assertTrue(tool.accounts_ok(before, after(), set(), set()))
        refused = (after(users={2: 'changed password'}), after(users={41: 'x'}), after(companies=[[5, 2]]),
                   after(groups=[[5, 12]]), {**after(), 'groups': [[2, 10]]}, {**after(), 'users': {2: 'a'}})
        for value in refused:
            self.assertFalse(tool.accounts_ok(before, value, {40}, {90}), value)


class Facts(unittest.TestCase):
    def test_new_facts_keep_the_live_identity_and_pass_the_customer_launcher(self):
        versions = {name: '20.0.1.0.0' for name in launcher.JAKH_MODULES}
        versions.update({name: '20.0.1.0' for name in launcher.STANDARD_MODULES | {'base', 'hr_recruitment'}})
        facts = tool.facts_for(LIVE_FACTS, launcher, 'sha256:' + 'a' * 64, '9' * 40, '4' * 64, versions)
        self.assertEqual(set(facts), launcher.KEYS)
        self.assertEqual(facts['release'], launcher.EXPECTED_RELEASE)
        for key in ('db_ip', 'db_role', 'database', 'marker_sha256', 'config_sha256', 'owner_login', 'company_id'):
            self.assertEqual(facts[key], LIVE_FACTS[key])
        self.assertEqual(facts['source_revision'], '9' * 40)
        self.assertEqual(facts['required_modules'], sorted(versions))
        self.assertEqual(set(facts['module_versions']), set(launcher.JAKH_MODULES))
        self.assertEqual(facts['launcher_sha256'], tool.sha(tool.LAUNCHER))

    def test_facts_without_every_jakh_addon_are_refused(self):
        with self.assertRaises(tool.Hold):
            tool.facts_for(LIVE_FACTS, launcher, 'sha256:' + 'a' * 64, '9' * 40, '4' * 64, {'base': '20.0.1.3'})
        incomplete = {key: value for key, value in LIVE_FACTS.items() if key != 'marker_sha256'}
        versions = {name: '20.0.1.0.0' for name in launcher.JAKH_MODULES | launcher.STANDARD_MODULES}
        with self.assertRaises(launcher.Hold):
            tool.facts_for(incomplete, launcher, 'sha256:' + 'a' * 64, '9' * 40, '4' * 64, versions)


class Proof(unittest.TestCase):
    endpoint = {'run': RUN, 'candidate': 'c' * 64, 'asset': '/web/assets/815df6b/web.assets_web.min.js',
                'bytes': 8891591, 'sha256': 'd' * 64}

    def proof(self, **changes):
        value = {'run': RUN, 'candidate': 'c' * 64, 'origin': 'https://18069-cs-1234-default.cs-europe-west4-fhkl.cloudshell.dev',
                 'asset': '/web/assets/815df6b/web.assets_web.min.js?preview_gzip=' + 'a' * 24, 'bytes': 8891591,
                 'sha256': 'd' * 64, 'gzip': True, 'disk_cache': False, 'english_home': True, 'arabic_rtl': True,
                 'syntax_errors': 0}
        value.update(changes)
        return value

    def test_full_answers_for_this_candidate_pass(self):
        tool.check_proof(self.proof(), self.endpoint)

    def test_any_no_or_other_candidate_is_refused(self):
        for changes in ({'english_home': False}, {'arabic_rtl': False}, {'syntax_errors': 1}, {'disk_cache': True},
                        {'candidate': 'e' * 64}, {'bytes': 1}, {'origin': 'https://evil.example'},
                        {'asset': '/web/assets/0000000/web.assets_web.min.js?preview_gzip=' + 'a' * 24}):
            with self.assertRaises(tool.Hold):
                tool.check_proof(self.proof(**changes), self.endpoint)
        with self.assertRaises(tool.Hold):
            tool.check_proof({**self.proof(), 'extra': 1}, self.endpoint)


class Files(unittest.TestCase):
    files = [RELEASE / 'demo_release.py', RELEASE / 'run_demo_release.sh', RELEASE / 'README-demo-release.md',
             ROOT / 'deploy/cleanup/demo_leftovers.py', ROOT / 'tests/test_demo_leftovers.py',
             *sorted((RELEASE / 'demo_preview').glob('*.py'))]

    def test_no_server_identity_is_written_in_the_tool(self):
        """The repository is public: the server's name, project, bucket and addresses stay out."""
        for path in self.files:
            text = path.read_text()
            for pattern in (r'instance-\d{8}', r'project-[0-9a-f]{8}', r'jakh-erp-backups-\d+', r'us-central1',
                            r'\b(?:10|34|35|172\.(?:1[6-9]|2\d|3[01])|192\.168)(?:\.\d{1,3}){2,3}\b', r'compute ssh [A-Za-z0-9._-]+@'):
                self.assertIsNone(re.search(pattern, text), '%s names %s' % (path.name, pattern))

    def test_preview_helpers_compile_and_pin_only_a_valid_script(self):
        for path in sorted((RELEASE / 'demo_preview').glob('*.py')):
            compile(path.read_text(), str(path), 'exec')
        sys.path.insert(0, str(RELEASE / 'demo_preview'))
        try:
            relay = load('preview_asset_relay', RELEASE / 'demo_preview/preview_asset_relay.py')
        finally:
            sys.path.remove(str(RELEASE / 'demo_preview'))
        relay.pin('/web/assets/815df6b/web.assets_web.min.js', 'd' * 64, 8891591)
        self.assertEqual((relay.ASSET, relay.SIZE), ('/web/assets/815df6b/web.assets_web.min.js', 8891591))
        for bad in (('/web/x.js', 'd' * 64, 1), ('/web/assets/815df6b/web.assets_web.min.js', 'x', 1),
                    ('/web/assets/815df6b/web.assets_web.min.js', 'd' * 64, 0)):
            with self.assertRaises(ValueError):
                relay.pin(*bad)

    def test_driver_script_parses_and_targets_the_shipped_tool(self):
        script = RELEASE / 'run_demo_release.sh'
        subprocess.run(['bash', '-n', str(script)], check=True)
        text = script.read_text()
        self.assertIn('tool="/opt/jakh-demo-release/$commit/deploy/release/demo_release.py"', text)
        opener = (RELEASE / 'demo_preview/open_preview.py').read_text()
        self.assertIn(r"/opt/jakh-demo-release/[0-9a-f]{40}/deploy/release/demo_release\.py", opener)
        self.assertIn('I authorize demo release $run', text)
        self.assertEqual(tool.APPROVAL % RUN, 'I authorize demo release ' + RUN)

    def test_ship_moves_source_and_image_through_the_bucket_and_can_run_again(self):
        """The real script, with stand-ins for the cloud, Docker and the server on this machine."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home, server, bucket, commands = (root / name for name in ('home', 'server', 'bucket', 'bin'))
            for folder in (home / '.jakh-demo-release', server, bucket, commands, root / 'repo/deploy/release'):
                folder.mkdir(parents=True)
            (home / '.jakh-demo-release/server.env').write_text('JAKH_DEMO_VM=v JAKH_DEMO_ZONE=z JAKH_DEMO_PROJECT=p\n')
            text = (RELEASE / 'run_demo_release.sh').read_text()
            (root / 'repo/deploy/release/run_demo_release.sh').write_text(
                text.replace('/opt/jakh-demo-release', str(server / 'opt')).replace('/var/tmp', str(server)).replace(' -o root -g root', ''))
            git = ['git', '-C', str(root / 'repo'), '-c', 'user.name=t', '-c', 'user.email=t@example.com']
            for command in (['init', '-q'], ['add', '-A'], ['commit', '-qm', 'x']):
                subprocess.run(git + command, check=True)
            commit = subprocess.run(git + ['rev-parse', 'HEAD'], check=True, capture_output=True, text=True).stdout.strip()
            image = 'sha256:' + 'a' * 64
            stand_ins = {
                'ssh': 'case " $* " in *" -O "*) exit 0;; esac; eval "${!#}"',
                'sudo': 'shift; if [ "$1" = python3 ]; then echo gs://bucket; else exec "$@"; fi',
                'gcloud': 'echo "$2" >> "$LOG"; a="${4/gs:\\/\\//$BUCKETS/}"; b="${5/gs:\\/\\//$BUCKETS/}"\n'
                          'case "$2" in rm) rm "$a";; cp) mkdir -p "$(dirname "$b")"; cp "$a" "$b"; if [ -n "$SPOIL" ]; then echo x >> "$b"; fi;; esac',
                'docker': 'echo "docker $1" >> "$LOG"; case "$1" in save) echo layers > "$4";; load) grep -q layers "$3"; echo "Loaded image ID: %s";;\n'
                          '  image) case "$*" in *RootFS*) echo same;; *revision*) echo "%s %s amd64";; esac;; esac' % (image, image, commit)}
            for name, body in stand_ins.items():
                (commands / name).write_text('#!/bin/bash\n' + body + '\n')
                (commands / name).chmod(0o755)

            def ship(spoil=''):
                log = root / 'log'
                log.write_text('')
                result = subprocess.run(['bash', str(root / 'repo/deploy/release/run_demo_release.sh'), 'ship', image], capture_output=True, text=True,
                                        env={**os.environ, 'PATH': '%s:%s' % (commands, os.environ['PATH']), 'HOME': str(home),
                                             'TMPDIR': temporary, 'LOG': str(log), 'BUCKETS': str(bucket), 'SPOIL': spoil})
                left = [path for path in [*bucket.rglob('*'), *server.glob('jakh-ship.*'), *(server / 'opt').glob('.incoming.*'),
                                          *root.glob('jakh-ship.*')] if not path.is_dir() or path.name.startswith('.incoming')]
                self.assertEqual(left, [], result.stderr)
                return result, log.read_text().split('\n')
            result, _log = ship(spoil='yes')
            self.assertNotEqual(result.returncode, 0, 'A file changed on its way is refused')
            self.assertFalse((server / 'opt' / commit).exists())
            result, log = ship()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('SHIPPED %s and %s' % (commit, image), result.stdout)
            self.assertEqual((log.count('cp'), log.count('docker load')), (4, 1), 'Source and image, up and down')
            self.assertTrue((server / 'opt' / commit / 'deploy/release/run_demo_release.sh').is_file())
            self.assertEqual((home / '.jakh-demo-release' / (commit + '.image')).read_text().strip(), image)
            result, log = ship()
            self.assertEqual((result.returncode, log.count('docker load')), (0, 0), 'The image that is there stays')
            (server / 'opt' / commit / 'deploy/release/run_demo_release.sh').write_text('changed')
            result, _log = ship()
            self.assertIn('A different source is already at', result.stderr)
            self.assertNotEqual(result.returncode, 0)

    def test_a_rehearsal_outlives_the_connection_and_is_found_again(self):
        self.assertIn('"${mode/rehearse/start-rehearsal}"', (RELEASE / 'run_demo_release.sh').read_text())
        unit = 'jakh-demo-rehearsal-' + RUN
        arguments = ['start-rehearsal', '--run', RUN, '--image', 'sha256:' + 'a' * 64, '--commit', 'b' * 40]

        def begin(root, states, finishes=True):
            """The states that systemd reports one after the other; the unit leaves its receipt when it finishes."""
            states, started, said = list(states), [], []

            def is_active(command, **_options):
                self.assertEqual(command, ['systemctl', 'is-active', unit])
                state = states.pop(0)
                if not states and finishes:
                    (root / RUN).mkdir(exist_ok=True)
                    (root / RUN / 'rehearsal.json').write_text('{}')
                return mock.Mock(stdout=state + '\n')
            with mock.patch.object(tool, 'ROOT', root), mock.patch.object(tool, 'run', lambda *args, **_: started.append([str(a) for a in args])), \
                    mock.patch.object(tool.subprocess, 'run', is_active), mock.patch.object(tool.subprocess, 'Popen') as follow, \
                    mock.patch.object(tool.time, 'sleep'), mock.patch.object(tool, 'log', said.append):
                try:
                    tool.main(arguments)
                    code = 0
                except SystemExit as error:
                    code = error.code
            self.assertEqual(follow.return_value.terminate.call_count, follow.call_count, 'Nothing keeps following')
            return code, started, ' '.join(said)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            code, started, _said = begin(root, ['inactive', 'activating', 'active', 'inactive'])
            self.assertEqual((code, len(started)), (0, 1))
            self.assertEqual(started[0][:3], ['systemd-run', '--unit', unit])
            self.assertEqual(started[0][started[0].index('rehearse'):], ['rehearse', *arguments[1:]])
            code, started, said = begin(root, [])
            self.assertEqual((code, started), (0, []))
            self.assertIn('rehearsed already', said)
        with tempfile.TemporaryDirectory() as temporary:
            code, started, said = begin(Path(temporary), ['active', 'active', 'inactive'])
            self.assertEqual((code, started), (0, []))
            self.assertIn('still running', said)
        with tempfile.TemporaryDirectory() as temporary:
            code, started, said = begin(Path(temporary), ['inactive', 'active', 'inactive'], finishes=False)
            self.assertEqual((code, len(started)), (1, 1))
            self.assertIn('did not finish', said)
            (Path(temporary) / RUN).mkdir()
            code, started, said = begin(Path(temporary), ['inactive'], finishes=False)
            self.assertEqual((code, started), (1, []))
            self.assertIn('choose the next run number', said)


class SharedFolders(unittest.TestCase):
    def test_container_folders_keep_their_mode_under_the_release_umask(self):
        import os, tempfile
        previous = os.umask(0o077)
        try:
            with tempfile.TemporaryDirectory() as root:
                made = tool.shared_dir(Path(root) / 'socket', 0o755, os.getuid(), os.getgid())
                self.assertEqual(made.stat().st_mode & 0o777, 0o755)
                plain = Path(root) / 'plain'
                plain.mkdir(mode=0o755)
                self.assertEqual(plain.stat().st_mode & 0o777, 0o700)
        finally:
            os.umask(previous)

    def test_release_commands_share_the_cutover_umask(self):
        text = (RELEASE / 'demo_release.py').read_text()
        main = text[text.index('def main('):]
        self.assertIn("if args.command in ('check', 'rehearse', 'cutover'):\n", main)
        self.assertLess(main.index("('check', 'rehearse', 'cutover')"), main.index('os.umask(0o077)'))
        self.assertNotIn('.mkdir(mode=0o755)', text)


class GuidedMount(unittest.TestCase):
    def test_only_read_only_fixed_source_is_allowed(self):
        mounts = dict.fromkeys(tool.LIVE_MOUNTS)
        tool.validate_mounts(mounts)
        for bad in ({'Type': 'bind', 'Source': '/other', 'RW': False},
                    {'Type': 'bind', 'Source': str(tool.GUIDED_HOST), 'RW': True}):
            with self.assertRaises(tool.Hold):
                tool.validate_mounts({**mounts, tool.GUIDED_TARGET: bad})
        with self.assertRaises(tool.Hold):
            tool.validate_mounts({**mounts, '/unexpected': {}})


class Restores(unittest.TestCase):
    def test_no_restore_holds_every_table_lock_in_one_transaction(self):
        text = (RELEASE / 'demo_release.py').read_text()
        self.assertNotIn('--single-transaction', text)
        self.assertEqual(text.count("'pg_restore', '--exit-on-error', '--no-owner'"), 1)

    def test_corrected_arabic_texts_reach_the_running_demo(self):
        update = [line for line in (RELEASE / 'demo_release.py').read_text(encoding='utf-8').splitlines() if "command += ['-u'" in line]
        self.assertEqual(len(update), 1)
        self.assertIn("'--i18n-overwrite'", update[0], 'An update alone keeps every Arabic text that the database already has')

    def test_the_rehearsal_restores_the_upgraded_dump_as_the_switch_over_will(self):
        text = (RELEASE / 'demo_release.py').read_text()
        upgrade = text[text.index('def upgrade_copy('):text.index('def rehearse(')]
        self.assertLess(upgrade.index("'pg_dump', '-Fc'"), upgrade.index("restore(scratch, 'postgres', reload, owner, dump)"))
        cutover = text[text.index('def cutover('):]
        self.assertIn("restore(db, administrator, n['new_db'], owner, dump)", cutover)

    def test_the_lock_table_error_is_named(self):
        def fake(*args, **kwargs):
            return subprocess.CompletedProcess(args, 1, b'', b'ERROR:  out of shared memory\nHINT:  You might '
                                               b'need to increase max_locks_per_transaction.')
        original = tool.subprocess.run
        tool.subprocess.run = fake
        try:
            with self.assertRaises(tool.Hold) as caught:
                tool.run('docker', 'exec', 'x')
        finally:
            tool.subprocess.run = original
        self.assertIn('out of shared memory', str(caught.exception))
        self.assertNotIn('ERROR', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
