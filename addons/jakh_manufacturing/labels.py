"""Printed QR labels (29 December 2026).

A label holds the address of one record in this ERP and nothing else: no name, price or project is inside the code. A phone that
scans it opens the record after sign-in, with that person's own access. The operator screen reads the same labels.
"""
import re

from odoo import _, http, models
from odoo.exceptions import UserError
from odoo.http import request
from odoo.tools.image import image_data_uri

KINDS = {
    'lot': 'stock.lot', 'order': 'mrp.production', 'work': 'mrp.workorder', 'centre': 'mrp.workcenter', 'tool': 'jakh.fabrication.tool',
    'place': 'stock.location', 'batch': 'jakh.fabrication.release',
}
PATTERN = re.compile(r'/jakh/scan/([a-z]+)/(\d+)/?$')


def read_code(env, text):
    """The record behind a scanned label, when this person may read it."""
    match = PATTERN.search((text or '').strip().split('?')[0])
    if not match or KINDS.get(match[1]) not in env:  # Another addon may add its own kind, such as a steel piece.
        return None
    record = env[KINDS[match[1]]].browse(int(match[2])).exists()
    return record if record and record.has_access('read') else None


class Labelled(models.AbstractModel):
    _name = 'jakh.labelled'
    _description = 'Record with a printed QR label'

    def _jakh_label_code(self):
        self.ensure_one()
        kind = next(key for key, model in KINDS.items() if model == self._name)
        return '%s/jakh/scan/%s/%s' % (self.get_base_url(), kind, self.id)

    def _jakh_label_image(self):
        """The QR code as an image inside the page, so that a printout needs no second request."""
        return image_data_uri(self.env['ir.actions.report'].sudo().barcode(
            'QR', self._jakh_label_code(), width=300, height=300, barLevel='M', quiet=0))


class LabelledLot(models.Model):
    _name = 'stock.lot'
    _inherit = ['stock.lot', 'jakh.labelled']

    def _jakh_label_facts(self):
        """What a person reads on the label without a phone: the batch, the project and the weight."""
        self.ensure_one()
        lot = self.sudo()
        batch = self.env['mrp.production'].sudo().search([('lot_producing_ids', 'in', lot.ids)], limit=1)._fabrication_releases()[:1]
        if not batch:
            batch = self.env['jakh.fabrication.relabel.line'].sudo().search([('lot_id', '=', lot.id)], limit=1).relabel_id.release_id
        if batch and not batch.with_env(self.env).has_access('read'):
            batch = batch.browse()
        return {'mark': batch.mark, 'drawing': batch.drawing, 'project': batch.project_id.display_name if batch else '', 'mass': batch.mass_kg}


class LabelledOrder(models.Model):
    _name = 'mrp.production'
    _inherit = ['mrp.production', 'jakh.labelled']


class LabelledWork(models.Model):
    _name = 'mrp.workorder'
    _inherit = ['mrp.workorder', 'jakh.labelled']


class LabelledCentre(models.Model):
    _name = 'mrp.workcenter'
    _inherit = ['mrp.workcenter', 'jakh.labelled']


class LabelledTool(models.Model):
    _name = 'jakh.fabrication.tool'
    _inherit = ['jakh.fabrication.tool', 'jakh.labelled']


class LabelledPlace(models.Model):
    _name = 'stock.location'
    _inherit = ['stock.location', 'jakh.labelled']


class LabelledRelease(models.Model):
    _name = 'jakh.fabrication.release'
    _inherit = ['jakh.fabrication.release', 'jakh.labelled']

    def action_print_labels(self):
        """One label for every unit or lot of these batches."""
        self.check_access('read')
        lots = self.env['stock.lot']
        for row in self.sudo():
            lots |= row._batch_lots()
        if not lots:
            raise UserError(_('Give the units their numbers first. Then print the labels.'))
        return self.env.ref('jakh_manufacturing.print_lot_labels').report_action(lots.with_env(self.env))


class Scan(http.Controller):
    @http.route('/jakh/scan/<string:kind>/<int:record_id>', type='http', auth='user', methods=['GET'], readonly=True)
    def scan(self, kind, record_id, **_params):
        record = read_code(request.env, '/jakh/scan/%s/%s' % (kind, record_id))
        if not record and kind == 'lot':
            # Site and project staff may read the batch of a unit without any right to the stock screens.
            order = request.env['mrp.production'].sudo().search([('lot_producing_ids', 'in', [record_id])], limit=1)
            batch = order._fabrication_releases()[:1].with_env(request.env)
            record = batch if batch and batch.has_access('read') else None
        if not record:
            return request.not_found()
        return request.redirect('/odoo/%s/%s' % (record._name, record.id))
