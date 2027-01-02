"""Designation workspaces: each access preset can narrow the menus its users see.

Presentation only. Hiding a menu removes clutter, never access: record rules and
the action's model access still decide what a user may open. Administrators
always see every menu. Presets nobody customised follow the reviewed defaults
below, resolved when menus load, so menus added by later modules join their
workspace without a data migration.
"""
from odoo import Command, api, fields, models

from .foundation import FINANCE_ONLY_MARGIN_ACTIONS, FINANCE_ONLY_MARGIN_MENUS

# Shown in every workspace: home, approvals, messages, own tasks and employee self-service.
# Project exceptions moved from Reports to My Work (31 October 2026); their own groups still
# decide who sees them. My Dashboard (the board module, once the base image carries it) is for
# everyone, so it shows in Reports > Saved Dashboards even where the workspace has no Reports.
ESSENTIAL_MENUS = (
    'jakh_core.menu_dashboard', 'jakh_core.menu_activities', 'jakh_core.menu_my_activities', 'jakh_core.menu_guides',
    'jakh_core.menu_approval_delegations', 'mail.menu_root_discuss', 'calendar.mail_menu_calendar',
    'project_todo.menu_todo_todos', 'hr_holidays.menu_hr_holidays_root', 'hr_attendance.menu_hr_attendance_root',
    'hr_expense.menu_hr_expense_root', 'jakh_resources.menu_my_training', 'jakh_resources.menu_my_payslips',
    'jakh_operations.menu_project_threshold_alerts', 'board.menu_board_my_dash', 'jakh_operations.menu_report_inbox',
)
# JAKH areas whose root opens a landing page: shown only when one of their sections is.
AREA_ROOTS = (
    'jakh_core.menu_area_sales', 'jakh_core.menu_area_people', 'jakh_core.menu_area_productivity',
    'jakh_core.menu_area_projects', 'jakh_core.menu_area_procurement', 'jakh_core.menu_area_stores', 'jakh_core.menu_reports', 'jakh_core.menu_administration', 'jakh_core.menu_assurance', 'jakh_estimate.menu_estimates',
    'jakh_operations.menu_area_commercial', 'jakh_operations.menu_area_subcontracts', 'jakh_operations.menu_area_plant',
    'jakh_designer.menu_area_studio', 'jakh_portal.menu_area_contract_administration', 'mrp.menu_mrp_root',
)
REPORTS = 'jakh_core.menu_reports'
# Each area's Analysis sub-menu (31 October 2026): pivots and graphs over that area's documents.
PROJECTS_ANALYSIS = 'jakh_operations.menu_projects_analysis'
COMMERCIAL_ANALYSIS = 'jakh_operations.menu_commercial_analysis'
PROCUREMENT_ANALYSIS = 'jakh_operations.menu_procurement_analysis'
STORES_ANALYSIS = 'jakh_operations.menu_stores_analysis'
PLANT_ANALYSIS = 'jakh_operations.menu_plant_analysis'
SUBCONTRACTS_ANALYSIS = 'jakh_operations.menu_subcontracts_analysis'
SITE_ANALYSIS = 'jakh_assurance.menu_site_analysis'
# Plant & Equipment › Register (31 October 2026, plan E1): where each machine is. Project managers and
# planners see only machines on their projects there; Directors and project managers keep Site resources,
# their way to the plant register and labour crews (critique 5).
WHERE_IS = 'jakh_resources.menu_equipment_whereabouts'
# Plant & Equipment › Set-up › Internal rate cards (31 October 2026, plan E2): Finance keeps them, project
# managers read them (decision 4); the plant team sees quantities only and never the rates (decision 2).
RATE_CARDS = 'jakh_resources.menu_equipment_rates'
# Plant & Equipment › Hire charges (31 October 2026, plan E3): internal hire charges month by month, which the plant
# team prepares (quantities only) and Finance accepts, and the plant hours site diaries record, whose idle
# causes the plant team or the project manager confirms.
HIRE_CHARGES = 'jakh_resources.menu_resource_charges'
DIARY_PLANT_HOURS = 'jakh_resources.menu_diary_plant_hours'
# Plant & Equipment › Requests › Transfers between sites, and Register › Returnable items on site and Lost or
# damaged items (31 October 2026, plan E5): the plant team and project managers move machines and items between
# sites and record losses, which Finance approves; storekeepers and inventory managers see what is on loan;
# Finance posts the monthly write-down of returnable stock (Hire charges › Write-down of returnable items).
TRANSFERS = 'jakh_resources.menu_equipment_transfers'
RETURNABLES_ON_SITE = 'jakh_resources.menu_returnables_on_site'
WRITE_OFFS = 'jakh_resources.menu_returnable_writeoffs'
WRITE_DOWNS = 'jakh_resources.menu_returnable_writedowns'
# Plant & Equipment › Requests › Equipment and tool requests (1 November 2026, plan E4): site and technical engineers,
# project managers and Directors raise them, the plant team sources machines and stores source tools and items, and
# planners follow them (critique 18: the site engineer's workspace gains the menu).
EQUIPMENT_REQUESTS = 'jakh_resources.menu_equipment_requests'
# Everybody may report a broken machine; the people on site need the menu for it.
REPAIR_REQUESTS = 'maintenance.menu_m_request_form'
# Plant & Equipment › Requests › Hire-ins (1 November 2026, plan E6): the plant team puts hired units on and off hire,
# project managers follow their projects' hires and extend them, procurement and project accountants check the
# supplier's bills against the days on hire, and planners see what is hired.
HIRE_INS = 'jakh_resources.menu_hire_orders'
# Projects & Budgets › Mobilisation (1 November 2026, plan M3): project managers and planners prepare mobilisation plans
# from templates, Finance reviews the larger ones and reads them with commercial managers, the plant team sees what
# sites will need, and Quality / HSE gives the evidence of the HSE plan, induction and fire-safety tasks.
MOBILISATION = 'jakh_workflow.menu_mobilisation'
# Mobilisation reports (1 November 2026, plan M6): Mobilisation status, Mobilisation assets by source and cost and Demobilisation
# returns, off-hire and write-offs sit in Mobilisation; stores reach the returns there too. Preliminaries recovery is a cost
# report (Reports › Project cost & forecast), which quantity surveyors read without the Reports area. Advance recovery and
# guarantee balance (plan M5) sits in Commercial › Analysis.
DEMOBILISATION_RETURNS = 'jakh_workflow.menu_demobilisation_returns'
PRELIMS_RECOVERY = 'jakh_operations.menu_prelims_recovery'
# Plant & Equipment › Analysis (1 November 2026, plan E7): plant managers, project managers and planners reach the whole
# folder. Project accountants (Finance) read utilisation and idle, recovery against ownership cost, cost by machine and the
# recharge and transfer log; storekeepers and inventory managers the custody of tools and returnable items. Fuel issued to
# plant sits under Inventory › Operations, which the stores workspaces show.
PLANT_UTILISATION = 'jakh_resources.menu_plant_utilisation'
PLANT_RECOVERY = 'jakh_resources.menu_plant_recovery'
PLANT_COST_BY_MACHINE = 'jakh_resources.menu_plant_cost_by_machine'
RECHARGE_LOG = 'jakh_resources.menu_plant_recharge_log'
CUSTODY = 'jakh_resources.menu_plant_custody'
# Reports that left the Reports area on 31 October 2026, and the screens that replaced its removed
# duplicates (Variation register, Quality / HSE Reporting, Posted Ledger). Every designation that
# lists Reports also lists where these are now, which tests check, and an upgrade adds them to
# customised workspaces that listed Reports (_jakh_keep_moved_reports).
REPORTS_MOVED_OUT = (
    'jakh_operations.menu_forecasts', 'jakh_operations.menu_cash_forecasts', 'jakh_operations.menu_budget_lines',
    'jakh_operations.menu_financial_report', 'jakh_operations.menu_cashflow_policies',
    'jakh_operations.menu_variations', 'jakh_assurance.menu_case_analysis', 'jakh_assurance.menu_document_reports',
    'account.menu_action_move_journal_line_form',
)
_PROCUREMENT = ('jakh_operations.menu_purchase_requests', 'jakh_operations.menu_quality_rejections_stores', 'purchase.menu_purchase_root',
                'jakh_operations.menu_material_batches', 'jakh_operations.menu_material_requests', 'jakh_operations.menu_material_returns',
                'jakh_operations.menu_project_stock', 'jakh_operations.menu_project_stock_releases',
                'jakh_operations.menu_subcontract_agreements', 'jakh_operations.menu_subcontract_amendments', 'jakh_operations.menu_ses', 'jakh_operations.menu_landed_costs', 'contacts.menu_contacts',
                'jakh_portal.supplier_submission_menu', 'jakh_operations.menu_material_plans',
                'jakh_operations.menu_procurement_dashboard', PROCUREMENT_ANALYSIS, HIRE_INS)
# Contract administration (jakh_portal): the registers shared with the Engineer and the Employer.
_LETTERS = ('jakh_portal.menu_project_correspondence', 'jakh_portal.menu_project_transmittals', 'jakh_portal.menu_project_samples')
_CONTRACT_ADMIN = ('jakh_portal.menu_rfis', 'jakh_portal.menu_submittals', 'jakh_portal.menu_ball_in_court') + _LETTERS
NOTICE_CLAUSES = 'jakh_assistant.menu_notice_clauses'
# People & HR (29 December 2026): HR managers prepare and approve pay, Finance posts it and spreads it to the projects. The
# screens arrived one by one without joining a workspace, so only a Director found them. Their own groups still decide.
_PAY = ('jakh_resources.menu_payroll', 'jakh_resources.menu_payroll_provision', 'jakh_resources.menu_final_settlement',
        'jakh_resources.menu_wps_company', 'jakh_resources.menu_wps_exclusion', 'jakh_resources.menu_payroll_labour_report',
        'jakh_resources.menu_labour_trueup', 'jakh_resources.menu_labour_trueup_line', 'jakh_resources.menu_housing_root')
_ATTENDANCE_CARE = ('jakh_resources.menu_attendance_booking', 'jakh_resources.menu_midday_flag')
_PEOPLE_CARE = _ATTENDANCE_CARE + (
    'hr_recruitment.menu_hr_recruitment_root', 'jakh_resources.menu_employee_review', 'jakh_resources.menu_probation_due',
    'jakh_resources.menu_health_insurance', 'jakh_resources.menu_document_renewal_root', 'jakh_resources.menu_emiratisation_check',
    'jakh_resources.menu_emiratisation_year', 'jakh_resources.menu_workforce_localization')
_STORES = ('stock.menu_stock_root', 'jakh_operations.menu_site_receipts', 'jakh_operations.menu_material_batches',
           'jakh_operations.menu_material_requests', 'jakh_operations.menu_material_returns', 'jakh_operations.menu_material_use',
           'jakh_operations.menu_project_stock', 'jakh_operations.menu_project_stock_releases',
           'jakh_operations.menu_quality_checks_stores', 'jakh_operations.menu_quality_rejections_stores', 'jakh_operations.menu_quality_recoveries', STORES_ANALYSIS)

# Manufacturing (jakh_manufacturing, 29 December 2026): the production manager keeps the whole area. Inspectors reach what
# they check and decide, the technical office the designs and the limits, stores what moves, and planners the load.
_WORKSHOP = 'jakh_manufacturing.menu_'
WORKSHOP_MENUS = {code: tuple(_WORKSHOP + name for name in names.split()) for code, names in {
    'quality_hse': 'workshop_checks first_pass reworks concessions relabels notices scraps waste tools curing curing_tests curing_plans custodies',
    'technical_engineer': 'designs releases revisions concessions curing_plans curing_tests',
    'project_manager': 'releases revisions concessions reworks transfers notices curing custodies',
    'site_engineer': 'releases revisions curing_tests',
    'planner': 'releases board material_plan capacity curing stoppages',
    'storekeeper': 'material_plan offcuts custodies transfers relabels parts tools cuttings waste',
    'inventory_manager': 'material_plan offcuts custodies transfers relabels parts tools cuttings waste scraps notices',
    'procurement': 'material_plan custodies notices', 'purchase_manager': 'material_plan custodies notices',
    'project_accountant': 'costs losses adjustments reversals transfers scraps',
}.items()}

# Steelwork (jakh_steel, 2 January 2027): each designation gets the screens of its own step, from the drawing office to the site.
_STEEL = 'jakh_steel.menu_'
STEEL_MENUS = {code: tuple(_STEEL + name for name in names.split()) for code, names in {
    'technical_engineer': 'lists marks pieces machine_files sections model',
    'quality_hse': 'pieces certificates model',
    'project_manager': 'scan lists pieces loads model',
    'site_engineer': 'pieces loads model',
    'planner': 'lists pieces loads model',
    'storekeeper': 'scan pieces loads certificates', 'inventory_manager': 'scan pieces loads certificates sections',
    'procurement': 'certificates', 'purchase_manager': 'certificates',
}.items()}

WORKSHOP_SECTIONS = tuple(_WORKSHOP + name for name in (
    'orders workshop quality curing_tools scrap cost_section board material_plan capacity designs cuttings relabels').split())

# A relocated register keeps the visible scope of an existing workspace. Resolve
# successors at menu-load time so customer selections are neither rewritten nor
# widened to an entire new area. Normal menu groups, ACLs and record rules apply.
WORKFLOW_MENU_SUCCESSORS = {
    'jakh_core.menu_assurance': ('jakh_assurance.menu_documents',),
    'jakh_assurance.menu_cases': ('jakh_assurance.menu_quality_control', 'jakh_assurance.menu_hse'),
    'jakh_core.menu_area_stores': ('jakh_operations.menu_material_installations',),
    'jakh_portal.menu_area_contract_administration': (
        'jakh_portal.supplier_submission_menu', 'jakh_portal.supplier_remittance_menu'),
    # A user selecting All submittals also needs the controlled files it sends.
    'jakh_portal.menu_submittals': ('jakh_assurance.menu_documents',),
    # Fabrication left Projects for its own area (1 January 2027): its sections, without the standard production screens.
    'jakh_core.menu_area_projects': WORKSHOP_SECTIONS,
    'jakh_manufacturing.menu_workshop': WORKSHOP_SECTIONS,
}


# Reviewed default workspace per designation code (a menu brings its sub-menus). Designations not
# listed (director, CFO, accountant, auditor) keep every menu their rights
# allow. Menus of modules that are not installed are skipped. List only menus the designation's
# own rights open: AP/AR clerks hold no JAKH cost data and Inventory Managers do not purchase.
# Reports that left the Reports area on 31 October 2026 (REPORTS_MOVED_OUT) stay in reach: every
# designation that listed Reports also lists their new place, which tests check. Budget by cost
# type brings its parent, WBS & Budgets, which commercial and tendering managers may read.
DEFAULT_WORKSPACES = {
    # Quantity surveyors also read the cost reports the report catalogue names them for (C01 to C05,
    # building and location budgets C09): the Reports hub lists only what the workspace shows.
    'quantity_surveyor': ('jakh_estimate.menu_estimates', 'jakh_operations.menu_project_contracts', 'jakh_operations.menu_variations',
                          'jakh_operations.menu_change_events', 'jakh_operations.menu_claims',
                          'jakh_operations.menu_payment_certificates', 'jakh_portal.menu_applications',
                          'jakh_portal.menu_client_responses', 'jakh_operations.menu_project_control_report',
                          'jakh_operations.menu_cost_by_type', 'jakh_operations.menu_commitments_by_supplier',
                          'jakh_operations.menu_construction_reports', 'jakh_operations.menu_cost_snapshots',
                          'jakh_operations.menu_location_budgets', PRELIMS_RECOVERY, COMMERCIAL_ANALYSIS, NOTICE_CLAUSES) + _LETTERS,
    'site_engineer': ('jakh_operations.menu_purchase_requests', 'jakh_operations.menu_site_receipts',
                      'jakh_operations.menu_site_diaries', 'jakh_assurance.menu_snags', 'jakh_assurance.menu_cases',
                      'jakh_assurance.menu_documents', EQUIPMENT_REQUESTS, REPAIR_REQUESTS) + _CONTRACT_ADMIN,
    'technical_engineer': ('jakh_estimate.menu_estimates', 'jakh_core.menu_assurance', 'jakh_operations.menu_site_diaries',
                           'jakh_operations.menu_purchase_requests', EQUIPMENT_REQUESTS) + _CONTRACT_ADMIN,
    'storekeeper': _STORES + (RETURNABLES_ON_SITE, EQUIPMENT_REQUESTS, CUSTODY, DEMOBILISATION_RETURNS),
    'inventory_manager': _STORES + (RETURNABLES_ON_SITE, EQUIPMENT_REQUESTS, CUSTODY, DEMOBILISATION_RETURNS, SITE_ANALYSIS, REPORTS),
    'procurement': _PROCUREMENT,
    'purchase_manager': _PROCUREMENT + (SITE_ANALYSIS, REPORTS),
    'subcontractor_manager': ('jakh_operations.menu_subcontract_finance',
                              'jakh_operations.menu_subcontract_amendments', 'jakh_operations.menu_ses',
                              'jakh_operations.menu_service_reversals', 'jakh_operations.menu_project_contracts',
                              'jakh_portal.menu_applications', 'contacts.menu_contacts', SUBCONTRACTS_ANALYSIS),
    'commercial_manager': ('jakh_workflow.menu_project_onboarding', MOBILISATION, 'jakh_estimate.menu_estimates', 'jakh_operations.menu_project_contracts',
                           'jakh_operations.menu_variations', 'jakh_operations.menu_change_events', 'jakh_operations.menu_claims',
                           'jakh_operations.menu_payment_certificates', 'jakh_operations.menu_bank_guarantees',
                           'jakh_portal.menu_client_responses', 'jakh_portal.menu_project_parties',
                           'jakh_operations.menu_project_final_accounts', COMMERCIAL_ANALYSIS, 'jakh_operations.menu_budget_lines',
                           NOTICE_CLAUSES, SITE_ANALYSIS, REPORTS) + _LETTERS,
    'tendering_manager': ('jakh_workflow.menu_project_onboarding', 'crm.crm_menu_root', 'jakh_estimate.menu_estimates', 'sale.sale_menu_root',
                          'jakh_operations.menu_bank_guarantees', 'jakh_operations.menu_variations', 'jakh_operations.menu_budget_lines',
                          SITE_ANALYSIS, REPORTS),
    'estimator': ('jakh_workflow.menu_project_onboarding', 'crm.crm_menu_root', 'jakh_estimate.menu_estimates'),
    'project_manager': ('jakh_workflow.menu_project_onboarding', MOBILISATION, 'project.menu_main_pm', 'jakh_core.menu_wbs', 'jakh_operations.menu_schedule',
                        'jakh_operations.menu_project_contracts',
                        'jakh_operations.menu_variations', 'jakh_operations.menu_change_events', 'jakh_operations.menu_claims',
                        'jakh_operations.menu_payment_certificates', 'jakh_operations.menu_purchase_requests',
                        'jakh_operations.menu_material_batches', 'jakh_operations.menu_material_requests', 'jakh_operations.menu_material_returns',
                        'jakh_operations.menu_material_use', 'jakh_operations.menu_material_plans',
                        'jakh_operations.menu_project_stock', 'jakh_operations.menu_project_stock_releases',
                        'jakh_operations.menu_site_diaries', 'jakh_operations.menu_resource_assignments', 'jakh_operations.menu_actual_feeds',
                        'jakh_resources.menu_labour_charge', WHERE_IS, 'jakh_operations.menu_site_resources', RATE_CARDS,
                        HIRE_CHARGES, DIARY_PLANT_HOURS, TRANSFERS, RETURNABLES_ON_SITE, WRITE_OFFS, EQUIPMENT_REQUESTS, REPAIR_REQUESTS, HIRE_INS,
                        'jakh_operations.menu_schedule_progress', 'jakh_operations.menu_ses', 'jakh_portal.menu_applications', 'jakh_core.menu_assurance',
                        PROJECTS_ANALYSIS, COMMERCIAL_ANALYSIS, PROCUREMENT_ANALYSIS, STORES_ANALYSIS, PLANT_ANALYSIS,
                        SUBCONTRACTS_ANALYSIS, 'jakh_portal.menu_client_responses', 'jakh_portal.menu_project_parties',
                        NOTICE_CLAUSES) + _CONTRACT_ADMIN + (REPORTS,),
    'planner': ('project.menu_main_pm', MOBILISATION, 'jakh_core.menu_wbs', 'jakh_operations.menu_schedule', 'jakh_operations.menu_schedule_progress',
                'jakh_operations.menu_site_diaries', 'jakh_operations.menu_resource_assignments', WHERE_IS, DIARY_PLANT_HOURS,
                EQUIPMENT_REQUESTS, HIRE_INS, PROJECTS_ANALYSIS, PLANT_ANALYSIS, SITE_ANALYSIS, REPORTS),
    'quality_hse': ('jakh_resources.menu_training_root', 'jakh_core.menu_assurance', 'jakh_operations.menu_site_diaries', MOBILISATION, REPORTS) + _LETTERS,
    'document_controller': ('jakh_core.menu_assurance', 'jakh_portal.menu_client_responses',
                            'jakh_portal.menu_project_parties') + _CONTRACT_ADMIN + (REPORTS,),
    'project_accountant': ('account.menu_finance', 'jakh_operations.menu_payment_certificates',
                           'jakh_operations.menu_project_contracts', 'jakh_core.menu_wbs', 'jakh_operations.menu_actual_feeds',
                           'jakh_resources.menu_labour_charge', RATE_CARDS, HIRE_CHARGES, WRITE_OFFS, WRITE_DOWNS, HIRE_INS, MOBILISATION,
                           PLANT_UTILISATION, PLANT_RECOVERY, PLANT_COST_BY_MACHINE, RECHARGE_LOG,
                           'jakh_operations.menu_cost_allocations',
                           'jakh_operations.menu_landed_costs', 'jakh_operations.menu_variations', PROJECTS_ANALYSIS, COMMERCIAL_ANALYSIS,
                           'jakh_operations.menu_contract_cash_documents', 'jakh_operations.menu_subcontract_agreements',
                           # Payment terms, certificates, advances and retention, and corrections (owner, 1 January 2027).
                           'jakh_operations.menu_subcontract_finance', 'jakh_operations.menu_service_reversals',
                           SITE_ANALYSIS, REPORTS) + _PAY,
    'ap_clerk': ('account.menu_finance',),
    'ar_clerk': ('account.menu_finance',),
    'hr_manager': ('hr.menu_hr_root', 'hr_timesheet.timesheet_menu_root', 'jakh_resources.menu_training_root', SITE_ANALYSIS, REPORTS) + _PEOPLE_CARE + _PAY,
    'timekeeper': ('hr_timesheet.timesheet_menu_root',) + _ATTENDANCE_CARE,
    'plant_manager': ('maintenance.menu_maintenance_title', 'fleet.menu_root', 'jakh_operations.menu_resource_assignments',
                      WHERE_IS, 'jakh_operations.menu_plant_register', HIRE_CHARGES, DIARY_PLANT_HOURS, TRANSFERS,
                      RETURNABLES_ON_SITE, WRITE_OFFS, EQUIPMENT_REQUESTS, HIRE_INS, MOBILISATION, PLANT_ANALYSIS),
    'workshop_supervisor': ('maintenance.menu_maintenance_title',),
    'maintenance_technician': ('maintenance.menu_maintenance_title',),
    'fleet_coordinator': ('fleet.menu_root',),
}


for _code, _names in (*WORKSHOP_MENUS.items(), *STEEL_MENUS.items()):
    DEFAULT_WORKSPACES[_code] += _names

# Certified dashboards join the default workspaces; customised workspaces keep their owner's selection.
for _code, _dashboard in {
    'plant_manager': 'jakh_resources.menu_dashboard_d3',
    'procurement': 'jakh_operations.menu_dashboard_d4', 'purchase_manager': 'jakh_operations.menu_dashboard_d4',
    'inventory_manager': 'jakh_operations.menu_dashboard_d4', 'storekeeper': 'jakh_operations.menu_dashboard_d4',
    'quality_hse': 'jakh_operations.menu_dashboard_d6',
}.items():
    DEFAULT_WORKSPACES[_code] = DEFAULT_WORKSPACES.get(_code, ()) + (_dashboard,)


def _menus(env, xmlids):
    return env['ir.ui.menu'].sudo().union((menu for xmlid in xmlids if (menu := env.ref(xmlid, raise_if_not_found=False))))


class AccessPreset(models.Model):
    _inherit = 'jakh.access.preset'

    workspace_customized = fields.Boolean(
        string='Custom workspace',
        help='Off: the reviewed default workspace for this designation. On: the menus listed here; '
             'an empty custom list shows every menu the user\'s rights allow.')
    workspace_menu_ids = fields.Many2many(
        'ir.ui.menu', 'jakh_access_preset_workspace_menu_rel', 'preset_id', 'menu_id', string='Workspace menus',
        help='Menus this designation sees, with their sub-menus. Hiding a menu never removes access.')
    workspace_effective_ids = fields.Many2many(
        'ir.ui.menu', string='Menus shown', compute='_compute_workspace_effective_ids',
        help='Empty: every menu the user\'s rights allow. Dashboard, approvals, messages, tasks and '
             'self-service are always shown.')

    @api.depends('code', 'workspace_customized', 'workspace_menu_ids')
    def _compute_workspace_effective_ids(self):
        for preset in self:
            preset.workspace_effective_ids = preset._jakh_workspace_menus()

    def _jakh_workspace_menus(self):
        """The menus that define this designation's workspace; empty means every menu."""
        self.ensure_one()
        if self.workspace_customized:
            selected = self.sudo().workspace_menu_ids
        else:
            selected = _menus(self.env, DEFAULT_WORKSPACES.get(self.code, ()))
        # Empty remains the explicit full-workspace convention.
        if not selected:
            return selected
        original = selected
        for source, successors in WORKFLOW_MENU_SUCCESSORS.items():
            if _menus(self.env, (source,)) & original:
                selected |= _menus(self.env, successors)
        return selected

    @api.model
    def _jakh_keep_moved_reports(self):
        """Customised workspaces that list Reports also list where its moved reports went.

        Called by the jakh_operations upgrade to 20.0.6.2.0, once those menus exist. Presets that
        follow the reviewed default need nothing: DEFAULT_WORKSPACES already lists them.
        """
        reports = self.env.ref(REPORTS, raise_if_not_found=False)
        moved = _menus(self.env, REPORTS_MOVED_OUT)
        if not reports or not moved:
            return self.browse()
        presets = self.sudo().search([('workspace_customized', '=', True), ('workspace_menu_ids', 'in', reports.ids)])
        for preset in presets:
            missing = moved - preset.workspace_menu_ids
            if missing:
                preset.write({'workspace_menu_ids': [Command.link(menu.id) for menu in missing]})
        return presets

    @api.onchange('workspace_customized')
    def _onchange_workspace_customized(self):
        if self.workspace_customized and not self.workspace_menu_ids:
            self.workspace_menu_ids = _menus(self.env, DEFAULT_WORKSPACES.get(self.code, ()))

    def write(self, vals):
        result = super().write(vals)
        if {'workspace_customized', 'workspace_menu_ids'} & vals.keys():
            self.env.transaction.invalidate_ormcache()  # menus are cached per user
        return result


class Users(models.Model):
    _inherit = 'res.users'

    def _jakh_workspace_menus(self):
        """Workspace menus for this user, or None for the full menu (administrators, no designation)."""
        self.ensure_one()
        if not self._is_internal() or self._is_system():
            return None
        preset = self.sudo().jakh_access_preset_id
        return (preset and preset._jakh_workspace_menus()) or None


# Only replace known untranslated defaults. Preserve custom and upstream translations.
_ARABIC_MENU_DEFAULTS = {
    'account_payment.payment_provider_menu': ('Online payments', 'المدفوعات عبر الإنترنت'),
    'account.menu_action_account_cashflow_analysis': ('Cashflow analysis', 'تحليل التدفقات النقدية'),
    'hr_attendance.menu_hr_attendance_time_rules': ('Automatic rules', 'القواعد التلقائية'),
    'hr_attendance.menu_hr_attendance_work_entry_type': ('Time types', 'أنواع الوقت'),
    'hr_holidays_attendance.hr_leave_attendance_report': ('Time off ledger', 'سجل الإجازات'),
    'jakh_resources.menu_wps_company': ('Company WPS providers', 'مزودو نظام حماية الأجور للشركة'),
    'hr.menu_view_hr_contract_type': ('Employee types', 'أنواع الموظفين'),
    'hr.menu_config_working_times': ('Time management', 'إدارة الوقت'),
    'hr_work_entry.menu_hr_work_entry_type_view_employee': ('Time types', 'أنواع الوقت'),
    'hr_skills.menu_learnings_training_attendances': ('Training attendances', 'حضور التدريب'),
    'hr_expense.menu_hr_product': ('Expense products', 'منتجات المصروفات'),
    'hr_recruitment.menu_hr_talent_pools': ('By talent pools', 'حسب مجموعات المواهب'),
    'hr_recruitment.menu_hr_recruitment_contract_type': ('Employee types', 'أنواع الموظفين'),
    'hr_recruitment.menu_hr_job_tag_menu': ('Job tags', 'وسوم الوظائف'),
    'hr_holidays.menu_hr_holidays_time_rules': ('Automatic rules', 'القواعد التلقائية'),
    'hr_holidays.hr_holidays_public_time_off_menu_configuration': ('Company holidays', 'عطلات الشركة'),
    'hr_holidays.hr_holidays_status_menu_configuration': ('Time types', 'أنواع الوقت'),
    'hr_holidays.menu_hr_holidays_my_leaves': ('My time', 'وقتي'),
    'hr_holidays.hr_leave_menu_new_request': ('Days off', 'أيام الإجازة'),
    'hr_holidays.menu_open_allocation': ('Requests', 'الطلبات'),
    'fleet.fleet_vehicle_contract_types_menu': ('Contract types', 'أنواع العقود'),
    'calendar.menu_calendar_calendars': ('Calendars', 'التقويمات'),
    'hr_calendar.menu_hr_homeworking_location_menu': ('Work locations', 'مواقع العمل'),
    'contacts.menu_res_city': ('Cities', 'المدن'),
    'mail.menu_discuss_category': ('Categories', 'الفئات'),
    'sale_project_margin.analytic_projected_margins_menu_project': ('Forecast margins', 'هوامش الربح المتوقعة'),
    'sale_project.analytic_margins_menu_project': ('Margins', 'هوامش الربح'),
    'sale.payment_provider_menu': ('Payments', 'المدفوعات'),
    'sale_management.sale_order_template_menu': ('Templates', 'القوالب'),
    'sale.sales_team_config': ('Teams', 'الفرق'),
    'spreadsheet_dashboard.spreadsheet_dashboard_group_menu_configuration_sections': ('Sections', 'الأقسام'),
    'spreadsheet_dashboard.spreadsheet_dashboard_share_menu_configuration_share_links': ('Share links', 'روابط المشاركة'),
    'stock.menu_valuation': ('Stock by location', 'المخزون حسب المكان'),
    'stock.stock_picking_batch_menu': ('Batch transfers', 'عمليات النقل المجمّعة'),
    'stock.menu_stock_jobs': ('Jobs', 'المهام'),
    'sale.menu_service_material': ('Services & material', 'الخدمات والمواد'),
    'account.menu_action_rounding_form_view': ('Rounding methods', 'طرق التقريب'),
    'base.menu_action_res_groups_privilege': ('Scopes', 'النطاقات'),
    'base.menu_action_user_session': ('User sessions', 'جلسات المستخدمين'),
    'base.menu_ir_action_report': ('Report actions', 'إجراءات التقارير'),
    'base.menu_view_base_module_upgrade': ('Apply schedule upgrades', 'تطبيق الترقيات المجدولة'),
    'hr_recruitment.menu_hr_recruitment_utm_campaigns': ('Campaigns', 'الحملات'),
    'iap.iap_account_menu': ('In-app purchase accounts', 'حسابات الشراء داخل التطبيق'),
    'mail.ir_ui_view_menu_usage_mail_post': ('System notifications', 'إشعارات النظام'),
    'sale.menu_sale_marketplaces': ('Marketplaces', 'منصات البيع'),
    'spreadsheet_dashboard.spreadsheet_dashboard_menu_configuration_global_filters': ('User-defined dashboard filters', 'مرشحات لوحات المعلومات المحفوظة'),
    'stock_account.valuation_adjustments_menu': ('Valuation adjustments', 'تعديلات التقييم'),
    'account.menu_finance': ('الفوترة', 'المالية والمحاسبة'),
}

# The same for the title of a window, which the address line and the search show.
_ARABIC_WINDOW_DEFAULTS = {
    'account.action_account_cashflow_analysis': ('Cashflow analysis', 'تحليل التدفقات النقدية'),
    'account.rounding_list_action': ('Rounding methods', 'طرق التقريب'),
    'base.action_res_groups_privilege': ('Scopes', 'النطاقات'),
    'base.action_user_session': ('User sessions', 'جلسات المستخدمين'),
    'base.action_view_base_module_upgrade': ('Apply schedule upgrades', 'تطبيق الترقيات المجدولة'),
    'base.ir_action_report': ('Report actions', 'إجراءات التقارير'),
    'calendar.action_calendar_calendar': ('Calendars', 'التقويمات'),
    'fleet.fleet_vehicle_contract_types_action': ('Contract types', 'أنواع العقود'),
    'hr.hr_contract_type_action': ('Employee types', 'أنواع الموظفين'),
    'hr_expense.hr_expense_product': ('Expense products', 'منتجات المصروفات'),
    'hr_holidays.action_hr_leave_employee_report': ('Time off per employee analysis', 'تحليل الإجازات حسب الموظف'),
    'hr_holidays.open_view_public_holiday': ('Company holidays', 'عطلات الشركة'),
    'hr_holidays.open_view_work_entry_type': ('Time types', 'أنواع الوقت'),
    'hr_holidays_attendance.hr_leave_attendance_report_action': ('Time off ledger', 'سجل الإجازات'),
    'hr_recruitment.hr_job_tag_action': ('Job tags', 'وسوم الوظائف'),
    'hr_skills.hr_resume_lines_training_action': ('Training attendances', 'حضور التدريب'),
    'hr_skills.hr_resume_type_action': ('Resume sections', 'أقسام السيرة الذاتية'),
    'hr_work_entry.hr_time_rule_action': ('Time rules', 'قواعد الوقت'),
    'hr_work_entry.hr_work_entry_type_action': ('Time types', 'أنواع الوقت'),
    'iap.iap_account_action': ('In-app purchase accounts', 'حسابات الشراء داخل التطبيق'),
    'mail.discuss_category_settings_action': ('Categories', 'الفئات'),
    'mail.ir_ui_view_action_usage_mail_post': ('System notifications', 'إشعارات النظام'),
    'sale.action_service_material': ('Services & material', 'الخدمات والمواد'),
    'sale_management.sale_order_template_action': ('Templates', 'القوالب'),
    'sale_margin.action_order_report_projected_margins': ('Forecast margins', 'هوامش الربح المتوقعة'),
    'sale_project.action_analytic_reporting_inherit_sale_project': ('Margins', 'هوامش الربح'),
    'spreadsheet_dashboard.actions_spreadsheet_dashboard_favorite_filters_view': ('User-defined dashboard filters', 'مرشحات لوحات المعلومات المحفوظة'),
    'spreadsheet_dashboard.spreadsheet_dashboard_group_action_configuration_sections': ('Sections', 'الأقسام'),
    'spreadsheet_dashboard.spreadsheet_dashboard_share_action_configuration_share_links': ('Share links', 'روابط المشاركة'),
    'stock.stock_picking_batch_action': ('Batch transfers', 'عمليات النقل المجمّعة'),
    'stock_account.product_value_list_action': ('Valuation adjustments', 'تعديلات التقييم'),
}


class WindowAction(models.Model):
    _inherit = 'ir.actions.act_window'

    def _get_action_dict(self):
        result = super()._get_action_dict()
        if self.env.lang == 'ar_001':
            default = _ARABIC_WINDOW_DEFAULTS.get(result.get('xml_id'))
            if default and result.get('name') == default[0]:
                result['name'] = result['display_name'] = default[1]
        return result


class Menu(models.Model):
    _inherit = 'ir.ui.menu'

    @api.model
    def load_menus(self, debug):
        menus = super().load_menus(debug)
        if self.env.lang != 'ar_001':
            return menus
        # Parent returns a shared cached mapping. Never mutate its rows.
        result = menus.copy()
        for key, row in menus.items():
            default = _ARABIC_MENU_DEFAULTS.get(row.get('xmlid'))
            if default and row.get('name') == default[0]:
                result[key] = dict(row, name=default[1])
        return result

    def _load_menus_blacklist(self):
        """Hide what the user's workspace does not include, and JAKH areas with nothing visible."""
        hidden = set(super()._load_menus_blacklist())
        workspace = self.env.user._jakh_workspace_menus()
        # Read-only sudo resolves menu IDs; it grants no menu, action or model access.
        Menu = self.sudo().with_context(active_test=False)
        if not self.env.user.has_group('jakh_core.group_finance'):
            # Native analytic margins are for finance only; the CVR is the margin others see.
            hidden.update(_menus(self.env, FINANCE_ONLY_MARGIN_MENUS).ids)
        if workspace:
            keep = workspace | _menus(self.env, ESSENTIAL_MENUS)
            keep_ids = set(Menu.search([('id', 'child_of', keep.ids)]).ids) | set(Menu.search([('id', 'parent_of', keep.ids)]).ids)
            hidden.update(set(Menu.search([]).ids) - keep_ids)
        visible = self._visible_menu_ids()
        for menu in self._jakh_refused_menus():
            # With it goes each folder that shows nothing else.
            while menu and menu.id not in hidden:
                hidden.add(menu.id)
                folder = menu.parent_id
                menu = folder if folder and not folder.action and not (set(folder.child_id.ids) & visible) - hidden else folder.browse()
        # An area's landing action is always allowed, so its root would show with no
        # section the user can open. Hide such an area.
        allowed = set(self._visible_menu_ids())
        visible = allowed - hidden
        for area in _menus(self.env, AREA_ROOTS):
            if area.id not in hidden and not (set(Menu.search([('id', 'child_of', area.id), ('id', '!=', area.id)]).ids) & visible):
                hidden.add(area.id)
        # Reports opens the hub, which lists reports of every area the workspace shows, not only
        # those under Reports: it stays whenever the hub has one for the user, even where the
        # workspace lists nothing under Reports (plant, stores, estimating and others).
        reports = self.env.ref(REPORTS, raise_if_not_found=False)
        if reports and reports.id in hidden and reports.id in allowed:
            if self.env['jakh.report.catalogue']._jakh_has_entries(allowed - hidden):
                hidden.discard(reports.id)
        return sorted(hidden)

    @api.model
    def _jakh_refused_menus(self):
        """Menus that open through a server action which refuses this person. The engine shows them to whoever may read the
        records and refuses on the click: an accountant met "You don't have enough access rights" on Physical inventory and
        Stock by location (January 2027). The same test as ir.actions.server._can_execute_action_on_records."""
        menus = self.sudo().with_context({}).browse(self._visible_menu_ids()).filtered(
            lambda menu: menu.action and menu.action._name == 'ir.actions.server')
        groups = self.env.user.all_group_ids
        return menus.filtered(lambda menu: not (
            menu.action.group_ids & groups if menu.action.group_ids
            else menu.action.model_name in self.env and self.env[menu.action.model_name].has_access('write')))


class EmbeddedActions(models.Model):
    _inherit = 'ir.embedded.actions'

    def _compute_is_visible(self):
        """Native margin buttons on a project stay with finance (owner decision 15), even after an
        update of their upstream module links its own group again."""
        super()._compute_is_visible()
        if not self.env.user.has_group('jakh_core.group_finance'):
            margins = {ref.id for xmlid in FINANCE_ONLY_MARGIN_ACTIONS
                       if (ref := self.env.ref(xmlid, raise_if_not_found=False))}
            for action in self:
                if action.id in margins:
                    action.is_visible = False
