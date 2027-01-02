"""Sample data that did not fit its project or left a screen empty, put right (docs/FAULTS.md, 1 January 2027).

- Every sample person who signs in has an employee record, so each of them can claim an expense (5).
- Batches and site demands of the boundary wall project are charged to the general consumption place, not to another tower's (8).
- Site hours have a WBS line, and each person an hourly cost from their contract, so Charge timesheet labour has work to do (15).
- The first company works in dirhams too, so a product without a company shows one currency (18). Its country has a chart of accounts and stays,
  and so does its currency once it has entries in its books.
- A dollar is 3.6725 dirhams, not one (35).
- The application of the piling subcontractor is about piling (20); each advance guarantee names its advance (21);
  the warehouse has snags of a warehouse (25); every machine on a project is in the plant register (30); each open tender has a chance (34).

New sample companies are made right by the scripts themselves; this one corrects a demonstration that already has them. It looks for what is
wrong, so a record that is already right stays as it is. As the platform owner, demonstration database and company only, offline, no mail.
Accounting and project-control rows are compared and must be unchanged. A step that cannot run is undone and named, and the next
release tries again. Default rolls back. verify() is read-only.
"""
import json
from datetime import datetime, time, timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tools import SQL
from demo_people_and_contracts import Examples, quiet
from demo_steps import SKIPPED, run_steps
from demo_workshop import PROJECT, Workshop
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_sales_demo_field import APPLICATION, APPLICATION_PHOTO, SNAGS, site_photo, snag_photo

KEY = 'jakh.sales_demo.corrections.v1'
# The people without an employee record: login, job title, department, monthly wage in dirhams.
PEOPLE = (('view-as.production_manager', 'Production Manager', 'Workshop', 15000), ('view-as.production_operator', 'Workshop Operator', 'Workshop', 2600),
          ('view-as.site_project_manager', 'Project Manager', 'Projects', 19000), ('view-as.hr_second', 'HR Manager', 'HR & Admin', 14000))
MONTHLY_HOURS = 208
CHANCES = {'New': 20, 'Qualified': 40, 'Proposition': 60}
# Plant on a project: the word in its name, and how a machine of that kind is found and named.
MACHINES = (('Tower crane', 'Tower crane TC-%02d'), ('Excavator', 'Crawler excavator 30 t EX-%02d'), ('Concrete pump', 'Concrete pump truck CP-%02d'))


def fail(message):
    raise UserError('Sample corrections: %s' % message)


class Corrections(Workshop):
    def __init__(self, env, manifest):
        self.env, self.company = env, env['res.company'].browse(manifest['company_id'])
        self.real_today = fields.Date.context_today(env.user)
        self.people = {code: self._person(code) for code in ('cfo', 'director', 'hr_manager')}
        self.records = {}

    def own(self, model, domain=()):
        return self.env[model].search([('company_id', '=', self.company.id), *domain])

    # ------------------------------------------------------------ people and hours

    def employees(self):
        """Made by HR, with the contract facts that the other sample employees have."""
        HR, made = self.by('hr_manager'), self.env['hr.employee']
        for login, title, department, wage in PEOPLE:
            user = self.env['res.users'].sudo().search([('login', '=', login)])
            if not user or self.env['hr.employee'].sudo().with_context(active_test=False).search_count([('user_id', '=', user.id)]):
                continue
            place = HR['hr.department'].search([('name', '=', department), ('company_id', 'in', (self.company.id, False))], limit=1)
            employee = HR['hr.employee'].create({
                'name': user.name, 'job_title': title, 'company_id': self.company.id, 'user_id': user.id, 'tz': 'Asia/Dubai',
                'department_id': (place or HR['hr.department'].create({'name': department, 'company_id': self.company.id})).id})
            start = self.real_today.replace(day=1)
            employee.version_id.write({'contract_date_start': start, 'date_version': start, 'wage': wage,
                                       'jakh_housing_allowance': round(wage * 0.35), 'jakh_transport_allowance': 400 if wage < 9000 else 1000})
            Examples.pay_details(self, employee)
            made |= employee.with_env(self.env)
        if made:
            self.keep('employees', made)

    def hours(self):
        """Site hours that no month has charged yet get their WBS line and their cost. Time off stays as it is."""
        lines = self.own('account.analytic.line', [('project_id', '!=', False), ('employee_id', '!=', False), ('jakh_actual_feed_id', '=', False),
                                                   ('project_id', '!=', self.company.internal_project_id.id)])
        for line in lines.filtered(lambda row: not row.jakh_wbs_id):
            packages = self.own('jakh.wbs', [('project_id', '=', line.project_id.id), ('state', '=', 'released')])
            line.jakh_wbs_id = (packages.filtered('jakh_is_prelims') or packages.filtered(lambda row: '-SUP-' in row.code) or packages)[:1]
        for employee in lines.employee_id.sudo().filtered(lambda row: not row.hourly_cost):
            wage = employee.version_id.wage
            employee.hourly_cost = round((wage or 2600) * 1.4 / MONTHLY_HOURS, 2)
        changed = lines.filtered(lambda row: row.jakh_wbs_id and not row.amount)
        for line in changed:
            line.unit_amount = line.unit_amount  # The product works the cost out again.
        if changed:
            self.keep('hours', changed[:1])

    # ------------------------------------------------------------ places, names and links

    def consumption(self):
        """The general place has the same account, so no accounting changes. Documents and stock records move together."""
        batches = self.own('jakh.fabrication.release', [('project_id.name', '=', PROJECT)])
        demands = self.own('jakh.material.request', [('project_id.name', '=', PROJECT)])
        wrong = (batches.consumption_id | demands.consumption_location_id).filtered(lambda row: 'Crescent Tower' in row.name)
        right = self.own('stock.location', [('name', '=', 'Project consumption'), ('usage', '=', 'inventory')])[:1]
        if not wrong:
            return
        if not right or right.valuation_account_id != wrong.valuation_account_id:
            fail('there is no general consumption place with the same account.')
        products = batches.production_id.product_id | demands.product_id
        moves = self.env['stock.move'].search([('location_dest_id', 'in', wrong.ids), ('product_id', 'in', products.ids)])
        self.env.flush_all()
        for table, column, rows in (('jakh_fabrication_release', 'consumption_id', batches), ('jakh_material_request', 'consumption_location_id', demands),
                                    ('stock_move', 'location_dest_id', moves), ('stock_move_line', 'location_dest_id', moves.move_line_ids)):
            column = SQL.identifier(column)
            self.env.cr.execute(SQL('UPDATE %s SET %s = %s WHERE id = ANY(%s) AND %s = ANY(%s)', SQL.identifier(table), column, right.id, rows.ids, column, wrong.ids))
        self.env.cr.execute('UPDATE stock_quant SET location_id = %s WHERE location_id = ANY(%s) AND product_id = ANY(%s)', [right.id, wrong.ids, products.ids])
        self.env.invalidate_all()
        self.keep('batches', batches)

    def first_company(self):
        main = self.env.ref('base.main_company').sudo().with_context(allowed_company_ids=[self.company.id, self.env.ref('base.main_company').id])
        if main != self.company and main.currency_id != self.company.currency_id:
            if self.env['account.move.line'].sudo().search_count([('company_id', '=', main.id)]):
                return  # A company with entries in its books keeps its currency.
            main.currency_id = self.company.currency_id
            self.env['product.pricelist'].sudo().search([('company_id', '=', main.id)]).write({'currency_id': self.company.currency_id.id})
            self.keep('first_company', main)

    def dollar_rate(self):
        """The dirham is fixed to the dollar: 1 dollar is 3.6725 dirhams. Without a rate the dollar counts as one dirham."""
        dollar = self.env.ref('base.USD').sudo()
        if self.company.currency_id == self.env.ref('base.AED') and not dollar.rate_ids:
            self.keep('dollar_rate', self.env['res.currency.rate'].sudo().create(
                {'name': '2020-01-01', 'currency_id': dollar.id, 'company_id': False, 'rate': 1 / 3.6725}))

    def piling(self):
        rows = self.own('jakh.subcontract.application', [('comment', 'like', 'Second-fix MEP')]).filtered(lambda row: 'Piling' in row.partner_id.name)
        for row in rows:
            row.sudo().comment = APPLICATION
            row.attachment_ids.sudo().write({'name': 'measurement-piling.jpg', 'raw': site_photo(*APPLICATION_PHOTO)})
        if rows:
            self.keep('piling', rows)

    def guarantees(self):
        """Finance links each live guarantee to the advance of its contract."""
        linked = self.env['jakh.bank.guarantee']
        for row in self.own('jakh.bank.guarantee', [('kind', '=', 'advance'), ('direction', '=', 'issued'), ('cash_document_id', '=', False)]):
            advances = row.contract_id.cash_document_ids.filtered(lambda document: document.kind == 'advance' and document.state != 'cancelled')
            if len(advances) == 1:
                self.act('cfo', row).cash_document_id = advances
                linked |= row
        if linked:
            self.keep('guarantees', linked)

    def snags(self):
        cases = self.own('jakh.assurance.case', [('kind', '=', 'snag'), ('project_id.name', 'like', 'Warehouse'), ('name', 'ilike', 'villa')])
        for case, title in zip(cases.sorted('id'), SNAGS['warehouse']):
            caption = '%s · %s · Demo photo' % (case.project_id.name, case.create_date.strftime('%d %b %Y'))
            for photos, repaired in ((case.photo_before_ids, False), (case.photo_after_ids, True)):
                self.replace_files(photos.sudo(), snag_photo(title, caption, repaired))
            # The product keeps the text and the files of a closed case. The sample itself was wrong here, so both are replaced below it.
            self.env.cr.execute(SQL('UPDATE jakh_assurance_case SET name = %s WHERE id = %s', title, case.id))
        self.env.invalidate_all()
        if cases:
            self.keep('snags', cases)

    def replace_files(self, attachments, content):
        new = self.env['ir.attachment'].sudo().create({'name': 'replacement.jpg', 'raw': content})
        self.env.flush_all()
        self.env.cr.execute('UPDATE ir_attachment SET (store_fname, db_datas, checksum, file_size) = (SELECT store_fname, db_datas, checksum, file_size '
                            'FROM ir_attachment WHERE id = %s) WHERE id = ANY(%s)', [new.id, attachments.ids])
        self.env.invalidate_all()
        new.unlink()

    def pipeline(self):
        """An open opportunity that counted as nothing in the forecast gets the chance of its stage."""
        rows = self.own('crm.lead', [('type', '=', 'opportunity'), ('won_status', '=', 'pending'), ('probability', '=', 0)])
        for row in rows:
            row.probability = CHANCES.get(row.stage_id.with_context(lang='en_US').name, 30)
        if rows:
            self.keep('pipeline', rows)

    def plant(self):
        """Each plant entry names its machine. A machine that the company's list does not have yet is added."""
        Machine, linked = self.env['maintenance.equipment'], self.env['jakh.site.resource']
        for word, pattern in MACHINES:
            for entry in self.own('jakh.site.resource', [('kind', '=', 'plant'), ('equipment_id', '=', False), ('name', 'like', word)]):
                fleet = self.own('maintenance.equipment', [('name', 'ilike', word), ('name', 'not ilike', 'mobilisation')])
                taken = self.env['jakh.site.resource'].with_context(active_test=False).search([('equipment_id', 'in', fleet.ids)]).equipment_id
                machine = (fleet - taken).sorted('id')[:1]
                if not machine:
                    number = next(count for count in range(1, 99) if not fleet.filtered(lambda row, name=pattern % count: row.name == name))
                    machine = Machine.create({'name': pattern % number, 'serial_no': 'JSD-%s-%02d' % (pattern.split()[-1][:2], number),
                                              'category_id': fleet[:1].category_id.id, 'company_id': self.company.id})
                entry.equipment_id = machine
                linked |= entry
        if linked:
            self.keep('plant', linked)

    def bookings(self):
        """Cranes and excavators are on their projects now, booked as their earlier bookings were. Only machines without an
        internal rate, so that no booking commits money. The nightly date move keeps them current."""
        Booking, made = self.by('director')['jakh.resource.assignment'], self.env['jakh.resource.assignment']
        monday = datetime.combine(self.real_today - timedelta(days=self.real_today.weekday() + 7), time(3))
        for entry in self.own('jakh.site.resource', [('kind', '=', 'plant'), ('equipment_id', '!=', False)]):
            last = self.own('jakh.resource.assignment', [('resource_id', '=', entry.id)]).sorted('end_at')[-1:]
            if not last or last.end_at > monday or last.project_id.stage_id.fold or last.wbs_id.state != 'released' or 'pump' in entry.name:
                continue
            if entry._jakh_booking_obstacle():
                continue
            booking = Booking.create({
                'name': '%s — %s' % (entry.equipment_id.name, last.project_id.name), 'resource_id': entry.id, 'project_id': last.project_id.id,
                'wbs_id': last.wbs_id.id, 'site_reference': last.site_reference, 'contract_line_id': last.contract_line_id.id,
                'location_id': last.location_id.id, 'discipline_id': last.discipline_id.id,
                'start_at': monday, 'end_at': monday + timedelta(days=39, hours=14)})
            if booking.with_env(self.env).sudo()._jakh_allocation_terms()['unit_rate']:
                booking.with_env(self.env).sudo().unlink()
                continue
            booking.action_approve()
            made |= booking.with_env(self.env)
        if made:
            self.env['jakh.demo.calendar']._register_records(made, ['start_at', 'end_at'])
            self.keep('bookings', made)

    def steps(self):
        """Groups of steps: the hours need the people's wages, and the bookings need the machines."""
        return ((self.employees, self.hours), (self.consumption,), (self.first_company,), (self.dollar_rate,), (self.piling,), (self.guarantees,),
                (self.snags,), (self.pipeline,), (self.plant, self.bookings))


def wrong(env, company):
    """What is still not right."""
    own = [('company_id', '=', company.id)]
    found = {
        'people without an employee': env['res.users'].sudo().search_count([('login', 'in', [row[0] for row in PEOPLE]), ('employee_ids', '=', False)]),
        'hours without a cost': env['account.analytic.line'].search_count(own + [
            ('project_id', 'not in', (False, company.internal_project_id.id)), ('employee_id', '!=', False), '|', ('jakh_wbs_id', '=', False), ('amount', '=', 0)]),
        'batches at another tower': env['jakh.fabrication.release'].search_count(own + [('project_id.name', '=', PROJECT), ('consumption_id.name', 'like', 'Crescent')]),
        'villas at the warehouse': env['jakh.assurance.case'].search_count(own + [('project_id.name', 'like', 'Warehouse'), ('name', 'ilike', 'villa')]),
        'machines not in the register': env['jakh.site.resource'].search_count(own + [('kind', '=', 'plant'), ('equipment_id', '=', False)]),
        'dollars counted as dirhams': int(company.currency_id.name == 'AED' and env.ref('base.USD').rate == 1),
        'advances without a guarantee': env['jakh.bank.guarantee'].search_count(own + [
            ('kind', '=', 'advance'), ('direction', '=', 'issued'), ('cash_document_id', '=', False)]),
    }
    return {name: count for name, count in found.items() if count}


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = json.loads(params.get_str(KEY) or '{}')
    if prior and not prior.get('skipped') and not prior.get('left'):
        return dict(prior, already_present=True)
    env.flush_all()
    before, mail_before = financial_baseline(env), env['mail.mail'].sudo().search_count([])

    def check():
        after = financial_baseline(env)
        changed = [(table, ident) for table, rows in before.items() for ident, row in rows.items() if after[table].get(ident) != row]
        added = [row for table, rows in after.items() for ident, row in rows.items() if ident not in before[table]]
        if changed or any(row.get('source_model') != 'jakh.resource.assignment' or row['amount'] for row in added):
            fail('accounting or project-control rows changed (%s).' % (changed or added)[:3])
        if env['mail.mail'].sudo().search_count([]) != mail_before:
            fail('mail was queued.')
    with quiet(env):
        corrections = Corrections(env, manifest)
        corrections.records.update(prior.get('records', {}))
        skipped = run_steps(env, 'corrections', corrections.steps(), corrections.records, check)
        check()
        left = wrong(env, corrections.company)
        if left:
            print(SKIPPED % ('corrections', 'still wrong: %s' % left), flush=True)
        result = {'stage': 'corrections', 'records': corrections.records, 'skipped': skipped, 'left': left, 'earlier_accounting_and_project_rows_unchanged': True, 'mail_queued': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    params, manifest = require_demo(env)
    if not params.get_str(KEY):
        fail('they have not been applied; verification never applies them.')
    applied, left = json.loads(params.get_str(KEY)), wrong(env, env['res.company'].browse(manifest['company_id']))
    if left != applied.get('left', {}):
        fail('this is wrong: %s; when they were applied it was: %s' % (left, applied.get('left')))
    return {'stage': 'corrections-verification', 'examples': len(applied['records']), 'read_only_transaction': True}
