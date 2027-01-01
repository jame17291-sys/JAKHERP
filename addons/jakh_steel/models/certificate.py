"""Mill certificates: the steel maker's own test record for a heat, kept with every lot it covers and everything made from it."""
import io

from PIL import Image, ImageOps

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.pdf import PdfFileReader, PdfFileWriter, merge_pdf
from odoo.addons.jakh_operations.models.procurement import lock_records

from .access import flow, in_flow, require

KEEPERS = ['group_storekeeper', 'group_quality', 'group_procurement', 'group_manager']


class Certificate(models.Model):
    _name = 'jakh.steel.certificate'
    _description = 'Mill certificate'
    _inherit = ['mail.thread', 'jakh.audit.mixin']
    _order = 'id desc'
    _check_company_auto = True

    name = fields.Char(string='Certificate number', required=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    supplier_id = fields.Many2one('res.partner', string='Supplier', check_company=True, ondelete='restrict')
    mill = fields.Char(string='Steel maker')
    kind = fields.Selection([('3.1', 'EN 10204 type 3.1'), ('3.2', 'EN 10204 type 3.2'), ('2.2', 'EN 10204 type 2.2'), ('other', 'Other')],
                            string='Type', default='3.1', required=True)
    issued_on = fields.Date(string='Date')
    heats = fields.Char(string='Heat numbers', required=True, help='As printed on the certificate. Separate several with commas.')
    grade = fields.Char(string='Steel grade')
    file = fields.Binary(string='Certificate (PDF or picture)', attachment=True, required=True)
    filename = fields.Char()
    lot_ids = fields.Many2many('stock.lot', 'jakh_steel_certificate_lot_rel', 'certificate_id', 'lot_id', string='Lots of steel', check_company=True,
                               domain="[('product_id.needs_certificate', '=', True)]")
    state = fields.Selection([('new', 'To check'), ('accepted', 'Accepted'), ('refused', 'Refused')], default='new', required=True, readonly=True,
                             copy=False, tracking=True, string='Status')
    checked_by = fields.Many2one('res.users', string='Checked by', readonly=True, copy=False)
    checked_on = fields.Datetime(string='Checked on', readonly=True, copy=False)
    remark = fields.Char(string='Remarks')
    _inputs = {'name', 'company_id', 'supplier_id', 'mill', 'kind', 'issued_on', 'heats', 'grade', 'file', 'filename', 'lot_ids', 'remark'}
    _jakh_audit_fields = ('name', 'kind', 'heats', 'grade', 'state', 'lot_ids')

    @api.depends('name', 'heats')
    def _compute_display_name(self):
        for row in self:
            row.display_name = ' · '.join(filter(None, (row.name, row.heats)))

    def _as_pdf(self):
        """The file as plain PDF pages. A picture becomes one A4 page. Suppliers send damaged and locked files too, and those stop here."""
        self.ensure_one()
        raw, page = self.sudo().file.content or b'', io.BytesIO()
        try:
            if b'%PDF' in raw[:1024]:
                reader, writer = PdfFileReader(io.BytesIO(raw), strict=False), PdfFileWriter()
                if reader.is_encrypted:
                    reader.decrypt('')  # Many mills lock only the editing, and then no password is needed to read.
                if not len(reader.pages):
                    raise ValueError('no pages')
                writer.append_pages_from_reader(reader)
                writer.write(page)
            else:
                picture = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert('RGB')
                picture.save(page, 'PDF', resolution=max(picture.width / 8.27, picture.height / 11.69))
        except Exception as error:  # noqa: BLE001 - the readers fail in many ways on a file from outside
            raise UserError(_('The file of certificate %s cannot be opened. Add a PDF without a password, or a picture (JPG or PNG).', self.name)) from error
        return page.getvalue()

    @api.constrains('file')
    def _check_file(self):
        for row in self:
            row._as_pdf()

    @api.model_create_multi
    def create(self, vals_list):
        require(self.env, KEEPERS)
        if any(set(vals) - self._inputs - {'message_follower_ids'} for vals in vals_list) or any(
                'default_' + name in self.env.context for name in set(self._fields) - self._inputs):
            raise AccessError(_('Quality checks the certificate with its own button.'))
        return super().create(vals_list)

    def write(self, vals):
        if not in_flow(self):
            require(self.env, KEEPERS)
            if set(vals) - self._inputs - {'message_follower_ids', 'message_ids'}:
                raise AccessError(_('Quality checks the certificate with its own button.'))
            lock_records(self, touch=True)
            if set(vals) & self._inputs - {'remark'} and self.filtered(lambda row: row.state == 'accepted'):
                raise UserError(_('This certificate is accepted. Quality reopens it before anything changes.'))
        return super().write(vals)

    def unlink(self):
        if self.filtered(lambda row: row.state != 'new'):
            raise UserError(_('A checked certificate is kept.'))
        return super().unlink()

    def action_find_lots(self):
        """Tie the lots whose number is one of the heat numbers."""
        self.ensure_one()
        require(self.env, KEEPERS)
        heats = [heat.strip() for heat in (self.heats or '').replace(';', ',').split(',') if heat.strip()]
        lots = self.env['stock.lot'].search([('name', 'in', heats), ('product_id.needs_certificate', '=', True),
                                             ('company_id', 'in', (False, self.company_id.id))])
        if not lots - self.lot_ids:
            raise UserError(_('No other lot has one of these heat numbers. Choose the lots yourself.'))
        self.lot_ids |= lots
        return True

    def _decide(self, state):
        require(self.env, ['group_quality'])
        for row in self:
            row.check_access('read')
            lock_records(row.sudo(), touch=True)
            if state != 'new' and row.state != 'new':
                raise UserError(_('This step does not fit the current stage. Refresh the page.'))
            if state == 'accepted' and not row.lot_ids:
                raise UserError(_('Choose the lots that this certificate covers.'))
            flow(row).write({'state': state, 'checked_by': self.env.uid if state != 'new' else False, 'checked_on': fields.Datetime.now() if state != 'new' else False})
        return True

    def action_accept(self):
        return self._decide('accepted')

    def action_refuse(self):
        return self._decide('refused')

    def action_reopen(self):
        return self._decide('new')


class CertifiedProduct(models.Model):
    _inherit = 'product.template'

    needs_certificate = fields.Boolean(string='Needs a mill certificate', help='Quality cannot pass a finished lot while a heat of this material has no accepted certificate.')


class CertifiedLot(models.Model):
    _inherit = 'stock.lot'

    certificate_ids = fields.Many2many('jakh.steel.certificate', 'jakh_steel_certificate_lot_rel', 'lot_id', 'certificate_id', string='Mill certificates')
    needs_certificate = fields.Boolean(related='product_id.needs_certificate')
    certificate_state = fields.Selection([('missing', 'Missing'), ('new', 'To check'), ('accepted', 'Accepted')], compute='_compute_certificate_state',
                                         search='_search_certificate_state', compute_sudo=True, string='Mill certificate')

    @api.depends('certificate_ids.state', 'product_id.needs_certificate')
    def _compute_certificate_state(self):
        for row in self:
            states = set(row.certificate_ids.mapped('state'))
            row.certificate_state = 'accepted' if 'accepted' in states else 'new' if 'new' in states else 'missing' if row.needs_certificate else False

    def _search_certificate_state(self, operator, value):
        if operator != 'in':
            return NotImplemented
        found = self.env['jakh.steel.certificate'].sudo()
        accepted, waiting = (found.search([('state', '=', state)]).lot_ids.ids for state in ('accepted', 'new'))
        domains = {'accepted': [('id', 'in', accepted)], 'new': [('id', 'in', waiting), ('id', 'not in', accepted)],
                   'missing': [('product_id.needs_certificate', '=', True), ('id', 'not in', accepted + waiting)]}
        return fields.Domain.OR([domains[key] for key in value if key in domains])

    def _steel_sources(self):
        """Every lot that went into these lots, through sub-assemblies, repairs and new lot numbers, and the lots themselves."""
        if not self:
            return self
        self.env['stock.move.line'].flush_model(['lot_id', 'move_id', 'consume_line_ids'])
        self.env['stock.move'].flush_model(['production_id', 'state'])
        self.env.cr.execute("""
            WITH RECURSIVE source(lot_id) AS (
              SELECT UNNEST(%s)
              UNION
              SELECT used.lot_id FROM source
                JOIN stock_move_line made ON made.lot_id = source.lot_id
                JOIN stock_move m ON m.id = made.move_id AND m.production_id IS NOT NULL AND m.state = 'done'
                JOIN stock_move_line_consume_rel link ON link.consume_line_id = made.id
                JOIN stock_move_line used ON used.id = link.produce_line_id AND used.lot_id IS NOT NULL
            ) SELECT lot_id FROM source""", [self.ids])
        return self.browse([row[0] for row in self.env.cr.fetchall()])

    def _certificate_facts(self):
        """(accepted certificates behind these lots, source lots that need one and have none)"""
        sources = self.sudo()._steel_sources()
        return (sources.certificate_ids.filtered(lambda row: row.state == 'accepted'),
                sources.filtered(lambda lot: lot.needs_certificate and lot.certificate_state != 'accepted'))

    def action_certificates(self):
        """The certificates of this lot, or of all the steel inside it."""
        self.check_access('read')
        sources = self.sudo()._steel_sources()
        return {'type': 'ir.actions.act_window', 'name': _('Mill certificates'), 'res_model': 'jakh.steel.certificate', 'views': [(False, 'list'), (False, 'form')],
                'domain': [('lot_ids', 'in', sources.ids)], 'context': {'default_lot_ids': self.filtered('needs_certificate').ids}}


class CertifiedRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    certificate_count = fields.Integer(compute='_compute_certificates', compute_sudo=True, string='Mill certificates')
    certificate_missing = fields.Char(compute='_compute_certificates', compute_sudo=True, string='Heats without a mill certificate')

    def _compute_certificates(self):
        for row in self:
            found, missing = row._steel_lots()._certificate_facts()
            row.certificate_count, row.certificate_missing = len(found), ', '.join(missing.mapped('name')) or False

    def _steel_lots(self):
        """Finished lots, and the material already given to the open orders of this batch."""
        batch = self.sudo()
        return batch._batch_lots() | batch.orders.move_raw_ids.filtered(lambda move: move.state != 'cancel').move_line_ids.lot_id

    def action_certificates(self):
        self.ensure_one()
        self.check_access('read')
        return dict(self._steel_lots().action_certificates(), context={})

    def action_certificate_pack(self):
        """One PDF for the client: the list of heats and lots, then every certificate."""
        self.ensure_one()
        self.check_access('read')
        if not self.certificate_count:
            raise UserError(_('No accepted mill certificate belongs to this batch yet.'))
        return {'type': 'ir.actions.act_url', 'url': '/jakh/steel/certificates/%s' % self.id, 'target': 'download'}

    def _certificate_rows(self):
        """[(finished lot, [(source lot, its accepted certificates)])] for the cover page. Steel of unfinished units comes last, without a lot."""
        def facts(lots):
            return [(lot, lot.certificate_ids.filtered(lambda row: row.state == 'accepted'))
                    for lot in lots.filtered(lambda row: row.needs_certificate or row.certificate_ids).sorted('name')]
        rows, used = [], self.env['stock.lot'].sudo()
        for lot in self.sudo()._batch_lots().sorted('name'):
            sources = lot._steel_sources()
            used |= sources
            rows.append((lot, facts(sources)))
        waiting = self.sudo()._steel_lots() - used
        if waiting:
            rows.append((self.env['stock.lot'], facts(waiting)))
        return rows

    def _certificate_pdf(self):
        self.ensure_one()
        certificates = self._steel_lots()._certificate_facts()[0].sorted('name')
        documents = [self.env['ir.actions.report'].sudo()._render_qweb_pdf('jakh_steel.print_certificate_cover', self.ids)[0]]
        for row in certificates:
            documents.append(row._as_pdf())
        return merge_pdf(documents)


class CertifiedInspection(models.Model):
    _inherit = 'jakh.fabrication.inspection'

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create(vals_list)
        for row in rows.filtered(lambda row: row.result == 'pass'):
            missing = row.lot_id._certificate_facts()[1]
            if missing:
                raise UserError(_('These heats have no accepted mill certificate yet: %s', ', '.join(missing.mapped('name'))))
        return rows
