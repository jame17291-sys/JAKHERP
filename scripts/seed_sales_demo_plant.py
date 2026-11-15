"""Small plant workflow examples for a newly created fictional sales demonstration.

Requests, transfers and mobilisation remain drafts for practice. The hire-in is
created only by confirming its normal, reviewed purchase order; no state is forged.
"""
from datetime import timedelta
from odoo import Command
from seed_construction_demo import RecoveryRejected


def seed_plant_examples(demo):
    # Every name the fictional sales demonstration company has had; R39 made the last permanent.
    if demo.company.name not in {'Sandstone Contracting LLC', 'JAKH Contracting LLC', 'JAKH Demo Contracting LLC'}:
        raise RecoveryRejected('Plant examples belong only to the fictional sales demonstration.')
    director = demo.actor_env('director')
    pm = demo.actor_env('project_manager')
    finance = demo.actor_env('finance')
    buyer = demo.actor_env('procurement')
    plant = demo.env(user=demo.people['plant_manager'], context=dict(demo.env.context, allowed_company_ids=demo.company.ids))
    job = next(job for job in demo.jobs if not job['spec'].get('closed'))
    project, wbs = job['project'], job['wbs_list'][0]
    today = demo.real_today
    category = demo.env.ref('jakh_resources.equipment_type_excavators')
    machine = plant['maintenance.equipment'].create({'name': 'Excavator ready for mobilisation',
        'company_id': demo.company.id, 'category_id': category.id, 'serial_no': 'JSD-PL-EXAMPLE'})
    rate = director['jakh.equipment.rate'].create({'category_id': category.id, 'unit_rate': 100,
        'basis': 'day', 'date_from': today, 'note': 'Internal hire practice rate'})
    rate.action_submit()
    rate.with_env(finance).action_approve()
    need = pm['jakh.equipment.request'].create({'project_id': project.id, 'wbs_id': wbs.id,
        'required_date': today, 'reason': 'Excavation for site establishment',
        'line_ids': [Command.create({'equipment_category_id': category.id, 'wbs_id': wbs.id,
            'date_from': today, 'date_to': today + timedelta(days=7)})]})
    transfer = plant['jakh.equipment.transfer'].create({'company_id': demo.company.id, 'to_project_id': project.id,
        'to_wbs_id': wbs.id, 'transport_mode': 'supplier',
        'line_ids': [Command.create({'equipment_id': machine.id})]})
    plan = pm['jakh.mobilisation.plan'].create({'project_id': project.id, 'contract_id': job['contract'].id,
        'wbs_id': wbs.id, 'mobilisation_date': today, 'duration_months': 3,
        'item_ids': [Command.create({'name': 'Excavator for site establishment',
            'equipment_category_id': category.id, 'wbs_id': wbs.id, 'unit_cost': 100})]})
    product_category = demo.env['product.category'].create({'name': 'Plant hire services',
        'jakh_tracking_class': 'service', 'jakh_cost_type': 'equipment'})
    product = demo.env['product.product'].create({'name': 'Excavator hired for site works',
        'type': 'service', 'categ_id': product_category.id})
    request = pm['jakh.purchase.request'].create({'name': 'Short excavator hire', 'project_id': project.id,
        'wbs_id': wbs.id, 'required_date': today, 'material_plan_reference': 'Plant practice example',
        'supplier_id': demo.suppliers[-1].id,
        'line_ids': [Command.create({'name': 'Five-day excavator hire', 'product_id': product.id,
            'uom_id': product.uom_id.id, 'jakh_acquisition': 'hire', 'hire_units': 1,
            'hire_from': today, 'hire_to': today + timedelta(days=4), 'hire_rate_basis': 'day'})]})
    buyer['jakh.purchase.request.cost'].create({'line_id': request.line_ids.id, 'unit_price': 100})
    request.with_env(buyer).action_submit()
    request.with_env(director).action_approve()
    request.with_env(buyer).action_release()
    order = request.with_env(buyer).purchase_order_id
    order.button_confirm()
    hire = order.order_line.jakh_hire_order_id
    if not hire:
        raise RecoveryRejected('The demonstration hire purchase did not create its governed hire-in.')
    for key, record in [('plant_example_machine', machine), ('plant_example_rate', rate), ('plant_example_request', need),
                        ('plant_example_transfer', transfer), ('plant_example_mobilisation', plan), ('plant_example_hire', hire)]:
        demo.save(key, record)
    return {'plant_workflow_examples': 6}
