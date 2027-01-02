"""One small steel job for the steelwork screens of Manufacturing (2 January 2027): a canopy of 19 pieces, on its way from the drawing to the site.

Its 3D model was read, checked by a second person and sent to the workshop. The columns were made as one batch from steel with mill
certificates; they went to the site on the first truck, where one arrived damaged. Three beams are on the road on the second truck and a
third truck is planned. The other pieces stand at every step between the saw and the paint, so the 3D picture shows every colour. One
cutting file does not fit the list, one certificate waits for Quality and one heat has none. A second list, for the stairs, waits for the
person who sends it to the workshop, and a tender for four more canopies is priced from the same steel.

A script of its own: the workshop examples run once, so a demonstration that has them would never get these. It uses what those examples
(demo_workshop.py) hold and makes what is missing, so it also works on a demonstration without them. Every step is the normal action of the person whose job it is. As the platform owner (never superuser),
demonstration database and company only, offline, no mail. Earlier accounting and project-control rows are compared and must be
unchanged. Default rolls back. A replay finds the records and changes nothing. verify() is read-only.
"""
import io
import json
import zipfile
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tools import BinaryBytes
import demo_steel_files as office
from demo_people_and_contracts import quiet
from demo_workshop import WORKSHOP_PEOPLE, Workshop
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from uae_calendar import working_days

KEY = 'jakh.sales_demo.steel.v1'
PROJECT = 'Creekside Storage Canopy'
TENDER = 'Four storage canopies, phase 2'
MILL = 'Amber Coast Steelworks'
PEOPLE = ('director', 'project_manager', 'purchase_manager', 'storekeeper', 'quality_hse', 'technical_engineer', 'tendering_manager')
# Section, name in the store, code, price of one kg, kilos bought, heat, length of a bar or sheet, width of a sheet.
STEEL = (('HEB200', 'Steel column section HEB 200, 12 m bar', 'ST-HEB200', 3.9, 2250, 'HEAT-5521', 12000, 0),
         ('PL', 'Steel plate S355, 12 and 20 mm', 'ST-PLATE', 4.1, 420, 'HEAT-5570', 2400, 1200),
         ('IPE300', 'Steel beam section IPE 300, 12 m bar', 'ST-IPE300', 3.8, 1080, 'HEAT-5534', 12000, 0),
         ('IPE270', 'Steel beam section IPE 270, 12 m bar', 'ST-IPE270', 3.8, 940, 'HEAT-5540', 12000, 0),
         ('SHS100*5', 'Steel hollow section 100×100×5, 6 m bar', 'ST-SHS100', 4.4, 560, 'HEAT-5562', 6000, 0))
# The pieces that are not on the first truck, and how far each is. The rest of them is still to be made.
PROGRESS = {'B1/1': 'loaded', 'B1/2': 'loaded', 'B2/1': 'loaded', 'B1/3': 'passed', 'B2/2': 'passed', 'B1/4': 'finished', 'B2/3': 'finished',
            'P1/1': 'made', 'P1/2': 'made', 'P1/3': 'cut', 'P1/4': 'cut'}
PRICES = ('Beams and columns', '', 3900, 3, 22), ('Hollow sections', 'SHS', 4500, 4, 26), ('Plates', 'PL', 4200, 12, 30)
# Each screen and the fewest records it must show.
SCREENS = {'jakh.steel.list': 2, 'jakh.steel.mark': 7, 'jakh.steel.piece': 19, 'jakh.steel.machine.file': 4, 'jakh.steel.load': 3, 'jakh.steel.certificate': 3,
           'jakh.steel.section': 5, 'jakh.steel.price': 3, 'jakh.steel.takeoff': 1}


def fail(message):
    raise UserError('Steel examples: %s' % message)


class Steel(Workshop):
    def __init__(self, env, manifest):
        self.env, self.company = env, env['res.company'].browse(manifest['company_id'])
        self.real_today = fields.Date.context_today(env.user)
        self.people = {code: self._person(code) for code in PEOPLE}
        self.people.update({code: self._workshop_person(code, *who) for code, who in WORKSHOP_PEOPLE.items()})
        self.warehouse = env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        self.store, self.unit = self.warehouse.lot_stock_id, env.ref('uom.product_uom_unit')
        self.records = {}
        self.hinge = self.dowel = self.insert = env['product.product']
        self.surroundings()

    def surroundings(self):
        """What the workshop examples hold already is used. What a demonstration with another history lacks is made here."""
        env, company = self.env, self.company
        expense = self.account('500191', 'Workshop material and labour', 'expense_direct_cost')
        for place, account in ((company.scrap_location_id, self.account('500192', 'Scrap and rejected goods', 'expense')),
                               (env['product.product'].with_company(company).new({}).property_stock_production,
                                self.account('121191', 'Workshop work in progress', 'asset_current'))):
            if place and not place.valuation_account_id:
                place.valuation_account_id = account
        self.materials, self.products = (self.found('product.category', {'name': name}, {
            'property_cost_method': 'average', 'property_valuation': 'real_time', 'property_account_expense_categ_id': expense.id,
            'property_stock_valuation_account_id': company.account_stock_valuation_id.id}) for name in ('Workshop materials', 'Workshop products'))
        self.saw, self.weld = (self.found('mrp.workcenter', {'code': code}, {
            'name': name, 'costs_hour': rate, 'expense_account_id': expense.id, 'company_id': company.id})
            for code, name, rate in (('SAW', 'Saw', 75), ('WELD', 'Welding bay', 110)))
        self.site = self.found('stock.location', {'name': 'Project consumption', 'usage': 'inventory', 'company_id': company.id}, {'valuation_account_id': expense.id})
        self.supplier = self.fixings = self.found('res.partner', {'name': 'Falcon Bay Steel Supplies'}, {'is_company': True, 'supplier_rank': 1})
        self.client = self.found('res.partner', {'name': 'Harbour Logistics Parks'}, {'is_company': True, 'customer_rank': 1})
        keeper = self.people['quality_hse'].id
        self.calliper, self.tape = (self.found('jakh.quality.gauge', {'serial': serial}, {
            'name': name, 'kept_by': keeper, 'certificate': certificate, 'laboratory': 'Example calibration laboratory',
            'calibrated_on': self.real_today - timedelta(days=60), 'valid_until': self.real_today + timedelta(days=300)}, 'quality_hse')
            for name, serial, certificate in (('Digital calliper 300 mm', 'CAL-0147', 'EX-2107'), ('Steel tape 10 m, class I', 'TAP-0032', 'EX-2188')))

    def found(self, model, facts, values, person=None):
        """The record with these facts, of this company or of none in particular, or a new one."""
        Model = self.by(person)[model] if person else self.env[model]
        scope = [('company_id', 'in', (False, self.company.id))] if 'company_id' in Model._fields else []
        return Model.search(scope + [(name, '=', value) for name, value in facts.items()], order='id', limit=1) or Model.create({**facts, **values})

    # ------------------------------------------------------------ the store

    def steel(self):
        """The sections in the store, each with its heat, and the steel maker's certificates."""
        kilo, self.stock, sections = self.env.ref('uom.product_uom_kgm'), {}, []
        for section, name, code, price, _kilos, _heat, length, width in STEEL:
            self.stock[section] = self.env['product.product'].create({
                'name': name, 'default_code': code, 'type': 'consu', 'is_storable': True, 'company_id': self.company.id, 'categ_id': self.materials.id,
                'standard_price': price, 'tracking': 'lot', 'uom_id': kilo.id, 'purchase_method': 'receive', 'needs_certificate': True,
                'taxes_id': [Command.clear()], 'supplier_taxes_id': [Command.clear()]})
            names = ('PL20*320', 'PL12*200', 'PL12*150', 'PL12*135') if section == 'PL' else (section,)
            sections += [{'name': each, 'product_id': self.stock[section].id, 'stock_length_mm': length, 'stock_width_mm': width} for each in names]
        self.keep('sections', self.by('technical_engineer')['jakh.steel.section'].create(sections))
        with self.on(27):
            for section, _name, _code, price, kilos, heat, _length, _width in STEEL:
                checks = self.order_check(self.buy(self.stock[section], kilos, price, heat))
                if checks:  # Only where the demonstration checks what it receives.
                    self.answer(checks)
        store, heat_of = self.by('storekeeper')['jakh.steel.certificate'], {row[0]: row[5] for row in STEEL}
        found = store.browse()
        for number, day, rows, accepted in (
                ('MC-24118', 26, (('HEB200', .16, 1.42, 388, 521, 26), ('PL', .15, 1.38, 392, 530, 25)), True),
                ('MC-24131', 26, (('IPE300', .17, 1.44, 381, 517, 27),), True), ('MC-24140', 2, (('IPE270', .16, 1.40, 379, 514, 26),), False)):
            with self.on(day):
                heats = [heat_of[row[0]] for row in rows]
                shown = [(heat_of[row[0]], 'Plate 12 and 20 mm' if row[0] == 'PL' else row[0], *row[1:]) for row in rows]
                row = store.create({
                    'name': number, 'supplier_id': self.supplier.id, 'mill': MILL, 'kind': '3.1', 'issued_on': fields.Date.today() - timedelta(days=20),
                    'heats': ', '.join(heats), 'grade': office.GRADE + 'J2', 'file': BinaryBytes(office.certificate(number, MILL, shown)),
                    'filename': number + '.pdf'})
                row.action_find_lots()
            if accepted:
                with self.on(day - 1):
                    self.act('quality_hse', row).action_accept()
            found |= row
        self.keep('certificates', found)

    # ------------------------------------------------------------ the project

    def project_work(self):
        director = self.by('director')
        with self.on(40):
            project = director['project.project'].create({
                'name': PROJECT, 'company_id': self.company.id, 'user_id': self.people['project_manager'].id, 'privacy_visibility': 'employees',
                'date_start': fields.Date.today(), 'date': self.real_today + timedelta(days=45)})
            if not project.account_id:
                project.sudo().account_id = self.env['account.analytic.account'].sudo().create({
                    'name': PROJECT, 'company_id': self.company.id, 'plan_id': self.env['account.analytic.plan'].sudo().search([], limit=1).id})
            wbs = director['jakh.wbs'].create({'name': 'Canopy steelwork', 'code': 'STEEL', 'project_id': project.id, 'budget_amount': 42000})
            wbs.action_release()
            places = director['jakh.project.location'].create([{'name': name, 'code': code, 'project_id': project.id}
                                                               for name, code in (('Grid line A', 'GRID-A'), ('Grid line B', 'GRID-B'))])
            sales = self.env['account.journal'].search([('company_id', '=', self.company.id), ('type', '=', 'sale')], limit=1)
            contract = director['jakh.project.contract'].create({
                'name': PROJECT, 'project_id': project.id, 'partner_id': self.client.id, 'journal_id': sales.id, 'income_account_id': sales.default_account_id.id,
                'line_ids': [Command.create({'code': code, 'name': name, 'wbs_id': wbs.id, 'quantity': quantity, 'unit_price': price, 'uom_id': self.unit.id})
                             for code, name, quantity, price in (('S-01', 'Canopy columns', 6, 3400), ('S-02', 'Canopy beams', 7, 2900), ('S-03', 'Purlins', 6, 950))]})
            contract.action_activate()
        self.project, self.contract, self.wbs, self.places = project, contract, wbs, places
        self.keep('project', project)

    # ------------------------------------------------------------ the drawing office

    def lists(self):
        """The canopy's model becomes the list in the workshop. The stairs wait for the second person."""
        lists = self.by('technical_engineer')['jakh.steel.list']
        with self.on(25):
            canopy = lists.create({'title': 'Canopy steelwork', 'project_id': self.project.id, 'source': BinaryBytes(office.model()), 'source_name': 'storage-canopy.ifc'})
            canopy.action_read_file()
        with self.on(24):
            self.act('director', canopy).action_issue()
        with self.on(23):
            pack = io.BytesIO()
            with zipfile.ZipFile(pack, 'w') as files:
                for name, content in office.cutting_files().items():
                    files.writestr(name, content)
            canopy.write({'machine_upload': BinaryBytes(pack.getvalue()), 'machine_upload_name': 'canopy-cutting-files.zip'})
            canopy.action_add_machine_files()
            plans = self.env['jakh.fabrication.cutting'].browse(self.act('production_manager', canopy).action_cutting_plans()['domain'][0][2])
            for plan in self.act('production_manager', plans):
                plan.action_calculate()
        with self.on(1):
            stairs = lists.create({'title': 'Stairs and handrail', 'project_id': self.project.id, 'source': BinaryBytes(office.stairs()), 'source_name': 'canopy-stairs.csv'})
            stairs.action_read_file()
        self.list, self.plans = canopy, plans
        self.keep('lists', canopy | stairs)
        self.keep('cutting_plans', plans)

    def drawing(self, code, name, wbs, document=None, number='R1'):
        """The drawing that the workshop screen opens."""
        writer = self.by('technical_engineer')
        document = writer['jakh.document'].create({'name': name, 'code': code, 'project_id': self.project.id, 'wbs_id': wbs.id, 'kind': 'drawing'})
        revision = writer['jakh.document.revision'].create({
            'name': number, 'document_id': document.id, 'summary': 'Issued for the workshop', 'due_date': fields.Date.today(),
            'reviewer_id': self.people['director'].id, 'issued_for_construction': True})
        writer['ir.attachment'].create({'name': code + '.pdf', 'raw': office.column_drawing(), 'res_model': revision._name, 'res_id': revision.id})
        revision.action_submit()
        self.act('director', revision).action_approve()
        return revision

    # ------------------------------------------------------------ the workshop

    def piece(self, *names):
        found = self.env['jakh.steel.piece'].search([('project_id', '=', self.project.id), ('name', 'in', names)], order='name')
        return found if len(found) == len(names) else fail('a piece is missing: %s' % ', '.join(names))

    def scan(self, code, mode, names, **values):
        for name in names:
            self.by(code)['jakh.steel.screen'].scan(mode, name, **values)

    def saw_list(self, *sections, batch=None):
        """The cutting plans of these sections are released, and the operator confirms that they were cut."""
        for plan in self.plans.filtered(lambda row: row.title.rsplit(' ', 1)[-1] in sections):
            maker = self.act('production_manager', plan)
            if batch and plan.kind == 'bar':
                maker.release_id = batch
            maker.action_release()
            self.act('production_operator', plan).action_cut()

    def columns(self):
        """Six columns as one batch, from the cutting plan to the decision of Quality."""
        mark = self.list.mark_ids.filtered(lambda row: row.name == 'C1')
        six = ['C1/%d' % number for number in range(1, 7)]
        with self.on(22):
            recipe = self.env['mrp.bom'].browse(self.act('production_manager', mark).action_make_bom()['domain'][0][2])
            recipe.product_id.categ_id = self.products
            recipe.write({'operation_ids': [Command.create({
                'name': name, 'workcenter_id': centre.id, 'time_mode': 'manual', 'time_cycle_manual': minutes, 'cost_mode': 'actual', 'sequence': order})
                for order, (name, centre, minutes) in enumerate((('Cut and drill', self.saw, 25), ('Weld the plates', self.weld, 50)), 1)]})
            drawing = self.drawing('SC-101', 'Column C1', self.wbs)
            request = self.request(self.contract.line_ids.sorted('id')[0], (3, 3), 2100)
            batch = self.batch(request, recipe, drawing, (3, 3), trade='steel', mark='C1', specification='HEB200, S355', width_mm=200, height_mm=4232, depth_mm=200,
                               mass_kg=277)
            order = self.approve(batch)
            self.act('technical_engineer', mark).release_id = batch
            self.components(batch, order, 'IN-C1')
        with self.on(19):
            self.saw_list('HEB200', 'PL20*320', 'PL12*200', batch=batch)
            self.scan('production_operator', 'work', six, step='cut')
        with self.on(18):
            self.finish(order, (('COL-01', 6),))
            self.scan('production_operator', 'work', six, step='made')
        with self.on(17):
            self.scan('production_operator', 'work', six, step='finished')
            self.act('production_manager', self.piece(*six)).write({'lot_id': self.lot(recipe.product_id, 'COL-01').id})
        with self.on(16):
            checker, lot = self.act('quality_hse', batch), self.lot(recipe.product_id, 'COL-01')
            checker.write({'process_ref': 'QA-C1', 'finish_ref': 'DFT-C1'})
            self.by('quality_hse')['jakh.fabrication.inspection'].create({'release_id': batch.id, 'lot_id': lot.id, 'result': 'pass', 'reference': 'QC-C1'})
            checker.evidence = 'All six columns measured, welds and paint checked.'
            checker.action_release()
            self.act('quality_hse', self.piece(*six)).action_pass()
        with self.on(15):
            self.act('director', batch).action_site()
            for issue in batch.issues:
                issue = self.act('director', issue)
                issue.action_submit()
                issue.action_approve()
                picking = self.by('storekeeper')['stock.picking'].browse(self.act('storekeeper', issue).action_prepare_issue()['res_id'])
                picking.move_ids.picked = True
                picking.button_validate()
        self.keep('batch', batch)

    def others(self):
        """The beams and purlins, each as far as PROGRESS says."""
        steps = ('cut', 'made', 'finished', 'passed', 'loaded')
        for step, day in zip(steps[:4], (9, 7, 5, 3)):
            names = [name for name, last in PROGRESS.items() if steps.index(last) >= steps.index(step)]
            with self.on(day):
                if step == 'cut':
                    self.saw_list('IPE300', 'IPE270', 'PL12*150', 'PL12*135')
                if step == 'passed':
                    self.act('quality_hse', self.piece(*names)).action_pass()
                else:
                    self.scan('production_operator', 'work', names, step=step)

    # ------------------------------------------------------------ the trucks and the site

    def truck(self, number, driver, names, day=None):
        store = self.by('storekeeper')
        return store['jakh.steel.load'].create({
            'project_id': self.project.id, 'planned_on': day or fields.Date.today(), 'truck': number, 'driver': driver, 'limit_kg': 8000, 'place': 'Gate 2, crane side',
            'line_ids': [Command.create({'piece_id': piece.id}) for piece in self.piece(*names)]})

    def trucks(self):
        six = ['C1/%d' % number for number in range(1, 7)]
        with self.on(14, 5):
            first = self.truck('DXB 41872', 'Imtiaz Khan', six)
            self.scan('storekeeper', 'out', six, load_id=first.id)
            first.action_leave()
        with self.on(14, 8):
            self.scan('project_manager', 'in', six[:5], load_id=first.id)
            self.scan('project_manager', 'in', six[5:], load_id=first.id, condition='damaged', note='Base plate bent at one corner')
        with self.on(12):
            self.scan('project_manager', 'up', six[:4])
        with self.on(0, 4):
            second = self.truck('DXB 50316', 'Suresh Pillai', ('B1/1', 'B1/2', 'B2/1'))
            self.scan('storekeeper', 'out', ('B1/1', 'B1/2', 'B2/1'), load_id=second.id)
            second.action_leave()
        third = self.truck('DXB 41872', 'Imtiaz Khan', ('B1/3', 'B2/2'), working_days(self.real_today + timedelta(days=1), 2)[1])
        self.keep('trucks', first | second | third)

    # ------------------------------------------------------------ the next tender

    def tender(self):
        person = self.by('tendering_manager')
        with self.on(4):
            prices = person['jakh.steel.price'].create([{
                'name': name + ', example price', 'profile': profile, 'steel_price': steel, 'waste_percent': waste, 'hours': hours, 'hour_cost': 45, 'paint_price': 28,
                'transport_price': 120, 'erection_price': 850} for name, profile, steel, waste, hours in PRICES])
            study = person['jakh.estimate'].create({'title': TENDER, 'partner_id': self.client.id, 'line_ids': [Command.create({
                'code': 'S1', 'name': 'Structural steel, made, painted and erected', 'quantity': 1, 'uom_id': self.env.ref('uom.product_uom_ton').id})]})
            takeoff = person['jakh.steel.takeoff'].create({'estimate_id': study.id, 'line_id': study.line_ids.id, 'allowance_percent': 4,
                                                          'source': BinaryBytes(office.table(office.canopy_rows(4))), 'source_name': 'four-canopies.csv'})
            takeoff.action_read_file()
            takeoff.action_price()
        self.keep('prices', prices)
        self.keep('takeoff', takeoff)

    def run(self):
        for step in (self.project_work, self.steel, self.lists, self.columns, self.others, self.trucks, self.tender):
            step()
            self.env.flush_all()
            print('STEEL', step.__name__, flush=True)
        return self.records


def shown(env):
    """How many records each screen shows the platform owner."""
    return {model: env[model].search_count([]) for model in SCREENS}


def wrong(env, records):
    """What is not as the description above says, in words."""
    found = ['%s shows %s' % (model, count) for model, count in shown(env).items() if count < SCREENS[model]]
    stages = set(env['jakh.steel.list'].browse(records['lists']['ids'][0]).piece_ids.mapped('stage'))
    missing = {key for key, _label in env['jakh.steel.piece']._fields['stage'].selection} - stages
    if missing:
        found.append('no piece is at %s' % ', '.join(sorted(missing)))
    if env['jakh.fabrication.release'].browse(records['batch']['ids']).certificate_count != 1:
        found.append('the columns have no mill certificate')
    if not env['jakh.steel.takeoff'].browse(records['takeoff']['ids']).cost:
        found.append('the tender has no price')
    return found


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        return dict(json.loads(prior), already_present=True)
    env['jakh.demo.calendar'].sudo()._keep_current()
    env.flush_all()
    before, mail_before = financial_baseline(env), set(env['mail.mail'].sudo().search([]).ids)
    with quiet(env):
        records = Steel(env, manifest).run()
        env.flush_all()
        after = financial_baseline(env)
        changed = [(table, ident) for table, rows in before.items() for ident, row in rows.items() if after[table].get(ident) != row]
        if changed:
            fail('earlier accounting or project-control rows changed (%s); the transaction is refused.' % changed[:3])
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            fail('mail was queued; the transaction is refused.')
        if wrong(env, records):
            fail('the screens are not as described: %s' % '; '.join(wrong(env, records)))
        result = {'stage': 'steel', 'records': records, 'screens': shown(env), 'earlier_accounting_and_project_rows_unchanged': True, 'mail_queued': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Every record is still there and a replay changes nothing. A presenter moves the pieces on, so their steps are not compared."""
    params, _manifest = require_demo(env)
    if not params.get_str(KEY):
        fail('they have not been applied; verification never applies them.')
    before = shown(env)
    applied = run(env)
    gone = [key for key, row in applied['records'].items() if len(env[row['model']].with_context(active_test=False).browse(row['ids']).exists()) != len(row['ids'])]
    if applied.get('already_present') is not True or gone:
        fail('these examples are missing: %s' % gone)
    if shown(env) != before:
        fail('a replay must change nothing.')
    return {'stage': 'steel-verification', 'examples': len(applied['records']), 'screens': before, 'read_only_transaction': True}
