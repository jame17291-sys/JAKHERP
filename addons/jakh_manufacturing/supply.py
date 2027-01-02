"""The material plan: what will be missing, on which day, and who has to act (1 January 2027).

For each stored product it puts everything that is known in date order: the stock, what manufacturing orders, sites and customers need,
what is being delivered or made, and what has been asked for. Work that still waits for an approval is shown apart and never counted as
a firm need. Nothing is bought or made by itself: each missing quantity opens the step that already exists for it, so the budget checks and
approvals of a project stay in place. No price is shown, and the documents of a project that the reader may not open have no name.
"""
from collections import defaultdict
from datetime import timedelta

from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import form_action, refuse_read_only, require_role
from .access import require_fabrication
from .method import STANDARD

READERS = ['group_manager', 'group_production', 'group_planner', 'group_procurement', 'group_storekeeper']
MAKERS, BUYERS = ['group_manager', 'group_production'], ['group_manager', 'group_procurement']
STATES = [('short', 'Missing'), ('late', 'Comes too late'), ('asked', 'Asked for'), ('ok', 'Covered')]
KINDS = [('stock', 'In the store'), ('check', 'Waiting for its quality check'), ('production', 'For a manufacturing order'), ('site', 'For a site'),
         ('sale', 'For a customer'), ('out', 'Other goods going out'), ('minimum', 'Lowest stock level'), ('receipt', 'Delivery from a supplier'),
         ('made', 'Made in the workshop'), ('in', 'Other goods coming in'), ('request', 'Asked for, not ordered yet'),
         ('plan', 'Waits for approval')]
FINISHED = ('done', 'cancel')


class MaterialNeed(models.TransientModel):
    _name = 'jakh.material.need'
    _description = 'Material plan'
    _rec_name = 'product_id'
    _order = 'urgency, order_by, id'

    product_id = fields.Many2one('product.product', readonly=True, ondelete='cascade', string='Product')
    category_id = fields.Many2one('product.category', readonly=True, string='Category')
    company_id = fields.Many2one('res.company', readonly=True)
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    on_hand = fields.Float(readonly=True, digits='Product Unit', string='In the store')
    needed = fields.Float(readonly=True, digits='Product Unit', string='Needed')
    incoming = fields.Float(readonly=True, digits='Product Unit', string='Coming in')
    minimum = fields.Float(readonly=True, digits='Product Unit', string='Lowest level to keep')
    asked = fields.Float(readonly=True, digits='Product Unit', string='Asked for')
    short = fields.Float(readonly=True, digits='Product Unit', string='Missing', help='Needed, and neither in the store nor coming in.')
    to_order = fields.Float(readonly=True, digits='Product Unit', string='Still to order', help='Missing, and nobody has asked for it yet.')
    unapproved = fields.Float(readonly=True, digits='Product Unit', string='Needed after approval',
                              help='For batches, orders and site demands that still wait for their approval. Not part of what is missing.')
    short_on = fields.Date(readonly=True, string='Missing from')
    order_by = fields.Date(readonly=True, string='Order by', help='The day it is missing, less the time that the supplier or the workshop needs.')
    lead_days = fields.Integer(readonly=True, string='Days to get it')
    source = fields.Selection([('make', 'Make'), ('buy', 'Buy')], readonly=True, string='Make or buy')
    state = fields.Selection(STATES, readonly=True, string='Status')
    urgency = fields.Integer(readonly=True)
    overdue = fields.Boolean(readonly=True, string='Too late to order in time')
    advice = fields.Selection([('project', 'Ask on the project document'), ('make', 'Make'), ('buy', 'Buy')], readonly=True, string='Advice')
    bom_id = fields.Many2one('mrp.bom', readonly=True, string='Bill of materials')
    line_ids = fields.One2many('jakh.material.need.line', 'need_id', readonly=True, string='In date order')

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(_('Open the material plan from its menu.'))

    # ------------------------------------------------------------------ reading the facts

    @api.model
    def _today(self):
        return fields.Date.context_today(self)

    @api.model
    def _day(self, moment):
        return fields.Datetime.context_timestamp(self, moment).date() if moment else self._today()

    @api.model
    def _stock_facts(self):
        """Stock that can be used, and deliveries that wait for their quality check."""
        for product, place, quantity in self.env['stock.quant'].sudo()._read_group([
                ('company_id', '=', self.env.company.id), ('location_id.usage', '=', 'internal'), ('product_id.is_storable', '=', True),
                '|', ('location_id.jakh_quality_hold', '=', False), ('location_id.jakh_quality_hold', '=', 'inspection')],
                ['product_id', 'location_id.jakh_quality_hold'], ['quantity:sum']):
            if quantity:
                yield product, self._fact('check' if place else 'stock', self._today(), quantity)

    @api.model
    def _fact(self, kind, day, quantity, record=None, project=None, firm=True):
        return {'kind': kind, 'date': max(day, self._today()), 'quantity': quantity, 'record': record, 'project': project, 'firm': firm}

    @api.model
    def _move_facts(self):
        """Everything on its way in or out. A draft order waits for its approval."""
        moves = self.env['stock.move'].sudo().search([
            ('company_id', '=', self.env.company.id), ('state', 'not in', FINISHED), ('product_id.is_storable', '=', True)])
        for move in moves:
            usable = [place.usage == 'internal' and place.jakh_quality_hold != 'quarantine' for place in (move.location_id, move.location_dest_id)]
            if usable[0] == usable[1]:
                continue
            order = move.raw_material_production_id or move.production_id
            firm = move.state != 'draft'
            if not firm and not order:
                continue  # A draft transfer, sale or purchase is no need yet.
            sign = -1 if usable[0] else 1
            if order:
                kind, record, project = 'production' if move.raw_material_production_id else 'made', order, order._quality_project()
                if order._controlled():
                    record = order._fabrication_releases()[:1] or order
            elif move.jakh_material_request_id:
                kind, record, project = 'site', move.jakh_material_request_id, move.jakh_material_request_id.project_id
            elif move.sale_line_id:
                kind, record, project = 'sale', move.sale_line_id.order_id, None
            elif move.purchase_line_id:
                bought = move.purchase_line_id
                kind, record = 'receipt' if sign > 0 else 'out', bought.order_id
                project = bought.order_id.jakh_request_id.project_id or bought.jakh_wbs_id.project_id
            else:
                kind, record, project = 'in' if sign > 0 else 'out', move.picking_id, None
            yield move.product_id, self._fact(kind, self._day(move.date), sign * move.product_qty, record, project, firm)

    @api.model
    def _site_facts(self):
        """Site demands that no issue covers yet."""
        for row in self.env['jakh.material.request'].sudo().search([
                ('company_id', '=', self.env.company.id), ('state', 'in', ('submitted', 'approved')), ('product_id.is_storable', '=', True)]):
            moving = sum(row.picking_ids.move_ids.filtered(
                lambda move: move.state not in FINISHED and not move.jakh_material_return_id).mapped('product_qty'))
            quantity = row.remaining_quantity - moving
            if row.uom_id.compare(quantity, 0) > 0:
                yield row.product_id, self._fact('site', row.required_date, -quantity, row, row.project_id, row.state == 'approved')

    @api.model
    def _request_facts(self):
        """What has been asked for: requisitions without an order, and orders that are not sent yet."""
        company = ('company_id', '=', self.env.company.id)
        for line in self.env['jakh.purchase.request.line'].sudo().search([
                company, ('request_id.state', 'in', ('draft', 'submitted', 'approved')), ('product_id.is_storable', '=', True)]):
            yield line.product_id, self._fact('request', line.request_id.required_date, line.quantity, line.request_id, line.request_id.project_id, False)
        for line in self.env['purchase.order.line'].sudo().search([
                company, ('order_id.state', 'in', ('draft', 'sent', 'to approve')), ('product_id.is_storable', '=', True)]):
            request = line.order_id.jakh_request_id
            yield line.product_id, self._fact(
                'request', self._day(line.date_planned), line.uom_id._compute_quantity(line.product_qty, line.product_id.uom_id), line.order_id,
                request.project_id or line.jakh_wbs_id.project_id, False)

    @api.model
    def _batch_facts(self):
        """Components of fabrication batches that still wait for their approval."""
        for batch in self.env['jakh.fabrication.release'].sudo().search([
                ('company_id', '=', self.env.company.id), ('state', 'in', ('draft', 'review')), ('production_id', '=', False)]):
            day = (batch.promised or self._today()) - timedelta(days=batch.bom_id.produce_delay)
            for product, quantity in self._components(batch.bom_id, batch.batch_quantity).items():
                yield product, self._fact('plan', day, -quantity, batch, batch.project_id, False)

    @api.model
    def _components(self, bom, quantity, above=()):
        """What one recipe takes from the store, including the recipes of its own sub-assemblies."""
        total = defaultdict(float)
        for line, values in bom.explode(bom.product_id, bom.uom_id._compute_quantity(quantity, bom.uom_id) / bom.product_qty)[1]:
            made = line.fabrication_bom_id
            if made and made not in above:
                for product, part in self._components(made, line.uom_id._compute_quantity(values['qty'], made.uom_id), (*above, bom)).items():
                    total[product] += part
            elif line.product_id.is_storable:
                total[line.product_id] += line.uom_id._compute_quantity(values['qty'], line.product_id.uom_id)
        return total

    @api.model
    def _levels(self):
        """(lowest level to keep, the recipe of the rule) for each product with a stock rule."""
        levels = {}
        for rule in self.env['stock.warehouse.orderpoint'].sudo().search([('company_id', '=', self.env.company.id)]):
            lowest, bom = levels.get(rule.product_id, (0, rule.bom_id))
            levels[rule.product_id] = lowest + rule.product_min_qty, bom or rule.bom_id
        return levels

    # ------------------------------------------------------------------ working out the plan

    @api.model
    def _balance(self, facts, minimum):
        """Run through the facts in date order. Returns the lowest balance, the first short day, and the balance at the end."""
        balance = sum(fact['quantity'] for fact in facts if fact['kind'] in ('stock', 'check'))
        lowest, since = balance, self._today() if balance < minimum else None
        by_day = defaultdict(float)
        for fact in facts:
            if fact['kind'] not in ('stock', 'check'):
                by_day[fact['date']] += fact['quantity']
        for day in sorted(by_day):
            balance += by_day[day]
            lowest = min(lowest, balance)
            if since is None and balance < minimum:
                since = day
        return lowest, since, balance

    @api.model
    def _plan(self, product, facts, minimum, bom):
        """The row of one product, or nothing when nobody needs it and no level is set."""
        unit = product.uom_id
        firm = [fact for fact in facts if fact['firm']]
        needs = -sum(fact['quantity'] for fact in firm if fact['quantity'] < 0 and fact['kind'] not in ('stock', 'check'))
        waiting = -sum(fact['quantity'] for fact in facts if not fact['firm'] and fact['quantity'] < 0)
        if not needs and not waiting and not minimum:
            return None
        asked = sum(fact['quantity'] for fact in facts if not fact['firm'] and fact['quantity'] > 0)
        since, last = self._balance(firm, minimum)[1:]
        short = max(minimum - last, 0)
        short = short if unit.compare(short, 0) > 0 else 0
        if not short:  # Stock may run below its lowest level until the delivery arrives, but never below nothing.
            lowest, since, _last = self._balance(firm, 0)
            since = since if unit.compare(lowest, 0) < 0 else None
        to_order = max(short - asked, 0)
        to_order = to_order if unit.compare(to_order, 0) > 0 else 0
        state = 'short' if to_order else 'asked' if short else 'late' if since else 'ok'
        made = bom if bom.type == 'normal' else bom.browse()
        seller = product.seller_ids.filtered(lambda row: row.company_id in (self.env.company, self.env['res.company']))[:1]
        lead = int(made.produce_delay + made.days_to_prepare_mo) if made else seller.delay
        since = since if state != 'ok' else False
        order_by = since - timedelta(days=lead) if since else False
        return {
            'product_id': product.id, 'category_id': product.categ_id.id, 'company_id': self.env.company.id, 'bom_id': made.id,
            'on_hand': sum(fact['quantity'] for fact in facts if fact['kind'] == 'stock'), 'needed': needs, 'asked': asked, 'minimum': minimum,
            'incoming': sum(fact['quantity'] for fact in firm if fact['quantity'] > 0 and fact['kind'] != 'stock'),
            'unapproved': waiting, 'short': short, 'to_order': to_order, 'short_on': since, 'order_by': order_by, 'lead_days': lead,
            'source': 'make' if made else 'buy', 'state': state, 'urgency': [key for key, _name in STATES].index(state),
            'overdue': bool(order_by and order_by < self._today()), 'advice': self._advise(firm, made) if to_order else False,
        }

    @api.model
    def _first_short(self, facts):
        """The first need that the stock and the deliveries before it do not cover. A lowest level is no need of a project."""
        balance = sum(fact['quantity'] for fact in facts if fact['kind'] in ('stock', 'check'))
        for fact in sorted((fact for fact in facts if fact['kind'] not in ('stock', 'check')), key=self._in_order):
            balance += fact['quantity']
            if fact['quantity'] < 0 and balance < 0:
                return fact
        return None

    @api.model
    def _in_order(self, fact):
        return fact['date'], fact['quantity'] < 0, fact['kind'], fact['record'].id if fact['record'] else 0

    @api.model
    def _advise(self, firm, made):
        """What a project needs is asked for on its own document, so its budget is checked. The rest is made or bought for the store."""
        first = self._first_short(firm)
        if first and first['project'] and first['record']._name in ('jakh.fabrication.release', 'jakh.material.request'):
            return 'project'
        return 'make' if made else 'buy'

    @api.model
    def _lines(self, facts, minimum, readable):
        """The facts as lines with a running balance. Only firm ones and the stock change the balance."""
        balance, lines = 0, []
        opening = [fact for fact in facts if fact['kind'] in ('stock', 'check')]
        for fact in [*opening, *sorted((fact for fact in facts if fact not in opening), key=self._in_order)]:
            if fact['firm']:
                balance += fact['quantity']
            record, project = fact['record'], fact['project']
            named = not project or project.id in readable
            lines.append(Command.create({
                'kind': fact['kind'], 'date': fact['date'], 'quantity': fact['quantity'], 'balance': balance, 'firm': fact['firm'],
                'short': fact['firm'] and balance < minimum, 'project_id': project.id if project and named else False,
                'document': (record.display_name if named else _('Another project')) if record else False,
                'res_model': record._name if record and named else False, 'res_id': record.id if record and named else False}))
        return lines

    @api.model
    def action_open(self):
        """Work out the plan of the active company and show it."""
        require_fabrication(self.env, READERS)
        facts = defaultdict(list)
        for product, fact in (row for source in (self._stock_facts, self._move_facts, self._site_facts, self._request_facts, self._batch_facts)
                              for row in source()):
            facts[product].append(fact)
        levels = self._levels()
        products = self.env['product.product'].sudo().union(*facts, *levels)
        boms = self.env['mrp.bom'].sudo()._bom_find(products, company_id=self.env.company.id, bom_type='normal')
        projects = self.env['project.project'].union(*(fact['project'] for rows in facts.values() for fact in rows if fact['project']))
        readable = set(self.env['project.project'].with_context(active_test=False).search([('id', 'in', projects.ids)]).ids)
        rules = {}
        for product in products:
            minimum, bom = levels.get(product, (0, self.env['mrp.bom']))
            found = bom or boms[product]
            # A standard design is made here once it is approved. A design for one project is no source for the store.
            rules[product] = minimum, found if found.jakh_method in (False, *STANDARD) else found.browse()
        # What should be made needs its own components, as soon as somebody starts the order.
        for product, (minimum, bom) in rules.copy().items():
            row = self._plan(product, facts[product], minimum, bom)
            if row and row['to_order'] and row['source'] == 'make':
                for part, quantity in self._components(bom, product.uom_id._compute_quantity(row['to_order'], bom.uom_id)).items():
                    facts[part].append(self._fact('plan', row['order_by'], -quantity, product, None, False))
                    rules.setdefault(part, (0, boms.get(part) or self.env['mrp.bom'].sudo()._bom_find(part, company_id=self.env.company.id, bom_type='normal')[part]))
        values = [dict(row, line_ids=self._lines(facts[product], minimum, readable)) for product, (minimum, bom) in rules.items()
                  if (row := self._plan(product, facts[product], minimum, bom))]
        rows = super(MaterialNeed, self.sudo()).create(values).ids  # The rows still belong to the caller.
        return dict(type='ir.actions.act_window', name=_('Material plan'), res_model=self._name, view_mode='list,form',
                    views=[(False, 'list'), (False, 'form')], domain=[('id', 'in', rows)], context={'search_default_act': 1},
                    help='<p class="o_view_nocontent_smiling_face">%s</p>' % _('Nothing is missing'))

    # ------------------------------------------------------------------ acting on it

    def _still_open(self):
        """The plan is a picture of one moment. Refuse to act twice on the same missing quantity."""
        self.ensure_one()
        refuse_read_only(self.env)
        row = self.sudo()
        if row.company_id != self.env.company or row.to_order <= 0:
            raise UserError(_('Nothing is missing here any more. Open the material plan again.'))
        return row

    def _settle(self, row, record):
        """Show the quantity as asked for, so a second click opens nothing new."""
        row.write({'asked': row.asked + row.to_order, 'to_order': 0, 'state': 'asked', 'urgency': 2, 'advice': False})
        return form_action(record)

    def action_open_need(self):
        """Open the document that needs it first. Its own step asks for the material."""
        self.ensure_one()
        require_fabrication(self.env, READERS)
        line = self.sudo().line_ids.filtered(lambda row: row.firm and row.balance < 0 and row.quantity < 0)[:1]
        return line.with_env(self.env).action_open_document()

    def action_make(self):
        """Start a manufacturing order for what the store will miss."""
        row = self._still_open()
        require_fabrication(self.env, MAKERS)
        bom = row.bom_id
        if not bom:
            raise UserError(_('There is no bill of materials for this product.'))
        order = self.env['mrp.production'].sudo().create({
            'product_id': row.product_id.id, 'bom_id': bom.id, 'uom_id': bom.uom_id.id, 'company_id': row.company_id.id,
            'product_qty': row.uom_id._compute_quantity(row.to_order, bom.uom_id), 'origin': _('Material plan'),
            'date_deadline': fields.Datetime.to_datetime(row.short_on)})
        if not order._design_missing():
            order.action_confirm()
        return self._settle(row, self.env['mrp.production'].browse(order.id))

    def action_buy(self):
        """Start a request for quotation for general stock. What a project needs is asked for on its own document."""
        row = self._still_open()
        require_role(self.env, BUYERS)
        seller = row.product_id.seller_ids.filtered(lambda vendor: vendor.company_id in (row.company_id, self.env['res.company']))[:1]
        if not seller:
            raise UserError(_('Add a supplier to %s first: open the product and fill in the Purchase page.', row.product_id.display_name))
        order = self.env['purchase.order'].with_company(row.company_id).create({
            'partner_id': seller.partner_id.id, 'company_id': row.company_id.id, 'origin': _('Material plan'),
            'order_line': [Command.create({'product_id': row.product_id.id, 'product_qty': row.to_order, 'uom_id': row.uom_id.id,
                                           'date_planned': fields.Datetime.to_datetime(row.short_on)})]})
        return self._settle(row, order)


class MaterialNeedLine(models.TransientModel):
    _name = 'jakh.material.need.line'
    _description = 'Material plan line'
    _rec_name = 'document'
    _order = 'id'

    need_id = fields.Many2one('jakh.material.need', readonly=True, required=True, ondelete='cascade', string='Material')
    kind = fields.Selection(KINDS, readonly=True, string='What')
    date = fields.Date(readonly=True)
    document = fields.Char(readonly=True)
    project_id = fields.Many2one('project.project', readonly=True)
    quantity = fields.Float(readonly=True, digits='Product Unit', string='In or out')
    balance = fields.Float(readonly=True, digits='Product Unit', string='Left after it')
    firm = fields.Boolean(readonly=True)
    short = fields.Boolean(readonly=True)
    res_model = fields.Char(readonly=True, string='Kind of document')
    res_id = fields.Integer(readonly=True, string='Document number')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(_('Open the material plan from its menu.'))
        return super().create(vals_list)

    def action_open_document(self):
        row = self[:1].sudo()
        record = self.env[row.res_model].browse(row.res_id).exists() if row.res_model in self.env else None
        if not record or not record.has_access('read'):
            raise UserError(_('You cannot open this document. Ask the project manager or the store.'))
        return form_action(record)
