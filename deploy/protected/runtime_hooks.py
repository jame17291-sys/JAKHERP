"""Protected-profile hooks consumed by the patched native ERP, outside SQL.

Public bootstrap code, not a secret. Policy must be signed by the separately
trusted release authority. Existing ordinary runtimes do not import this module.
No hook alone establishes full ERP or hostile-host acceptance.
"""
from contextlib import contextmanager
from contextvars import ContextVar
import os
from pathlib import Path
import types

from .execution_policy import canonical, digest, Policy, Refused
from .secure_files import open_beneath
from .upgrade_plan import UpgradePlan

_policy = None
_policy_sha256 = None
_bundle_sha256 = None
_release_key = None
_vault = None
_upgrade_job = None
_registry_plan = ContextVar('protected_upgrade_plan', default=None)
_module_writes = ContextVar('protected_module_writes', default=False)
_release_xml_token = object()


def configure(envelope, trusted_key, expected_release, vault=None, *, bundle_sha256=None):
    global _policy, _policy_sha256, _bundle_sha256, _release_key, _vault
    if _policy is not None:
        raise Refused('runtime_policy_already_configured')
    verified = Policy.verified(envelope, trusted_key, expected_release)
    _policy_sha256 = digest(canonical(envelope))
    _bundle_sha256, _release_key = bundle_sha256, trusted_key
    _policy, _vault = verified, vault


def active():
    if _policy is None and os.environ.get('JAKH_PROTECTED_REQUIRED') == '1':
        raise Refused('signed_runtime_policy_required')
    return _policy is not None


def require_active():
    if not active():
        raise Refused('protected_runtime_not_configured')


def require_evaluation(source, context=None, *, mode='eval', access_model=None, release_xml=None):
    if not active():
        return
    if not isinstance(source, str):
        raise Refused('runtime_expression_refused')
    if (release_xml is _release_xml_token and _registry_plan.get() is not None
            and mode == 'eval' and access_model is None):
        return
    context = context or {}
    if access_model is not None:
        if not isinstance(access_model, str) or not access_model or mode != 'eval':
            raise Refused('invalid_access_domain_scope')
        purpose, target = 'access_domain', access_model
    elif mode == 'exec':
        if 'model' in context:
            purpose, target = 'server_action', context['model']._name
        elif 'self' in context:
            purpose, target = 'computed', context['self']._name
        else:
            raise Refused('unscoped_database_code')
    else:
        purpose, target = 'data', ''
    _policy.expression(source, purpose=purpose, target=target, mode=mode)


def template_identity(qweb, template):
    from lxml import etree
    element, _document, _ref = qweb._get_template(template)
    if isinstance(template, (str,int)):
        info = qweb._get_template_info(template)
        name = info.get('xmlid') or info.get('key') or str(info.get('id'))
    else:
        name = '<inline>'
    return name, etree.tostring(element, method='c14n', with_comments=False)


def require_template(qweb, template):
    if active():
        name, canonical_xml = template_identity(qweb, template)
        _policy.template(name, canonical_xml)


def require_module_change(method=None):
    if active() and not (_module_writes.get() and method in {
        'update_list', 'button_install', 'button_upgrade',
    }):
        raise Refused('use_signed_release_update')


def run_signed_upgrade(envelope, scope):
    """Run one registry migration inside an already verified offline process."""
    global _upgrade_job
    require_active()
    if (_upgrade_job is not None or _vault is None or scope.get('release') != _policy.release
            or scope.get('policy_sha256') != _policy_sha256
            or scope.get('bundle_sha256') != _bundle_sha256):
        raise Refused('upgrade_runtime_binding_mismatch')
    plan = UpgradePlan.verified(envelope, _release_key, scope)
    for name in plan.after:
        _policy.module(name)

    from odoo.orm.registry import Registry
    from odoo.tools import config
    if (config['db_name'] != [plan.database] or config['http_enable']
            or config['max_cron_threads'] or config['pre_upgrade_scripts'] or config['test_enable']):
        raise Refused('offline_only_upgrade')
    _upgrade_job = plan
    try:
        registry = Registry.new(plan.database, update_module=True, install_modules=sorted(plan.install),
                                upgrade_modules=sorted(plan.upgrade), new_db_demo=False)
        with registry.cursor() as cr:
            plan.require_after(cr)
    finally:
        _upgrade_job = None
    return {'before': len(plan.before), 'after': len(plan.after)}


def authorize_registry_upgrade(cr, update, install, upgrade, reinit, demo):
    if not active() or not update:
        return
    plan = _upgrade_job
    if (plan is None or set(install) != plan.install or set(upgrade) != plan.upgrade
            or reinit or demo or _registry_plan.get() is not None):
        raise Refused('use_signed_release_update')
    plan.require_before(cr)
    _registry_plan.set((plan, cr))


@contextmanager
def registry_module_writes(cr):
    if not active():
        yield
        return
    if _registry_plan.get() != (_upgrade_job, cr):
        raise Refused('use_signed_release_update')
    flag = _module_writes.set(True)
    try:
        yield
    finally:
        _module_writes.reset(flag)
    _upgrade_job.require_pending(cr)


def check_upgrade_module_states(cr):
    entry = _registry_plan.get()
    if entry is not None:
        plan, cursor = entry
        if plan is not _upgrade_job or cursor is not cr:
            raise Refused('upgrade_registry_mismatch')
        plan.require_pending(cr)


def registry_xml_origin(cr, module, stream):
    """Accept only a native file descriptor from the measured addon tree."""
    entry = _registry_plan.get()
    if entry is None:
        return None
    plan, cursor = entry
    if plan is not _upgrade_job or cursor is not cr or module not in plan.after:
        raise Refused('unapproved_release_xml_origin')
    try:
        file = Path(stream.name).resolve(strict=True)
        path_stat, fd_stat = file.stat(), os.fstat(stream.fileno())
        for root in addon_paths(()):
            module_root = Path(root) / module
            if (file.is_relative_to(module_root) and file.is_file() and file.suffix == '.xml'
                    and (path_stat.st_dev, path_stat.st_ino) == (fd_stat.st_dev, fd_stat.st_ino)):
                return _release_xml_token
    except (AttributeError, OSError, TypeError, ValueError):
        pass
    raise Refused('unapproved_release_xml_origin')


def addon_paths(paths):
    if not active():
        return paths
    # Both directories belong to the immutable application image, never its
    # customer-controlled data/filestore mount. Do not include data_dir/addons.
    import odoo
    framework = Path(odoo.__file__).resolve().parent
    runtime = Path(__file__).resolve().parent.parent
    if framework.parent != runtime or framework.name not in ('odoo', 'jakh_erp'):
        raise Refused('unexpected_framework_package')
    return (str(framework/'addons'), str(runtime.parent/'addons'))


def require_module_load(name):
    if not active():
        return
    _policy.module(name)
    from odoo.modules.module import Manifest
    manifest=Manifest.for_addon(name)
    roots=tuple(Path(p).resolve() for p in addon_paths(()))
    if not manifest or not any(Path(manifest.path).resolve().is_relative_to(root) for root in roots):
        raise Refused('customer_supplied_module_path')


def attachment_open(root, filename):
    require_active()
    return open_beneath(root, filename)


def stream_open(stream):
    root = getattr(stream, 'jakh_filestore', None)
    return attachment_open(root, stream.path) if active() and root else open(stream.path, 'rb')


def send_file(send, stream, kwargs):
    root = getattr(stream, 'jakh_filestore', None)
    if not active() or not root:
        return send(stream.path, **kwargs)
    # Keep the validated inode pinned while native send_file opens its own FD.
    # Preserve native range/conditional/file-size handling without loading a
    # large attachment into RAM. Never delegate the path to an external proxy.
    with attachment_open(root, stream.path) as file:
        base = '/proc/self/fd' if os.path.isdir('/proc/self/fd') else '/dev/fd'
        options = {**kwargs, 'use_x_sendfile':False}
        return send(base+'/'+str(file.fileno()), **options)


def migration(path, module_name):
    if _vault is None:
        return None
    # Only scripts in the exact encrypted source inventory are dispatched.
    parts = Path(path).parts
    for index, part in enumerate(parts):
        if part.startswith('jakh_') and index+1 < len(parts) and parts[index+1] == 'migrations':
            relative = 'addons/'+'/'.join(parts[index:])
            module = types.ModuleType(module_name)
            _vault.exec_migration(relative, module.__dict__)
            return module
    return None


def public_error(error, lang='en_US'):
    # Do not forward expression text, native source, tokens, stack locals or
    # tracebacks. A product wrapper can retain its request/audit identifier.
    if lang.startswith('ar'):
        return 'هذه العملية غير مسموح بها في هذه النسخة المحمية. استخدم أدوات إعداد جاخ أو تحديثاً معتمداً.'
    return 'This operation is unavailable in this protected installation. Use JAKH setup tools or an approved update.'


def serialize_error(error):
    import time
    module = type(error).__module__
    approved = module in ('odoo.exceptions', 'jakh_erp.exceptions')
    message = str(error) if approved else public_error(error)
    return {'name':module+'.'+type(error).__name__, 'message':message,
            'arguments':error.args if approved else (message,), 'timestamp':int(time.time()),
            'context':{}, 'debug':''}
