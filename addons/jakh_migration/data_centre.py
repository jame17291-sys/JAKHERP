"""Initial setup adapter; no replacement import logic or privileged ORM path."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.binary import BinaryBytes
from .implementation import SHEETS
from odoo.addons.jakh_core.models.data_centre import DataImportJob as BaseDataImportJob


def retain_setup_history(records):
    if records:
        raise UserError(records.env._('Keep the implementation module while setup import history exists.'))


class DataCentre(models.AbstractModel):
    _inherit = 'jakh.data.centre'

    def _additional_entries(self):
        entries = super()._additional_entries()
        if self.env.user.has_group('jakh_core.group_manager'):
            entries.append({'key': 'setup', 'engine': 'setup', 'title': self.env._('Initial setup workbook'),
                'mode': 'ready', 'models': [row[4] for row in SHEETS if row[4] in self.env],
                'area': self.env._('Initial setup'), 'can_import': True, 'dependencies': [],
                'identity': self.env._('Use stable codes and exact project names. Review matches before importing.'),
                'detail': self.env._('Users, partners, products, projects, budgets, people, equipment and counted opening stock. Choose one dataset or the complete setup workbook.')})
        specialists = [
            ('crm', 'jakh_migration.action_crm_import', 'crm.lead', self.env._('Reviewed CRM migration')),
            ('boq', 'jakh_estimate.action_boq_intake', 'jakh.boq.import.batch', self.env._('Reviewed BOQ intake')),
            ('schedule', 'jakh_operations.action_schedule_imports', 'jakh.schedule.import', self.env._('Schedule import: P6 / MS Project')),
            ('mapping', 'jakh_operations.action_integration_bindings', 'jakh.integration.binding', self.env._('P6 / Jisr source mappings')),
        ]
        for key, xmlid, model, title in specialists:
            action = self.env.ref(xmlid, False)
            if action and action.id in self._visible_actions().ids and model in self.env and self.env[model].has_access('read') and self.env[model].has_access('create'):
                entries.append({'key': key, 'engine': 'specialist', 'title': title, 'action': xmlid,
                    'mode': 'specialist', 'models': [model], 'area': self.env._('Specialist imports'), 'can_import': False,
                    'dependencies': [], 'identity': '', 'detail': self.env._('Open the existing reviewed importer. Its mapping, source review and approval steps remain required.')})
        return entries


class DataImportJob(models.Model):
    _inherit = 'jakh.data.import.job'
    engine = fields.Selection(selection_add=[('setup', 'Initial setup workbook')], ondelete={'setup': retain_setup_history})
    setup_sheet = fields.Selection([('all', 'Complete setup workbook')] + [(row[0], row[1]) for row in SHEETS],
                                   default='all', string='Setup dataset')

    @api.depends('engine', 'group_key', 'company_id')
    def _compute_can_import(self):
        super()._compute_can_import()
        for row in self.filtered(lambda r: r.engine == 'setup'):
            row.can_import = self.env.user.has_group('jakh_core.group_manager')

    def write(self, vals):
        if 'setup_sheet' in vals and self.filtered(lambda r: r.state != 'draft'):
            # Route through the base invalidation path, never preserve a different preview.
            vals = dict(vals, group_key=False)
        return super().write(vals)

    @api.onchange('setup_sheet')
    def _onchange_setup_sheet(self):
        self._onchange_inputs()

    def _digest(self):
        return super()._digest() + ':' + (self.setup_sheet or 'all')

    def _engine_record(self):
        if self.engine != 'setup':
            return super()._engine_record()
        self._guard()
        if not self.env.user.has_group('jakh_core.group_manager'):
            raise AccessError(self.env._('Initial setup requires the construction director role.'))
        return self.env['jakh.implementation.import'].with_context(allowed_company_ids=[self.company_id.id],
            jakh_setup_sheet=self.setup_sheet or 'all', jakh_data_centre_job=True).with_company(self.company_id).create({
                'company_id': self.company_id.id, 'include_existing': self.include_existing,
                'upload': BinaryBytes(self.upload.content) if self.upload else False, 'filename': self.filename})

    def action_download(self):
        if self.engine != 'setup':
            return super().action_download()
        self.ensure_one()
        return self._engine_record().action_download_template()

    def _execute(self, engine, commit):
        if self.engine != 'setup':
            return super()._execute(engine, commit)
        summary, errors = engine._run(commit=commit)
        return summary, errors, [], engine._report(summary, errors), engine.issues or []

    @api.model
    def _record_setup_result(self, transfer, summary, result):
        self.env['jakh.data.centre']._require_internal()
        row = super(BaseDataImportJob, self).create({'name': transfer.name, 'company_id': transfer.company_id.id,
            'engine': 'setup', 'setup_sheet': 'all', 'state': 'done', 'summary': summary, 'result': result,
            'source': 'Implementation workbook', 'completed_at': fields.Datetime.now()})
        row._guard()
        return row
