"""Data captured on the existing construction requests and used by their PDFs."""
import re

from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_operations.models.procurement import creation_parents, lock_records


MAR_FIELDS = {
    'mar_item_ids', 'mar_specification', 'mar_boq_reference', 'mar_drawing_ids',
    'mar_location_id', 'mar_required_on_site', 'mar_compliance', 'mar_contract_reference',
}
INSPECTION_FIELDS = {
    'work_request', 'inspection_appointment', 'inspection_activity', 'inspection_drawing_ids',
    'inspection_itp_id', 'inspection_method_id', 'inspection_checkpoint_ids',
    'inspection_test_reference', 'inspection_contract_reference', 'mir_companion_ids', 'mir_delivery_note',
}
REPORTS = {
    'mar': 'jakh_portal.construction_mar_document',
    'mir': 'jakh_portal.construction_mir_document',
    'wir': 'jakh_portal.construction_wir_document',
}


def check_project_sources(record, revisions):
    if any(revision.project_id != record.project_id for revision in revisions):
        raise ValidationError(_('Select controlled revisions from this project.'))


class Submittal(models.Model):
    _inherit = 'jakh.submittal'

    mar_item_ids = fields.One2many('jakh.mar.item', 'submittal_id', string='Proposed materials', copy=False)
    mar_specification = fields.Char(string='Specification section', copy=False)
    mar_boq_reference = fields.Char(string='BOQ reference', copy=False)
    mar_contract_reference = fields.Char(string='Contract reference', copy=False)
    mar_drawing_ids = fields.Many2many('jakh.document.revision', 'jakh_mar_drawing_rel', string='Drawing revisions',
        domain="[('project_id', '=', project_id), ('document_id.kind', '=', 'drawing')]", copy=False)
    mar_location_id = fields.Many2one('jakh.project.location', string='Location of use', check_company=True, copy=False,
        domain="[('project_id', '=', project_id)]")
    mar_required_on_site = fields.Date(string='Required on site', copy=False)
    mar_compliance = fields.Text(string='Contractor compliance statement', copy=False)

    def write(self, values):
        if MAR_FIELDS.intersection(values):
            self.check_access('write')
            self._check_mar_editable()
        return super().write(values)

    def _check_mar_editable(self):
        lock_records(self, touch=True)
        if any(record.state != 'draft' for record in self):
            raise UserError(_('Keep submitted material details with the issued revision. Change them on a resubmission.'))

    @api.constrains('document_revision_id', 'project_id', *sorted(MAR_FIELDS))
    def _check_mar_sources(self):
        for record in self:
            check_project_sources(record, record.mar_drawing_ids)
            if any(revision.document_id.kind != 'drawing' for revision in record.mar_drawing_ids):
                raise ValidationError(_('Select drawing revisions.'))
            if record.mar_location_id and record.mar_location_id.project_id != record.project_id:
                raise ValidationError(_('Select a location from this project.'))
            if record.document_kind and record.document_kind != 'submittal' and (
                record.mar_item_ids or any(record[key] for key in MAR_FIELDS - {'mar_item_ids'})
            ):
                raise ValidationError(_('Material approval details belong to a material submittal.'))

    def _check_mar_printable(self):
        self.ensure_one()
        self.check_access('read')
        if not self.env.user.has_group('base.group_user'):
            raise AccessError(_('Internal access is required to print this construction form.'))
        if self.document_kind != 'submittal' and (self.state != 'draft' or self.document_revision_id):
            raise UserError(_('Select a material approval request.'))

    def action_print_mar(self):
        self._check_mar_printable()
        return self.env.ref('jakh_portal.action_print_mar').report_action(self)

    def _mar_pdf_name(self):
        self.ensure_one()
        return (self.name or 'MAR').replace('/', '_').replace('\\', '_')

    def action_resubmit(self):
        action = super().action_resubmit()
        if self.document_kind == 'submittal':
            follow = self.browse(action['res_id'])
            values = {name: self[name] for name in MAR_FIELDS - {'mar_item_ids', 'mar_drawing_ids', 'mar_location_id'}}
            follow.write({
                **values, 'mar_location_id': self.mar_location_id.id,
                'mar_drawing_ids': [Command.set(self.mar_drawing_ids.ids)],
                'mar_item_ids': [Command.create(item) for item in self.mar_item_ids.copy_data()],
            })
        return action


class MaterialItem(models.Model):
    _name = 'jakh.mar.item'
    _description = 'Material proposed for approval'
    _order = 'id'

    submittal_id = fields.Many2one('jakh.submittal', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='submittal_id.company_id', store=True)
    project_id = fields.Many2one(related='submittal_id.project_id', store=True)
    description = fields.Char(required=True)
    manufacturer = fields.Char()
    model_reference = fields.Char(string='Brand / model')
    supplier = fields.Char()
    origin = fields.Char(string='Country of origin')
    standard = fields.Char(string='Standard / specification clause')
    deviation = fields.Text(string='Deviation / substitution')
    evidence_reference = fields.Char(string='Evidence reference', help='File name, certificate number or sample ID in the controlled revision.')

    @api.model_create_multi
    def create(self, vals_list):
        parents = creation_parents(self, vals_list, 'submittal_id', 'jakh.submittal')
        parents._check_mar_editable()
        return super().create(vals_list)

    def write(self, values):
        self.check_access('write')
        if 'submittal_id' in values:
            raise AccessError(_('Material items cannot move between approvals.'))
        self.submittal_id.check_access('write')
        self.submittal_id._check_mar_editable()
        return super().write(values)

    def unlink(self):
        self.check_access('unlink')
        self.submittal_id.check_access('write')
        self.submittal_id._check_mar_editable()
        return super().unlink()


class AssuranceCase(models.Model):
    _inherit = 'jakh.assurance.case'

    work_request = fields.Boolean(string='General work inspection', index=True,
        help='Use for work such as reinforcement or formwork that has no linked material installation.')
    inspection_appointment = fields.Datetime(string='Requested inspection time')
    inspection_activity = fields.Char(string='Work activity')
    inspection_test_reference = fields.Char(string='Test / certificate reference')
    inspection_contract_reference = fields.Char(string='Contract reference')
    inspection_drawing_ids = fields.Many2many('jakh.document.revision', 'jakh_inspection_drawing_rel', string='Drawing revisions',
        domain="[('project_id', '=', project_id), ('document_id.kind', '=', 'drawing')]")
    inspection_itp_id = fields.Many2one('jakh.document.revision', string='Inspection and test plan',
        domain="[('project_id', '=', project_id), ('document_id.kind', '=', 'itp')]")
    inspection_method_id = fields.Many2one('jakh.document.revision', string='Method statement',
        domain="[('project_id', '=', project_id), ('document_id.kind', '=', 'method')]")
    inspection_checkpoint_ids = fields.One2many('jakh.inspection.checkpoint', 'case_id', string='Inspection checklist', copy=False)
    mir_delivery_note = fields.Char(string='Supplier delivery note')
    mir_companion_ids = fields.Many2many('jakh.assurance.case', 'jakh_mir_companion_rel', 'case_id', 'companion_id',
        string='Other inspected lots on this delivery', copy=False,
        help='Each lot keeps its own decision and stock release. Select other inspections from the same receipt for the PDF.')

    def write(self, values):
        if INSPECTION_FIELDS.intersection(values):
            self.check_access('write')
            self._check_inspection_form_editable()
            if 'work_request' in values and any(row.state != 'draft' for row in self):
                raise UserError(_('Inspection type is fixed on submission.'))
        return super().write(values)

    def _check_inspection_form_editable(self):
        lock_records(self, touch=True)
        if any(row.portal_inspection_requested_at or row.state in ('closed', 'cancelled') for row in self):
            raise UserError(_('Sent or closed inspection details are retained. Use a new inspection for changes.'))

    @api.constrains('kind', 'project_id', 'material_result', 'material_receipt_line_id', 'material_installation_id', *sorted(INSPECTION_FIELDS))
    def _check_inspection_form_sources(self):
        for record in self:
            if record.work_request and (record.kind != 'inspection' or record.material_result
                                        or record.material_receipt_line_id or record.material_installation_id):
                raise ValidationError(_('A general work inspection cannot also be a material receipt or installation inspection.'))
            checks = ((record.inspection_drawing_ids, 'drawing'), (record.inspection_itp_id, 'itp'),
                      (record.inspection_method_id, 'method'))
            for revisions, kind in checks:
                check_project_sources(record, revisions)
                if any(revision.document_id.kind != kind for revision in revisions):
                    raise ValidationError(_('Select revisions of the required document type.'))
            if record.mir_companion_ids:
                record._check_mir_companions()

    def _check_mir_companions(self):
        self.ensure_one()
        receipt = self.material_receipt_line_id
        companions = self.mir_companion_ids
        companions.check_access('read')
        if not receipt.picking_id or len((self | companions).mapped('material_receipt_line_id')) != len(companions) + 1 or any(
            row.kind != 'inspection' or row.project_id != self.project_id
            or row.material_receipt_line_id.picking_id != receipt.picking_id for row in companions
        ):
            raise ValidationError(_('Select one inspection per distinct lot or serial on the same project receipt.'))

    def action_submit(self):
        self.ensure_one()
        if self.work_request and not (self.inspection_activity and self.location_id and self.inspection_itp_id
                                      and self.inspection_appointment and self.inspection_checkpoint_ids):
            raise UserError(_('Enter the activity, location, inspection time, ITP and checklist before submitting a work inspection.'))
        return super().action_submit()

    def _check_inspection_printable(self, form):
        self.ensure_one()
        self.check_access('read')
        if not self.env.user.has_group('base.group_user'):
            raise AccessError(_('Internal access is required to print this construction form.'))
        if self.kind != 'inspection' or (form == 'mir' and not self.material_receipt_line_id) or (
            form == 'wir' and not (self.work_request or self.material_installation_id)
        ):
            raise UserError(_('Select an inspection of the matching form type.'))

    def action_print_mir(self):
        self._check_inspection_printable('mir')
        return self.env.ref('jakh_portal.action_print_mir').report_action(self)

    def action_print_wir(self):
        self._check_inspection_printable('wir')
        return self.env.ref('jakh_portal.action_print_wir').report_action(self)

    def _inspection_request_number(self, form):
        self.ensure_one()
        prefix = form.upper()
        if self.name and re.fullmatch(rf'{prefix}-[0-9]+(?:-[A-Z0-9]+)*', self.name, re.IGNORECASE):
            return self.name
        return f'{prefix}-{self.id}'

    def _mir_pdf_rows(self):
        self._check_inspection_printable('mir')
        if self.mir_companion_ids:
            self._check_mir_companions()
        return [case._mir_pdf_receipt() for case in self | self.mir_companion_ids]

    def _mir_pdf_receipt(self):
        self._check_inspection_printable('mir')
        receipt = self.material_receipt_line_id
        # Quality can read the inspected movement, but not the procurement
        # transfer. Only publish these delivery identifiers after scope checks.
        receipt.check_access('read')
        receipt_facts = receipt.sudo()
        order = receipt_facts.move_id.purchase_line_id.order_id
        request = order.jakh_request_id
        if (receipt.company_id != self.company_id or request.project_id.id != self.project_id.id
                or request.wbs_id.id != self.wbs_id.id):
            raise AccessError(_('The receipt does not belong to this inspection project and work package.'))
        picking = receipt_facts.picking_id
        release = self.env['jakh.material.batch.release'].search([('receipt_line_id', '=', receipt.id)])
        released = release.state == 'released' and release.inspection_id == self
        rejected = self.state == 'closed' and self.material_result == 'rejected'
        return {
            'case': self, 'receipt': receipt, 'release': release,
            'lot': receipt_facts.lot_id.name, 'storage': receipt_facts.location_dest_id.display_name,
            'receipt_reference': picking.name, 'supplier': picking.partner_id.name, 'purchase_order': order.name,
            'accepted': receipt.quantity if self.state == 'closed' and self.material_result == 'accepted' else 0,
            'rejected': receipt.quantity if rejected else 0,
            'held': 0 if released or rejected else receipt.quantity,
        }


class InspectionCheckpoint(models.Model):
    _name = 'jakh.inspection.checkpoint'
    _description = 'Inspection checklist item'
    _order = 'id'

    case_id = fields.Many2one('jakh.assurance.case', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='case_id.company_id', store=True)
    project_id = fields.Many2one(related='case_id.project_id', store=True)
    criterion = fields.Char(required=True, string='Check / acceptance criterion')
    measured = fields.Char(string='Measurement / observation')
    hold_point = fields.Boolean()
    result = fields.Selection([('pending', 'Pending'), ('pass', 'Pass'), ('fail', 'Fail'), ('na', 'Not applicable')],
                              required=True, default='pending')
    note = fields.Char(string='Remarks')

    @api.model_create_multi
    def create(self, vals_list):
        parents = creation_parents(self, vals_list, 'case_id', 'jakh.assurance.case')
        parents._check_inspection_form_editable()
        return super().create(vals_list)

    def write(self, values):
        self.check_access('write')
        if 'case_id' in values:
            raise AccessError(_('Checklist items cannot move between inspections.'))
        self.case_id.check_access('write')
        self.case_id._check_inspection_form_editable()
        return super().write(values)

    def unlink(self):
        self.check_access('unlink')
        self.case_id.check_access('write')
        self.case_id._check_inspection_form_editable()
        return super().unlink()


class IrActionsReport(models.Model):
    _inherit = 'ir.actions.report'

    @api.model
    def _jakh_governed_reports(self):
        return super()._jakh_governed_reports().union(REPORTS.values())
