"""Offline additive examples for the retained public demonstration, not customers.

Default rolls back. An explicit release controller must checkpoint first, stop
HTTP/cron, run on its matched isolated copy, verify it, then repeat under the
same guards before commit. Existing examples are never reset or silently rebuilt.
"""
import json
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from seed_construction_demo import offline_only
from seed_connected_demo import require_exclusive_database
from expand_sales_demo import Coverage, financial_baseline, verify_financial_baseline
from demo_feature_profile import run as feature_profile
from demo_material_walkthrough import create as material_walkthrough

KEY = 'jakh.sales_demo.readiness.v2'
PORTAL_KEY = 'jakh.sales_demo.portal_walkthrough.v1'
PRESENTATION_KEY = 'jakh.sales_demo.presentation_examples.v1'
SUPPORT_KEY = 'jakh.sales_demo.supporting_examples.v1'


def require_demo(env):
    if env.su or not env.user.has_group('jakh_core.group_platform_owner'):
        raise AccessError('Use the normal platform owner; demo examples never run as superuser.')
    params = env['ir.config_parameter'].sudo()
    manifest = json.loads(params.get_str('jakh.sales_demo.manifest') or '{}')
    if (not params.get_bool('jakh_branding.demonstration_database')
            or manifest.get('scenario') != 'jakh-sales-demo-v3'
            or not manifest.get('company_id')
            or env.companies.ids != [manifest['company_id']]):
        raise UserError('Only the retained marked sales-demo company may receive these examples.')
    require_exclusive_database(env)
    return params, manifest


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    previous = params.get_str(KEY)
    if previous:
        previous = json.loads(previous)
        for record in previous['records'].values():
            existing = env[record['model']].with_context(active_test=False).browse(record['ids']).exists()
            if len(existing) != len(record['ids']):
                raise UserError('A saved walkthrough record is missing; review rather than reseed.')
        feature_profile(env)
        return dict(previous, already_present=True)
    before = financial_baseline(env)
    queued_before = set(env['mail.mail'].sudo().search([]).ids)
    Thread = type(env['mail.thread'])
    with offline_only(), env.cr.savepoint(), patch.object(Thread, '_notify_thread', return_value={}):
        features = feature_profile(env)
        coverage = Coverage(env, manifest)
        material = material_walkthrough(coverage)
        integrity = verify_financial_baseline(env, before)
        if set(env['mail.mail'].sudo().search([]).ids) != queued_before:
            raise UserError('Demo preparation queued outgoing mail; transaction refused.')
        result = {'stage': 'demo-readiness-extension', 'version': 2,
                  'records': coverage.records, 'material': material, 'features': features,
                  'integrity': integrity, 'mail_queued': False, 'customer_seeding': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def run_portals(env, *, commit=False):
    """Append one explicit scoped portal walkthrough after the material phase."""
    params, manifest = require_demo(env)
    material = json.loads(params.get_str(KEY) or '{}')
    if not material.get('records'):
        raise UserError('Complete the retained material walkthrough before its portal examples.')
    prior = params.get_str(PORTAL_KEY)
    if prior:
        result = json.loads(prior)
        for record in result['records'].values():
            if len(env[record['model']].with_context(active_test=False).browse(record['ids']).exists()) != len(record['ids']):
                raise UserError('Saved portal evidence is missing; inspect rather than reseed.')
        return dict(result, already_present=True)
    from demo_portal_walkthrough import create
    before = financial_baseline(env)
    queued_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        coverage = Coverage(env, manifest)
        summary = create(coverage, material['records'])
        integrity = verify_financial_baseline(env, before)
        if set(env['mail.mail'].sudo().search([]).ids) != queued_before:
            raise UserError('Portal examples queued mail; transaction refused.')
        result = {'stage': 'demo-portal-walkthrough', 'records': coverage.records,
                  'summary': summary, 'integrity': integrity, 'mail_queued': False}
        params.set_str(PORTAL_KEY, json.dumps(result, sort_keys=True))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def run_presentations(env, *, commit=False):
    params, manifest = require_demo(env)
    material = json.loads(params.get_str(KEY) or '{}')
    if not material.get('records'):
        raise UserError('Complete the retained material walkthrough before its presentation examples.')
    prior = params.get_str(PRESENTATION_KEY)
    if prior:
        result = json.loads(prior)
        for record in result['records'].values():
            if len(env[record['model']].with_context(active_test=False).browse(record['ids']).exists()) != len(record['ids']):
                raise UserError('Saved presentation examples are missing; inspect rather than reseed.')
        return dict(result, already_present=True)
    from demo_presentation_examples import create
    before = financial_baseline(env)
    queued_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        coverage = Coverage(env, manifest)
        summary = create(coverage, material['records'])
        integrity = verify_financial_baseline(env, before)
        if set(env['mail.mail'].sudo().search([]).ids) != queued_before:
            raise UserError('Presentation examples queued mail; transaction refused.')
        result = {'stage': 'demo-presentation-examples', 'records': coverage.records,
                  'summary': summary, 'integrity': integrity, 'mail_queued': False}
        params.set_str(PRESENTATION_KEY, json.dumps(result, sort_keys=True))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def run_supporting(env, *, commit=False):
    params, manifest = require_demo(env)
    presentation = json.loads(params.get_str(PRESENTATION_KEY) or '{}')
    if not presentation.get('records'):
        raise UserError('Complete the retained presentation examples before supporting queues.')
    prior = params.get_str(SUPPORT_KEY)
    if prior:
        result = json.loads(prior)
        for record in result['records'].values():
            if len(env[record['model']].with_context(active_test=False).browse(record['ids']).exists()) != len(record['ids']):
                raise UserError('Saved supporting examples are missing; inspect rather than reseed.')
        return dict(result, already_present=True)
    from demo_supporting_examples import create
    before = financial_baseline(env)
    queued_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        coverage = Coverage(env, manifest)
        summary = create(coverage, presentation['records'])
        integrity = verify_financial_baseline(env, before)
        if set(env['mail.mail'].sudo().search([]).ids) != queued_before:
            raise UserError('Supporting examples queued mail; transaction refused.')
        result = {'stage': 'demo-supporting-examples', 'records': coverage.records,
                  'summary': summary, 'integrity': integrity, 'mail_queued': False}
        params.set_str(SUPPORT_KEY, json.dumps(result, sort_keys=True))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result
