"""R45 demo phases (partners, thin screens): the release contract and fictional-data rules, without a database.

The phases import the engine; here they are loaded with stand-ins for the engine and the shared demo helpers, so
their data and pure helpers can be checked portably. Their database behaviour is proven natively (the rehearsal).
"""
import ast
import importlib.util
from pathlib import Path
import re
import sys
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PHASES = {'partners': ROOT / 'scripts/demo_r45_partners.py', 'screens': ROOT / 'scripts/demo_r45_screens.py',
          'people': ROOT / 'scripts/demo_r45_people.py'}


def stand_ins():
    """Modules the phases import, as empty stand-ins (attributes are only used inside run/verify)."""
    names = ['odoo', 'odoo.exceptions', 'odoo.tools', 'odoo.addons', 'odoo.addons.jakh_core',
             'odoo.addons.jakh_core.chatter_history', 'expand_sales_demo', 'extend_demo_readiness', 'seed_construction_demo']
    modules = {name: types.ModuleType(name) for name in names}
    modules['odoo'].Command = object
    modules['odoo'].fields = types.SimpleNamespace()
    modules['odoo.exceptions'].UserError = type('UserError', (Exception,), {})
    modules['odoo.tools'].SQL = object
    modules['odoo.addons'].jakh_core = modules['odoo.addons.jakh_core']
    modules['odoo.addons.jakh_core'].chatter_history = modules['odoo.addons.jakh_core.chatter_history']
    modules['expand_sales_demo'].financial_baseline = None
    modules['extend_demo_readiness'].require_demo = None
    modules['seed_construction_demo'].offline_only = None
    return modules


def load(name):
    path = PHASES[name]
    with mock.patch.dict(sys.modules, stand_ins()):
        sys.path.insert(0, str(ROOT / 'scripts'))
        try:
            spec = importlib.util.spec_from_file_location('r45_' + name, path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        finally:
            sys.path.remove(str(ROOT / 'scripts'))
    return module


class TestR45PhaseContract(unittest.TestCase):
    def test_each_phase_reports_what_a_release_requires(self):
        # Like R44's require_feature_phase: run() reports no mail, no invitation and unchanged accounting; verify() is
        # read-only and creates nothing; both refuse superuser and other companies through require_demo.
        for name, path in PHASES.items():
            source = path.read_text()
            functions = {node.name: ast.unparse(node) for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)}
            self.assertIn("KEY = 'jakh.sales_demo.r45_", source, name)
            for key in ("'mail_queued'", "'invitations_sent'", "'accounting_and_project_facts_unchanged'", 'financial_baseline(env)',
                        'offline_only()', "'_notify_thread'", 'require_demo(env)', 'already_present=True'):
                self.assertIn(key, functions['run'], (name, key))
            for key in ("'new_rows_created'", "'read_only_transaction'", 'require_demo(env)', 'replay = run(env)'):
                self.assertIn(key, functions['verify'], (name, key))
            self.assertNotIn('sudo().write', source, name)
            self.assertNotIn('commit=True', functions['verify'], name)

    def test_phases_never_send_mail_or_write_accounting_tables(self):
        for name, path in PHASES.items():
            source = path.read_text()
            for forbidden in ('send_mail', 'force_send', 'action_post', 'button_confirm', 'action_approve(', 'UPDATE account',
                              'INSERT INTO account', 'jakh_project_control_entry'):
                self.assertNotIn(forbidden, source, (name, forbidden))


class TestR45FictionalPartners(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.phase = load('partners')

    def test_every_organisation_is_complete_and_fictional(self):
        phase = self.phase
        people, refs, slugs = set(), set(), set()
        for index, (name, profile) in enumerate(phase.PROFILES.items()):
            self.assertIn(profile['role'], phase.OWNER, name)
            self.assertIn(profile['emirate'], phase.EMIRATES, name)
            self.assertTrue(profile['street'] and profile['area'] and profile['contacts'], name)
            self.assertNotIn(profile['ref'], refs)
            self.assertNotIn(profile['slug'], slugs)
            refs.add(profile['ref'])
            slugs.add(profile['slug'])
            serial, trn = phase.numbering(index)
            self.assertRegex(trn, phase.TRN)
            self.assertRegex('+971 %d 000 %04d' % (phase.EMIRATES[profile['emirate']][1], serial), phase.PHONE)
            for person, function in profile['contacts']:
                self.assertNotIn(person, people, 'one fictional person, one organisation')
                people.add(person)
                self.assertTrue(function)
                self.assertTrue(phase.email_of(person, profile['slug']).endswith('.example'))
            for key in profile['tags']:
                self.assertIn(key, phase.TAGS, name)
            if profile['role'] in ('supplier', 'subcontractor'):
                self.assertTrue(profile.get('goods') and profile.get('lead') and profile.get('topic'), name)
                self.assertIn('buyer', profile, name)
            if profile['role'] == 'client':
                self.assertIn(profile.get('term'), phase.TERMS, name)
                self.assertIn('sales', profile, name)
            self.assertTrue(phase.note(profile, name).startswith('<p>'), name)

    def test_trn_and_phone_rules_cannot_reach_a_real_number(self):
        phase = self.phase
        # A UAE subscriber number never starts with 0; a TRN with ten zeros after the leading 1 is not issued.
        self.assertRegex('+971 4 000 0101', phase.PHONE)
        self.assertNotRegex('+971 4 321 0101', phase.PHONE)
        self.assertRegex('100000000000013', phase.TRN)
        self.assertNotRegex('100345678912343', phase.TRN)
        self.assertTrue(phase.reserved_email('info@crescentbay.example'))
        self.assertTrue(phase.reserved_email('mep.subconsultant@example.com'))
        self.assertFalse(phase.reserved_email('someone@gmail.com'))

    def test_every_tag_has_arabic(self):
        for key, (english, arabic) in self.phase.TAGS.items():
            self.assertTrue(english and arabic, key)
            self.assertRegex(arabic, '[؀-ۿ]', key)

    def test_contact_people_are_not_named_like_the_named_colleagues(self):
        # The seed's named colleagues (scripts/seed_sales_demo.PEOPLE) keep their names to themselves.
        source = (ROOT / 'scripts/seed_sales_demo.py').read_text()
        colleagues = set(re.findall(r"'([A-Z][a-z]+ [A-Z][A-Za-z ]+)'", source.split('PEOPLE = {', 1)[1].split('}', 1)[0]))
        self.assertGreater(len(colleagues), 20)
        contacts = {person for profile in self.phase.PROFILES.values() for person, _function in profile['contacts']}
        self.assertFalse(colleagues & contacts)


class TestR45Screens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.phase = load('screens')

    def test_every_screen_names_a_model_and_the_minimum(self):
        phase = self.phase
        self.assertGreaterEqual(phase.MINIMUM, 3)
        self.assertGreaterEqual(len(phase.SCREENS), 20)
        for screen, (model, domain) in phase.SCREENS.items():
            self.assertRegex(model, r'^[a-z_]+(\.[a-z_]+)+$', screen)
            self.assertIsInstance(domain, list, screen)
        self.assertEqual([name for name, _filler in phase.FILLERS], ['configuration', 'sales', 'commercial', 'procurement'])

    def test_requisitions_stop_before_approval(self):
        # Approving a requisition commits budget (project-control rows): the phase submits only.
        source = ast.unparse([node for node in ast.parse(PHASES['screens'].read_text()).body
                              if isinstance(node, ast.FunctionDef) and node.name == 'requisitions'][0])
        self.assertIn('action_submit()', source)
        self.assertNotIn('action_approve', source)
        self.assertNotIn('action_release', source)


class TestR45People(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.phase = load('people')

    def test_courses_and_assessments_are_bilingual_and_scored(self):
        for name, arabic, days, content, content_ar in self.phase.COURSES:
            self.assertRegex(arabic + content_ar, '[\u0600-\u06ff]', name)
            self.assertTrue(1 <= days <= 36500)
        for title, arabic, questions in self.phase.ASSESSMENTS:
            self.assertRegex(arabic, '[\u0600-\u06ff]', title)
            for text, *answers in questions:
                self.assertEqual(sum(1 for _value, correct in answers if correct), 1, text)

    def test_never_writes_the_administrators_own_employee(self):
        source = PHASES['people'].read_text()
        self.assertIn("('user_id.login', '=like', STAFF + '%')", source)
        self.assertIn("'id', 'not in', exclude.ids", source)

    def test_every_screen_reaches_the_minimum(self):
        self.assertGreaterEqual(self.phase.MINIMUM, 3)
        self.assertGreaterEqual(len(self.phase.SCREENS), 9)


if __name__ == '__main__':
    unittest.main()
