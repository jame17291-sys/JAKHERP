"""Offline, backup-first readability samples for the marked sales scenario only.

No accounting/document workflow changes, deletion, password change or reseeding.
Default rolls back. Existing projects with tasks are left intact. Label changes
are restricted to sample-company records and partners referenced by that company.
"""
from datetime import timedelta
from html import escape
import hashlib
import json
from odoo import Command, fields
from seed_construction_demo import RecoveryRejected, offline_only
from seed_connected_demo import require_exclusive_database
from expand_sales_demo import clean_label, financial_baseline, verify_financial_baseline

KEY = 'jakh.sales_demo.readability.v1'
LABEL_MODELS = ('project.project', 'jakh.project.contract', 'jakh.wbs', 'jakh.purchase.request',
                'jakh.site.resource', 'jakh.document', 'jakh.submittal', 'jakh.training.course')


def identity_fingerprint(env):
    env.flush_all()
    env.cr.execute("SELECT id,to_jsonb(t)::text FROM res_users t ORDER BY id")
    users = env.cr.fetchall()
    env.cr.execute("SELECT uid,gid FROM res_groups_users_rel ORDER BY uid,gid")
    return hashlib.sha256(json.dumps([users,env.cr.fetchall()],default=str).encode()).hexdigest()


def run(env, *, commit=False):
    if env.su or not env.user.has_group('jakh_core.group_platform_owner'):
        raise RecoveryRejected('Use a normal platform owner for the selected sample company.')
    params = env['ir.config_parameter'].sudo()
    manifest = json.loads(params.get_str('jakh.sales_demo.manifest') or '{}')
    company_id = manifest.get('company_id')
    if (not params.get_bool('jakh_branding.demonstration_database')
            or manifest.get('scenario') != 'jakh-sales-demo-v3'
            or env.companies.ids != [company_id] or not manifest.get('jobs')):
        raise RecoveryRejected('Select exactly the retained marked sales-sample company.')
    require_exclusive_database(env)
    projects = env['project.project'].browse([row['project_id'] for row in manifest['jobs']]).exists()
    if len(projects) != len(manifest['jobs']) or any(p.company_id.id != company_id for p in projects):
        raise RecoveryRejected('Sample project provenance differs; do not adopt or reseed records.')
    # The direct-award example is in the same fictional company but is not
    # listed in the original awarded-job array. Include company-owned projects;
    # the separate retained practice company is never selected here.
    projects |= env['project.project'].search([('company_id', '=', company_id)])
    prior = params.get_str(KEY)
    if prior:
        result = json.loads(prior)
        tasks = env['project.task'].browse(result['task_ids']).exists()
        if sorted(tasks.ids) != sorted(result['task_ids']) or any(t.project_id not in projects for t in tasks):
            raise RecoveryRejected('A saved sample task changed scope or is missing; inspect rather than reseed.')
        return dict(result, already_present=True)
    baseline = financial_baseline(env)
    identity_before = identity_fingerprint(env)
    with offline_only(), env.cr.savepoint():
        labels = []
        # Only plain stored presentation names. Never edit users, logins, email,
        # document numbers, approval evidence, quantities or attachment bytes.
        if clean_label(env.company.name) != env.company.name:
            before = env.company.name
            env.company.write({'name': clean_label(before)})
            labels.append({'model': 'res.company', 'id': company_id, 'before': before, 'after': env.company.name})
        partners = env.company.partner_id
        for model in LABEL_MODELS:
            M = env[model]
            if 'name' not in M._fields or 'company_id' not in M._fields:
                continue
            rows = M.search([('company_id', '=', company_id)])
            if 'partner_id' in M._fields:
                partners |= rows.partner_id
            if model == 'project.project':
                partners |= rows.partner_id
            for row in rows.filtered(lambda r: isinstance(r.name, str) and clean_label(r.name) != r.name):
                before = row.name
                row.write({'name': clean_label(before)})
                labels.append({'model': model, 'id': row.id, 'before': before, 'after': row.name})
        for model in ('sale.order', 'purchase.order', 'account.move'):
            partners |= env[model].search([('company_id', '=', company_id)]).partner_id
        # Shared partners are changed only if no other company's business records use them.
        for partner in partners:
            if not partner.name or clean_label(partner.name) == partner.name:
                continue
            for model in ('sale.order', 'purchase.order', 'account.move', 'project.project'):
                if env[model].sudo().search_count([('partner_id', '=', partner.id), ('company_id', '!=', company_id)]):
                    raise RecoveryRejected('A sample label is shared with another company; manual review required.')
            before = partner.name
            partner.write({'name': clean_label(before)})
            labels.append({'model': 'res.partner', 'id': partner.id, 'before': before, 'after': partner.name})
        today = fields.Date.context_today(env.user)
        added = env['project.task']
        for project in projects.filtered(lambda p: p.active and not p.jakh_workflow_closed):
            if env['project.task'].with_context(active_test=False).search_count([('project_id', '=', project.id)]):
                continue
            stages = project.type_ids.filtered(lambda stage: not stage.fold).sorted(lambda stage: (stage.sequence, stage.id))[:2]
            if not stages:
                stages = env['project.task.type'].create([
                    {'name': name, 'sequence': sequence, 'project_ids': [Command.link(project.id)]}
                    for sequence, name in enumerate(('To plan', 'In progress'), 1)])
            work_packages = project.jakh_wbs_ids.filtered(lambda w: w.state == 'released' and not w.jakh_is_summary).sorted('id')
            packages = [(w.name, w.code) for w in work_packages[:3]] or [('Project mobilisation', 'SETUP'), ('Baseline programme', 'PLAN'), ('Site readiness', 'SITE')]
            for index, (package_name, package_code) in enumerate(packages):
                verbs = ('Confirm workfront and material readiness', 'Coordinate site execution', 'Review quality and measured progress')
                task = env['project.task'].create({'name': verbs[index] + ' — ' + package_name,
                    'project_id': project.id, 'stage_id': stages[min(index, len(stages)-1)].id,
                    'user_ids': [Command.set(project.user_id.ids)],
                    'date_deadline': today + timedelta(days=(2, 5, 8)[index]),
                    'description': '<p>Work package: '+escape(package_code or '')+'. Coordinate the programme, site records and responsible team. Use the linked project documents for controlled quantities and approvals.</p>'})
                added |= task
        if identity_fingerprint(env) != identity_before:
            raise RecoveryRejected('Existing users or access groups changed; sample refinement rolled back.')
        result = {'version': 1, 'company_id': company_id, 'task_ids': added.ids,
                  'projects_checked': len(projects), 'label_changes': labels,
                  'financial_integrity': verify_financial_baseline(env, baseline),
                  'accounting_posted': False, 'existing_tasks_changed': False, 'existing_users_and_groups_unchanged': True}
        params.set_str('jakh.sales_demo.manifest', json.dumps(dict(manifest, company=env.company.name)))
        params.set_str(KEY, json.dumps(result))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback(); env.invalidate_all()
    return result
