"""Stock bought for one project is kept for it (29 December 2026). A company switches this on; it is off by default.

What a project holds is worked out from the stock movements themselves, so there is no second stock record to keep right:
receipts of its purchase orders add to it, returns to the supplier and issues to its site take from it, and material that
comes back from its site adds to it again. In a project's own site store everything belongs to that project unless it was
bought for, or released to, another one. A closed project holds nothing.

Another project takes only what nobody holds. To use more it asks: the project that holds the stock, or a Director,
approves the release, and never the person who asked. No money moves with a release. The project that uses the material
pays for it when it is issued to its site, and the one that gave it buys again if it still needs it.

Not followed: stock moved between two general stores stays with the project in the first one, and stock counts, sales, fuel
and plant repairs are not checked.
"""
from collections import defaultdict, namedtuple

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import SQL

from odoo.addons.jakh_core.workflow import has_server_defaults
from .procurement import form_action, lock_records, refuse_read_only, require_role
from .stores import LENT_CLASSES, lent_product

ASKERS = ['group_manager', 'group_project_manager', 'group_procurement', 'group_storekeeper']
Right = namedtuple('Right', 'own open')


def next_step(env):
    """The next number in the order in which movements and releases were completed. Their times are kept to the second only."""
    env.cr.execute("SELECT nextval('jakh_stock_step')")
    return env.cr.fetchone()[0]


class ResCompany(models.Model):
    _inherit = 'res.company'

    jakh_keep_project_stock = fields.Boolean(
        string='Keep stock for the project it was bought for',
        help='On: material bought for one project is issued to another only after the project that holds it, or a Director, '
             'releases it. Off: any project may use any stock.')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_keep_project_stock = fields.Boolean(related='company_id.jakh_keep_project_stock', readonly=False)


class Project(models.Model):
    _inherit = 'project.project'

    @api.model
    def _jakh_store_owner(self, warehouse):
        """The open project whose own site store this is, if it is one project's."""
        owner = self.sudo().with_context(active_test=False).search(
            [('jakh_warehouse_id', '=', warehouse.id), ('jakh_workflow_closed', '=', False)]) if warehouse else self.sudo()
        return owner if len(owner) == 1 else owner.browse()


class ProjectStock(models.Model):
    _name = 'jakh.project.stock'
    _description = 'Stock kept for projects'
    _auto = False
    _order = 'project_id, product_id, id'
    _depends = {
        'stock.move': ['company_id', 'purchase_line_id', 'jakh_material_request_id', 'jakh_material_return_id',
                       'jakh_quality_rejection_id', 'jakh_step'],
        'stock.move.line': ['move_id', 'product_id', 'lot_id', 'owner_id', 'location_id', 'location_dest_id', 'quantity_product_uom',
                            'state', 'date'],
        'stock.quant': ['product_id', 'lot_id', 'owner_id', 'location_id', 'quantity'],
        'stock.location': ['usage', 'warehouse_id'],
        'purchase.order.line': ['jakh_request_line_id', 'jakh_wbs_id'],
        'jakh.purchase.request.line': ['request_id'],
        'jakh.purchase.request': ['project_id'],
        'jakh.wbs': ['project_id'],
        'jakh.quality.rejection': ['project_id'],
        'jakh.material.request': ['project_id'],
        'jakh.project.stock.release': ['state', 'company_id', 'from_project_id', 'to_project_id', 'product_id', 'lot_id', 'location_id',
                                       'quantity', 'approved_at', 'step'],
        'project.project': ['jakh_warehouse_id', 'jakh_workflow_closed'],
        'product.product': ['product_tmpl_id'],
        'product.template': ['is_storable', 'categ_id'],
        'res.company': ['jakh_keep_project_stock'],
    }

    company_id = fields.Many2one('res.company', readonly=True)
    project_id = fields.Many2one('project.project', string='Kept for', readonly=True)
    product_id = fields.Many2one('product.product', string='Product', readonly=True)
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    lot_id = fields.Many2one('stock.lot', string='Lot', readonly=True)
    warehouse_id = fields.Many2one('stock.warehouse', string='Store', readonly=True)
    location_id = fields.Many2one('stock.location', string='Location', readonly=True, help='Only for a location outside every store.')
    quantity = fields.Float(digits=(16, 6), min_display_digits=2, readonly=True)
    own_store = fields.Boolean(string='In its own site store', readonly=True)

    @api.model
    def _line_columns(self, number, project, place, sign):
        """One stock movement line as an addition to, or a deduction from, what ``project`` holds at ``place``."""
        return f"""
            SELECT line.id::bigint * 16 + {number} AS id, move.company_id, {project} AS project_id, line.product_id, line.lot_id,
                   {place}.warehouse_id, CASE WHEN {place}.warehouse_id IS NULL THEN {place}.id END AS location_id,
                   {sign} line.quantity_product_uom AS quantity, line.date AS at, move.jakh_step AS step"""

    @api.model
    def _movements(self):
        """What adds to or takes from a project's stock, as queries with the same columns. ``id`` only keeps rows apart."""
        lines = """
              FROM stock_move_line line
              JOIN stock_move move ON move.id = line.move_id
              JOIN stock_location source ON source.id = line.location_id
              JOIN stock_location target ON target.id = line.location_dest_id"""
        done = "line.state = 'done' AND line.owner_id IS NULL"
        select = self._line_columns
        release = """SELECT release.id::bigint * 16 + %s AS id, release.company_id, release.%s AS project_id, release.product_id, release.lot_id,
                   place.warehouse_id, CASE WHEN place.warehouse_id IS NULL THEN place.id END AS location_id,
                   %s release.quantity AS quantity, release.approved_at AS at, release.step
              FROM jakh_project_stock_release release JOIN stock_location place ON place.id = release.location_id
             WHERE release.state = 'approved' AND release.%s IS NOT NULL"""
        bought = """
              JOIN purchase_order_line ordered ON ordered.id = move.purchase_line_id
              LEFT JOIN jakh_purchase_request_line asked ON asked.id = ordered.jakh_request_line_id
              LEFT JOIN jakh_purchase_request request ON request.id = asked.request_id
              LEFT JOIN jakh_wbs wbs ON wbs.id = ordered.jakh_wbs_id"""
        buyer = "COALESCE(request.project_id, wbs.project_id)"
        needed = """
              JOIN jakh_material_request demand ON demand.id = move.jakh_material_request_id"""
        moved = done + """ AND move.jakh_material_request_id IS NULL AND source.usage = 'internal' AND target.usage = 'internal'
                 AND source.warehouse_id IS DISTINCT FROM target.warehouse_id"""
        return [SQL(query) for query in (
            select(0, buyer, 'target', '') + lines + bought + " WHERE " + done + " AND source.usage = 'supplier' AND target.usage = 'internal'",
            select(1, buyer, 'source', '-') + lines + bought + " WHERE " + done + " AND source.usage = 'internal' AND target.usage = 'supplier'",
            select(2, 'demand.project_id', 'source', '-') + lines + needed + " WHERE " + done
            + " AND move.jakh_material_return_id IS NULL AND source.usage = 'internal'",
            select(3, 'demand.project_id', 'target', '') + lines + needed + " WHERE " + done
            + " AND move.jakh_material_return_id IS NOT NULL AND target.usage = 'internal'",
            # Into a project's own site store, and out of it to a general store.
            select(4, 'site.project_id', 'source', '-') + lines + " JOIN site ON site.warehouse_id = target.warehouse_id WHERE " + moved,
            select(5, 'site.project_id', 'target', '') + lines + " JOIN site ON site.warehouse_id = source.warehouse_id WHERE " + moved
            + " AND NOT EXISTS (SELECT 1 FROM site other WHERE other.warehouse_id = target.warehouse_id)",
            # Written off by a quality decision.
            select(12, 'rejected.project_id', 'source', '-') + lines
            + " JOIN jakh_quality_rejection rejected ON rejected.id = move.jakh_quality_rejection_id WHERE " + done
            + " AND source.usage = 'internal' AND target.usage = 'inventory'",
            release % (6, 'from_project_id', '-', 'from_project_id'),
            release % (7, 'to_project_id', '', 'to_project_id'),
        )]

    @property
    def _table_sql(self):
        lent = [category.id for category in self.env['product.category'].sudo().search([]) if category._jakh_tracking_class() in LENT_CLASSES]
        # Each step can be read for one product alone, so a single check stays quick however long the history is.
        return SQL("""(
            WITH site AS NOT MATERIALIZED (
                SELECT jakh_warehouse_id AS warehouse_id, MIN(id) AS project_id FROM project_project
                 WHERE jakh_warehouse_id IS NOT NULL AND jakh_workflow_closed IS NOT TRUE GROUP BY jakh_warehouse_id HAVING COUNT(*) = 1
            ), movement AS NOT MATERIALIZED (%(movements)s
            ), running AS NOT MATERIALIZED (
                SELECT *, SUM(quantity) OVER (PARTITION BY company_id, project_id, product_id, lot_id, warehouse_id, location_id
                                              ORDER BY at, step NULLS FIRST, quantity DESC, id ROWS UNBOUNDED PRECEDING) AS balance
                  FROM movement
            ), held AS NOT MATERIALIZED (
                -- Using more than it held leaves a project with nothing, not with a debt that its next delivery repays.
                SELECT MIN(id) AS id, company_id, project_id, product_id, lot_id, warehouse_id, location_id,
                       SUM(quantity) - LEAST(0, MIN(balance)) AS quantity
                  FROM running WHERE project_id IS NOT NULL
                 GROUP BY company_id, project_id, product_id, lot_id, warehouse_id, location_id
            ), kept AS NOT MATERIALIZED (
                SELECT held.*, FALSE AS own_store FROM held
                  JOIN project_project project ON project.id = held.project_id AND project.jakh_workflow_closed IS NOT TRUE
                 WHERE NOT EXISTS (SELECT 1 FROM site WHERE site.project_id = held.project_id AND site.warehouse_id = held.warehouse_id)
            )
            SELECT stock.id, stock.company_id, stock.project_id, stock.product_id, stock.lot_id, stock.warehouse_id, stock.location_id,
                   stock.quantity, stock.own_store
              FROM (
                SELECT * FROM kept
                UNION ALL
                SELECT MIN(quant.id)::bigint * 16 + 15, quant.company_id, site.project_id, quant.product_id, quant.lot_id, site.warehouse_id,
                       NULL::integer, SUM(quant.quantity) - COALESCE((
                           SELECT SUM(kept.quantity) FROM kept WHERE kept.product_id = quant.product_id AND kept.warehouse_id = site.warehouse_id
                              AND kept.lot_id IS NOT DISTINCT FROM quant.lot_id), 0), TRUE
                  FROM stock_quant quant JOIN stock_location place ON place.id = quant.location_id AND place.usage = 'internal'
                  JOIN site ON site.warehouse_id = place.warehouse_id
                 WHERE quant.owner_id IS NULL
                 GROUP BY quant.company_id, site.project_id, quant.product_id, quant.lot_id, site.warehouse_id
              ) stock
              JOIN res_company company ON company.id = stock.company_id AND company.jakh_keep_project_stock
              JOIN product_product product ON product.id = stock.product_id
              JOIN product_template template ON template.id = product.product_tmpl_id AND template.is_storable
             WHERE stock.quantity > 0.0000005 AND (template.categ_id IS NULL OR template.categ_id != ALL(%(lent)s))
            )""", movements=SQL(' UNION ALL ').join(self._movements()), lent=lent)

    @api.model
    def _state(self, product, location):
        """({(project id, lot id): quantity kept}, {lot id: on hand}, {lot id: reserved}, the store's locations), read now."""
        self.env.flush_all()
        warehouse = location.warehouse_id
        places = self.env['stock.location'].sudo().search([('warehouse_id', '=', warehouse.id), ('usage', '=', 'internal'),
                                                            ('jakh_quality_hold', '=', False)]) if warehouse else location
        kept, hand, reserved = defaultdict(float), defaultdict(float), defaultdict(float)
        # Grouped, so the product's own movements are read once. Reading rows by their number would go through the whole history.
        for project, lot, quantity in self.sudo()._read_group(
                [('product_id', '=', product.id), ('company_id', '=', location.company_id.id), ('warehouse_id', '=', warehouse.id),
                 ('location_id', '=', False if warehouse else location.id)], ['project_id', 'lot_id'], ['quantity:sum']):
            kept[project.id, lot.id] = quantity
        # Goods that wait for a quality decision are not on hand yet, so they are not taken from anyone either.
        for model, states in (('jakh.quality.check', ('waiting',)), ('jakh.quality.rejection', ('open', 'proposed', 'return', 'rework'))):
            for project, lot, quantity in self.env[model].sudo()._read_group(
                    [('product_id', '=', product.id), ('warehouse_id', '=', warehouse.id), ('state', 'in', states), ('project_id', '!=', False)],
                    ['project_id', 'lot_id'], ['quantity:sum']) if warehouse else ():
                if (project.id, lot.id) in kept:
                    kept[project.id, lot.id] = max(0, kept[project.id, lot.id] - quantity)
        for lot, quantity, taken in self.env['stock.quant'].sudo()._read_group(
                [('product_id', '=', product.id), ('location_id', 'in', places.ids), ('owner_id', '=', False)],
                ['lot_id'], ['quantity:sum', 'reserved_quantity:sum']):
            hand[lot.id], reserved[lot.id] = quantity, taken
        return kept, hand, reserved, places

    @api.model
    def _rights(self, product, location, project):
        """{lot id: Right} in the store of ``location``. ``own``: what the project holds and has not reserved yet. ``open``: what
        it may still reserve, which is its own or whatever nobody holds."""
        kept, hand, reserved, places = self._state(product, location)
        waiting = defaultdict(float)
        for line in self.env['stock.move.line'].sudo().search([
                ('product_id', '=', product.id), ('location_id', 'in', places.ids), ('owner_id', '=', False),
                ('state', 'not in', ('done', 'cancel')), ('quantity', '>', 0)]):
            taker = line.move_id._jakh_taking_project()
            if taker:
                waiting[taker.id, line.lot_id.id] += line.quantity_product_uom
        rights = {}
        for lot, quantity in hand.items():
            free = max(0, quantity - reserved[lot])
            left = {holder: max(0, held - waiting[holder, lot]) for (holder, held_lot), held in kept.items() if held_lot == lot}
            own = min(free, left.pop(project.id, 0))
            rights[lot] = Right(own, max(own, free - sum(left.values())))
        return rights


class StockMove(models.Model):
    _inherit = 'stock.move'

    jakh_step = fields.Integer(string='Order of completion', readonly=True, copy=False)

    def init(self):
        super().init()
        self.env.cr.execute('CREATE SEQUENCE IF NOT EXISTS jakh_stock_step AS integer')

    def _jakh_taking_project(self):
        """The project that takes this stock, empty when it is no project's, or None when the movement is not checked."""
        self.ensure_one()
        move = self.sudo()
        if not move.company_id.jakh_keep_project_stock or lent_product(move.product_id):
            return None
        if move.jakh_material_request_id:
            return None if move.jakh_material_return_id else move.jakh_material_request_id.project_id
        if (move.location_id.usage == move.location_dest_id.usage == 'internal'
                and move.location_id.warehouse_id != move.location_dest_id.warehouse_id):
            return self.env['project.project']._jakh_store_owner(move.location_dest_id.warehouse_id) or None
        return None

    def _update_reserved_quantity_vals(self, need, location_id, lot_id=None, package_id=None, owner_id=None, strict=True):
        """Reserve only what the project holds or nobody does."""
        project = self._jakh_taking_project() if not owner_id else None
        if project is None:
            return super()._update_reserved_quantity_vals(need, location_id, lot_id, package_id, owner_id, strict)
        rights = self.env['jakh.project.stock']._rights(self.product_id, location_id, project)
        if not self.product_id.tracking or lot_id:
            right = rights.get(lot_id.id if lot_id else False)
            return super()._update_reserved_quantity_vals(min(need, right.open) if right else need, location_id, lot_id, package_id, owner_id, strict)
        # Oldest lots first, as the store's own rule orders them, each up to what this project may take of it.
        quants = self.env['stock.quant'].sudo()._gather(self.product_id, location_id, package_id=package_id, strict=strict)
        values, taken = [], 0
        for lot in quants.lot_id:
            if self.product_id.uom_id.compare(need, taken) <= 0:
                break
            if lot.id in rights and self.product_id.uom_id.compare(rights[lot.id].open, 0) > 0:
                more, got = super()._update_reserved_quantity_vals(
                    min(need - taken, rights[lot.id].open), location_id, lot, package_id, owner_id, strict)
                values, taken = values + more, taken + got
        return values, taken

    def _action_done(self, cancel_backorder=False):
        Stock, before = self.env['jakh.project.stock'], {}
        checked = self.filtered(lambda move: move.state not in ('done', 'cancel') and move._jakh_taking_project() is not None)
        if checked:
            # One at a time for each product, so two projects cannot both take the last free stock.
            lock_records(checked.product_id.sudo().sorted('id'), touch=True)
            for move in checked:
                for location in move.move_line_ids.location_id | move.location_id:
                    key = move.product_id, location.warehouse_id or location
                    if key not in before:
                        before[key] = Stock._state(move.product_id, location)
        # Taken first, so movements that this one starts come after it.
        step = next_step(self.env)
        result = super()._action_done(cancel_backorder=cancel_backorder)
        result.sudo().filtered(lambda move: move.state == 'done' and not move.jakh_step).jakh_step = step
        for move in result & checked:
            project, unit = move._jakh_taking_project(), move.product_id.uom_id
            for (location, lot), lines in move.move_line_ids.filtered(lambda line: not line.owner_id).grouped(
                    lambda line: (line.location_id, line.lot_id)).items():
                key = move.product_id, location.warehouse_id or location
                kept, hand, _reserved, _places = before.get(key) or before.setdefault(key, ({}, {}, {}, {}))
                others = sum(quantity for (holder, held), quantity in kept.items() if held == lot.id and holder != project.id)
                own, taken = kept.get((project.id, lot.id), 0), sum(lines.mapped('quantity_product_uom'))
                limit = max(own, hand.get(lot.id, 0) - others)
                if others and unit.compare(taken, limit) > 0:
                    raise UserError(_('Only %(left)s %(unit)s of %(product)s in %(store)s can be used here. The rest is kept for other '
                                      'projects. Ask to use it first.', left=unit.round(max(0, limit)), unit=unit.name,
                                      product=(lot or move.product_id).display_name, store=(location.warehouse_id or location).display_name))
                hand[lot.id] = hand.get(lot.id, 0) - taken
                kept[project.id, lot.id] = max(0, own - taken)
        return result


class MaterialRequest(models.Model):
    _inherit = 'jakh.material.request'

    kept_quantity = fields.Float(string='Kept for other projects', compute='_compute_quantities', digits=(16, 6), min_display_digits=2,
                                 help='In this store and not reserved, but bought for or released to other projects.')

    def _compute_quantities(self):
        super()._compute_quantities()
        for row in self:
            row.kept_quantity = 0
            if row.available_quantity and row.company_id.jakh_keep_project_stock:
                rights = self.env['jakh.project.stock']._rights(row.product_id, row.source_location_id, row.project_id.sudo())
                free = min(row.available_quantity, sum(right.open for right in rights.values()))
                row.kept_quantity = row.available_quantity - free
                row.available_quantity = free
                row.shortage_quantity = max(0, row.remaining_quantity - free)

    def _jakh_short_of_stock(self):
        if self.uom_id.compare(self.kept_quantity, 0) > 0:
            return _('Only %(left)s %(unit)s is free for this project. Another %(kept)s %(unit)s is kept for other projects: ask to use '
                     'it, or buy the shortage.', left=self.uom_id.round(self.available_quantity), unit=self.uom_id.name,
                     kept=self.uom_id.round(self.kept_quantity))
        return super()._jakh_short_of_stock()

    def action_use_project_stock(self):
        """Ask another project for stock it holds. The form offers the projects this person can open."""
        self.ensure_one()
        self.check_access('read')
        require_role(self.env, ASKERS)
        self._refresh_quantities()
        if self.state != 'approved' or self.uom_id.compare(self.kept_quantity, 0) <= 0:
            raise UserError(_('No stock in this store is kept for other projects, or this request is not approved.'))
        return dict(type='ir.actions.act_window', res_model='jakh.project.stock.release', name=_('Use stock of another project'),
                    views=[(False, 'form')], target='current', context=dict(
                        default_to_project_id=self.project_id.id, default_product_id=self.product_id.id,
                        default_location_id=self.source_location_id.id, default_material_request_id=self.id,
                        default_quantity=min(self.shortage_quantity, self.kept_quantity), default_reason=self.reason))


class ProjectStockRelease(models.Model):
    _name = 'jakh.project.stock.release'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'jakh.audit.mixin']
    _description = 'Release of project stock'
    _order = 'id desc'
    _check_company_auto = True

    name = fields.Char(string='Number', readonly=True, copy=False, default='/')
    company_id = fields.Many2one('res.company', required=True, readonly=True, default=lambda self: self.env.company, index=True)
    from_project_id = fields.Many2one('project.project', string='Project that holds it', required=True, check_company=True, ondelete='restrict',
                                      index=True, tracking=True)
    to_project_id = fields.Many2one('project.project', string='Project that uses it', check_company=True, ondelete='restrict', index=True,
                                    tracking=True, help='Leave empty to let any project use it.')
    product_id = fields.Many2one('product.product', required=True, check_company=True, ondelete='restrict', index=True, string='Product',
                                 domain=[('is_storable', '=', True)])
    tracking = fields.Selection(related='product_id.tracking')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    lot_id = fields.Many2one('stock.lot', string='Lot', check_company=True, ondelete='restrict', domain="[('product_id', '=', product_id)]")
    location_id = fields.Many2one('stock.location', string='Store', required=True, check_company=True, ondelete='restrict',
                                  domain="[('usage', '=', 'internal')]")
    quantity = fields.Float(required=True, digits=(16, 6), min_display_digits=2, tracking=True)
    reason = fields.Text(required=True)
    material_request_id = fields.Many2one('jakh.material.request', string='Material request', check_company=True, ondelete='restrict')
    held_quantity = fields.Float(string='Held and not reserved', compute='_compute_held', digits=(16, 6), min_display_digits=2)
    holder_ids = fields.Many2many('project.project', compute='_compute_held')
    state = fields.Selection([('draft', 'Draft'), ('submitted', 'Awaiting approval'), ('approved', 'Released'), ('refused', 'Refused'),
                              ('cancelled', 'Cancelled')], default='draft', required=True, readonly=True, copy=False, tracking=True, string='Status')
    submitted_by = fields.Many2one('res.users', string='Asked by', readonly=True, copy=False)
    submitted_at = fields.Datetime(string='Asked on', readonly=True, copy=False)
    approved_by = fields.Many2one('res.users', string='Decided by', readonly=True, copy=False)
    approved_at = fields.Datetime(string='Decided on', readonly=True, copy=False)
    step = fields.Integer(string='Order of completion', readonly=True, copy=False)
    decision_note = fields.Char(string='Decision note', copy=False)
    can_decide = fields.Boolean(compute='_compute_can_decide')
    _positive = models.Constraint('CHECK(quantity > 0)', 'Enter a quantity above zero.')
    _two_projects = models.Constraint('CHECK(from_project_id != to_project_id)', 'Choose another project.')
    _server_fields = {'name', 'company_id', 'state', 'submitted_by', 'submitted_at', 'approved_by', 'approved_at', 'step'}
    _jakh_audit_fields = ('from_project_id', 'to_project_id', 'product_id', 'lot_id', 'location_id', 'quantity', 'reason')

    @api.depends('product_id', 'location_id', 'lot_id', 'from_project_id', 'state')
    def _compute_held(self):
        """What the chosen project can give, and which projects this person can open that hold some."""
        Stock, Project = self.env['jakh.project.stock'], self.env['project.project']
        for row in self:
            row.held_quantity, row.holder_ids = 0, Project
            product, location = row.product_id._origin, row.location_id._origin
            if product and location:
                domain = [('product_id', '=', product.id), ('warehouse_id', '=', location.sudo().warehouse_id.id)]
                if not location.sudo().warehouse_id:
                    domain += [('location_id', '=', location.id)]
                self.env.flush_all()
                holders = Project.union(*(project for project, in Stock._read_group(domain, ['project_id'])))
                row.holder_ids = holders._filtered_access('read') - row.to_project_id._origin
                if row.from_project_id:
                    rights = Stock._rights(product, location, row.from_project_id._origin.sudo())
                    lot = row.lot_id._origin.id
                    row.held_quantity = sum(right.own for key, right in rights.items() if not lot or key == lot)

    @api.depends_context('uid')
    @api.depends('state', 'from_project_id', 'submitted_by')
    def _compute_can_decide(self):
        for row in self:
            row.can_decide = row.state == 'submitted' and row._may_decide()

    def _may_decide(self):
        """The manager of the project that gives it, or a Director. Never the person who asked."""
        self.ensure_one()
        user = self.env.user
        return (user not in self.create_uid | self.submitted_by and not (user.jakh_access_managed and user.jakh_access_readonly)
                and (user == self.from_project_id.sudo().user_id or user.has_group('jakh_core.group_manager')))

    @api.model_create_multi
    def create(self, values_list):
        refuse_read_only(self.env)
        require_role(self.env, ASKERS)
        if any(set(values) & self._server_fields for values in values_list) or has_server_defaults(self.env, self._server_fields):
            raise AccessError(_('A release of project stock is decided by its workflow.'))
        for values in values_list:
            place = self.env['stock.location'].browse(values.get('location_id') or self.env.context.get('default_location_id')).exists()
            values.update(name=self.env['ir.sequence'].next_by_code('jakh.project.stock.release') or '/',
                          company_id=(place.company_id or self.env.company).id)
        rows = super().create(values_list)
        # Only projects this person can open: the form must not tell who holds what elsewhere.
        rows.from_project_id.check_access('read')
        return rows

    def write(self, values):
        refuse_read_only(self.env)
        if set(values) & self._server_fields:
            raise AccessError(_('A release of project stock is decided by its workflow.'))
        lock_records(self, touch=True)
        for row in self:
            if row.state != 'draft' and not (row.state == 'submitted' and set(values) == {'decision_note'} and row._may_decide()):
                raise UserError(_('Only a draft can be changed.'))
        result = super().write(values)
        if 'from_project_id' in values:
            self.from_project_id.check_access('read')
        return result

    def unlink(self):
        refuse_read_only(self.env)
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('Keep what was asked and decided. Only a draft can be deleted.'))
        return super().unlink()

    @api.constrains('product_id', 'lot_id', 'location_id', 'from_project_id', 'to_project_id', 'material_request_id')
    def _check_stock(self):
        for row in self:
            if not row.product_id.is_storable or lent_product(row.product_id):
                raise ValidationError(_('Only stocked material that is issued to site can be released. Items on loan are transferred.'))
            if row.location_id.usage != 'internal' or row.location_id.company_id != row.company_id:
                raise ValidationError(_('Choose a store of this company.'))
            if row.lot_id and row.lot_id.product_id != row.product_id:
                raise ValidationError(_('Choose a lot of this product.'))
            if row.material_request_id and row.material_request_id.project_id != row.to_project_id:
                raise ValidationError(_('The material request belongs to another project.'))
            if not row.to_project_id and self.env['project.project']._jakh_store_owner(row.location_id.sudo().warehouse_id) == row.from_project_id:
                raise ValidationError(_('This is the project\'s own site store. Choose the project that uses the stock, or move the stock to '
                                        'a general store first.'))

    def _check_held(self):
        """The project still holds this much, and has not reserved it for its own issues."""
        self.ensure_one()
        if not self.company_id.jakh_keep_project_stock:
            raise UserError(_('Any project may use any stock in this company. No release is needed.'))
        if self.product_id.tracking and not self.lot_id:
            raise UserError(_('Choose the lot.'))
        rights = self.env['jakh.project.stock']._rights(self.product_id, self.location_id.sudo(), self.from_project_id.sudo())
        own = rights[self.lot_id.id].own if self.lot_id.id in rights else 0
        if self.uom_id.compare(self.quantity, own) > 0:
            raise UserError(_('%(project)s holds only %(left)s %(unit)s of this that it has not reserved.', unit=self.uom_id.name,
                              project=self.from_project_id.sudo().display_name, left=self.uom_id.round(max(0, own))))

    def _transition(self, **values):
        super(ProjectStockRelease, self.sudo()).write(values)
        for row in self:
            self.env['jakh.audit.event']._append(row.company_id, 'project_stock.' + row.state, row, {
                'from_project': row.from_project_id.id, 'to_project': row.to_project_id.id, 'product': row.product_id.id,
                'lot': row.lot_id.id, 'location': row.location_id.id, 'quantity': row.quantity})

    @api.model
    def _grant(self, giver, taker, product, location, quantity, reason, asked_by, lot=None):
        """Release up to ``quantity`` of what ``giver`` holds, one record for each lot. For a server action whose own approval
        by two people already decided it."""
        lock_records(product.sudo(), touch=True)
        model = self.sudo().with_context({key: value for key, value in self.env.context.items() if not key.startswith('default_')})
        rows, unit = model.browse(), product.uom_id
        for key, right in sorted(self.env['jakh.project.stock']._rights(product, location.sudo(), giver).items()):
            part = min(right.own, quantity)
            if unit.compare(part, 0) > 0 and (not lot or key == lot.id):
                row = model.create({'from_project_id': giver.id, 'to_project_id': taker.id, 'product_id': product.id, 'lot_id': key,
                                    'location_id': location.id, 'quantity': part, 'reason': reason})
                now = fields.Datetime.now()
                row._transition(state='approved', submitted_by=asked_by.id, submitted_at=now, approved_by=self.env.uid,
                                approved_at=now, step=next_step(self.env))
                rows, quantity = rows | row, quantity - part
        return rows

    def action_submit(self):
        refuse_read_only(self.env)
        require_role(self.env, ASKERS)
        for row in self:
            lock_records(row, touch=True)
            if row.state != 'draft' or not (row.reason or '').strip():
                raise UserError(_('Submit a draft with its reason.'))
            (row.from_project_id | row.to_project_id).sudo()._jakh_assert_open()
            row._check_held()
            row._transition(state='submitted', submitted_by=self.env.uid, submitted_at=fields.Datetime.now())
            row._ask()
        return True

    def _ask(self):
        """A to-do for the manager of the project that holds it, or for the Directors when that is nobody else."""
        self.ensure_one()
        people = self.from_project_id.sudo().user_id
        if not people.active or not self.with_user(people)._may_decide() or not self.with_user(people).has_access('read'):
            people = self.env.ref('jakh_core.group_manager').sudo().all_user_ids.filtered(
                lambda user: user.active and not user.share and self.company_id in user.company_ids
                and self.with_user(user)._may_decide() and self.with_user(user).has_access('read'))
        for user in people:
            self.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=user.id, summary=_('Release project stock'),
                                          note=_('%(person)s asks to use stock kept for %(project)s.', person=self.env.user.name,
                                                 project=self.from_project_id.sudo().display_name))

    def _decide(self):
        refuse_read_only(self.env)
        self.check_access('read')
        lock_records(self.sudo(), touch=True)
        if self.state != 'submitted':
            raise UserError(_('This request has already been decided.'))
        if not self._may_decide():
            raise AccessError(_('The manager of the project that holds the stock, or a Director, decides. The person who asked cannot.'))

    def action_approve(self):
        for row in self:
            row._decide()
            (row.from_project_id | row.to_project_id).sudo()._jakh_assert_open()
            lock_records(row.product_id.sudo(), touch=True)
            row.sudo()._check_held()
            row._transition(state='approved', approved_by=self.env.uid, approved_at=fields.Datetime.now(), step=next_step(self.env))
            row.sudo().activity_ids.unlink()
        return True

    def action_refuse(self):
        for row in self:
            row._decide()
            if not (row.decision_note or '').strip():
                raise UserError(_('Record why the request is refused.'))
            row._transition(state='refused', approved_by=self.env.uid, approved_at=fields.Datetime.now())
            row.sudo().activity_ids.unlink()
        return True

    def action_cancel(self):
        refuse_read_only(self.env)
        for row in self:
            lock_records(row, touch=True)
            if row.state not in ('draft', 'submitted') or self.env.user not in row.create_uid | row.submitted_by \
                    and not self.env.user.has_group('jakh_core.group_manager'):
                raise UserError(_('The person who asked can cancel a request that is not decided yet.'))
            row._transition(state='cancelled')
            row.sudo().activity_ids.unlink()
        return True

    def action_open_request(self):
        return form_action(self.material_request_id)
