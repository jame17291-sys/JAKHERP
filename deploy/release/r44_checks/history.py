"""R44 acceptance of the document history feature (owner, 18 November 2026: an approval in My Approvals showed no
history of who created it, when, or any note).

Run in the release's ERP shell after the module upgrade, with a superuser ``env``, ``json`` and ``api`` in scope.
Read-only (rolled back); it does not depend on the demonstration data, so it passes before and after the demo
phase (scripts/demo_r44_history.py checks the demonstration's history in its own verify()).
"""
CHECK = r'''
# R44 history: the product sweep, the approval mixin's history entries, Arabic for them and the WBS label.
import inspect as r44hist_inspect
from lxml import etree as r44hist_etree
from jakh_erp.tools.translate import code_translations as r44hist_code_translations
from jakh_erp.addons.jakh_core import chatter_history as r44hist_history
from jakh_erp.addons.jakh_core.models import approvals as r44hist_approvals
r44hist_listed=('jakh.assurance.case','jakh.bank.guarantee','jakh.boq.import.batch','jakh.boq.location.budget','jakh.cashflow.policy',
    'jakh.change.event','jakh.claim','jakh.contract.boq.revision','jakh.contract.cash.document','jakh.cost.allocation','jakh.cost.snapshot',
    'jakh.curing','jakh.document.renewal','jakh.document.revision','jakh.employee.recharge','jakh.employee.review','jakh.equipment.rate','jakh.equipment.request','jakh.equipment.transfer',
    'jakh.estimate',
    'jakh.fabrication.adjustment','jakh.fabrication.concession','jakh.fabrication.custody','jakh.fabrication.cutting','jakh.fabrication.loss',
    'jakh.fabrication.notice','jakh.fabrication.relabel','jakh.fabrication.release',
    'jakh.fabrication.replacement','jakh.fabrication.reversal','jakh.fabrication.rework',
    'jakh.fabrication.scrap','jakh.fabrication.tool','jakh.fabrication.tool.service','jakh.fabrication.transfer','jakh.fabrication.waste',
    'jakh.final.settlement','jakh.fixed.asset','jakh.fleet.accident','jakh.fleet.fine','jakh.health.insurance','jakh.hire.order','jakh.integration.binding','jakh.landed.cost','jakh.material.batch.release','jakh.material.installation',
    'jakh.material.plan','jakh.material.request','jakh.material.request.batch','jakh.material.return','jakh.midday.flag','jakh.mobilisation.plan',
    'jakh.payment.certificate','jakh.payroll','jakh.payroll.provision','jakh.plant.fuel.issue','jakh.production.readiness','jakh.project.actual.feed','jakh.project.budget.revision',
    'jakh.project.cash.forecast','jakh.project.contract','jakh.project.final.account','jakh.project.forecast','jakh.project.party',
    'jakh.project.schedule.progress','jakh.project.stock.release','jakh.project.threshold.alert','jakh.project.threshold.policy','jakh.project.variation',
    'jakh.purchase.request','jakh.quality.check','jakh.quality.recovery','jakh.quality.rejection','jakh.resource.assignment','jakh.returnable.writedown','jakh.returnable.writeoff','jakh.rfi',
    'jakh.schedule.import','jakh.site.diary','jakh.site.receipt','jakh.subcontract.amendment','jakh.subcontract.application',
    'jakh.subcontract.cash.document','jakh.subcontract.finance.agreement','jakh.subcontract.payment.certificate',
    'jakh.subcontract.service.entry','jakh.subcontract.service.reversal','jakh.submittal','jakh.supplier.submission',
    'jakh.training.assignment','jakh.wbs','jakh.website.enquiry','jakh.wip.policy')
assert tuple(r44hist_history.HISTORY_MODELS)==r44hist_listed, 'R44 history: the document sweep list differs'
# Every listed document: a chatter (creation entry), its status tracked, the chatter on its form.
r44hist_sweep={}
for r44hist_name in r44hist_listed:
    assert r44hist_name in env, 'R44 history: %s is not installed'%r44hist_name
    r44hist_model=env[r44hist_name]
    r44hist_arch=r44hist_model.get_views([(False,'form')])['views']['form']['arch']
    r44hist_sweep[r44hist_name]={'chatter':'message_ids' in r44hist_model._fields,
                                 'status_tracked':'state' in r44hist_model._track_get_fields(),
                                 'form_chatter':'<chatter' in r44hist_arch or 'oe_chatter' in r44hist_arch}
r44hist_missing={r44hist_name:r44hist_row for r44hist_name,r44hist_row in r44hist_sweep.items() if not all(r44hist_row.values())}
assert not r44hist_missing, 'R44 history: documents without a chatter or status tracking: %r'%(r44hist_missing,)
# Every JAKH model with a stored status and a workflow action is listed, or named as not a document.
r44hist_unlisted=sorted(r44hist_name for r44hist_name,r44hist_class in env.registry.items()
    if r44hist_name.startswith('jakh.') and not r44hist_class._abstract and not r44hist_class._transient
    and r44hist_class._fields.get('state') is not None and r44hist_class._fields['state'].store and r44hist_class._fields['state'].type=='selection'
    and any(hasattr(r44hist_class,r44hist_action) for r44hist_action in r44hist_history.WORKFLOW_ACTIONS)
    and r44hist_name not in r44hist_listed and r44hist_name not in r44hist_history.NOT_DOCUMENTS)
assert not r44hist_unlisted, 'R44 history: documents left out of the sweep: %r'%(r44hist_unlisted,)
r44hist_bound=r44hist_approvals._models_with_approval(env)
assert set(r44hist_bound)<=set(r44hist_listed), 'R44 history: My Approvals documents outside the sweep'
# The approval mixin: submit, approve, reject, return and cancel each leave their history entry, on every bound document.
r44hist_mixin=r44hist_approvals.ApprovalMixin
r44hist_actions=('action_submit','action_approve','action_reject','action_jakh_return','action_cancel')
for r44hist_action in r44hist_actions:
    assert "_jakh_history_note(before, " in r44hist_inspect.getsource(getattr(r44hist_mixin,r44hist_action)), 'R44 history: %s writes no entry'%r44hist_action
r44hist_wrapped={}
for r44hist_name in r44hist_bound:
    r44hist_mro=type(env[r44hist_name]).__mro__
    r44hist_wrapped[r44hist_name]=sorted(r44hist_action for r44hist_action in r44hist_actions
        if any(r44hist_class.__dict__.get(r44hist_action) is r44hist_mixin.__dict__[r44hist_action] for r44hist_class in r44hist_mro))
    assert set(r44hist_wrapped[r44hist_name])==set(r44hist_actions), 'R44 history: %s does not go through the mixin: %r'%(r44hist_name,r44hist_wrapped[r44hist_name])
r44hist_source=r44hist_inspect.getsource(r44hist_mixin._jakh_history_note)
assert 'message_post(' in r44hist_source and 'author_id=user.partner_id.id' in r44hist_source, 'R44 history: the entry does not name its person'
# Arabic for the entries the mixin writes.
r44hist_arabic=r44hist_code_translations.get_python_translations('jakh_core','ar_001')
r44hist_texts=('Submitted by %s.','Approved by %s.','Rejected by %s.','Returned for revision by %s.','Cancelled by %s.')
assert all(r44hist_arabic.get(r44hist_text) for r44hist_text in r44hist_texts), 'R44 history: the entries lack Arabic'
# "Wbs" reads "WBS" (Arabic: its Arabic name), on the subcontract work entry and everywhere else.
r44hist_labels={r44hist_lang:env['jakh.subcontract.service.entry'].with_context(lang=r44hist_lang).fields_get(['wbs_id'],['string'])['wbs_id']['string']
                for r44hist_lang in ('en_US','ar_001')}
assert r44hist_labels['en_US']=='WBS' and r44hist_labels['ar_001'] not in ('WBS','Wbs',''), 'R44 history: the WBS label %r'%(r44hist_labels,)
r44hist_wbs=sorted('%s.%s'%(r44hist_field.model,r44hist_field.name) for r44hist_field in env['ir.model.fields'].sudo().with_context(lang='en_US').search(
    [('model','=like','jakh.%')]) if 'Wbs' in (r44hist_field.field_description or ''))
assert not r44hist_wbs, 'R44 history: labels still read "Wbs": %r'%(r44hist_wbs,)
r44hist_form=r44hist_etree.fromstring(env['jakh.subcontract.service.entry'].get_views([(False,'form')])['views']['form']['arch'])
assert r44hist_form.xpath('//chatter') or r44hist_form.xpath("//*[contains(@class,'oe_chatter')]"), 'R44 history: the work entry form has no chatter'
env.cr.rollback()
r44_history={'documents':len(r44hist_listed),'with_chatter_and_status_tracking':len(r44hist_sweep),'approval_documents':sorted(r44hist_bound),
             'mixin_actions_logged':list(r44hist_actions),'entries_arabic':True,'wbs_label':r44hist_labels,'not_documents':sorted(r44hist_history.NOT_DOCUMENTS)}
'''
