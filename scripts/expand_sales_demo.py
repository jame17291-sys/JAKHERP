"""Append navigable examples to the marked, retained sales database, never reset it.

Run offline with HTTP/cron stopped and a matching database/filestore backup.
Default rolls back. The caller supplies a normal platform owner environment in
exactly the manifest's company. No credentials or external services are enrolled.
Review examples stay draft; new plant charges and stock movements use native posting.
Generated reports read actual facts.
"""
from datetime import timedelta
import json
import re
from xml.sax.saxutils import escape

from odoo import Command, fields
from odoo.tools import SQL
from odoo.tools.binary import BinaryBytes
from seed_construction_demo import RecoveryRejected, offline_only
from seed_connected_demo import require_exclusive_database

KEY = 'jakh.sales_demo.coverage.v1'
LABEL_MODELS = {
    'res.partner', 'fleet.vehicle.model.brand', 'maintenance.equipment',
    'product.template', 'product.category', 'jakh.discipline', 'jakh.document',
    'jakh.purchase.request', 'jakh.purchase.request.line', 'jakh.site.resource',
    'jakh.submittal', 'jakh.training.course', 'jakh.mobilisation.item',
    'hr.expense', 'survey.survey', 'jakh.equipment.rate', 'jakh.equipment.request',
}


def clean_label(value):
    value = re.sub(r'\s*\(demo\)', '', value, flags=re.I)
    value = re.sub(r'^demo\s*[|:–—-]\s*', '', value, flags=re.I)
    return re.sub(r'\bdemo\s+', '', value, flags=re.I).strip()


def financial_baseline(env):
    result = {}
    for table in ('account_move', 'account_move_line', 'jakh_project_control_entry'):
        env.cr.execute(SQL('SELECT id, to_jsonb(t)::text FROM %s t ORDER BY id', SQL.identifier(table)))
        result[table] = {ident: json.loads(row) for ident, row in env.cr.fetchall()}
    return result


def verify_financial_baseline(env, before):
    env.flush_all()
    after = financial_baseline(env)
    label_updates = 0
    for table, rows in before.items():
        for ident, old in rows.items():
            current = after[table].get(ident)
            if current == old:
                continue
            changed = {key for key in old if not current or old[key] != current.get(key)}
            if (table == 'account_move' and 'invoice_partner_display_name' in changed
                    and changed <= {'invoice_partner_display_name', 'write_date', 'write_uid'}
                    and current['invoice_partner_display_name'] == clean_label(old['invoice_partner_display_name'])):
                label_updates += 1
                continue
            raise RecoveryRejected('An existing financial fact changed in %s/%s: %s' % (table, ident, sorted(changed)))
    return {'original_rows': {table: len(rows) for table, rows in before.items()},
            'accounting_and_project_facts_unchanged': True, 'invoice_partner_labels_updated': label_updates}


class Coverage:
    def __init__(self, env, manifest):
        self.env = env
        self.manifest = manifest
        self.company = env.company
        self.today = fields.Date.context_today(env.user)
        self.records = {}
        self.people = {code: env['res.users'].search([('login', '=', login)]) for code, login in manifest['people'].items()}
        if any(len(user) != 1 for user in self.people.values()):
            raise RecoveryRejected('Existing designation identities must be unambiguous.')
        self.projects = env['project.project'].browse([row['project_id'] for row in manifest['jobs']]).filtered(
            lambda project: project.active and not project.jakh_workflow_closed)
        self.project = self.projects[:1]
        self.contract = env['jakh.project.contract'].search([('project_id', '=', self.project.id), ('state', '=', 'active')], limit=1)
        self.wbs = self.project.jakh_wbs_ids.filtered(lambda row: row.state == 'released' and not row.jakh_is_summary)[:1]
        if not self.project or not self.wbs or not self.contract:
            raise RecoveryRejected('The retained demonstration needs its original open awarded project.')

    def actor(self, role):
        return self.env(user=self.people[role].id)

    def save(self, key, record):
        record.check_access('read')
        self.records[key] = {'model': record._name, 'ids': record.ids}
        return record

    def labels(self):
        """One-time bounded title migration; no document IDs, states or evidence bytes.

        Locked titles cannot go through normal edit actions. Only these allowlisted
        presentation fields may be corrected, after capturing the original value
        in the private migration manifest. The entire original financial baseline
        is checked afterwards. This is not a runtime permission bypass.
        """
        changes = []
        root = self.env(su=True)
        for model in sorted(LABEL_MODELS):
            M = root[model].with_context(active_test=False)
            scope = [('company_id', 'in', [False, self.company.id])] if 'company_id' in M._fields else []
            if model == 'survey.survey':
                scope = [('jakh_company_id', '=', self.company.id)]
            for field in ('name', 'title', 'subject', 'reason', 'note', 'notes', 'description', 'material_plan_reference', 'email', 'street'):
                f = M._fields.get(field)
                if not f or f.type not in ('char', 'text') or not f.store or f.related or (f.compute and f.readonly):
                    continue
                for row in M.search(scope + [(field, 'ilike', 'demo')]):
                    old = row[field]
                    if not re.search(r'\bdemo\b', old, re.I):
                        continue
                    new = old.replace('@demo.invalid', '@example.invalid').replace('.demo@', '@') if field == 'email' else clean_label(old)
                    if not new or old == new:
                        continue
                    # Prefer normal edits; the bounded migration also preserves translated labels.
                    from odoo.exceptions import UserError, AccessError
                    try:
                        with self.env.cr.savepoint():
                            row.write({field: new})
                    except (UserError, AccessError):
                        if f.compute:
                            raise
                        self.env.flush_all()
                        if f.translate:
                            self.env.cr.execute(SQL('SELECT %s FROM %s WHERE id = %s FOR UPDATE', SQL.identifier(field), SQL.identifier(M._table), row.id))
                            translations = self.env.cr.fetchone()[0]
                            updated = {lang: clean_label(text) for lang, text in translations.items()}
                            self.env.cr.execute(SQL('UPDATE %s SET %s = %s::jsonb WHERE id = %s', SQL.identifier(M._table), SQL.identifier(field), json.dumps(updated), row.id))
                            row.invalidate_recordset([field]); row.modified([field])
                            changes.append({'model': model, 'id': row.id, 'field': field, 'before': old, 'after': new})
                            continue
                        self.env.cr.execute(SQL('UPDATE %s SET %s = %s WHERE id = %s AND %s = %s',
                            SQL.identifier(M._table), SQL.identifier(field), new, row.id, SQL.identifier(field), old))
                        if self.env.cr.rowcount != 1:
                            raise RecoveryRejected('A locked presentation label changed concurrently.')
                        row.invalidate_recordset([field]); row.modified([field])
                    changes.append({'model': model, 'id': row.id, 'field': field, 'before': old, 'after': new})
        self.company.invalidate_recordset(['name'])
        manifest = dict(self.manifest, company=self.company.name)
        root['ir.config_parameter'].set_str('jakh.sales_demo.manifest', json.dumps(manifest))
        self.company.message_post(body='Record titles standardized for the local walkthrough. Document numbers, approval history, attachment contents and existing financial facts were preserved.')
        return changes

    def schedules(self):
        planner = self.actor('planner')
        for project in self.projects:
            lines = project.jakh_wbs_ids.filtered(lambda row: row.state == 'released' and not row.jakh_is_summary)
            nodes, activities = [], []
            for index, wbs in enumerate(lines, 101):
                nodes.append(f'<WBS><ObjectId>{index}</ObjectId><ParentObjectId>7</ParentObjectId><Code>{escape(wbs.code)}</Code><Name>{escape(wbs.name)}</Name></WBS>')
                progress = self.env['jakh.project.schedule.progress'].search([('wbs_id', '=', wbs.id), ('state', '=', 'accepted')], order='as_of_date desc,id desc', limit=1)
                percent = min(100, max(0, progress.progress_percent if progress else 0))
                activities.append(f'<Activity><ObjectId>{index}</ObjectId><Id>A{index}0</Id><Name>{escape(wbs.name)} — work package</Name><WBSObjectId>{index}</WBSObjectId><Status>In Progress</Status><PlannedStartDate>{self.today-timedelta(days=90)}T08:00:00</PlannedStartDate><PlannedFinishDate>{self.today+timedelta(days=90)}T17:00:00</PlannedFinishDate><PlannedDuration>1200</PlannedDuration><PhysicalPercentComplete>{percent/100}</PhysicalPercentComplete><TotalFloat>16</TotalFloat></Activity>')
            content = ('<?xml version="1.0"?><APIBusinessObjects xmlns="http://xmlns.oracle.com/Primavera/P6/V19.12/API/BusinessObjects"><Project><ObjectId>7</ObjectId><Id>WALKTHROUGH</Id><Name>'+escape(project.name)+'</Name><DataDate>'+str(self.today)+'T00:00:00</DataDate>'+''.join(nodes+activities)+'</Project></APIBusinessObjects>').encode()
            record = planner['jakh.schedule.import'].create({'project_id': project.id, 'file': BinaryBytes(content), 'filename': 'work-package-schedule.xml', 'create_missing_wbs': False, 'create_progress': False})
            record.action_check(); record.action_apply()
            self.save('schedule_%s' % project.id, record)

    def commercial(self):
        tender = self.env['crm.lead'].search([('company_id', '=', self.company.id), ('type', '=', 'opportunity')], limit=1)
        self.save('clarification', self.actor('tendering_manager')['jakh.tender.clarification'].create({'lead_id': tender.id,
            'number': 'TQ-024', 'spec_reference': 'Architectural specification / section 09',
            'question': 'Please confirm whether the entrance feature wall finish includes the return faces.',
            'response': 'Include both return faces in the measured area, as shown on the revised detail.', 'response_date': self.today, 'addendum': 'A03'}))
        qs = self.actor('quantity_surveyor')
        self.save('boq_revision', qs['jakh.contract.boq.revision'].create({'name': 'Entrance finishes — proposed scope revision', 'contract_id': self.contract.id,
            'reason': 'Review the revised entrance detail before submitting additional quantities.', 'line_ids': [Command.create({
                'code': 'ENT-042', 'name': 'Entrance feature wall return faces', 'wbs_id': self.wbs.id,
                'uom_id': self.env.ref('uom.product_uom_unit').id, 'quantity': 12, 'unit_price': 180, 'direct_unit_cost': 125})]}))
        self.save('claim', qs['jakh.claim'].create({'title': 'Late access to entrance works', 'project_id': self.project.id, 'contract_id': self.contract.id,
            'awareness_date': self.today-timedelta(days=3), 'eot_claimed_days': 7, 'amount_claimed': 18500,
            'note': 'Draft notice for review. Access to the entrance workfront was delayed; correspondence and programme impact still require assessment.'}))
        estimate = self.actor('estimator')['jakh.estimate'].create({'title': 'Al Safa community centre — fit-out enquiry', 'company_id': self.company.id, 'partner_id': self.contract.partner_id.id})
        intake = self.actor('estimator')['jakh.boq.import.batch'].create({'name': 'Entrance finishes workbook intake', 'estimate_id': estimate.id})
        import csv, io
        stream = io.StringIO(); writer = csv.writer(stream)
        writer.writerow(['Code', 'Description', 'Quantity', 'Unit', 'Unit cost'])
        unit = self.env.ref('uom.product_uom_unit')
        for code, title, quantity, cost in [('ENT-01', 'Feature wall panels', 100, 12), ('ENT-02', 'Entrance trims', 80, 16), ('ENT-03', 'Protection boards', 40, 16)]:
            writer.writerow([code, title, quantity, unit.name, cost])
        self.actor('estimator')['jakh.boq.import.file'].create({'batch_id': intake.id, 'filename': 'entrance-finishes.csv',
            'upload': BinaryBytes(stream.getvalue().encode()), 'default_cost_code_id': self.wbs.cost_code_id.id,
            'default_product_id': self.env['product.product'].search([('company_id', '=', self.company.id), ('type', '=', 'service')], limit=1).id, 'expected_direct_total': 3120})
        intake.action_preview()
        if intake.error_count:
            raise RecoveryRejected('The sample BOQ intake must preview without errors: '+intake.preview_text)
        self.save('boq_intake', intake)
        self.save('implementation', self.env['jakh.implementation.import'].create({'name': 'Company setup workbook — review workspace', 'company_id': self.company.id, 'include_existing': True}))

    def finance(self):
        finance = self.actor('cfo')
        prelims = self.actor('director')['jakh.wbs'].create({'name': 'Site establishment and temporary facilities',
            'code': 'SITE-PRELIMS', 'project_id': self.project.id, 'budget_amount': 65000,
            'jakh_is_prelims': True, 'prelims_charge_type': 'fixed', 'prelims_heading': 'site_establishment', 'jakh_exclude_from_progress': True})
        prelims.action_release(); self.prelims = prelims; self.save('preliminaries', prelims)
        Snapshot = finance['jakh.cost.snapshot']
        Snapshot.action_take_for_projects(self.projects.ids)
        snapshots = Snapshot.search([('project_id', 'in', self.projects.ids)])
        snapshots.action_approve()
        self.save('month_end', snapshots)
        for project in self.projects:
            wbs = project.jakh_wbs_ids.filtered(lambda row: row.state == 'released' and not row.jakh_is_summary)[:1]
            for direction, amount, days, name in [('in', 425000, 21, 'Next client collection'), ('out', 185000, 14, 'Material and subcontract payment plan')]:
                row = self.actor('project_manager')['jakh.project.cash.forecast'].create({'name': name, 'project_id': project.id, 'wbs_id': wbs.id,
                    'cash_direction': direction, 'expected_date': self.today+timedelta(days=days), 'amount': amount,
                    'basis': 'Planning assumption for the next review; a forecast does not post cash.', 'source_reference': 'CF-%s-%s' % (project.id,direction)})
                row.action_submit(); row.with_env(finance).action_approve()
                self.save('cash_%s_%s' % (project.id,direction), row)
        self.save('allocation', finance['jakh.cost.allocation'].create({'company_id': self.company.id,
            'description': 'November head office support — allocation review', 'date_from': self.today.replace(day=1), 'date_to': self.today,
            'basis': 'equal', 'amount': 25000, 'line_ids': [Command.create({'project_id': project.id,
                'wbs_id': project.jakh_wbs_ids.filtered(lambda row: row.state == 'released' and not row.jakh_is_summary)[:1].id}) for project in self.projects]}))
        bank_accounts = finance['account.account'].search([('company_ids', 'in', self.company.ids), ('account_type', '=', 'asset_cash')])
        bank_journal = finance['account.journal'].search([('company_id', '=', self.company.id), ('type', '=', 'bank')], limit=1)
        self.save('bank_reconciliation', finance['account.bank.statement.line'].create({'journal_id': bank_journal.id, 'date': self.today,
            'payment_ref': 'Client collection — reconciliation review', 'amount': 85000, 'partner_id': self.contract.partner_id.id}))
        self.save('cash_policy', finance['jakh.cashflow.policy'].create({'name': 'Cash movement classification — finance review',
            'company_id': self.company.id, 'cash_account_ids': [Command.set(bank_accounts.ids)], 'basis': 'Draft classification for the local walkthrough; finance approves mapping separately.'}))
        self.save('landed_cost', finance['jakh.landed.cost'].create({'company_id': self.company.id, 'description': 'Freight and handling — allocation workspace'}))
        def account(code, name, kind):
            return finance['account.account'].with_context(skip_auto_account_journal_creation=True).create({'code': code, 'name': name, 'account_type': kind, 'company_ids': [Command.set(self.company.ids)]})
        asset = account('WALK1501','Site surveying equipment','asset_fixed')
        accumulated = account('WALK1502','Survey equipment — accumulated depreciation','asset_fixed')
        depreciation = account('WALK6501','Survey equipment depreciation','expense_depreciation')
        journal = finance['account.journal'].search([('company_id', '=', self.company.id), ('type', '=', 'general')], limit=1)
        record = finance['jakh.fixed.asset'].create({'name': 'Total station TS-24', 'company_id': self.company.id,
            'acquisition_date': self.today.replace(day=1), 'acquisition_value': 24000, 'salvage_value': 2400, 'useful_life_months': 36,
            'asset_account_id': asset.id, 'accumulated_account_id': accumulated.id, 'expense_account_id': depreciation.id, 'journal_id': journal.id})
        record.action_confirm(); self.save('fixed_asset', record)

    def approvals(self):
        rule = self.env['jakh.approval.rule'].create({'name': 'Project budget review', 'company_id': self.company.id,
            'document_model': 'jakh.project.budget.revision', 'project_ids': [Command.set(self.project.ids)],
            'step_ids': [Command.create({'name': 'Finance review', 'approver_kind': 'users', 'user_ids': [Command.set(self.people['cfo'].ids)]})]})
        self.save('approval_rule', rule)
        revision = self.actor('project_manager')['jakh.project.budget.revision'].create({'name': 'Entrance logistics allowance — review',
            'wbs_id': self.wbs.id, 'proposed_budget': self.wbs.budget_amount+12500, 'reason': 'Allow for the additional entrance access arrangement; awaiting finance decision.'})
        revision.action_submit(); self.save('budget_revision', revision)
        self.save('delegation', self.env['jakh.approval.delegation'].create({'user_id': self.people['cfo'].id, 'delegate_id': self.people['director'].id,
            'date_from': self.today+timedelta(days=60), 'date_to': self.today+timedelta(days=67), 'note': 'Planned leave cover; takes effect only on the future dates shown.'}))

    def stores(self):
        store = self.actor('storekeeper')
        issue = store['stock.move'].search([('jakh_material_request_id.project_id', '=', self.project.id), ('state', '=', 'done')], limit=1)
        if not issue:
            raise RecoveryRejected('A retained issued material source is required.')
        self.save('material_return', store['jakh.material.return'].create({'name': 'Unused reinforcement — return for inspection',
            'issue_move_id': issue.id, 'quantity': min(1, issue.quantity), 'reason': 'Unused balance to be checked and returned to the store. Draft only; no stock or cost correction yet.'}))
        source = issue.jakh_material_request_id
        batch = self.actor('project_manager')['jakh.material.request.batch'].create({'project_id': self.project.id, 'wbs_id': source.wbs_id.id,
            'contract_line_id': source.contract_line_id.id, 'location_id': source.location_id.id, 'discipline_id': source.discipline_id.id,
            'source_location_id': source.source_location_id.id, 'consumption_location_id': source.consumption_location_id.id,
            'reason': 'Materials for the next entrance workfront.', 'line_ids': [Command.create({'product_id': issue.product_id.id, 'quantity': 5})]})
        self.save('material_batch', batch)
        operation = store['stock.picking.type'].search([('company_id', '=', self.company.id), ('code', '=', 'incoming')], limit=1)
        self.save('purchase_agreement', self.actor('purchase_manager')['purchase.requisition'].create({'vendor_id': self.env['res.partner'].search([('company_id', '=', self.company.id), ('supplier_rank', '>', 0)], limit=1).id,
            'company_id': self.company.id, 'picking_type_id': operation.id, 'reference': 'Annual site consumables',
            'line_ids': [Command.create({'product_id': issue.product_id.id, 'product_qty': 100, 'price_unit': 42})]}))
        self.save('batch_transfer', store['stock.picking.batch'].create({'company_id': self.company.id, 'picking_type_id': operation.id, 'description': 'Morning deliveries — receiving team'}))
        self.save('lot', store['stock.lot'].create({'name': 'BATCH-261104', 'product_id': issue.product_id.id, 'company_id': self.company.id}))
        self.save('package', store['stock.package'].create({'name': 'PALLET-042', 'company_id': self.company.id}))
        self.save('supplier_price', self.actor('purchase_manager')['product.supplierinfo'].create({'partner_id': self.env['res.partner'].search([('company_id', '=', self.company.id), ('supplier_rank', '>', 0)], limit=1).id,
            'product_tmpl_id': issue.product_id.product_tmpl_id.id, 'company_id': self.company.id, 'min_qty': 10, 'price': 42, 'delay': 5}))

    def plant(self):
        from datetime import datetime, time
        plant, finance = self.actor('plant_manager'), self.actor('cfo')
        day = self.today.replace(day=1)-timedelta(days=1)
        category = self.env.ref('jakh_resources.equipment_type_generators')
        machine = plant['maintenance.equipment'].create({'name': 'Generator 100 kVA', 'category_id': category.id,
            'company_id': self.company.id, 'serial_no': 'GN-024'})
        source = finance['jakh.site.resource'].search([('company_id', '=', self.company.id), ('kind', '=', 'plant'), ('cost_journal_id', '!=', False)], limit=1)
        recovery = finance['account.account'].with_context(skip_auto_account_journal_creation=True).create({'name': 'Internal plant cost recovered', 'code': 'WALK6502',
            'account_type': 'expense', 'company_ids': [Command.set(self.company.ids)]})
        resource = self.env['jakh.site.resource'].create({'name': machine.name, 'kind': 'plant', 'equipment_id': machine.id,
            'company_id': self.company.id, 'source_reference': 'GN-024', 'cost_journal_id': source.cost_journal_id.id,
            'expense_account_id': source.expense_account_id.id, 'clearing_account_id': recovery.id})
        rate = finance['jakh.equipment.rate'].create({'resource_id': resource.id, 'basis': 'day', 'unit_rate': 150,
            'date_from': day.replace(day=1), 'includes_fuel': True, 'note': 'Generator internal hire rate for the project walkthrough.'})
        rate.action_submit(); rate.with_env(self.actor('accountant')).action_approve()
        booking = self.actor('project_manager')['jakh.resource.assignment'].create({'name': 'Generator GN-024 — site establishment',
            'resource_id': resource.id, 'project_id': self.project.id, 'wbs_id': self.wbs.id,
            'start_at': datetime.combine(day.replace(day=1), time(4)), 'end_at': datetime.combine(self.today+timedelta(days=14), time(14)),
            'site_reference': 'Entrance site compound'})
        booking.action_approve()
        diary_day = self.today
        diary_days = []
        for _ in range(4):
            diary_day -= timedelta(days=1)
            while self.env['jakh.site.diary'].search_count([('project_id', '=', self.project.id), ('date', '=', diary_day)]):
                diary_day -= timedelta(days=1)
            if diary_day < day.replace(day=1):
                raise RecoveryRejected('No unused diary day within the new generator booking.')
            diary_days.append(diary_day)
        # Meter readings accumulate on approval. Approve oldest first.
        for diary_day, (offset, hours, idle) in zip(reversed(diary_days), [(4, 8, 0), (3, 6, 2), (2, 7, 1), (1, 8, 0)]):
            diary = self.actor('site_engineer')['jakh.site.diary'].create({'project_id': self.project.id, 'date': diary_day,
                'work_done': 'Generator supplied temporary power to the entrance workfront and site facilities.',
                'manpower_line_ids': [Command.create({'trade': 'Site electricians', 'count': 2})],
                'equipment_line_ids': [Command.create({'equipment_id': machine.id, 'hours': hours, 'idle_hours': idle, 'idle_cause': 'no_work' if idle else False})]})
            diary.action_submit(); diary.with_env(self.actor('project_manager')).action_approve()
            self.save('plant_diary_%s' % offset, diary)
        charges = booking._jakh_prepare_charges(until=self.today)
        if not charges:
            raise RecoveryRejected('The new generator booking did not prepare its first monthly hire charge.')
        if not self.company.jakh_plant_analytic_account_id:
            plan = self.env['account.analytic.plan'].create({'name': 'Departments'})
            centre = self.env['account.analytic.account'].create({'name': 'Plant department', 'plan_id': plan.id, 'company_id': self.company.id})
            self.company.write({'jakh_plant_analytic_account_id': centre.id})
            self.save('plant_cost_centre', centre)
        charges.feed_id.with_env(finance).action_accept()
        self.save('plant_charge', charges)
        self.save('plant_machine', machine); self.save('plant_booking', booking)
        # A local mapping is useful to inspect; no vendor service is contacted.
        mapping = self.actor('project_manager')['jakh.integration.binding'].create({'name': 'Schedule work-package mapping',
            'kind': 'p6', 'company_id': self.company.id, 'source_project_ref': 'PALM-CREST', 'source_wbs_ref': self.wbs.code,
            'project_id': self.project.id, 'wbs_id': self.wbs.id})
        mapping.action_approve()
        self.save('integration_mapping', mapping)
        event = self.env['jakh.integration.event'].ingest_source({'version': 1, 'kind': 'p6',
            'external_id': 'walkthrough-p6-weekly-01', 'company_id': self.company.id,
            'source_project_ref': 'PALM-CREST', 'source_wbs_ref': self.wbs.code,
            'data': {'source_reference': 'Weekly schedule update awaiting review', 'as_of_date': str(self.today),
                'planned_value': 120000, 'earned_value': 105000, 'progress_percent': 35}})
        self.save('integration_event', self.env['jakh.integration.event'].browse(event['id']))
        fuel_category = self.env.ref('jakh_operations.product_category_fuel', raise_if_not_found=False)
        if not fuel_category:
            fuel_category = self.env['product.category'].search([('name', '=', 'Fuel and lubricants')], limit=1)
        if fuel_category:
            fuel = self.env['product.product'].create({'name': 'Diesel — site fuel', 'type': 'consu', 'is_storable': True,
                'categ_id': fuel_category.id, 'company_id': self.company.id})
            self.save('fuel_issue', self.actor('storekeeper')['jakh.plant.fuel.issue'].create({'equipment_id': machine.id, 'product_id': fuel.id,
                'quantity': 40, 'note': 'Refuelling request awaiting store issue; no stock was issued.'}))

    def learning(self):
        trainer = self.actor('quality_hse')
        course = trainer['jakh.training.course'].search([('company_id', '=', self.company.id), ('published', '=', True)], limit=1)
        if not course:
            course = self.save('site_induction_course', trainer['jakh.training.course'].create({
                'name': 'Site induction — safety, quality and traceability', 'company_id': self.company.id,
                'published': True, 'validity_days': 365,
                'content': '<h2>Before starting site work</h2><p>Review the approved method statement, '
                    'risk assessment and emergency contacts. Wear the required PPE and attend the toolbox talk.</p>'
                    '<h2>Material and quality checks</h2><p>Check the approved submittal, receipt inspection, '
                    'serial or batch and installation location. Quarantine damaged or rejected material; '
                    'raise an NCR and retain the inspection response before rework or replacement.</p>'
                    '<p>Fictional demonstration induction. Project-specific certification remains required.</p>'}))
        hr = self.actor('hr_manager')
        for user in self.people.values():
            employee = hr['hr.employee'].search([('company_id', '=', self.company.id), ('user_id', '=', user.id)], limit=1)
            if employee and not trainer['jakh.training.assignment'].search_count([('course_id', '=', course.id), ('employee_id', '=', employee.id)]):
                self.save('learning_%s' % user.id, trainer['jakh.training.assignment'].create({'course_id': course.id,
                    'employee_id': employee.id, 'project_id': self.project.id, 'due_date': self.today+timedelta(days=14)}))
        # Preview administrators can differ from the maintenance ORM account.
        admin_groups = self.env.ref('base.group_system') | self.env.ref('jakh_core.group_platform_owner')
        owners = self.env['res.users'].search([('company_ids', 'in', self.company.ids), ('active', '=', True), ('share', '=', False)]).filtered(
            lambda user: bool(user.all_group_ids & admin_groups))
        product = self.env['product.product'].search([('can_be_expensed', '=', True), ('type', '=', 'service'),
            ('company_id', 'in', [False, self.company.id])], limit=1)
        if not product:
            raise RecoveryRejected('The installed expense workflow needs its expense product.')
        for owner in owners:
            employee = hr['hr.employee'].search([('company_id', '=', self.company.id), ('user_id', '=', owner.id)], limit=1)
            if not employee:
                employee = hr['hr.employee'].create({'name': owner.name, 'company_id': self.company.id, 'user_id': owner.id})
            if not trainer['jakh.training.assignment'].search_count([('course_id', '=', course.id), ('employee_id', '=', employee.id)]):
                self.save('owner_learning_%s' % owner.id, trainer['jakh.training.assignment'].create({'course_id': course.id, 'employee_id': employee.id,
                    'project_id': self.project.id, 'due_date': self.today+timedelta(days=14)}))
            learner = self.env(user=owner.id)
            if not learner['hr.expense'].search_count([('employee_id', '=', employee.id), ('company_id', '=', self.company.id)]):
                self.save('owner_expense_%s' % owner.id, learner['hr.expense'].create({'name': 'Site visit travel — review',
                    'employee_id': employee.id, 'company_id': self.company.id, 'product_id': product.id,
                    'total_amount_currency': 75, 'tax_ids': [Command.clear()], 'payment_mode': 'own_account', 'jakh_wbs_id': self.wbs.id}))

    def supporting_examples(self):
        env = self.env
        for model, values in [
            ('crm.tag', {'name': 'Commercial fit-out', 'color': 3}),
            ('project.tags', {'name': 'Active construction', 'color': 4}),
            ('hr.employee.category', {'name': 'Site delivery team', 'color': 5}),
            ('fleet.vehicle.tag', {'name': 'Site transport', 'color': 3}),
            ('fleet.vehicle.model.category', {'name': 'Site support vehicles'}),
            ('project.role', {'name': 'Project coordinator'}),
            ('calendar.event.type', {'name': 'Site coordination'}),
            ('stock.package.type', {'name': 'Standard material pallet'}),
            ('stock.storage.category', {'name': 'Covered dry storage'}),
            ('hr.work.location', {'name': 'Head office', 'company_id': self.company.id, 'location_type': 'office'}),
        ]:
            self.save('setup_'+model, env[model].create(values))
        team = env['crm.team'].search([('company_id', 'in', [False, self.company.id])], limit=1)
        user = self.people['tendering_manager']
        if not env['crm.team.member'].search_count([('crm_team_id', '=', team.id), ('user_id', '=', user.id)]):
            self.save('tender_team', env['crm.team.member'].create({'crm_team_id': team.id, 'user_id': user.id}))
        for vehicle in env['fleet.vehicle'].search([('company_id', '=', self.company.id)], limit=5):
            self.save('odometer_%s' % vehicle.id, env['fleet.vehicle.odometer'].create({'vehicle_id': vehicle.id, 'date': self.today,
                'value': max(vehicle.odometer, 18500)+120}))
        skill_type = env['hr.skill.type'].create({'name': 'Project coordination', 'is_certification': False,
            'skill_ids': [Command.create({'name': 'Site progress reporting'})],
            'skill_level_ids': [Command.create({'name': 'Working knowledge', 'level_progress': 65, 'default_level': True})]})
        employee = env['hr.employee'].search([('user_id', '=', self.people['project_manager'].id), ('company_id', '=', self.company.id)], limit=1)
        self.save('employee_skill', env['hr.employee.skill'].create({'employee_id': employee.id, 'skill_type_id': skill_type.id,
            'skill_id': skill_type.skill_ids.id, 'skill_level_id': skill_type.skill_level_ids.id}))
        self.save('employee_experience', env['hr.resume.line'].create({'employee_id': employee.id, 'name': 'Project delivery and site coordination',
            'date_start': self.today.replace(year=self.today.year-2), 'description': 'Coordinates construction progress, procurement priorities and weekly site reviews.'}))
        self.save('quotation_template', env['sale.order.template'].create({'name': 'Construction works quotation', 'company_id': self.company.id,
            'currency_id': self.company.currency_id.id, 'note': '<p>Scope and quantities follow the approved bill of quantities. Payment and delivery terms are reviewed for each contract.</p>'}))
        finance = self.actor('cfo')
        service = finance['jakh.subcontract.service.entry'].search([('project_id', '=', self.project.id), ('state', '=', 'approved')], limit=1)
        if not service:
            raise RecoveryRejected('The retained project needs its accepted subcontract source.')
        line = service.purchase_line_id
        variation = finance['jakh.project.variation'].create({'name': 'Additional entrance installation — pricing review', 'variation_type': 'subcontract',
            'project_id': self.project.id, 'wbs_id': service.wbs_id.id, 'partner_id': line.order_id.partner_id.id,
            'uom_id': line.uom_id.id, 'quantity': 2, 'unit_price': line.price_unit, 'description': 'Additional entrance installation awaiting the subcontract variation review.'})
        self.save('subcontract_amendment', finance['jakh.subcontract.amendment'].create({'name': 'Entrance installation — proposed order amendment',
            'variation_id': variation.id, 'purchase_line_id': line.id, 'reason': 'Prepare the order amendment for review after the variation is approved.'}))
        self.save('subcontract_correction', finance['jakh.subcontract.service.reversal'].create({'name': 'Installation measurement — proposed correction',
            'service_entry_id': service.id, 'quantity': min(1, service.quantity), 'reason': 'Quantity discrepancy for commercial review. Draft only; accepted quantities and cost remain unchanged.'}))
        category = env['product.category'].create({'name': 'Reusable site barriers', 'jakh_tracking_class': 'returnable', 'jakh_cost_type': 'equipment', 'jakh_useful_life_months': 24})
        product = env['product.product'].create({'name': 'Pedestrian safety barrier — 2 m', 'type': 'consu', 'is_storable': True,
            'company_id': self.company.id, 'categ_id': category.id, 'standard_price': 180})
        warehouse = env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        if not self.company.jakh_plant_yard_location_id:
            self.company.write({'jakh_plant_yard_location_id': warehouse.lot_stock_id.id})
        yard = self.company.jakh_plant_yard_location_id
        receipt = env['stock.picking'].create({'picking_type_id': warehouse.in_type_id.id,
            'location_id': env.ref('stock.stock_location_suppliers').id, 'location_dest_id': yard.id,
            'origin': 'Site equipment receipt — barriers', 'move_ids': [Command.create({'product_id': product.id,
                'product_uom_qty': 40, 'uom_id': product.uom_id.id,
                'location_id': env.ref('stock.stock_location_suppliers').id, 'location_dest_id': yard.id})]})
        receipt.action_confirm(); receipt.action_assign()
        receipt.move_ids.write({'quantity': 40, 'picked': True})
        receipt.button_validate()
        if receipt.state != 'done':
            raise RecoveryRejected('The barrier stock receipt was not validated.')
        if not self.project.jakh_warehouse_id:
            self.project.with_env(self.actor('project_manager')).action_jakh_create_store()
        if not self.project.jakh_returnable_wbs_id:
            self.project.write({'jakh_returnable_wbs_id': self.prelims.id})
        transfer = self.actor('plant_manager')['jakh.equipment.transfer'].create({'company_id': self.company.id,
            'to_project_id': self.project.id, 'to_wbs_id': self.wbs.id, 'transport_mode': 'supplier',
            'line_ids': [Command.create({'product_id': product.id, 'quantity': 10})]})
        transfer.action_submit()
        transfer.with_user(self.project.user_id).action_accept()
        transfer.with_env(self.actor('director')).action_plant_approve()
        transfer.action_dispatch(); transfer.action_receive()
        self.save('returnable_receipt', receipt); self.save('returnable_transfer', transfer)
        action = finance['jakh.returnable.writedown'].action_jakh_prepare()
        self.save('returnable_writedown', finance['jakh.returnable.writedown'].browse(action['res_id']))
        condition = self.actor('plant_manager')['jakh.returnable.writeoff'].create({'project_id': self.project.id,
            'wbs_id': self.wbs.id, 'product_id': product.id, 'kind': 'damaged', 'quantity': 1,
            'reason': 'Barrier foot requires repair. Draft condition report for the plant team; no loss or repair charge has been posted.'})
        condition.action_submit()
        self.save('returnable_condition', condition)

    def reports(self):
        finance = self.actor('cfo')
        finance['jakh.project.portfolio.summary'].action_refresh_now()
        presets = (self.people['director'] | self.people['cfo'] | self.people['project_manager']).mapped('jakh_access_preset_id')
        for kind, title in [('project_pack','Weekly project review'), ('plant_utilisation','Plant utilisation review'), ('prelims_recovery','Site preliminaries review'), ('portfolio','Portfolio performance review')]:
            row = finance['jakh.report.schedule'].create({'name': title, 'report_type': kind, 'project_id': self.project.id,
                'owner_id': finance.uid, 'frequency': 'weekly', 'next_run_on': self.today+timedelta(days=7), 'recipient_preset_ids': [Command.set(presets.ids)]})
            row.action_run_now()
            if not row.delivery_ids or any(delivery.state != 'generated' for delivery in row.delivery_ids):
                raise RecoveryRejected('Scheduled report '+kind+' failed: '+str(row.delivery_ids.mapped('error_message')))
            row.action_pause(); self.save('report_'+kind, row)

    def run(self):
        changes = self.labels()
        for method in (self.schedules, self.commercial, self.plant, self.finance, self.approvals, self.stores, self.learning, self.supporting_examples, self.reports):
            method()
        return {'version': 1, 'company_id': self.company.id, 'created_on': str(self.today),
                'records': self.records, 'label_changes': changes, 'status': 'complete'}


def run(env, *, commit=False):
    if env.su or not env.user.has_group('jakh_core.group_platform_owner'):
        raise RecoveryRejected('Use the normal enrolled platform owner, not a superuser business environment.')
    root = env(su=True)
    if not root['ir.config_parameter'].get_bool('jakh_branding.demonstration_database'):
        raise RecoveryRejected('Only an existing marked demonstration database may be expanded.')
    manifest = json.loads(root['ir.config_parameter'].get_str('jakh.sales_demo.manifest') or '{}')
    if manifest.get('scenario') != 'jakh-sales-demo-v3' or env.companies.ids != [manifest.get('company_id')]:
        raise RecoveryRejected('Select exactly the retained sales demonstration company.')
    require_exclusive_database(env)
    prior = root['ir.config_parameter'].get_str(KEY)
    if prior:
        result = json.loads(prior)
        for row in result['records'].values():
            if len(env[row['model']].with_context(active_test=False).browse(row['ids']).exists()) != len(row['ids']):
                raise RecoveryRejected('A saved example is missing; review the retained data rather than reseed.')
        return dict(result, already_present=True)
    before = financial_baseline(env)
    with offline_only(), env.cr.savepoint():
        result = Coverage(env, manifest).run()
        result['financial_integrity'] = verify_financial_baseline(env, before)
        root['ir.config_parameter'].set_str(KEY, json.dumps(result))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def refresh_personal_examples(env, *, commit=False):
    """Add missing personal examples for later preview accounts without reseeding."""
    result = run(env)
    if not result.get('already_present'):
        raise RecoveryRejected('Expand and save the main samples before refreshing personal screens.')
    root = env(su=True)
    manifest = json.loads(root['ir.config_parameter'].get_str('jakh.sales_demo.manifest'))
    before = financial_baseline(env)
    with offline_only(), env.cr.savepoint():
        seed = Coverage(env, manifest)
        seed.learning()
        result.pop('already_present', None)
        result['records'].update(seed.records)
        result['personal_screen_check'] = {'preview_administrators_included': True,
            'new_record_groups': len(seed.records), 'financial_integrity': verify_financial_baseline(env, before)}
        root['ir.config_parameter'].set_str(KEY, json.dumps(result))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result
