"""Fictional workbook rows. These values are never looked up or exported from ERP records."""

PROJECT = 'EXAMPLE Crescent Tower'
CLIENT = 'EXAMPLE-CLIENT'
PRODUCT = 'EXAMPLE-BRACKET'
WBS = 'EXAMPLE-FACADE'
TENDER = 'EXAMPLE Crescent Tower tender'
CONTRACT = 'EXAMPLE-CT-CONTRACT'
REQUEST = 'EXAMPLE-CT-REQUEST'

# Where a module uses existing master data, replace the example references with
# the customer's codes before validating. Rows within a workbook use matching keys.
EXAMPLES = {
    'cost_codes': {
        'jakh.cost.code': (
            {'code': 'EXAMPLE-MAT', 'name': 'Façade materials', 'resource_type': 'material', 'active': 'Yes'},
            {'code': 'EXAMPLE-BRKT', 'name': 'Façade brackets', 'parent_id': 'EXAMPLE-MAT',
             'resource_type': 'material', 'active': 'Yes'},
        ),
    },
    'disciplines': {
        'jakh.discipline': ({'code': 'EXAMPLE-FAC', 'name': 'Façade engineering', 'active': 'Yes'},),
    },
    'locations': {
        'jakh.project.location': (
            {'project_id': PROJECT, 'code': 'EXAMPLE-TOWER', 'name': 'Main tower', 'kind': 'building'},
            {'project_id': PROJECT, 'code': 'EXAMPLE-L02', 'name': 'Level 02', 'kind': 'floor',
             'parent_id': 'EXAMPLE-TOWER'},
            {'project_id': PROJECT, 'code': 'EXAMPLE-EAST', 'name': 'East elevation', 'kind': 'zone',
             'parent_id': 'EXAMPLE-L02'},
        ),
    },
    'tender_studies': {
        'jakh.estimate': ({'title': 'EXAMPLE Crescent façade study', 'partner_id': CLIENT,
                          'opportunity_id': TENDER, 'unit_count': 1,
                          'overhead_percent': 5, 'profit_percent': 8},),
    },
    'wbs': {
        'jakh.wbs': ({'project_id': PROJECT, 'code': WBS, 'name': 'Façade bracket installation'},),
        'jakh.wbs.budget.line': ({'wbs_id': WBS, 'name': 'Galvanized support brackets',
                                  'cost_type': 'material', 'quantity': 24, 'unit_rate': 35},),
    },
    'contracts': {
        'jakh.project.contract': ({'project_id': PROJECT, 'name': CONTRACT, 'partner_id': CLIENT,
                                   'retention_percent': 5},),
        'jakh.project.contract.line': ({'contract_id': CONTRACT, 'code': 'EXAMPLE-FAC-010',
                                        'name': 'Supply and install support brackets', 'wbs_id': WBS,
                                        'uom_id': 'Units', 'quantity': 24, 'unit_price': 52},),
    },
    'purchase_requests': {
        'jakh.purchase.request': ({'project_id': PROJECT, 'name': REQUEST, 'wbs_id': WBS,
                                   'material_plan_reference': 'EXAMPLE-FAC-MP-01'},),
        'jakh.purchase.request.line': ({'request_id': REQUEST, 'product_id': PRODUCT,
                                        'name': 'Galvanized support brackets', 'uom_id': 'Units',
                                        'quantity': 24},),
    },
    'change_control': {
        'jakh.change.event': ({'project_id': PROJECT, 'title': 'EXAMPLE Additional east elevation brackets',
                               'contract_id': CONTRACT, 'origin': 'site_instruction',
                               'reference': 'EXAMPLE-SI-001', 'description': 'Add 24 brackets to support the revised east elevation.',
                               'rom_cost': 840, 'rom_revenue': 1248},),
        'jakh.claim': ({'project_id': PROJECT, 'title': 'EXAMPLE Time for additional east elevation brackets',
                        'contract_id': CONTRACT, 'change_event_id': 'EXAMPLE-SI-001',
                        'party': 'contractor', 'eot_claimed_days': 2,
                        'amount_claimed': 1248},),
    },
    'tender_clarifications': {
        'jakh.tender.clarification': ({'lead_id': TENDER, 'number': 'EXAMPLE-TQ-001', 'direction': 'ours',
                                       'spec_reference': 'EXAMPLE-FAC-210',
                                       'question': 'Confirm the finish for the east elevation support brackets.'},),
    },
}
