"""Direct calls, imports and exports by every kind of person, and the same job in three countries."""
from psycopg2 import Error as DatabaseError
from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.service.model import call_kw
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from odoo.tools import mute_logger
from .test_sharing import SharingCase
from .test_workboard import WorkboardCase

REFUSED = (AccessError, UserError, ValidationError)


class MatrixCase(WorkboardCase, SharingCase):

    def busy_batch(self):
        """One batch with a decided lot, a rejected lot, goods outside, a recall, scrap and waste."""
        self.supply(20, 10)
        lot = self.run_batch(10)[0]
        self.time_passes()
        bad = self.split(lot, [('PC-CHIP', 1)])
        self.decide(lot, 'pass', 'QC-1')
        self.decide(bad, 'reject', 'NCR-1')
        rejection = self.release.inspections.filtered(lambda row: row.result == 'reject')
        self.env['jakh.fabrication.replacement'].with_user(self.inspector).create(dict(
            release_id=self.release.id, inspection_id=rejection.id, cause='handling', reason='Cast one unit again'))
        self.env['jakh.fabrication.scrap'].with_user(self.inspector).create(dict(
            release_id=self.release.id, kind='reject', inspection_id=rejection.id, quantity=1, cause='handling', note='Chipped'))
        self.send(self.panel, 2, lot)
        self.env['jakh.fabrication.notice'].with_user(self.inspector).create(dict(
            supplier_id=self.supplier.id, reference='SR-1', reason='Weak bars', lot_ids=[Command.set(self.heat.ids)])).action_raise()
        self.env['jakh.fabrication.waste'].with_user(self.store).create(dict(
            project_id=self.project.id, stream='concrete', route='recycle', mass_kg=100, carrier_id=self.coater.id,
            manifest='WTN-1', destination='Crushing yard'))
        self.env.flush_all()
        return lot

    def records(self):
        """One record of every fabrication type that has one, read with full rights."""
        names = sorted(name for name in self.env.registry if name.startswith('jakh.fabrication.') and not self.env[name]._abstract)
        return {name: self.env[name].sudo().search([], limit=1) for name in names}

    def state(self):
        """Everything a refused call must leave alone."""
        self.env.flush_all()
        tables = {self.env[name]._table for name in self.records() if self.env[name]._auto and not self.env[name]._transient}
        tables |= {'stock_move', 'stock_picking', 'account_move', 'account_analytic_line', 'jakh_project_control_entry', 'mrp_production',
                   'purchase_order', 'stock_quant', 'stock_lot'}
        found = {}
        for table in sorted(tables):
            self.env.cr.execute('SELECT count(*), max(write_date) FROM "%s"' % table)
            found[table] = self.env.cr.fetchone()
        return found

    def actions(self, model):
        """The names a browser or a script can call on one type that this addon defines or changes."""
        return sorted({name for base in type(model).mro() if base.__module__.startswith('odoo.addons.jakh_manufacturing')
                       for name, value in vars(base).items()
                       if callable(value) and name.startswith(('action_', 'button_')) and not getattr(value, '_api_private', False)})

    def attempt(self, user, record, name, *args):
        """Call like a browser does. Returns the answer, or None when the call was refused."""
        self.env.flush_all()
        self.env.invalidate_all()
        try:
            with mute_logger('odoo.sql_db'), self.env.cr.savepoint():
                model = record.with_user(user).with_context(lang=self.language).browse()
                ids = [] if getattr(getattr(model, name), '_api_model', False) else [record.ids]
                return call_kw(model, name, [*ids, *args], {})
        except (*REFUSED, DatabaseError, ValueError):  # A hand-made call on a record without the link it asks for.
            return None


@tagged('post_install', '-at_install', 'jakh')
class TestMatrix(MatrixCase):

    def test_outsiders_reach_nothing(self):
        self.busy_batch()
        company = self.env['res.company'].create(dict(name='Other contractor'))
        people = [new_test_user(self.env, login='fab.' + login, groups=groups, **values) for login, groups, values in (
            ('portal', 'base.group_portal', {}), ('public', 'base.group_public', {}),
            ('foreign', 'jakh_core.group_manager,mrp.group_mrp_manager,jakh_core.group_quality,jakh_core.group_finance', dict(
                company_id=company.id, company_ids=[Command.set(company.ids)])))]
        rows, reached = self.records(), []
        self.assertGreaterEqual(len([row for row in rows.values() if row]), 12)
        for user in people[:2]:
            for name in rows:
                for operation in ('read', 'create', 'write', 'unlink'):
                    self.assertFalse(self.env[name].with_user(user).has_access(operation), (user.login, name, operation))
        before = self.state()
        for user in people:
            for name, row in rows.items():
                if not row or self.env[name]._transient:
                    continue
                for call, args in (('read', (['display_name'],)), ('export_data', (['id', 'display_name'],)), ('write', ({'display_name': 'X'},)),
                                   ('unlink', ()), *((action, ()) for action in self.actions(row))):
                    # A manager elsewhere may use the shared entry points. They open that manager's own company.
                    own = user == people[2] and getattr(getattr(row, call), '_api_model', False)
                    if self.attempt(user, row, call, *args) is not None and not own:
                        reached.append((user.login, name, call))
                try:
                    found = self.env[name].with_user(user).search_count([('id', '=', row.id)])
                except AccessError:
                    found = 0
                if found:
                    reached.append((user.login, name, 'search'))
        self.assertFalse(reached)
        self.assertEqual(self.state(), before)
        for user in people[:2]:
            self.refuse(lambda user=user: self.env['ir.actions.report'].with_user(user)._render_qweb_html(
                'jakh_manufacturing.batch_trace', self.release.ids), AccessError)
            attached = self.env['ir.attachment'].sudo().create(dict(
                name='Test.txt', raw=b'Private', res_model=self.release._name, res_id=self.release.id))
            self.refuse(lambda user=user, attached=attached: attached.with_user(user).read(['raw']), AccessError)

    def test_readers_change_nothing(self):
        """An auditor and an estimator may open windows. No call of theirs changes a record."""
        self.busy_batch()
        people = [self.staff('auditor'), self.staff('estimator')]
        rows, before = self.records(), self.state()
        orders = self.release.sudo().orders
        for user in people:
            for row in (*rows.values(), orders[:1], orders.workorder_ids[:1]):
                if not row or row._transient:
                    continue
                for name in self.actions(row):
                    self.attempt(user, row, name)
                    after = self.state()
                    self.assertEqual(after, before, (user.login, row._name, name))

    def test_an_import_cannot_decide(self):
        """An imported file has the rights of the person who imports it. It cannot set a stage, a decision or a signature."""
        self.busy_batch()
        self.env['jakh.fabrication.criterion']  # Limits are locked with the engineering stage as well.
        people = (self.manager, self.approver, self.inspector, self.finance)
        for user in people:
            user.sudo().group_ids |= self.env.ref('base.group_allow_export')
        tried = 0
        for name, row in self.records().items():
            model = self.env[name]
            field = next((model._fields[key] for key in ('state', 'result') if key in model._fields and model._fields[key].store), None)
            if not row or not field or model._transient or not model._auto:
                continue
            xmlid = 'fabrication_check.%s' % name.replace('.', '_')
            module, key = xmlid.split('.')
            self.env['ir.model.data'].sudo().create(dict(module=module, name=key, model=name, res_id=row.id))
            for other in dict(field._description_selection(self.env)):
                if other == row[field.name]:
                    continue
                for user in people:
                    self.env.flush_all()
                    self.env.invalidate_all()
                    kept = row[field.name]
                    try:
                        with mute_logger('odoo.sql_db'), self.env.cr.savepoint():
                            answer = self.env[name].with_user(user).with_context(lang='en_US').load(['id', field.name], [[xmlid, other]])
                    except (*REFUSED, DatabaseError):
                        answer = dict(ids=False)
                    self.env.invalidate_all()
                    tried += 1
                    self.assertFalse(answer['ids'], (user.login, name, other))
                    self.assertEqual(row[field.name], kept, (user.login, name, other))
        self.assertGreater(tried, 60)

    def test_an_export_shows_what_the_screen_shows(self):
        lot = self.busy_batch()
        names = ['mark', 'project_id/name', 'state', 'completed', 'cleared', 'rejected', 'inspections/result']
        people = {code: self.staff(code) for code in ('production_manager', 'quality_hse', 'auditor')}
        for code, user in people.items():
            batch = self.release.with_user(user).with_context(lang=self.language)
            data = batch.export_data(names)['datas']
            self.assertEqual((data[0][0], data[0][1], float(data[0][3]), float(data[0][5])), (batch.mark, batch.project_id.name, 10, 1), code)
            stages = dict(batch._fields['state']._description_selection(batch.env))
            self.assertEqual(data[0][2], stages[batch.state])
            self.assertEqual(any('\u0600' <= char <= '\u06ff' for char in data[0][2]), self.language == 'ar_001')
        # A cost column stays with Finance in an export as well.
        self.refuse(lambda: self.release.with_user(people['quality_hse']).export_data(['cost_difference']), AccessError)
        self.assertTrue(lot)


class CountryCase(SharingCase):
    country, currency, zone = 'AE', 'AED', 'Asia/Dubai'
    late = True

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        (cls.manager | cls.pm | cls.approver | cls.inspector | cls.operator | cls.receiver).tz = cls.zone

    def setUp(self):
        super().setUp()
        (self.finance | self.clerk).tz = self.zone  # A colleague left on UTC is a day behind after midnight.


@tagged('post_install', '-at_install', 'jakh')
class TestCountry(CountryCase):

    def test_one_job_from_purchase_to_site(self):
        """Prices, journals, the project and the printed trace use the company's currency. A foreign bill is converted once."""
        company = self.env.company
        self.assertEqual((company.currency_id.name, company.country_id.code), (self.currency, self.country))
        steel, _fittings = self.stock_up()
        lots = self.make_and_release()
        self.accept_at_site(lots)
        self.check('site', 1000, 1000, 1000, 1000)
        self.bill(steel, 36)
        record = self.correct()
        self.assertEqual((record.currency_id, record.project_cost), (company.currency_id, 120))
        self.check('site', 1120, 1120, 1120, 1120)
        self.assertEqual(record.sudo().move_id.line_ids.currency_id, company.currency_id)
        page = self.env['ir.actions.report'].with_user(self.manager).with_context(lang=self.language)._render_qweb_html(
            'jakh_manufacturing.batch_trace', self.release.ids)[0].decode()
        self.assertIn(lots[0].name, page)
        others = {'AED', 'SAR', 'EGP'} - {self.currency}
        self.assertFalse([name for name in others if name in page])


@tagged('post_install', '-at_install', 'jakh')
class TestCountrySaudi(TestCountry):
    country, currency, zone, language = 'SA', 'SAR', 'Asia/Riyadh', 'ar_001'
    allow_inherited_tests_method = True


@tagged('post_install', '-at_install', 'jakh')
class TestCountryEgypt(TestCountry):
    country, currency, zone, language = 'EG', 'EGP', 'Africa/Cairo', 'ar_001'
    allow_inherited_tests_method = True


@tagged('post_install', '-at_install', 'jakh')
class TestMatrixArabic(TestMatrix):
    language = 'ar_001'
    allow_inherited_tests_method = True
