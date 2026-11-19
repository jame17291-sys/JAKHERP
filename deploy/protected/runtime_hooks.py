"""Protected-profile hooks consumed by the patched native ERP, outside SQL.

Public bootstrap code, not a secret. Policy must be signed by the separately
trusted release authority. Existing ordinary runtimes do not import this module.
No hook alone establishes full ERP or hostile-host acceptance.
"""
import os
from pathlib import Path
import types

from .execution_policy import Policy, Refused
from .secure_files import open_beneath

_policy = None
_vault = None


def configure(envelope, trusted_key, expected_release, vault=None):
    global _policy, _vault
    if _policy is not None:
        raise Refused('runtime_policy_already_configured')
    verified = Policy.verified(envelope, trusted_key, expected_release)
    _policy, _vault = verified, vault


def active():
    if _policy is None and os.environ.get('JAKH_PROTECTED_REQUIRED') == '1':
        raise Refused('signed_runtime_policy_required')
    return _policy is not None


def require_active():
    if not active():
        raise Refused('protected_runtime_not_configured')


def require_evaluation(source, context=None, *, mode='eval'):
    if not active():
        return
    if not isinstance(source, str):
        raise Refused('runtime_expression_refused')
    context = context or {}
    if mode == 'exec':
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


def require_module_change():
    if active():
        raise Refused('use_signed_release_update')


def addon_paths(paths):
    if not active():
        return paths
    # Both directories belong to the immutable application image, never its
    # customer-controlled data/filestore mount. Do not include data_dir/addons.
    runtime=Path(__file__).resolve().parent.parent
    return (str(runtime/'odoo/addons'),str(runtime.parent/'addons'))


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
