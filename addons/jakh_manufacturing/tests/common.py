"""One synthetic project, contract and set of roles for every fabrication test."""
from odoo import Command, fields
from odoo.tests import TransactionCase
from odoo.tests.common import new_test_user


class FabricationCase(TransactionCase):
    currency, country = 'AED', False

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if cls.country:
            # The ERP locks a country once accounts exist, so another country is another company, as in a real group.
            company = cls.env['res.company'].create(dict(name='Works ' + cls.country, country_id=cls.env.ref('base.' + cls.country.lower()).id))
            cls.env.user.company_ids |= company
            cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=company.ids))
        cls.manager = new_test_user(cls.env, login='fabrication.manager', groups='jakh_core.group_manager,mrp.group_mrp_user')
        cls.pm = new_test_user(cls.env, login='fabrication.pm', groups='jakh_core.group_project_manager')
        cls.env_manager = cls.env(user=cls.manager.id)
        company = cls.env.company
        # The ERP locks the currency once a project has a budget, so it comes first.
        money = cls.env.ref('base.' + cls.currency)
        money.active = True
        company.currency_id = money
        cls.approver = new_test_user(cls.env, login='fab.approver',
            groups='jakh_core.group_manager,mrp.group_mrp_manager,stock.group_stock_manager')
        cls.inspector = new_test_user(cls.env, login='fab.inspector',
            groups='jakh_core.group_project_manager,jakh_core.group_quality,mrp.group_mrp_user,purchase.group_purchase_user')
        cls.operator = new_test_user(cls.env, login='fab.operator', groups='mrp.group_mrp_user')
        cls.receiver = new_test_user(cls.env, login='fab.receiver',
            groups='jakh_core.group_project_manager,mrp.group_mrp_user')
        project = cls.env_manager['project.project'].create(dict(
            name='Panel pilot', company_id=company.id, user_id=cls.manager.id, privacy_visibility='employees'))
        wbs = cls.env_manager['jakh.wbs'].create(dict(
            name='Panels', code='FAB', project_id=project.id, budget_amount=1000))
        wbs.action_release()
        cls.locations = cls.env_manager['jakh.project.location'].create([
            dict(name=code, code=code, project_id=project.id) for code in ('East', 'West')])
        income = cls.env['account.account'].create(dict(
            code='FAB902', name='Pilot income', account_type='income', company_ids=[Command.set(company.ids)]))
        ar = cls.env['account.account'].create(dict(
            code='FAB901', name='Pilot AR', account_type='asset_receivable', reconcile=True,
            company_ids=[Command.set(company.ids)]))
        journal = cls.env['account.journal'].create(dict(
            name='Pilot sales', code='FABS', type='sale', company_id=company.id, default_account_id=income.id))
        customer = cls.env['res.partner'].create(dict(name='Pilot buyer', property_account_receivable_id=ar.id))
        contract = cls.env_manager['jakh.project.contract'].create(dict(
            name='Panel contract', project_id=project.id, partner_id=customer.id,
            journal_id=journal.id, income_account_id=income.id, line_ids=[Command.create(dict(
                code='P10', name='Panels', wbs_id=wbs.id, quantity=10, unit_price=200,
                uom_id=cls.env.ref('uom.product_uom_unit').id)), Command.create(dict(
                code='P04', name='Extra panels', wbs_id=wbs.id, quantity=4, unit_price=200,
                uom_id=cls.env.ref('uom.product_uom_unit').id))]))
        contract.action_activate()
        cls.boq, cls.extra_boq = contract.line_ids.sorted("id")

    def plan(self, **kw):
        return self.env_manager['jakh.boq.location.budget'].create(dict(
            contract_line_id=self.boq.id, reason='Approved distribution by building',
            line_ids=[Command.create(dict(location_id=loc.id, quantity=q, budget_amount=q*100))
                      for loc, q in zip(self.locations, (6, 4))], **kw))


class BatchCase(FabricationCase):
    """A precast batch of ten with labour, overhead and WIP clearing. AED 100 a unit."""
    language = 'en_US'
    input_method, input_prices = 'standard', (30, 10)

    def setUp(self):
        super().setUp()
        self.env = self.env(context=dict(self.env.context, lang=self.language))
        self.env_manager = self.env(user=self.manager.id)
        company = self.env.company

        def account(code, kind):
            return self.env['account.account'].create(dict(
                code=code, name=code, account_type=kind, company_ids=[Command.set(company.ids)]))
        self.inventory, self.clearing = account('RP901', 'asset_current'), account('RP903', 'asset_current')
        self.expense, self.labour, self.overhead = (
            account(code, 'expense_direct_cost') for code in ('RP902', 'RP904', 'RP905'))
        self.journal = self.env['account.journal'].create(dict(name='Fabrication stock', code='RPV', type='general'))
        company.write(dict(account_stock_journal_id=self.journal.id, account_stock_valuation_id=self.inventory.id))
        self.site = self.env['stock.location'].create(dict(
            name='Site', usage='inventory', company_id=company.id, valuation_account_id=self.expense.id))
        average, inputs = self.env['product.category'].create([dict(
            name=name, property_cost_method=method, property_valuation='real_time',
            property_stock_valuation_account_id=self.inventory.id, property_account_expense_categ_id=self.expense.id)
            for name, method in (('Finished average', 'average'), ('Inputs', self.input_method))])
        self.panel, self.profile, self.fitting = self.env['product.product'].create([dict(
            name=name, type='consu', is_storable=True, standard_price=price, tracking=tracking, categ_id=category.id)
            for name, price, tracking, category in (
                ('Wall panel', 0, 'lot', average), ('Reinforcement', self.input_prices[0], 'lot', inputs),
                ('Insert', self.input_prices[1], False, inputs))])
        self.panel.property_stock_production.valuation_account_id = self.clearing
        self.loss = account('RP906', 'expense')
        company.scrap_location_id.valuation_account_id = self.loss
        centres = self.env['mrp.workcenter'].create([dict(name=name, costs_hour=rate, expense_account_id=charge.id)
            for name, rate, charge in (('Casting', 100, self.labour), ('Crane', 50, self.overhead))])
        self.bom = self.env['mrp.bom'].create(dict(
            product_id=self.panel.id, product_tmpl_id=self.panel.product_tmpl_id.id, code='PC-R1',
            uom_id=self.panel.uom_id.id, product_qty=1, type='normal',
            operation_ids=[Command.create(dict(name=centre.name, workcenter_id=centre.id, time_mode='manual',
                                               time_cycle_manual=12, cost_mode='actual')) for centre in centres],
            bom_line_ids=[Command.create(dict(product_id=part.id, product_qty=qty))
                          for part, qty in ((self.profile, 2), (self.fitting, 1))]))
        plan = self.plan()
        plan.action_submit()
        plan.action_approve()
        self.project = plan.project_id
        document = self.env_manager['jakh.document'].create(dict(
            name='Wall panel', code='PC-101', project_id=plan.project_id.id, wbs_id=plan.wbs_id.id, kind='drawing'))
        revision = self.env_manager['jakh.document.revision'].create(dict(
            name='R1', document_id=document.id, summary='Synthetic panel', due_date=fields.Date.today(),
            reviewer_id=self.approver.id, issued_for_construction=True))
        self.env_manager['ir.attachment'].create(dict(
            name='Panel.txt', raw=b'Synthetic panel', res_model=revision._name, res_id=revision.id))
        revision.action_submit()
        revision.with_user(self.approver).action_approve()
        self.release = self.env_manager['jakh.fabrication.release'].create(dict(
            demand_id=plan.action_fabrication_demand()['res_id'], consumption_id=self.site.id, bom_id=self.bom.id,
            revision_id=revision.id, specification='C40', mark='PC-10', trade='precast', depth_mm=150,
            width_mm=1000, height_mm=2000))
        self.release.action_submit()
        self.approved = self.release.with_user(self.approver)
        self.checker = self.release.with_user(self.inspector)
        self.order = self.env['mrp.production'].with_user(self.approver).browse(
            self.approved.action_approve()['res_id'])
        self.stock = self.order.location_src_id
        self.quants = self.env['stock.quant']
        self.heat = self.env['stock.lot'].create(dict(name='HEAT-1', product_id=self.profile.id))

    # Steps used by more than one scenario.
    def supply(self, profiles, fittings):
        self.quants._update_available_quantity(self.profile, self.stock, profiles, lot_id=self.heat)
        if fittings:
            self.quants._update_available_quantity(self.fitting, self.stock, fittings)

    def new_lot(self, name):
        return self.env['stock.lot'].create(dict(name=name, product_id=self.panel.id))

    def evidence(self, holder, mix='MX-1'):
        now = fields.Datetime.now()
        holder.write(dict(mix_batch=mix, mould='M-1', strength_ref='LAB-' + mix, lift_ref='LFT-' + mix,
                          cast_at=fields.Datetime.subtract(now, days=5), cure_at=now, process_ref='QA-' + mix))

    def produce(self, order, lot, quantity, keep_open=False):
        """Enter time and quantity, then finish. The balance stays open as a native backorder."""
        order.action_assign()
        order.write(dict(lot_producing_ids=[Command.set(lot.ids)], qty_producing=quantity))
        order._set_qty_producing()
        for work in order.workorder_ids.filtered(lambda row: row.state != 'cancel').with_user(self.operator):
            work.duration = quantity * 12
            work.button_finish()
        action = order.button_mark_done()
        if not keep_open:
            return self.assertEqual(order.state, 'done')
        self.env[action['res_model']].with_user(self.approver).with_context(
            **action['context']).create({}).action_backorder()
        self.assertEqual(order.state, 'done')
        return order.production_group_id.production_ids.filtered(
            lambda row: row.state != 'done' and row.fabrication_replacement_id == order.fabrication_replacement_id)

    def decide(self, lot, result, reference, correction=False):
        return self.checker.env['jakh.fabrication.inspection'].create(dict(
            release_id=self.release.id, lot_id=lot.id, result=result, reference=reference, correction=correction))

    def transfer(self, lot, quantity, target=None):
        target = target or self.env['stock.location'].create(dict(
            name='Dispatch', usage='internal', location_id=self.stock.location_id.id))
        move = self.env['stock.move'].create(dict(
            product_id=lot.product_id.id, product_uom_qty=quantity, uom_id=lot.product_id.uom_id.id,
            location_id=self.stock.id, location_dest_id=target.id))
        move._action_confirm()
        move.write(dict(quantity=quantity, picked=True))
        move.move_line_ids.write(dict(lot_id=lot.id))
        move._action_done()
        return move

    def on_hand(self, lot):
        return sum(self.quants.search([('lot_id', '=', lot.id), ('location_id.usage', '=', 'internal')]).mapped('quantity'))

    def run_batch(self, *quantities):
        """Check components and finish the original batch in one lot per quantity."""
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        self.evidence(self.checker)
        order, lots = self.order, []
        for index, quantity in enumerate(quantities, 1):
            lots.append(self.new_lot('PC-LOT-%s' % index))
            order = self.produce(order, lots[-1], quantity, keep_open=index < len(quantities))
        return lots

    def balance(self, account):
        lines = self.env['account.move.line'].search([
            ('parent_state', '=', 'posted'), ('journal_id', '=', self.journal.id), ('account_id', '=', account.id)])
        return sum(lines.mapped('balance'))

    def count(self, *names):
        self.env.flush_all()
        return {name: self.env[name].search_count([]) for name in names}

    # Replacement and site steps.
    def ask_replacement(self, source, user=None, **values):
        return self.env['jakh.fabrication.replacement'].with_user(user or self.inspector).create(dict(
            {'inspection_id' if source._name.endswith('inspection') else 'scrap_id': source.id,
             'cause': 'workmanship', 'reason': 'Cracked lifting insert'}, **values))

    def approve(self, request):
        action = request.with_user(self.approver).action_approve()
        return self.env['mrp.production'].with_user(self.approver).browse(action['res_id'])

    def check_components(self, request, reference='IN-R1'):
        request = request.with_user(self.inspector)
        request.check_reference = reference
        request.production_id.action_assign()
        request.action_check()
        return request

    def receive(self, request, share=1):
        request = request.with_user(self.manager)
        request.supplier_id = self.env['res.partner'].create(dict(name='Reinforcement supplier'))
        for line in request.line_ids:
            self.env_manager['jakh.purchase.request.cost'].create(dict(line_id=line.id, unit_price=30))
        request.action_submit()
        request.action_approve()
        request.action_release()
        request.purchase_order_id.button_confirm()
        moves = request.purchase_order_id.picking_ids.move_ids
        for move in moves:
            move.write(dict(quantity=move.product_uom_qty * share, picked=True))
        moves.move_line_ids.write(dict(lot_id=self.heat.id))
        moves._action_done(cancel_backorder=share < 1)

    def issue_to_site(self, lots):
        self.stock.warehouse_id.int_type_id.active = True
        self.release.action_site()
        self.assertEqual(sum(self.release.issues.mapped('quantity')), self.release.batch_quantity)
        for issue in self.release.issues:
            issue.action_submit()
            issue.action_approve()
            picking = self.env_manager['stock.picking'].browse(issue.action_prepare_issue()['res_id'])
            self.assertLessEqual(picking.move_ids.move_line_ids.lot_id, lots)
            picking.move_ids.picked = True
            picking.move_ids._action_done()

    def accept_at_site(self, lots):
        self.issue_to_site(lots)
        for issue in self.release.issues:
            self.env_manager['jakh.fabrication.installation'].create(dict(
                release_id=self.release.id, issue_id=issue.id, reference='WIR-%s' % issue.id))
        taker = self.release.with_user(self.receiver)
        taker.acceptance = 'SITE-10'
        taker.action_accept()
        self.assertEqual(self.release.accepted_by, self.receiver)

    # Engineering changes.
    def next_drawing(self, name='R2'):
        """Issue the next approved revision of the same construction drawing. The earlier one is superseded."""
        revision = self.env_manager['jakh.document.revision'].create(dict(
            name=name, document_id=self.release.revision_id.document_id.id, summary='Revised panel',
            due_date=fields.Date.today(), reviewer_id=self.approver.id, issued_for_construction=True))
        self.env_manager['ir.attachment'].create(dict(
            name='Panel-%s.txt' % name, raw=b'Revised synthetic panel', res_model=revision._name, res_id=revision.id))
        revision.action_submit()
        revision.with_user(self.approver).action_approve()
        return revision

    def next_bom(self, code='PC-R2', profiles=3, fittings=1):
        bom = self.bom.copy(dict(code=code, product_id=self.panel.id, product_tmpl_id=self.panel.product_tmpl_id.id))
        for part, quantity in ((self.profile, profiles), (self.fitting, fittings)):
            bom.bom_line_ids.filtered(lambda line: line.product_id == part).product_qty = quantity
        return bom

    def ask_change(self, built=False, reason='Drawing revised'):
        self.release.write(dict(change_reason=reason, **({'built_action': built} if built else {})))
        self.release.action_request_change()

    def change_to(self, built=False, **values):
        """Request, approve and submit the change. A manager who asked does not decide."""
        self.ask_change(built)
        self.approved.action_accept_change()
        self.release.write(values)
        self.release.action_submit()
        return self.env['mrp.production'].with_user(self.approver).browse(self.approved.action_approve()['res_id'])
