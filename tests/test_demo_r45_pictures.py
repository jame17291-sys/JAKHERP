"""R45 demo pictures: the drawing (scripts/demo_r45_drawing.py), the demo phase (scripts/demo_r45_pictures.py) and the
read-only acceptance (deploy/release/r45_checks/pictures.py).

The drawing is tested directly (Pillow only): deterministic, small PNGs without text or metadata, every motif, mark and
vehicle type drawable, nothing fetched. The phase and the acceptance are checked statically: demonstration database
only, as the platform owner, offline, no mail, accounting and project control compared, only empty pictures (or the
engine's initials placeholder) written, verification and acceptance read-only. Native behaviour: jakh_resources
test_demo_pictures (synthetic records); the whole phase was run on a database seeded like the live demo."""
import ast
import hashlib
import io
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
DRAWING = SCRIPTS / 'demo_r45_drawing.py'
SOURCE = SCRIPTS / 'demo_r45_pictures.py'
CHECK = ROOT / 'deploy/release/r45_checks/pictures.py'

try:
    from PIL import Image
except ImportError:  # pragma: no cover - the native runtime always has Pillow
    Image = None


def drawing():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import demo_r45_drawing
    return demo_r45_drawing


def tree():
    return ast.parse(SOURCE.read_text())


def pure(names):
    """The phase's constants and pure helpers, without importing the ERP."""
    body = [node for node in tree().body
            if (isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id in names for target in node.targets))
            or (isinstance(node, ast.FunctionDef) and node.name in names)]
    scope = {'re': re}
    exec(compile(ast.Module(body=body, type_ignores=[]), str(SOURCE), 'exec'), scope)
    return scope


def function(name):
    return ast.unparse(next(node for node in tree().body if isinstance(node, ast.FunctionDef) and node.name == name))


def chunks(data):
    position, found = 8, []
    while position + 8 <= len(data):
        length = int.from_bytes(data[position:position + 4], 'big')
        found.append(data[position + 4:position + 8].decode('latin-1'))
        position += 12 + length
    return found


@unittest.skipIf(Image is None, 'Pillow is not installed')
class Drawing(unittest.TestCase):
    def test_every_picture_is_a_small_plain_png_and_deterministic(self):
        module = drawing()
        pictures = {'portrait': lambda: module.portrait('Layla Hassan', gender='female'),
                    'site portrait': lambda: module.portrait('Arif Hossain', gender='male', hat='yellow'),
                    'neutral portrait': lambda: module.portrait('Demo · Project Manager'),
                    'logo': lambda: module.logo('Arabian Steel Rebar Trading', mark='beam'),
                    'vehicle': lambda: module.vehicle('tanker', 'Oasis Trucks'),
                    'scene': lambda: module.scene('Glazing traceability'),
                    'neutral car make': module.make_icon, 'neutral car make 128': lambda: module.make_icon(128)}
        pictures.update({'product %s' % motif: (lambda motif=motif: module.product(motif, 'seed')) for motif in module.MOTIFS})
        pictures.update({'mark %s' % mark: (lambda mark=mark: module.logo('Seed company', mark=mark)) for mark in module.MARKS})
        pictures.update({'vehicle %s' % kind: (lambda kind=kind: module.vehicle(kind, 'Seed make')) for kind in module.VEHICLES})
        for name, make in pictures.items():
            with self.subTest(name):
                data = make()
                self.assertEqual(data, make(), 'the same input gives the same bytes')
                self.assertLessEqual(len(data), module.LIMIT)
                self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n')
                self.assertLessEqual(set(chunks(data)), {'IHDR', 'PLTE', 'tRNS', 'IDAT', 'IEND'}, 'no text or metadata chunk')
                image = Image.open(io.BytesIO(data))
                self.assertEqual(image.size, module.SCENE if name == 'scene' else (128, 128) if name.endswith('128') else (module.SIZE, module.SIZE))
                self.assertGreater(len(set(image.convert('RGB').getdata())), 8, 'an actual drawing, not a flat tile')

    def test_choices_follow_the_input_only(self):
        module = drawing()
        self.assertNotEqual(module.portrait('Omar Farouk', gender='male'), module.portrait('Khalid Al Mansoori', gender='male'))
        self.assertNotEqual(module.portrait('Ahmed Raza', gender='male'), module.portrait('Ahmed Raza', gender='male', hat='white'))
        self.assertEqual(module.chooser('a', 1).random(), module.chooser('a', 1).random())
        self.assertEqual(module.product('no such motif'), module.product('box'), 'an unknown motif draws a box')
        self.assertEqual(module.make_icon(), module.make_icon(), 'one neutral icon for every car make')
        self.assertNotIn(module.make_icon(), {module.vehicle(kind, 'Seed make') for kind in module.VEHICLES})
        digests = {hashlib.sha256(module.logo('Company %d' % index)).hexdigest() for index in range(12)}
        self.assertGreater(len(digests), 10, 'organisations get different logos')

    def test_nothing_fetched_no_text_no_real_brand(self):
        source = DRAWING.read_text()
        tree_ = ast.parse(source)
        imported = {alias.name.split('.')[0] for node in ast.walk(tree_) if isinstance(node, (ast.Import, ast.ImportFrom))
                    for alias in node.names} | {node.module.split('.')[0] for node in ast.walk(tree_) if isinstance(node, ast.ImportFrom)}
        self.assertLessEqual(imported, {'hashlib', 'io', 'math', 'random', 'PIL', 'Image', 'ImageDraw'})
        for term in ('ImageFont', '.text(', 'urlopen', 'requests', 'socket', 'http', 'random.seed', 'time.', 'datetime', 'os.environ'):
            self.assertNotIn(term, source)
        self.assertNotIn('Odoo', source)


class Phase(unittest.TestCase):
    def test_choices(self):
        scope = pure({'KEY', 'FEATURE', 'LANGUAGES', 'FIELDS', 'STORED_AS_DRAWN', 'SYSTEM_ACCOUNTS', 'PROTECTED_TABLES',
                      'PROTECTED_PREFIXES', 'PLACEHOLDER'})
        self.assertEqual((scope['KEY'], scope['FEATURE']), ('jakh.sales_demo.r45_pictures.v1', 'pictures'))
        self.assertEqual(scope['LANGUAGES'], ('en_US', 'ar_001'))
        self.assertEqual({model for model, _field in scope['FIELDS']},
                         {'hr.employee', 'res.partner', 'product.template', 'product.product', 'fleet.vehicle.model.brand',
                          'res.company', 'discuss.channel', 'survey.survey'})
        self.assertLessEqual(scope['STORED_AS_DRAWN'], set(scope['FIELDS']))
        self.assertIn('base.user_admin', scope['SYSTEM_ACCOUNTS'])
        self.assertEqual(scope['PROTECTED_PREFIXES'], ('account_', 'jakh_project'))
        # The engine's own placeholder, exactly as base avatar.mixin generates it, and nothing else.
        engine = ('<?xml version="1.0" encoding="UTF-8" ?><svg height="180" width="180" xmlns="http://www.w3.org/2000/svg" '
                  'xmlns:xlink="http://www.w3.org/1999/xlink"><rect fill="hsl(212, 46%, 54%)" height="180" width="180"/>'
                  '<text fill="#ffffff" font-size="96" text-anchor="middle" x="90" y="125" font-family="sans-serif">K</text></svg>')
        self.assertTrue(scope['PLACEHOLDER'].match(engine.encode()))
        self.assertFalse(scope['PLACEHOLDER'].match(engine.replace('</svg>', '<image href="photo.png"/></svg>').encode()))
        self.assertFalse(scope['PLACEHOLDER'].match(b'\x89PNG\r\n\x1a\n'))

    def test_who_wears_what(self):
        scope = pure({'SITE_DEPARTMENTS', 'SITE_WORDS', 'HAT_WORDS', 'FEMALE', 'MALE', 'hat_for', 'gender_of'})
        hat = scope['hat_for']
        expected = {('Site Engineer', 'Site'): 'white', ('Land Surveyor', 'Site'): 'white', ('Construction Manager', 'Site'): 'white',
                    ('Plant & Equipment Manager', 'Plant'): 'white', ('General Foreman', 'Site'): 'yellow', ('Site Supervisor', 'Site'): 'yellow',
                    ('MEP Supervisor', 'Site'): 'blue', ('Plant Mechanic', 'Plant'): 'blue', ('Plant Electrician', 'Plant'): 'blue',
                    ('Maintenance Technician', ''): 'blue', ('Workshop Supervisor', ''): 'blue', ('HSE Officer', 'HSE'): 'green',
                    ('QA/QC and HSE Manager', 'HSE'): 'green', ('Safety Officer', 'HSE'): 'green', ('Crane Operator', 'Plant'): 'orange',
                    ('Heavy Vehicle Driver', 'Plant'): 'orange', ('Bus Driver', 'Plant'): 'orange',
                    ('Project Manager', 'Projects'): None, ('Chief Financial Officer', 'Finance'): None, ('Storekeeper', 'Procurement'): None,
                    ('Fleet Coordinator', ''): None, ('Technical Engineer', 'Projects'): None}
        for (title, department), colour in expected.items():
            with self.subTest(title):
                self.assertEqual(hat(title, department), colour)
        gender = scope['gender_of']
        self.assertEqual([gender(name) for name in ('Layla Hassan', 'Omar Farouk', 'Demo · Project Manager', 'Fictional reviewer')],
                         ['female', 'male', None, None])
        self.assertEqual(gender('Layla Hassan', 'male'), 'male', "the employee's recorded sex wins")
        self.assertFalse(scope['FEMALE'] & scope['MALE'], 'a first name is never in both lists')
        self.assertEqual([gender(name) for name in ('Shabana Qureshi', 'Khalifa Al Ketbi', 'Kiran Rao')], ['female', 'male', None],
                         "the R45 partners phase's contact people; an ambiguous name is drawn neutral")

    def test_organisations_and_products(self):
        scope = pure({'MARK_WORDS', 'PRODUCT_WORDS', 'VEHICLE_WORDS', 'CHANNEL_MARKS', 'first_match'})
        match = scope['first_match']
        marks = {'Arabian Steel Rebar Trading': 'beam', 'Emirates Cement Supplies': 'brick', 'Jebel Ali Blocks Factory': 'brick',
                 'Delta Electrical Wholesale': 'bolt', 'BlueShield Waterproofing': 'drop', 'Skyline MEP Contracting': 'drop',
                 'Prime Glass & Aluminium': 'grid', 'Coastal Timber & Formwork': 'leaf', 'Greenline Landscaping': 'leaf',
                 'Safety First PPE Trading': 'shield', 'Sandstone Insurance': 'shield', 'Al Qudra Education Trust': 'peaks',
                 'Emirates Trade Bank': 'columns', 'Titan Piling & Shoring': 'gear', 'Dunes Fleet Leasing': 'road',
                 'Al Noor Engineering Consultants': 'compass', 'Sand Dune Properties': 'house', 'Marina Gate Holdings': 'tower',
                 'Creekside Healthcare': 'hexagon', 'Desert Star Hospitality': 'sun', 'Precision Joinery': 'arch',
                 'Horizon Paints & Coatings': 'wave'}
        for name, mark in marks.items():
            with self.subTest(name):
                self.assertEqual(match(name, scope['MARK_WORDS'], None), mark)
        rules = [(motif, words) for words, motif in scope['PRODUCT_WORDS']]
        products = {'Concrete blocks 200 mm (100 pcs)': 'blocks', 'Ready-mix concrete C40 (m³)': 'concrete',
                    'Reinforcement steel B500 (t)': 'rebar', 'Porcelain tiles 60×60 (m²)': 'tiles', 'Diesel — site fuel': 'fuel',
                    'W01 double-glazed window — 1200 × 1500 mm': 'window', 'Façade and glazing package': 'facade',
                    'Site survey and glazing coordination': 'drawing', 'MEP installation package': 'hvac', 'Joinery package': 'door',
                    'Landscaping package': 'garden', 'Piling package': 'piling', 'Waterproofing package': 'membrane',
                    'Measured construction work': 'building', 'Excavator hired for site works': 'excavator',
                    'Pedestrian safety barrier — 2 m': 'barrier', 'Hydraulic filter - fictional spare': 'filter',
                    'Fictional W01 maintenance handle kit': 'tools', 'Installation subcontract': 'subcontract'}
        for name, motif in products.items():
            with self.subTest(name):
                self.assertEqual(match(name, rules, None), motif)
        module = drawing() if Image else None
        if module:
            self.assertLessEqual({motif for _words, motif in scope['PRODUCT_WORDS']}, set(module.MOTIFS))
            self.assertLessEqual({mark for mark, _words in scope['MARK_WORDS'] + scope['CHANNEL_MARKS']}, set(module.MARKS))
            self.assertLessEqual({kind for kind, _words in scope['VEHICLE_WORDS']}, set(module.VEHICLES))
        vehicles = {'Double-cab pickup 4x4': 'pickup', 'Staff bus 66 seats': 'bus', 'Water tanker 5,000 gallons': 'tanker'}
        for name, kind in vehicles.items():
            self.assertEqual(match(name, scope['VEHICLE_WORDS'], 'car'), kind)

    def test_boundaries(self):
        source = SOURCE.read_text()
        for term in ('require_demo(env)', 'with offline_only(), env.cr.savepoint()', "patch.object(type(env['mail.thread']), '_notify_thread'",
                     'before = financial_baseline(env)', 'protected_before = protected_digest(env)', 'mail_before', 'messages_before',
                     'if prior:', 'env.cr.rollback()', 'inspect rather than repeat', 'replay = run(env)', 'placeholder_counts_as_empty',
                     'drawing.LIMIT', 'row_counts(env) != rows_before'):
            self.assertIn(term, source)
        code = source.split('"""', 2)[2]
        for term in ('action_post', 'action_reset_password', 'send_invitation', '.unlink()', 'UPDATE ', 'INSERT ', 'DELETE ',
                     "'group_ids'", 'su=True', 'signature', 'urlopen', 'requests', 'Odoo'):
            self.assertNotIn(term, code)
        run = next(node for node in tree().body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')
        body = function('run')
        for key in ("'stage': FEATURE", "'accounting_and_project_facts_unchanged': True", "'mail_queued': False", "'invitations_sent': False",
                    'dict(result, already_present=True)', 'still_missing(env, planned)'):
            self.assertIn(key, body)
        apply_ = function('apply')
        self.assertIn('lacks_picture(record, field, placeholder_counts_as_empty=placeholders)', apply_)
        self.assertNotIn('is_engine_logo', SOURCE.read_text(), "car makes are the product's (jakh_resources), not the phase's")
        for name in ('run', 'verify'):
            self.assertIn('makers_logos_left(env)', function(name), "the phase refuses while a car maker's logo is shown")
        self.assertIn('_jakh_makes_showing_maker_logos()', function('makers_logos_left'))
        self.assertIn("placeholders = model in ('hr.employee', 'res.partner')", apply_, 'only people lose the initials placeholder')
        verify = function('verify')
        self.assertNotIn('commit=True', verify)
        for key in ("'stage': FEATURE + '-verification'", "'new_rows_created': 0", "'read_only_transaction': True",
                    "'browser_acceptance_completed': False", 'draw(spec) != data'):
            self.assertIn(key, verify)
        for helper in ('verify', 'plan', 'still_missing', 'team_pictures', 'readers', 'not_pictured', 'protected_digest', 'row_counts',
                       'system_users', 'digest', 'makers_logos_left'):
            text = function(helper)
            for term in ('.write(', '.create(', 'set_str', '.commit(', 'unlink'):
                self.assertNotIn(term, text, (helper, term))

    def test_people_never_pictured(self):
        plan = function('plan')
        self.assertIn('excluded = system_users(env)', plan)
        self.assertIn('row.user_id in excluded', plan)
        users = function('system_users')
        for term in ('_is_superuser()', '_is_admin()', '_is_system()', 'group_platform_owner'):
            self.assertIn(term, users)


class NeutralCarMakes(unittest.TestCase):
    """Product rule, every database (owner, 19 November 2026): no car makers' trademarks; make and model stay as text."""
    MODULE = ROOT / 'addons/jakh_resources'

    def test_runs_on_install_and_every_update_after_fleet(self):
        manifest = ast.literal_eval((self.MODULE / '__manifest__.py').read_text())
        self.assertGreaterEqual(tuple(map(int, manifest['version'].split('.'))), (20, 0, 1, 23, 0))
        self.assertIn('fleet', manifest['depends'], "after the fleet app's data")
        self.assertIn('data/fleet_make_data.xml', manifest['data'])
        data = (self.MODULE / 'data/fleet_make_data.xml').read_text()
        self.assertIn('<function model="fleet.vehicle.model.brand" name="_jakh_neutral_makes"/>', data)
        self.assertNotIn('noupdate', data, 'it must run on every update, not only on install')
        self.assertIn('from . import fleet_makes', (self.MODULE / 'models/__init__.py').read_text())

    def test_only_the_fleet_apps_exact_logos_change(self):
        source = (self.MODULE / 'models/fleet_makes.py').read_text()
        self.assertIn("FLEET_MAKES = 'fleet/data/fleet_cars_data.xml'", source)
        self.assertIn('make.image_128 and make.image_128.content == logos[make.id]', source, "a make's own picture is kept")
        code = source.split('"""', 2)[2]
        for term in ('unlink', "'name'", 'ir.attachment', 'UPDATE ', 'DELETE ', 'Odoo'):
            self.assertNotIn(term, code)

    def test_badge_is_a_small_plain_png(self):
        data = (self.MODULE / 'static/img/neutral_make.png').read_bytes()
        self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n')
        self.assertLessEqual(set(chunks(data)), {'IHDR', 'PLTE', 'tRNS', 'IDAT', 'IEND'})
        self.assertLess(len(data), 8 * 1024)
        if Image:
            self.assertEqual(Image.open(io.BytesIO(data)).size, (128, 128), 'stored as is: image_128 keeps 128 px')
            import PIL
            if PIL.__version__ == '10.2.0':   # the runtime's Pillow (Python 3.12): the file is exactly the generator's output
                self.assertEqual(data, drawing().make_icon(128))

    def test_release_candidate(self):
        tree_ = ast.parse((ROOT / 'deploy/release/r45_pictures_candidate.py').read_text())
        values = {target.id: ast.literal_eval(node.value) for node in tree_.body if isinstance(node, ast.Assign)
                  for target in node.targets if isinstance(target, ast.Name)}
        self.assertEqual(values['VERSION_CHANGES'], {'jakh_resources': '20.0.1.23.0'})
        self.assertLessEqual(set(values['NEW_FILES']), set(values['FILES']))
        for path in values['FILES'] + values['DEMO_TOOLS'] + (values['ACCEPTANCE'],):
            self.assertTrue((ROOT / path).is_file(), path)
        self.assertEqual(values['PARENT_SOURCE'], '05cb28f0308b1c6ca18db9d8478280b5a876145a')


class Acceptance(unittest.TestCase):
    def test_read_only_prefixed_and_compiles(self):
        scope = {}
        exec(compile(CHECK.read_text(), str(CHECK), 'exec'), scope)
        check = scope['CHECK']
        compile(check, 'pictures-check', 'exec')
        for term in ('.write(', '.create(', '.unlink(', '.commit(', 'set_param', 'set_str', 'UPDATE ', 'INSERT ', 'DELETE '):
            self.assertNotIn(term, check)
        self.assertIn('env.cr.rollback()', check)
        self.assertTrue(check.strip().splitlines()[-1].endswith("'read_only': True}"))
        parsed = ast.parse(check)
        assigned = {node.id for node in ast.walk(parsed) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
        assigned |= {node.name for node in ast.walk(parsed) if isinstance(node, ast.FunctionDef)}
        assigned |= {alias.asname for node in ast.walk(parsed) if isinstance(node, (ast.Import, ast.ImportFrom)) for alias in node.names}
        self.assertEqual({name for name in assigned if not name.startswith('r45pic_')}, {'r45_pictures'})
        for message in re.findall(r"assert [^\n]+?, \\?\s*'([^']+)'", check):
            self.assertTrue(message.startswith('pictures:'), message)
        self.assertIn("'jakh.sales_demo.r45_pictures.v1'", check)
        self.assertIn("'fleet/data/fleet_cars_data.xml'", check)
        self.assertIn("r45pic_counts['car_maker_logos'] = len(r45pic_trademarks)", check)
        self.assertIn('assert not r45pic_trademarks', check)
        self.assertIn("r45pic_resources.latest_version == '20.0.1.23.0'", check)
        self.assertNotIn("logo after the demo phase", check, 'car makes hold before and after the demo phase')

    def test_acceptance_and_phase_agree(self):
        """The acceptance recognises the same placeholder and the same size limit as the phase."""
        scope = {}
        exec(compile(CHECK.read_text(), str(CHECK), 'exec'), scope)
        check = scope['CHECK']
        phase = SOURCE.read_text()
        pattern = re.search(r"PLACEHOLDER = re\.compile\(\n(.*?)\)\n", phase, re.S).group(1)
        for line in (part.strip() for part in pattern.splitlines()):
            self.assertIn(line.rstrip(')'), check)
        self.assertIn('r45pic_limit = 60 * 1024', check)
        if Image:
            self.assertEqual(drawing().LIMIT, 60 * 1024)


if __name__ == '__main__':
    unittest.main()
