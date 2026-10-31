"""Which data-entry screens have an Excel template and import, and how (models/excel_transfer.py).

Every concrete jakh.* model, and the native models listed in NATIVE_DATA_ENTRY, is in exactly
one of: SHEETS (this engine), OTHER_IMPORTERS (an existing reviewed import), EXCLUDED (not
data entry: evidence, generated, configuration or machine-fed, with the reason) or PLANNED
(data entry still waiting for its sheet, with its area). tests/test_excel.py fails when a
model is in none, so a new screen cannot be forgotten. PLANNED shrinks with each release.

A sheet lists its columns in import order: (field, options). Options:
  key      part of the natural key: a blank JAKH ID with a matching key updates that record
  match    for links: the linked model's fields compared exactly, in order (default: name)
  within   for links: (linked field, row path) restricting matches, e.g. a parent WBS of the
           same project: ('project_id', 'project_id')
  label    (English, Arabic) heading, instead of the field's own label
Workflow fields (state, approvals, revisions) are never columns. 'editable' is the domain a
record must match before a row may change it (drafts); 'parent' names the header link of a
line sheet, whose export follows the exported headers.
"""

MAX_ROWS = 10000

GROUPS = {
    'tender_studies': {'title': ('Tender studies', 'دراسات المناقصات'), 'sheets': ('jakh.estimate',),
                       'note': 'boq_intake'},
    'contracts': {'title': ('Contracts and contract BOQ', 'العقود وجداول كميات العقود'),
                  'sheets': ('jakh.project.contract', 'jakh.project.contract.line')},
    'wbs': {'title': ('WBS and budgets', 'هيكل تجزئة العمل والموازنات'), 'sheets': ('jakh.wbs', 'jakh.wbs.budget.line')},
    'cost_codes': {'title': ('Cost codes', 'رموز التكلفة'), 'sheets': ('jakh.cost.code',)},
    'locations': {'title': ('Buildings, floors and zones', 'المباني والطوابق والمناطق'), 'sheets': ('jakh.project.location',)},
    'disciplines': {'title': ('Construction disciplines', 'التخصصات الإنشائية'), 'sheets': ('jakh.discipline',)},
    'purchase_requests': {'title': ('Purchase requests', 'طلبات الشراء'),
                          'sheets': ('jakh.purchase.request', 'jakh.purchase.request.line')},
    'change_control': {'title': ('Change events and claims', 'أحداث التغيير والمطالبات'), 'sheets': ('jakh.change.event', 'jakh.claim')},
    'tender_clarifications': {'title': ('Tender clarifications', 'استيضاحات المناقصات'), 'sheets': ('jakh.tender.clarification',)},
}

PROJECT = ('project_id', {'match': ('name',), 'key': True, 'label': ('Project', 'المشروع')})

SHEETS = {
    'jakh.estimate': {
        'title': ('Tender studies', 'دراسات المناقصات'),
        'columns': (
            ('name', {'key': True, 'label': ('Reference', 'المرجع'), 'info': True}),
            ('title', {}),
            ('partner_id', {'match': ('ref', 'name'), 'label': ('Customer', 'العميل')}),
            ('opportunity_id', {'match': ('name',), 'label': ('Opportunity', 'الفرصة')}),
            ('estimator_id', {'match': ('login', 'name'), 'label': ('Estimator (login)', 'المقدّر (اسم الدخول)')}),
            ('project_manager_id', {'match': ('login', 'name'), 'label': ('Project manager (login)', 'مدير المشروع (اسم الدخول)')}),
            ('unit_count', {}),
            ('header_markup_percent', {}),
            ('indirect_amount', {}),
            ('overhead_percent', {}),
            ('profit_percent', {}),
            ('note', {}),
        ),
        'editable': [('state', '=', 'draft')],
    },
    'jakh.project.contract': {
        'title': ('Contracts', 'العقود'),
        'columns': (
            PROJECT,
            ('name', {'key': True, 'label': ('Contract', 'العقد')}),
            ('partner_id', {'match': ('ref', 'name'), 'label': ('Client', 'العميل')}),
            ('retention_percent', {'label': ('Retention (%)', 'المحتجزات (%)')}),
            ('retention_cap', {'label': ('Retention cap', 'سقف المحتجزات')}),
            ('recovery_percent', {'label': ('Advance recovery (%)', 'استرداد الدفعة المقدمة (%)')}),
            ('advance_cap', {}),
            ('certificate_review_policy', {}),
            ('certificate_independent_review', {}),
        ),
        'editable': [('state', '=', 'draft')],
    },
    'jakh.project.contract.line': {
        'title': ('Contract BOQ', 'جدول كميات العقد'),
        'parent': 'contract_id',
        'columns': (
            ('contract_id', {'match': ('name',), 'key': True, 'label': ('Contract', 'العقد')}),
            ('code', {'key': True, 'label': ('BOQ code', 'رمز البند')}),
            ('name', {'label': ('Description', 'الوصف')}),
            ('wbs_id', {'match': ('code',), 'within': ('project_id', 'contract_id.project_id'),
                        'label': ('WBS code', 'رمز هيكل تجزئة العمل')}),
            ('uom_id', {'match': ('name',), 'label': ('Unit', 'الوحدة')}),
            ('quantity', {'label': ('Quantity', 'الكمية')}),
            ('unit_price', {'label': ('Rate', 'سعر الوحدة')}),
            ('location_id', {'match': ('code',), 'within': ('project_id', 'contract_id.project_id'),
                             'label': ('Location code', 'رمز الموقع')}),
            ('discipline_id', {'match': ('code',), 'label': ('Discipline code', 'رمز التخصص')}),
        ),
        'editable': [('contract_id.state', '=', 'draft')],
    },
    'jakh.wbs': {
        'title': ('WBS', 'هيكل تجزئة العمل'),
        'columns': (
            PROJECT,
            ('code', {'key': True, 'label': ('Code', 'الرمز')}),
            ('name', {'label': ('Name', 'الاسم')}),
            ('sequence', {'label': ('Sequence', 'الترتيب')}),
            ('parent_id', {'match': ('code',), 'within': ('project_id', 'project_id'), 'label': ('Parent code', 'رمز الأب')}),
            ('cost_code_id', {'match': ('code',), 'label': ('Cost code', 'رمز التكلفة')}),
            ('budget_amount', {'label': ('Budget', 'الموازنة')}),
        ),
        'editable': [('state', '=', 'draft')],
    },
    'jakh.cost.code': {
        'title': ('Cost codes', 'رموز التكلفة'),
        'columns': (
            ('code', {'key': True, 'label': ('Code', 'الرمز')}),
            ('name', {'label': ('Name', 'الاسم')}),
            ('parent_id', {'match': ('code',), 'label': ('Parent code', 'رمز الأب')}),
            ('resource_type', {'label': ('Resource type', 'نوع المورد')}),
            ('active', {'label': ('Active', 'نشط')}),
        ),
    },
    'jakh.project.location': {
        'title': ('Locations', 'المواقع'),
        'columns': (
            PROJECT,
            ('code', {'key': True, 'label': ('Code', 'الرمز')}),
            ('name', {'label': ('Name', 'الاسم')}),
            ('kind', {'label': ('Kind', 'النوع')}),
            ('parent_id', {'match': ('code',), 'within': ('project_id', 'project_id'), 'label': ('Parent code', 'رمز الأب')}),
            ('active', {'label': ('Active', 'نشط')}),
        ),
    },
    'jakh.discipline': {
        'title': ('Disciplines', 'التخصصات'),
        'columns': (
            ('code', {'key': True, 'label': ('Code', 'الرمز')}),
            ('name', {'label': ('Name', 'الاسم')}),
            ('active', {'label': ('Active', 'نشط')}),
        ),
    },
    'jakh.purchase.request': {
        'title': ('Purchase requests', 'طلبات الشراء'),
        'columns': (
            PROJECT,
            ('name', {'label': ('Request', 'الطلب')}),
            ('wbs_id', {'match': ('code',), 'within': ('project_id', 'project_id'), 'label': ('WBS code', 'رمز هيكل تجزئة العمل')}),
            ('required_date', {'label': ('Required by', 'مطلوب بتاريخ')}),
            ('material_plan_reference', {'label': ('Material plan reference', 'مرجع خطة المواد')}),
            ('supplier_id', {'match': ('ref', 'name'), 'label': ('Supplier', 'المورد')}),
        ),
        'editable': [('state', '=', 'draft')],
    },
    'jakh.purchase.request.line': {
        'title': ('Request lines', 'بنود الطلبات'),
        'parent': 'request_id',
        'columns': (
            ('request_id', {'match': ('name',), 'label': ('Request', 'الطلب')}),
            ('product_id', {'match': ('default_code', 'name'), 'label': ('Product', 'المنتج')}),
            ('name', {'label': ('Description', 'الوصف')}),
            ('uom_id', {'match': ('name',), 'label': ('Unit', 'الوحدة')}),
            ('quantity', {'label': ('Quantity', 'الكمية')}),
            ('contract_line_id', {'match': ('code',), 'within': ('contract_id.project_id', 'request_id.project_id'),
                                  'label': ('Contract BOQ code', 'رمز بند العقد')}),
            ('location_id', {'match': ('code',), 'within': ('project_id', 'request_id.project_id'),
                             'label': ('Location code', 'رمز الموقع')}),
            ('discipline_id', {'match': ('code',), 'label': ('Discipline code', 'رمز التخصص')}),
        ),
        'editable': [('request_id.state', '=', 'draft')],
    },
    'jakh.wbs.budget.line': {
        'title': ('WBS budget lines', 'بنود موازنة هيكل العمل'),
        'parent': 'wbs_id',
        'columns': (
            ('wbs_id', {'match': ('code',), 'key': True, 'label': ('WBS code', 'رمز هيكل تجزئة العمل')}),
            ('name', {'key': True, 'label': ('Description', 'الوصف')}),
            ('cost_type', {'label': ('Cost type', 'نوع التكلفة')}),
            ('cost_code_id', {'match': ('code',), 'label': ('Cost code', 'رمز التكلفة')}),
            ('product_id', {'match': ('default_code', 'name'), 'label': ('Product', 'المنتج')}),
            ('uom_id', {'match': ('name',), 'label': ('Unit', 'الوحدة')}),
            ('quantity', {'label': ('Quantity', 'الكمية')}),
            ('unit_rate', {'label': ('Rate', 'سعر الوحدة')}),
        ),
        'editable': [('wbs_id.state', '=', 'draft')],
    },
    'jakh.change.event': {
        'title': ('Change events', 'أحداث التغيير'),
        'columns': (
            PROJECT,
            ('name', {'key': True, 'info': True, 'label': ('Number', 'الرقم')}),
            ('title', {'label': ('Title', 'العنوان')}),
            ('contract_id', {'match': ('name',), 'within': ('project_id', 'project_id'), 'label': ('Contract', 'العقد')}),
            ('origin', {'label': ('Origin', 'المصدر')}),
            ('reference', {'label': ('Instruction / RFI reference', 'مرجع التعليمات / الاستفسار')}),
            ('date', {'label': ('Received', 'تاريخ الاستلام')}),
            ('basis', {'label': ('Contract basis', 'الأساس التعاقدي')}),
            ('scope', {'label': ('Scope', 'النطاق')}),
            ('description', {'label': ('Description', 'الوصف')}),
            ('rom_cost', {'label': ('Rough cost', 'التكلفة التقريبية')}),
            ('rom_revenue', {'label': ('Rough value', 'القيمة التقريبية')}),
            ('time_requested_days', {'label': ('Time asked (days)', 'المدة المطلوبة (أيام)')}),
            ('time_granted_days', {'label': ('Time granted (days)', 'المدة الممنوحة (أيام)')}),
            ('completion_date', {'label': ('Completion date before', 'تاريخ الإنجاز قبل التغيير')}),
        ),
        'editable': [('state', '=', 'open')],
    },
    'jakh.claim': {
        'title': ('Claims', 'المطالبات'),
        'columns': (
            PROJECT,
            ('name', {'key': True, 'info': True, 'label': ('Number', 'الرقم')}),
            ('title', {'label': ('Title', 'العنوان')}),
            ('contract_id', {'match': ('name',), 'within': ('project_id', 'project_id'), 'label': ('Contract', 'العقد')}),
            ('change_event_id', {'match': ('name',), 'within': ('project_id', 'project_id'), 'label': ('Change event', 'حدث التغيير')}),
            ('party', {'label': ('Party', 'الطرف')}),
            ('user_id', {'match': ('login', 'name'), 'label': ('Responsible (login)', 'المسؤول (اسم الدخول)')}),
            ('awareness_date', {'label': ('Aware since', 'تاريخ العلم')}),
            ('notice_date', {'label': ('Notice given', 'تاريخ الإشعار')}),
            ('detailed_date', {'label': ('Detailed claim given', 'تاريخ المطالبة المفصلة')}),
            ('continuing', {'label': ('Continuing effect', 'أثر مستمر')}),
            ('eot_claimed_days', {'label': ('Time claimed (days)', 'المدة المطالب بها (أيام)')}),
            ('eot_granted_days', {'label': ('Time granted (days)', 'المدة الممنوحة (أيام)')}),
            ('amount_claimed', {'label': ('Amount claimed', 'المبلغ المطالب به')}),
            ('amount_agreed', {'label': ('Amount agreed', 'المبلغ المتفق عليه')}),
            ('determination_date', {'label': ('Agreed or determined on', 'تاريخ الاتفاق أو القرار')}),
            ('note', {'label': ('Notes', 'ملاحظات')}),
        ),
        'editable': [('state', 'in', ('draft', 'notified', 'submitted'))],
    },
    'jakh.tender.clarification': {
        'title': ('Clarifications', 'الاستيضاحات'),
        'columns': (
            ('lead_id', {'match': ('name',), 'key': True, 'label': ('Tender', 'المناقصة')}),
            ('number', {'key': True, 'label': ('Number', 'الرقم')}),
            ('date', {'label': ('Date', 'التاريخ')}),
            ('direction', {'label': ('Direction', 'الاتجاه')}),
            ('spec_reference', {'label': ('Document reference', 'مرجع المستند')}),
            ('question', {'label': ('Question', 'السؤال')}),
            ('response', {'label': ('Answer', 'الرد')}),
            ('response_date', {'label': ('Answered on', 'تاريخ الرد')}),
            ('addendum', {'label': ('Addendum', 'الملحق')}),
        ),
    },
}

# Imported through an existing, reviewed screen instead of this engine.
OTHER_IMPORTERS = {
    'jakh.estimate.line': 'Tender study, Import BOQ: the reviewed BOQ intake (jakh.boq.import.batch) with mapping, provenance and review',
}

# Not data entry here: what the reason says.
EXCLUDED = {
    'jakh.cost.snapshot': 'Month-end snapshot built from the project-control ledger',
    'jakh.cost.snapshot.line': 'Lines of a month-end snapshot',
    'jakh.landed.cost.line': 'Shares calculated by a landed cost allocation',
    'jakh.schedule.activity': 'Imported from the P6 or MS Project schedule',
    'jakh.schedule.import': 'The schedule file import itself',
    'jakh.approval.rule': 'Approval set-up: a few reviewed rules kept in the Approval rules screen',
    'jakh.approval.step': 'Approval set-up: steps of a rule',
    'jakh.approval.delegation': 'Personal, dated delegations entered by each approver',
    'jakh.approval.request': 'Created by the approval engine when a document is submitted',
    'jakh.approval.decision': 'Immutable record of approval decisions',
    'jakh.access.preset': 'Designation presets: reviewed access, applied only through Users & Access',
    'jakh.audit.event': 'Immutable audit trail',
    'jakh.boq.import.batch': 'The reviewed BOQ intake itself',
    'jakh.boq.import.file': 'Source files of the reviewed BOQ intake',
    'jakh.boq.import.row': 'Immutable BOQ import provenance',
    'jakh.certificate.review': 'Immutable certificate review evidence',
    'jakh.client.response': "Clients' and consultants' answers from the portals, or recorded from their letters",
    'jakh.project.party': 'Project parties: appointed one by one, with their portal contacts',
    'jakh.project.party.member': 'Portal contacts: given access only through Give portal access',
    'jakh.rfi': 'RFIs: raised one by one and answered by the Engineer',
    'jakh.submittal': 'Submittals: one per controlled document revision sent to the Engineer',
    'jakh.ball.in.court': 'A live list over the RFI and submittal registers',
    'jakh.designer.automation': 'Designer configuration, made in Automation Builder',
    'jakh.designer.automation.receipt': 'Designer delivery audit',
    'jakh.designer.design': 'Designer configuration, made in Form Designer',
    'jakh.designer.report': 'Designer configuration, made in Report Builder',
    'jakh.designer.revision': 'Designer publication audit',
    'jakh.designer.screen': 'Designer configuration, made in Screen Builder',
    'jakh.designer.screen.revision': 'Designer publication audit',
    'jakh.fixed.asset.line': 'Depreciation schedules, built when an asset is confirmed',
    'jakh.estimate.version': 'Immutable tender study snapshots',
    'jakh.implementation.import': 'The implementation workbook itself',
    'jakh.integration.binding': 'Approved P6 / Jisr / plant source mappings, set by the integration owner',
    'jakh.integration.event': 'Machine-fed integration inbox',
    'jakh.mcp.grant': 'AI connections, made by signing in from the AI app',
    'jakh.meeting.recording.consent': "Immutable answers from each meeting participant's browser",
    'jakh.meeting.recording.notice': 'The single recording notice, edited and approved on its screen',
    'jakh.meeting.recording.notice.version': 'Immutable approved notice versions',
    'jakh.production.readiness': 'Customer acceptance evidence',
    'jakh.project.actual.feed': 'Verified labour and plant feeds from integrations',
    'jakh.project.control.entry': 'Immutable project-control ledger',
    'jakh.project.onboarding': 'The guided project set-up checklist',
    'jakh.project.onboarding.team': 'Team members of the guided project set-up',
    'jakh.project.threshold.alert': 'Exceptions generated by threshold rules',
    'jakh.report.delivery': 'Generated report snapshots',
    'jakh.report.schedule': 'Scheduled report configuration, made on its screen',
    'jakh.subcontract.application': "Subcontractors' payment applications from the subcontractor portal",
    'jakh.subcontract.application.line': "Lines of subcontractors' portal applications",
    'jakh.website.enquiry': 'Website enquiries, received from the website',
}

# Data entry that still waits for its sheet: area and the slice it belongs to.
PLANNED = {
    'jakh.material.request.batch': 'Stores: multi-item material requests',
    'jakh.material.request.batch.line': 'Stores: materials of a multi-item request',
    'jakh.cost.allocation': 'Finance: overhead allocations',
    'jakh.cost.allocation.line': 'Finance: project shares of an overhead allocation',
    'jakh.landed.cost': 'Finance: landed costs',
    'jakh.estimate.building': 'Tendering: repeated building quantities',
    'jakh.estimate.quantity.override': 'Tendering: per-building quantity overrides',
    'jakh.estimate.resource': 'Tendering: resource build-ups per BOQ line',
    'jakh.project.variation': 'Contracts: variations',
    'jakh.project.budget.revision': 'Contracts: budget revisions',
    'jakh.contract.boq.revision': 'Contracts: post-award BOQ revisions',
    'jakh.contract.boq.revision.line': 'Contracts: post-award BOQ revision items',
    'jakh.boq.location.budget': 'Contracts: building budget allocations',
    'jakh.boq.location.budget.line': 'Contracts: building quantities and budgets',
    'jakh.project.forecast': 'Contracts: forecast final cost',
    'jakh.project.cash.forecast': 'Finance: project cash forecasts',
    'jakh.project.final.account': 'Contracts: final accounts',
    'jakh.project.threshold.policy': 'Contracts: alert threshold rules',
    'jakh.bank.guarantee': 'Contracts: bank guarantees and bonds',
    'jakh.contract.cash.document': 'Finance: contract advances and retention releases',
    'jakh.cashflow.policy': 'Finance: cash-flow classification policy',
    'jakh.cashflow.policy.line': 'Finance: cash-flow classification lines',
    'jakh.purchase.request.cost': 'Procurement: requisition pricing',
    'jakh.material.request': 'Procurement: site material requests',
    'jakh.material.return': 'Procurement: material returns',
    'jakh.subcontract.amendment': 'Procurement: subcontract amendments',
    'jakh.subcontract.finance.agreement': 'Procurement: subcontract finance agreements',
    'jakh.subcontract.cash.document': 'Procurement: subcontract advances and retention releases',
    'jakh.subcontract.payment.certificate': 'Procurement: subcontract payment certificates',
    'jakh.subcontract.service.entry': 'Procurement: subcontract service entries',
    'jakh.subcontract.service.reversal': 'Procurement: subcontract service corrections',
    'jakh.site.receipt': 'Site: site receipts',
    'jakh.site.receipt.line': 'Site: site receipt items',
    'jakh.site.diary': 'Site: daily site diaries',
    'jakh.site.diary.equipment': 'Site: site diary equipment',
    'jakh.site.diary.manpower': 'Site: site diary manpower',
    'jakh.site.resource': 'Site: labour and plant resources',
    'jakh.resource.assignment': 'Site: resource allocations',
    'jakh.equipment.meter.reading': 'Plant: hour-meter readings',
    'jakh.maintenance.part': 'Plant: spare parts on repair requests',
    'jakh.fixed.asset': 'Plant: fixed asset register',
    'jakh.project.schedule.progress': 'Site: schedule progress',
    'jakh.payment.certificate': 'Measurements: client certificates',
    'jakh.payment.certificate.line': 'Measurements: certificate measurements',
    'jakh.payment.certificate.variation.line': 'Measurements: variation measurements',
    'jakh.assurance.case': 'Quality and HSE: cases',
    'jakh.document': 'Documents: controlled documents',
    'jakh.document.revision': 'Documents: document revisions',
}

# Native screens people enter construction data on. Each is classified above like a JAKH model;
# until its sheet exists, the native list Export and Import stay available.
NATIVE_DATA_ENTRY = {
    'project.project': 'Contracts: projects (the implementation workbook covers set-up)',
    'project.task': 'Site: tasks',
    'crm.lead': 'Tendering: opportunities',
    'sale.order': 'Tendering: quotations',
    'purchase.order': 'Procurement: purchase orders',
    'res.partner': 'Masters: partners (the implementation workbook covers set-up)',
    'product.product': 'Masters: products (the implementation workbook covers set-up)',
    'hr.employee': 'HR: employees (the implementation workbook covers set-up)',
    'maintenance.equipment': 'Plant: equipment (the implementation workbook covers set-up)',
    'account.analytic.line': 'HR: timesheets',
}
PLANNED.update(NATIVE_DATA_ENTRY)
