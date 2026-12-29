from lxml import etree
from odoo.tools.safe_eval import safe_eval
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from .common import FabricationCase


@tagged('post_install', '-at_install', 'jakh')
class TestFabrication(FabricationCase):
    def test_refusal_and_retry(self):
        plan = self.plan()
        with self.assertRaises(UserError):
            plan.action_fabrication_demand()
        plan.action_submit()
        plan.action_approve()
        with self.assertRaises(AccessError):
            plan.with_user(self.pm).action_fabrication_demand()
        models = ['stock.move', 'mrp.production', 'account.move', 'jakh.project.control.entry']
        counts = {m: self.env[m].search_count([]) for m in models}
        action = plan.with_context(**self.boq.action_open_location_budgets()['context']).action_fabrication_demand()
        demand = self.env_manager[action['res_model']].browse(action['res_id'])
        self.assertEqual(demand.contract_line_id, self.boq)
        self.assertEqual(demand.quantity, 10)
        self.assertEqual(plan.with_context(lang='ar_001').action_fabrication_demand()['res_id'], demand.id)
        self.assertEqual(counts, {m: self.env[m].search_count([]) for m in models})
        with self.assertRaises(AccessError):
            demand.create(dict(allocation_id=plan.id, quantity=20))
        with self.assertRaises(AccessError):
            demand.write({'allocation_id': plan.id})
        with self.assertRaises(AccessError):
            demand.unlink()

    def test_replaced_source(self):
        plan = self.plan()
        plan.action_submit()
        plan.action_approve()
        plan.action_fabrication_demand()
        newer = self.plan(replaces_id=plan.id)
        newer.action_submit()
        newer.action_approve()
        for source in (plan, newer):
            with self.assertRaises(UserError):
                source.action_fabrication_demand()

    def test_native_panel_split(self):
        self._panel_split(False)

    def test_absorption(self):
        self._panel_split(True)

    def test_absorption_arabic(self):
        self.env = self.env(context=dict(self.env.context, lang='ar_001'))
        self.env_manager = self.env(user=self.manager.id)
        self.assertEqual(self.env.lang, 'ar_001')
        self.assertEqual(self.env.ref('jakh_manufacturing.menu_releases').name,'أذونات التصنيع')
        self.assertIn('اعتماد وبدء التصنيع',self.env.ref('jakh_manufacturing.release_form').arch_db)
        self._panel_split(True)

    def test_partial_lot_inspection(self):
        self._panel_split(True,partial=True)

    def test_partial_lot_inspection_arabic(self):
        self.env = self.env(context=dict(self.env.context, lang='ar_001'))
        self.env_manager = self.env(user=self.manager.id)
        self._panel_split(True,partial=True)

    def test_wip(self):
        self.env = self.env(context=dict(self.env.context, lang='en_US'))
        self.env_manager = self.env(user=self.manager.id)
        self._panel_split(True,wip=True)

    def test_wip_arabic(self):
        self.env = self.env(context=dict(self.env.context, lang='ar_001'))
        self.env_manager = self.env(user=self.manager.id)
        self._panel_split(True,wip=True)

    def _sector(self, trade, language, partial=False):
        self.env = self.env(context=dict(self.env.context, lang=language))
        self.env_manager = self.env(user=self.manager.id)
        self.assertEqual(self.env.lang, language)
        self._panel_split(True, trade=trade, partial=partial)

    def test_precast_partial_en_US(self):
        self._sector('precast', 'en_US', partial=True)

    def test_precast_partial_ar_001(self):
        self._sector('precast', 'ar_001', partial=True)

    def test_steel_en_US(self):
        self._sector('steel', 'en_US')

    def test_steel_ar_001(self):
        self._sector('steel', 'ar_001')

    def test_precast_en_US(self):
        self._sector('precast', 'en_US')

    def test_precast_ar_001(self):
        self._sector('precast', 'ar_001')

    def test_joinery_en_US(self):
        self._sector('joinery', 'en_US')

    def test_joinery_ar_001(self):
        self._sector('joinery', 'ar_001')

    def test_mep_en_US(self):
        self._sector('mep', 'en_US')

    def test_mep_ar_001(self):
        self._sector('mep', 'ar_001')

    def test_change_en(self):
        self._sector('change', 'en_US')

    def test_change_ar(self):
        self._sector('change', 'ar_001')

    def test_remnant_en_US(self):
        self._sector('remnant', 'en_US')

    def test_remnant_ar_001(self):
        self._sector('remnant', 'ar_001')

    def test_shared_en_US(self):
        self._sector('shared', 'en_US')

    def test_shared_ar_001(self):
        self._sector('shared', 'ar_001')

    def _panel_split(self, absorbed, partial=False,wip=False,trade='aluminium'):
        recover = trade == 'remnant'
        if recover:
            trade = 'steel'
            wip = True
        shared = trade == 'shared'
        if shared:
            trade = 'aluminium'
            wip = True
        change = trade == 'change'
        if change:
            trade = 'aluminium'
        """Independent native-engine experiment, with synthetic opening quants."""
        panel, profile, fitting = self.env['product.product'].create([
            dict(name=name, type='consu', is_storable=True, standard_price=price, tracking=tracking)
            for name, price, tracking in [('Panel', 0 if absorbed else 70, 'lot'), ('Profile', 30, 'lot'), ('Fitting', 10, False)]])
        def account(code, kind):
            return self.env['account.account'].create(dict(code=code,name=code,account_type=kind,
                company_ids=[Command.set(self.env.company.ids)]))
        inventory = account('AL901','asset_current')
        expense = account('AL902','expense_direct_cost')
        journal = self.env['account.journal'].create(dict(name='Aluminium stock',code='ALV',type='general'))
        self.env.company.write(dict(account_stock_journal_id=journal.id,account_stock_valuation_id=inventory.id))
        consumption = self.env['stock.location'].create(dict(name='Site',usage='inventory',
            company_id=self.env.company.id,valuation_account_id=expense.id))
        if absorbed:
            category = self.env['product.category'].create(dict(
                name='Aluminium average', property_cost_method='average',property_valuation='real_time',
                property_stock_valuation_account_id=inventory.id,property_account_expense_categ_id=expense.id))
            panel.categ_id = category
            self.assertEqual(panel.standard_price, 0)
            self.assertEqual(panel.cost_method, 'average')
        centre = self.env['mrp.workcenter'].create(dict(name='Assembly',costs_hour=100 if absorbed else 0))
        operations = [Command.create(dict(name='Assembly',workcenter_id=centre.id,
            time_mode='manual',time_cycle_manual=12,cost_mode='actual'))]
        if wip:
            clearing=account('AL903','asset_current')
            labour=account('AL904','expense_direct_cost')
            overhead=account('AL905','expense_direct_cost')
            centre.expense_account_id=labour
            machine=self.env['mrp.workcenter'].create(dict(
                name='Machine',costs_hour=50,expense_account_id=overhead.id))
            operations.append(Command.create(dict(name='Machine use',workcenter_id=machine.id,
                time_mode='manual',time_cycle_manual=12,cost_mode='actual')))
            raw_category=self.env['product.category'].create(dict(
                name='Inputs',property_cost_method='standard',property_valuation='real_time',
                property_stock_valuation_account_id=inventory.id,property_account_expense_categ_id=expense.id))
            (profile|fitting).write(dict(categ_id=raw_category.id))
            panel.property_stock_production.valuation_account_id=clearing
        bom = self.env['mrp.bom'].create(dict(
            product_id=panel.id, product_tmpl_id=panel.product_tmpl_id.id, extra_cost=100 / 10 if absorbed and not wip else 0,
            operation_ids=operations,
            uom_id=panel.uom_id.id, product_qty=1, type='normal',
            bom_line_ids=[Command.create(dict(product_id=p.id, product_qty=q))
                          for p, q in [(profile, 2), (fitting, 1)]]))
        if recover:
            mm = self.env.ref('uom.product_uom_millimeter')
            offcut = self.env['product.product'].create(dict(name='Profile remnant', type='consu',
                is_storable=True, tracking='lot', uom_id=mm.id, standard_price=0, categ_id=category.id))
            offcut_lot = self.env['stock.lot'].create(dict(name='REM-01', product_id=offcut.id))
            bom.byproduct_ids = [Command.create(dict(product_id=offcut.id, product_qty=180, uom_id=mm.id))]
        if shared:
            def allocation(boq, qty, mode):
                return self.env_manager['jakh.boq.location.budget'].create(dict(
                    name=boq.code, contract_line_id=boq.id, reason='Shared production',
                    allocation_mode=mode, line_ids=[Command.create(dict(
                        location_id=self.locations[0].id, quantity=qty, budget_amount=qty*100))]))
            plan = allocation(self.boq, 6, 'partial')
        else:
            plan = self.plan()
        plan.action_submit()
        plan.action_approve()
        demand = plan.action_fabrication_demand()['res_id']
        bom.code = 'AL-R1'
        doc = self.env_manager['jakh.document'].create(dict(
            name='Panel drawing', code='A-101', project_id=plan.project_id.id,
            wbs_id=plan.wbs_id.id,kind='drawing'))
        rev = self.env_manager['jakh.document.revision'].create(dict(
            name='R1',document_id=doc.id,summary='Synthetic panel dimensions',
            due_date=fields.Date.today(),reviewer_id=self.approver.id,issued_for_construction=True))
        self.env_manager['ir.attachment'].create(dict(
            name='Panel.txt',raw=b'Synthetic panel specification',res_model=rev._name,res_id=rev.id))
        release = self.env_manager['jakh.fabrication.release'].create(dict(
            demand_id=demand,consumption_id=consumption.id,bom_id=bom.id,revision_id=rev.id,specification='Frame A',mark='AL-10',width_mm=1000,height_mm=2000))
        if shared:
            other = allocation(self.extra_boq, 4, 'complete')
            other.action_submit()
            other.action_approve()
            extra = other.action_fabrication_demand()['res_id']
            with self.assertRaises(UserError), self.cr.savepoint():
                release.write({'extra_demand_ids': [Command.link(demand)]})
            with self.assertRaises(AccessError), self.cr.savepoint():
                release.write({'extra_demand_ids': [Command.update(extra, {'quantity': 99})]})
            release.write({'extra_demand_ids': [Command.set([extra])]})
            self.assertEqual(release.extra_demand_ids.action_engineering()['res_id'], release.id)
            with self.assertRaises(UserError), self.cr.savepoint():
                release.create(dict(demand_id=extra,bom_id=bom.id,mark='Duplicate',width_mm=1,height_mm=1))
            self.assertEqual(release.batch_quantity, 10)
        self.assertEqual(release.area,20)
        self.assertEqual(release.demand_id.action_engineering()['res_id'],release.id)
        with self.assertRaises(UserError):
            release.action_submit()
        rev.action_submit()
        rev.with_user(self.approver).action_approve()
        release.action_submit()
        with self.assertRaises(AccessError):
            release.write(dict(state='released'))
        with self.assertRaises(AccessError):
            release.write(dict(width_mm=900))
        bom.code = 'AL-R2'
        with self.assertRaises(UserError):
            release.with_user(self.approver).action_approve()
        release.action_revise()
        release.write(dict(trade='steel'))
        with self.assertRaises(UserError):
            release.action_submit()
        release.write(dict(mass_kg=15))
        self.assertEqual(release.total_mass,150)
        release.write(dict(trade='precast',mass_kg=0,depth_mm=100))
        self.assertAlmostEqual(release.volume,2)
        release.write(dict(trade=trade,depth_mm=100 if trade in ('joinery','precast') else 0,
                           mass_kg=15 if trade=='steel' else 0))
        if trade == 'precast':
            release.promised = fields.Date.today()
        release.action_submit()
        with self.assertRaises(AccessError):
            release.action_approve()
        approved = release.with_user(self.approver)
        action = approved.action_approve()
        self.assertEqual(approved.action_approve()['res_id'],action['res_id'])
        mo = self.env['mrp.production'].with_user(self.approver).browse(action['res_id'])
        self.assertEqual(mo.project_id,plan.project_id)
        self.assertEqual(mo.product_qty, 10)
        if shared:
            with self.assertRaises(AccessError):
                release.write({'extra_demand_ids':[Command.clear()]})
            self.assertEqual(release.extra_demand_ids.ids, [extra])
        self.assertTrue(approved.unscheduled)
        with self.assertRaises(AccessError):
            release.with_user(self.inspector).action_schedule()
        if trade == 'precast':
            start = fields.Datetime.now()
            end = fields.Datetime.add(start, days=3)
            self.env['resource.calendar.leaves'].create(dict(
                name='Planned maintenance', resource_id=centre.resource_id.id,
                calendar_id=centre.resource_calendar_id.id,
                date_from=fields.Datetime.subtract(start, hours=1), date_to=end))
            self.assertFalse(approved.schedule_risk)
        approved.action_schedule()
        if trade == 'precast':
            self.assertGreaterEqual(mo.workorder_ids.date_start, end)
            self.assertTrue(approved.schedule_risk)
            self.assertFalse(approved.late)
        slots = mo.workorder_ids.leave_id
        self.assertTrue(slots)
        self.assertTrue(approved.scheduled_end)
        self.assertEqual(approved.unscheduled,0)
        self.assertEqual(approved.conflicts,0)
        approved.action_schedule()
        self.assertEqual(mo.workorder_ids.leave_id,slots)
        if trade == 'precast':
            start = mo.workorder_ids.date_start
            stop = fields.Datetime.add(start, days=1)
            self.env['resource.calendar.leaves'].create(dict(
                name='Emergency shutdown', resource_id=centre.resource_id.id,
                calendar_id=centre.resource_calendar_id.id, date_from=start, date_to=stop))
            self.assertEqual(approved.blocked_starts, 1)
            with self.assertRaises(AccessError):
                release.with_user(self.operator).action_reschedule()
            approved.action_reschedule()
            self.assertEqual(approved.blocked_starts, 0)
            self.assertGreaterEqual(mo.workorder_ids.date_start, stop)
            self.assertFalse(slots.exists())
            revised = mo.workorder_ids.leave_id
            approved.action_reschedule()
            self.assertEqual(mo.workorder_ids.leave_id, revised)
        stock = mo.location_src_id
        quant = self.env['stock.quant']
        heat = self.env['stock.lot'].create(dict(name='HEAT-1', product_id=profile.id))
        quant._update_available_quantity(profile, stock, 16, lot_id=heat)
        quant._update_available_quantity(fitting, stock, 10)
        raw = mo.move_raw_ids.filtered(lambda m: m.product_id == profile)
        for _ in range(2):
            mo.action_assign()
            self.assertEqual(raw.product_uom_qty - raw.quantity, 4)
        if change:
            with self.assertRaises(UserError), self.cr.savepoint():
                bom.code = 'MUTATION'
            with self.assertRaises(UserError), self.cr.savepoint():
                bom.bom_line_ids[0].product_qty = 8
            with self.assertRaises(UserError), self.cr.savepoint():
                bom.operation_ids[0].name = 'MUTATION'
            with self.assertRaises(UserError), self.cr.savepoint():
                mo.with_context(_fabrication_cancel=True).action_cancel()
            with self.assertRaises(UserError):
                release.action_request_change()
            release.change_reason = 'Replace section'
            release.action_request_change()
            with self.assertRaises(AccessError):
                release.action_accept_change()
            with self.assertRaises(UserError):
                approved.action_shortage()
            with self.assertRaises(UserError):
                mo.workorder_ids.with_user(self.operator).button_start()
            approved.action_refuse_change()
            self.assertEqual(release.state,'work')
            self.assertEqual(raw.quantity,16)
            release.change_reason = 'Revised dimensions'
            release.action_request_change()
            approved.action_accept_change()
            self.assertEqual(mo.state,'cancel')
            self.assertEqual(release.state,'draft')
            self.assertEqual(release.prior_orders,mo)
            self.assertEqual(len(release.change_log),2)
            self.assertEqual(quant._get_available_quantity(profile,stock),16)
            self.assertFalse(release.production_id)
            with self.assertRaises(UserError):
                release.action_submit()
            with self.assertRaises(UserError), self.cr.savepoint():
                bom.bom_line_ids[0].product_qty = 99
            with self.assertRaises(UserError), self.cr.savepoint():
                mo.unlink()
            replacement = bom.copy(dict(code='AL-R3',product_id=panel.id,product_tmpl_id=panel.product_tmpl_id.id))
            with self.assertRaises(UserError), self.cr.savepoint():
                mo.write({'bom_id':replacement.id})
            release.bom_id = replacement
            today = fields.Date.context_today(release.with_context(tz=release.company_id.tz or 'UTC'))
            future = fields.Date.add(today, days=2)
            release.write(dict(valid_from=future,valid_until=today))
            with self.assertRaises(UserError):
                release.action_submit()
            release.write(dict(valid_until=future))
            release.action_submit()
            with self.assertRaises(UserError):
                approved.action_approve()
            release.action_revise()
            release.write(dict(valid_from=today, valid_until=today))
            release.action_submit()
            new = approved.action_approve()['res_id']
            self.assertNotEqual(new,mo.id)
            self.assertEqual(approved.action_approve()['res_id'],new)
            self.assertEqual(release.production_id.bom_id,replacement)
            return
        inspector = release.with_user(self.inspector)
        with self.assertRaises(AccessError):
            release.with_user(self.operator).read(['signature'])
        with self.assertRaises(AccessError):
            approved.write(dict(check_reference='self'))
        with self.assertRaises(AccessError):
            inspector.action_shortage()
        inspector.write(dict(check_reference='IN-01'))
        with self.assertRaises(UserError):
            inspector.action_check()
        request_action = approved.action_shortage()
        self.assertEqual(approved.action_shortage()['res_id'],request_action['res_id'])
        request = approved.shortage_id
        self.assertEqual(sum(request.line_ids.mapped('quantity')),4)
        if shared:
            self.assertEqual({line.contract_line_id.id: line.quantity for line in request.line_ids},
                             {self.boq.id:2, self.extra_boq.id:2})
            self.assertEqual([qty for _, qty in release._shortage_shares(1, profile.uom_id)], [1])
            metre = self.env.ref('uom.product_uom_meter')
            self.assertEqual([qty for _, qty in release._shortage_shares(4, metre)], [2.4, 1.6])
            self.assertAlmostEqual(sum(qty for _, qty in release._shortage_shares(1.01, metre)), 1.01)
        vendor = self.env['res.partner'].create(dict(name='Profile supplier'))
        request.write(dict(supplier_id=vendor.id))
        for item in request.line_ids:
            self.env_manager['jakh.purchase.request.cost'].create(dict(line_id=item.id,unit_price=30))
        request.action_submit()
        request.action_approve()
        self.assertEqual((approved.gross_commitment, approved.received_value, approved.open_commitment),
                         (120, 0, 120))
        with self.assertRaises(AccessError):
            inspector.action_purchase_facts()
        request.action_release()
        order = request.purchase_order_id
        order.button_confirm()
        incoming = order.picking_ids.move_ids
        for receipt in incoming:
            receipt.write(dict(quantity=receipt.product_uom_qty,picked=True))
        incoming.move_line_ids.write(dict(lot_id=heat.id))
        incoming._action_done()
        self.assertEqual(set(incoming.mapped('state')), {'done'})
        self.assertEqual((approved.gross_commitment, approved.received_value, approved.open_commitment,
                          approved.cancelled_commitment, approved.site_cost), (120, 120, 0, 0, 0))
        self.assertEqual(len(approved.action_purchase_facts()['domain'][0][2]), 2 * len(request.line_ids))
        mo.action_assign()
        self.assertEqual(raw.quantity, 20)
        inspector.action_check()
        arch = self.env.ref('jakh_manufacturing.release_search').arch_db
        filters = etree.fromstring(arch.encode()).xpath('//field/@filter_domain')
        self.assertEqual(len(filters), 4)
        def lookup(index, value):
            domain = safe_eval(filters[index], {'self': value})
            return self.env_manager['jakh.fabrication.release'].search(domain)
        self.assertFalse(release.input_lots)
        self.assertNotIn(release, lookup(0, heat.name))
        with self.assertRaises(AccessError):
            inspector.write(dict(check_reference='altered'))
        self.assertEqual(quant._get_available_quantity(profile, stock), 0)
        self.assertEqual(quant._get_available_quantity(panel, mo.location_dest_id), 0)
        lot = self.env['stock.lot'].create(dict(name='PANEL-1', product_id=panel.id))

        def finish(order, qty, extra_mm=0):
            order.write(dict(lot_producing_ids=[Command.set(lot.ids)], qty_producing=qty))
            order._set_qty_producing()
            if recover:
                order.move_byproduct_ids.write(dict(quantity=qty * 180 + extra_mm, picked=True))
                order.move_byproduct_ids.move_line_ids.write(dict(lot_id=offcut_lot.id))
            self.assertEqual(len(order.workorder_ids),2 if wip else 1)
            for work in order.workorder_ids.with_user(self.operator):
                work.duration = qty * 12
                work.button_finish()
            return order.button_mark_done()

        if trade in ('aluminium','steel'):
            inspector.write(dict(cut_ref='CUT-1',stock_mm=20000,parts_mm=18000,remnant_mm=1800,
                                 loss_mm=200,finish_ref='FIN-1'))
            self.assertEqual(release.material_yield,90)
        elif trade == 'precast':
            now = fields.Datetime.now()
            inspector.write(dict(mix_batch='MX-1',mould='M-1',strength_ref='LAB-1',lift_ref='LFT-1',
                                 cast_at=fields.Datetime.subtract(now,days=5),cure_at=now))
        elif trade == 'joinery':
            inspector.write(dict(sheet_m2=25,usable_m2=20,grain='long',hardware_ref='HW-1',room='L2-12'))
            self.assertEqual(release.material_yield,80)
        elif trade == 'mep':
            inspector.system_test='SYSTEM-01'

        if partial:
            lots = [lot]
            current = mo
            for index,qty in enumerate([8,1,1]):
                if index:
                    lot = self.env['stock.lot'].create(dict(name='HOLD-'+str(index),product_id=panel.id))
                    lots.append(lot)
                current.action_assign()
                result = finish(current,qty)
                if index < 2:
                    self.env[result['res_model']].with_user(self.approver).with_context(
                        **result['context']).create({}).action_backorder()
                    current = mo.production_group_id.production_ids.filtered(lambda m:m.state!='done')
                    self.assertEqual(len(current),1)
            decisions = inspector.env['jakh.fabrication.inspection']
            def decide(idx,result,ref,proof=False):
                return decisions.create(dict(release_id=release.id,lot_id=lots[idx].id,
                    reference=ref,result=result,correction=proof))
            with self.assertRaises(AccessError):
                decisions.with_context(default_result='pass').create(dict(
                    release_id=release.id,lot_id=lots[0].id,reference='NO-RESULT'))
            if trade == 'precast':
                inspector.process_ref = 'QA-precast'
                inspector.strength_ref = False
                with self.assertRaises(UserError):
                    decide(0, 'pass', 'QC8')
                inspector.strength_ref = 'LAB-1'
            else:
                inspector.loss_mm = 100
                with self.assertRaises(UserError):
                    decide(0, 'pass', 'QC8')
                inspector.loss_mm = 200
            good = decide(0,'pass','QC8')
            with self.assertRaises(AccessError):
                if trade == 'precast':
                    inspector.mix_batch = 'REPLACED'
                else:
                    inspector.parts_mm = 1
            decide(1,'hold','QC9')
            decide(2,'hold','QC10')
            self.assertEqual((release.cleared,release.pending),(8,2))
            with self.assertRaises(AccessError):
                good.write({'result':'reject'})
            target = self.env['stock.location'].create(dict(
                name='Dispatch',usage='internal',location_id=stock.location_id.id))
            def transfer(idx,qty):
                move = self.env['stock.move'].create(dict(product_id=panel.id,product_uom_qty=qty,
                    uom_id=panel.uom_id.id,location_id=stock.id,location_dest_id=target.id))
                move._action_confirm()
                move.write(dict(quantity=qty,picked=True))
                move.move_line_ids.write(dict(lot_id=lots[idx].id))
                move._action_done()
            transfer(0,8)
            for idx in (1,2):
                with self.assertRaises(UserError), self.cr.savepoint():
                    transfer(idx,1)
            work = decide(1,'rework','NCR1')
            ledgers = ('account.move', 'account.move.line', 'jakh.project.control.entry', 'stock.move')
            before_rejection = {name: self.env[name].search_count([]) for name in ledgers}
            decide(2,'reject','NCR2')
            self.env.flush_all()
            # The rejected unit is set aside in the workshop. Nothing else moves, and nothing is posted.
            self.assertEqual(dict(before_rejection, **{'stock.move': before_rejection['stock.move'] + 1}),
                             {name: self.env[name].search_count([]) for name in ledgers})
            aside = self.env['stock.quant'].search([('lot_id', '=', lots[2].id), ('location_id.usage', '=', 'internal'), ('quantity', '>', 0)])
            self.assertEqual((aside.quantity, aside.location_id.location_id), (1, stock))
            with self.assertRaises(UserError):
                decide(1,'pass','QC11')
            cleared = decide(1,'pass','QC11','RW-1')
            self.assertEqual(cleared.previous_id,work)
            transfer(1,1)
            with self.assertRaises(UserError), self.cr.savepoint():
                transfer(2,1)
            with self.assertRaises(UserError):
                decide(2,'pass','QC12')
            inspector.write(dict(evidence='Inspection summary'))
            with self.assertRaises(UserError):
                inspector.action_release()
            self.assertEqual((release.cleared,release.rejected,release.pending),(9,1,0))
            self.assertEqual(quant._get_available_quantity(panel,target),9)
            self.assertEqual(quant._get_available_quantity(panel,stock),1)
            return

        if wip:
            before = self.env['account.move'].search_count([])
            with self.assertRaisesRegex(UserError,'manual valuation|تقييم يدوي'), self.cr.savepoint():
                self.env['product.value'].create(dict(product_id=panel.id,company_id=self.env.company.id,value=0,
                    date=fields.Datetime.add(fields.Datetime.now(),minutes=1)))
                finish(mo,10)
            self.assertEqual(self.env['account.move'].search_count([]),before)
            self.assertEqual(quant._get_available_quantity(panel,stock),0)
        if recover:
            before = self.env['account.move'].search_count([])
            with self.assertRaises(UserError), self.cr.savepoint():
                finish(mo, 6, extra_mm=1)
            with self.assertRaises(UserError), self.cr.savepoint():
                offcut.standard_price = 1
                finish(mo, 6)
            self.assertEqual(self.env['account.move'].search_count([]), before)
            self.assertEqual(quant._get_available_quantity(offcut, stock), 0)
        action = finish(mo, 6)
        self.assertEqual(action['res_model'], 'mrp.production.backorder')
        self.env[action['res_model']].with_user(self.approver).with_context(**action['context']).create({}).action_backorder()
        orders = mo.production_group_id.production_ids
        self.assertEqual(len(orders), 2)
        self.assertEqual(mo.state, 'done')
        inspector.write({'evidence':'INCOMPLETE'})
        with self.assertRaises(UserError):
            inspector.action_release()
        inspector.write({'evidence':False})
        self.assertEqual(quant._get_available_quantity(panel, mo.location_dest_id, lot_id=lot), 6)
        remaining = orders - mo
        self.assertEqual(remaining.product_qty, 4)
        remaining.action_assign()
        finish(remaining, 4)
        self.assertEqual(remaining.state, 'done')
        self.assertEqual(quant._get_available_quantity(panel, mo.location_dest_id, lot_id=lot), 10)
        self.assertAlmostEqual(sum(orders.workorder_ids.mapped('duration')),240 if wip else 120)
        self.assertAlmostEqual(orders.workorder_ids._cal_cost(),300 if wip else (200 if absorbed else 0))
        self.assertEqual(sum(m.product_qty*m.extra_cost for m in orders),100 if absorbed and not wip else 0)
        if wip:
            lines=self.env['account.move.line'].search([('parent_state','=','posted'),('journal_id','=',journal.id)])
            def balance(ac):
                return sum(lines.filtered(lambda l:l.account_id==ac).mapped('balance'))
            self.assertEqual(balance(labour),-200)
            self.assertEqual(balance(overhead),-100)
            self.assertEqual(balance(clearing),0)
            self.assertEqual(sum(lines.filtered(lambda l:l.account_id==clearing).mapped('debit')),1000)
            self.assertEqual(balance(inventory),300)
        inputs = orders.move_raw_ids
        self.assertEqual(inputs.move_line_ids.lot_id, heat)
        self.assertEqual(abs(sum(inputs.mapped('value'))), 700)
        if recover:
            self.assertEqual(release.remnant_lots, offcut_lot)
            self.assertEqual(release.recovered_mm, 1800)
            self.assertEqual(sorted(orders.move_byproduct_ids.mapped('quantity')), [720,1080])
            self.assertEqual(orders.move_byproduct_ids.mapped('value'), [0,0])
            self.assertEqual(quant._get_available_quantity(offcut,stock,lot_id=offcut_lot),1800)
            self.assertFalse(quant._gather(offcut,stock,lot_id=offcut_lot,qty=1))
        self.assertEqual(sorted((orders.move_finished_ids - orders.move_byproduct_ids).mapped('value')), [400, 600] if absorbed else [280, 420])

        with self.assertRaisesRegex(UserError,'quality hold|الجودة'), self.cr.savepoint():
            blocked = self.env['stock.move'].create(dict(product_id=panel.id,product_uom_qty=1,
                uom_id=panel.uom_id.id,location_id=stock.id,location_dest_id=consumption.id))
            blocked._action_confirm()
            blocked._action_assign()
            self.assertFalse(blocked.quantity)
            blocked.write(dict(quantity=1,picked=True))
            blocked.move_line_ids.write(dict(lot_id=lot.id))
            blocked._action_done()
        inspector = release.with_user(self.inspector)
        with self.assertRaises(UserError):
            inspector.action_release()
        inspector.write({'evidence':'QC-123'})
        if trade != 'aluminium':
            with self.assertRaises(UserError):
                inspector.action_release()
            with self.assertRaises(UserError):
                inspector.env['jakh.fabrication.inspection'].create(dict(
                    release_id=release.id,lot_id=lot.id,result='pass',reference='EARLY'))
            inspector.write({'process_ref':'QA-'+trade})
        key = {'aluminium':'parts_mm','steel':'finish_ref','precast':'strength_ref',
               'joinery':'hardware_ref','mep':'system_test'}[trade]
        if trade == 'precast':
            for field, invalid in [('mix_batch', '  '), ('mould', False), ('lift_ref', '  '),
                                   ('cast_at', False), ('cure_at', False),
                                   ('cure_at', fields.Datetime.subtract(now, days=6)),
                                   ('cure_at', fields.Datetime.add(now, days=1))]:
                with self.subTest(field=field, invalid=invalid):
                    saved = inspector[field]
                    inspector[field] = invalid
                    with self.assertRaises(UserError):
                        inspector.action_release()
                    with self.assertRaises(UserError):
                        inspector.env['jakh.fabrication.inspection'].create(dict(
                            release_id=release.id, lot_id=lot.id, result='pass', reference='BLOCK'))
                    inspector[field] = saved
        original_value = inspector[key]
        inspector[key] = False
        with self.assertRaises(UserError):
            inspector.action_release()
        inspector[key] = original_value
        if recover:
            inspector.write(dict(remnant_mm=1700,loss_mm=300))
            with self.assertRaises(UserError):
                inspector.action_release()
            inspector.write(dict(remnant_mm=1800,loss_mm=200))
        inspector.action_release()
        if recover:
            self.assertTrue(quant._gather(offcut,stock,lot_id=offcut_lot,qty=1))
        self.assertEqual(release.state, 'released')

        # Move part of the lot to an internal staging bin, then return it.
        bin_location = self.env['stock.location'].create(dict(
            name='Dispatch', usage='internal', location_id=stock.location_id.id))
        counts = {m: self.env[m].search_count([]) for m in ('account.move', 'jakh.project.control.entry')}
        for source, dest, expected in [(stock, bin_location, 4), (bin_location, stock, 10)]:
            move = self.env['stock.move'].create(dict(
                product_id=panel.id, product_uom_qty=6, uom_id=panel.uom_id.id,
                location_id=source.id, location_dest_id=dest.id))
            move._action_confirm()
            move._action_assign()
            self.assertEqual(move.quantity, 6)
            self.assertEqual(move.move_line_ids.lot_id, lot)
            move.picked = True
            if wip and source == stock:
                def decision(user, reference):
                    action = release.with_user(user).action_recall()
                    wizard = self.env[action['res_model']].with_user(user).browse(action['res_id'])
                    wizard.reference = reference
                    return wizard
                with self.assertRaises(AccessError):
                    release.with_user(self.receiver).action_recall()
                with self.assertRaises(AccessError):
                    release.write({'recalled': True})
                with self.assertRaises(UserError):
                    decision(self.inspector, '  ').action_apply()
                stale = decision(self.manager, 'OLD')
                hold = decision(self.manager, 'NCR-6')
                hold.action_apply()
                self.assertTrue(release.recalled)
                if recover:
                    self.assertFalse(quant._gather(offcut,stock,lot_id=offcut_lot,qty=1))
                with self.assertRaises(UserError):
                    hold.action_apply()
                with self.assertRaises(AccessError):
                    decision(self.manager, 'SELF').action_apply()
                with self.assertRaises(AccessError):
                    decision(self.inspector, 'NO-MANAGER').action_apply()
                with self.assertRaises(UserError):
                    release.action_site()
                with self.assertRaises(UserError), self.cr.savepoint():
                    move._action_done()
                self.assertEqual(move.quantity, 6)
                self.assertFalse(quant._gather(panel, stock, lot_id=lot, qty=1))
                transit = self.env['stock.location'].create(dict(
                    name='In transit', usage='transit', location_id=stock.location_id.id))
                with self.assertRaisesRegex(UserError, 'quality hold|حجز الجودة|الجودة'), self.cr.savepoint():
                    onward = self.env['stock.move'].create(dict(
                        product_id=panel.id, product_uom_qty=1, uom_id=panel.uom_id.id,
                        location_id=transit.id, location_dest_id=dest.id))
                    onward._action_confirm()
                    onward.write(dict(quantity=1, picked=True))
                    onward.move_line_ids.write(dict(lot_id=lot.id))
                    onward._action_done()
                with self.assertRaises(UserError):
                    decision(self.approver, ' ncr-6 ').action_apply()
                decision(self.approver, 'CLEAR-6').action_apply()
                with self.assertRaises(UserError):
                    stale.action_apply()
                self.assertFalse(release.recalled)
                self.assertEqual([item['held'] for item in release.recall_log], [True, False])
            move._action_done()
            self.assertEqual(move.state, 'done')
            self.assertEqual(quant._get_available_quantity(panel, stock, lot_id=lot), expected)
            self.assertEqual(quant._get_available_quantity(panel, bin_location, lot_id=lot), 10 - expected)
            self.assertEqual(counts, {m: self.env[m].search_count([]) for m in counts})

        if absorbed:
            stock.warehouse_id.int_type_id.active=True
            release.action_site()
            release.action_site()
            self.assertEqual(len(release.issues),2)
            for issue in release.issues:
                issue.action_submit()
                issue.action_approve()
                picking = self.env_manager['stock.picking'].browse(issue.action_prepare_issue()['res_id'])
                picking.move_ids.write(dict(quantity=issue.quantity,picked=True))
                if wip:
                    with self.assertRaisesRegex(UserError, 'released lot|الدفعة المفرج عنها'), self.cr.savepoint():
                        wrong = self.env['stock.lot'].create(dict(name='UNRELATED',product_id=panel.id))
                        picking.move_ids.move_line_ids.write(dict(lot_id=wrong.id))
                        picking.move_ids._action_done()
                picking.move_ids._action_done()
            facts = self.env['jakh.project.control.entry'].search([
                ('project_id','=',plan.project_id.id),('entry_type','=','actual_cost')])
            self.assertEqual(sorted(facts.mapped('amount')),[400,600])
            if shared:
                self.assertEqual(release._batch_cost_rows(), [('P10',6,600,600),('P04',4,400,400)])
                with self.assertRaises(AccessError):
                    release.with_user(self.receiver)._batch_cost_rows()
                self.assertEqual({f.contract_line_id.id:f.amount for f in facts},
                                 {self.boq.id:600, self.extra_boq.id:400})
            self.assertEqual(sum(facts.account_move_line_id.mapped('balance')),1000)
            self.assertEqual((release.completed,release.yield_pct,release.shortage_count),(10,100,0))
            self.assertIn(lot,release.output_lots)
            self.assertEqual(release.input_lots, heat)
            self.assertIn(release, lookup(0, heat.name))
            self.assertIn(release, lookup(1, lot.name))
            self.assertNotIn(release, lookup(0, lot.name))
            self.assertNotIn(release, lookup(2, lot.name))
            self.assertTrue(release.action_trace()['domain'][0][2])
            self.assertTrue(release.action_journal()['domain'][0][2])
            self.assertEqual((release.finished_value,release.site_cost,release.site_gl),(1000,1000,1000))
            original = picking.move_ids
            returned = self.env_manager['jakh.material.return'].create(dict(
                name='Panel return', issue_move_id=original.id,quantity=1,reason='Unused panel'))
            proof = self.env_manager['ir.attachment'].create(dict(
                name='Return.txt',raw=b'Unused unit',res_model=returned._name,res_id=returned.id))
            returned.write(dict(evidence_attachment_ids=[Command.set(proof.ids)]))
            returned.action_submit()
            returned.action_approve()
            back = self.env_manager['stock.picking'].browse(returned.action_prepare_picking()['res_id'])
            back.move_ids.write(dict(quantity=1,picked=True))
            back.move_ids.move_line_ids.write(dict(lot_id=lot.id))
            back.move_ids._action_done()
            def net():
                records = self.env['jakh.project.control.entry'].search([
                    ('project_id','=',plan.project_id.id),('entry_type','=','actual_cost')])
                self.assertEqual(sum(records.mapped('amount')),sum(records.account_move_line_id.mapped('balance')))
                return sum(records.mapped('amount'))
            self.assertEqual(net(),900)
            self.assertEqual((release.site_cost,release.site_gl),(900,900))
            with self.assertRaises(AccessError):
                inspector.write(dict(acceptance='invalid'))
            release = release.with_user(self.receiver)
            release.write(dict(acceptance='SITE-10'))
            with self.assertRaises(UserError):
                release.action_accept()
            retry = self.env_manager['stock.picking'].browse(issue.action_prepare_issue()['res_id'])
            retry.move_ids.write(dict(quantity=1,picked=True))
            retry.move_ids._action_done()
            retry.move_ids._action_done()
            self.assertEqual(net(),1000)
            with self.assertRaises(UserError):
                release.action_accept()
            for site in release.issues:
                installed = self.env_manager['jakh.fabrication.installation'].create(dict(
                    release_id=release.id,issue_id=site.id,reference='WIR-'+str(site.id)))
                self.assertEqual(installed.lot_ids,lot)
                with self.assertRaises(AccessError):
                    installed.write(dict(reference='changed'))
            release.action_accept()
            self.assertEqual(net(),1000)
            self.assertEqual(release.accepted_by,self.receiver)
            self.assertFalse(release.schedule_risk)
            self.assertIn(release, lookup(2, lot.name))
            self.assertNotIn(release, lookup(2, heat.name))
            for location in release.installations.location_id:
                self.assertIn(release, lookup(3, location.name))
            if wip:
                other = self.env['res.company'].create({'name': 'Isolated recall company'})
                external = new_test_user(self.env, login='recall.external',
                    groups='jakh_core.group_manager,mrp.group_mrp_user',
                    company_id=other.id, company_ids=[Command.set(other.ids)])
                for index, text in enumerate([heat.name, lot.name, lot.name, location.name]):
                    domain = safe_eval(filters[index], {'self': text})
                    self.assertFalse(release.with_user(external).search(domain))
                    with self.assertRaises(AccessError):
                        release.with_user(self.operator).search(domain)
                for user in (self.operator, external):
                    with self.assertRaises(AccessError):
                        release.with_user(user).action_trace()
                    with self.assertRaises(AccessError):
                        release.with_user(user).export_data(['mark','input_lots','output_lots'])
                # The combined project-manager fixtures inherit financial access.
                for lead in (self.receiver, self.inspector):
                    self.assertTrue(lead.has_group('jakh_core.group_financial'))
                quality_only = new_test_user(self.env, login='recall.quality',
                    groups='jakh_core.group_quality')
                for user in (self.operator, quality_only, self.receiver, self.inspector):
                    self.assertFalse(user.has_group('jakh_core.group_finance'))
                    available = release.with_user(user).fields_get(['site_gl','site_cost','finished_value','open_commitment','gross_commitment','received_value','cancelled_commitment'])
                    self.assertFalse(available)
                    with self.assertRaises(AccessError):
                        release.with_user(user).read(['site_gl','finished_value'])
                    with self.assertRaises(AccessError):
                        release.with_user(user).action_journal()
                printer = self.env_manager['ir.actions.report'].with_context(force_report_rendering=True)
                report = 'jakh_manufacturing.print_batch'
                with self.assertRaises(AccessError):
                    printer.with_user(self.operator)._render_qweb_html(report,release.ids)
                html, _kind = printer._render_qweb_html(report,release.ids)
                title = 'تتبع التصنيع' if self.env.lang == 'ar_001' else 'Fabrication trace'
                self.assertIn(title,html.decode())
                if shared:
                    for token in (b'P10', b'P04', b'600', b'400'):
                        self.assertIn(token, html)
                for ref in (b'HEAT-1',b'PANEL-1',b'AL-10',b'WIR-'):
                    self.assertIn(ref,html)
                pdf, kind = printer._render_qweb_pdf(report,release.ids)
                self.assertEqual(kind,'pdf')
                self.assertTrue(pdf.startswith(b'%PDF-'))
                decision(self.inspector, 'SITE-HOLD-10').action_apply()
                self.assertTrue(release.recalled)
                self.assertEqual(release.accepted_by, self.receiver)
                self.assertEqual(net(), 1000)
                held_html, _kind = printer._render_qweb_html(report, release.ids)
                label = 'حجز للاستدعاء' if self.env.lang == 'ar_001' else 'Recall hold'
                self.assertIn(label, held_html.decode())
                self.assertIn(b'SITE-HOLD-10', held_html)
                with self.assertRaises(UserError):
                    release.action_accept()
                decision(self.manager, 'SITE-CLEAR-10').action_apply()
                self.assertEqual(len(release.recall_log), 4)
                self.assertEqual(net(), 1000)
                exported = release.with_user(self.manager).export_data(['completed','site_cost','site_gl'])
                self.assertEqual(list(map(float,exported['datas'][0])),[10,1000,1000])
                if recover:
                    # An offcut has no value here: the store asks, Quality agrees, and nothing reaches the accounts.
                    keeper = new_test_user(self.env, login='offcut.store', groups='jakh_core.group_storekeeper')
                    listed = self.env['stock.quant'].with_user(keeper).search(
                        release.with_user(keeper).action_offcuts()['domain'])
                    self.assertEqual((listed.lot_id, listed.quantity), (offcut_lot, 1800))
                    posted = self.env['account.move'].search_count([])
                    waste = self.env['jakh.fabrication.scrap'].with_user(keeper).create(dict(
                        release_id=release.id, kind='offcut', lot_id=offcut_lot.id, quantity=300, cause='offcut',
                        note='Too short to reuse'))
                    with self.assertRaises(AccessError), self.cr.savepoint():
                        waste.action_post()
                    waste.with_user(self.inspector).action_post()
                    listed.invalidate_recordset()
                    self.assertEqual((waste.state, listed.quantity), ('posted', 1500))
                    self.assertEqual(posted, self.env['account.move'].search_count([]))
                    self.assertEqual(net(), 1000)

    def test_labels_and_company_isolation(self):
        menu = self.env.ref('jakh_manufacturing.menu_demands')
        self.assertEqual(menu.with_context(lang='ar_001').name, 'طلبات التصنيع')
        self.assertEqual(menu.with_context(lang='en_US').name, 'Fabrication requests')
        plan = self.plan()
        plan.action_submit()
        plan.action_approve()
        action = plan.action_fabrication_demand()
        other = self.env['res.company'].create({'name': 'Other synthetic company'})
        outsider = new_test_user(self.env, login='fabrication.other', groups='jakh_core.group_manager',
                                 company_id=other.id, company_ids=[Command.set(other.ids)])
        demands = self.env[action['res_model']].with_user(outsider)
        self.assertFalse(demands.search([('id', '=', action['res_id'])]))
        with self.assertRaises(AccessError):
            demands.browse(action['res_id']).read(['quantity'])
        with self.assertRaises(AccessError):
            plan.with_user(outsider).action_fabrication_demand()
