"""Prepare native protection hooks in a NEW copy of the selected source tree.

The source remains LGPL; modifications and hashes are recorded for a matching
source offer. This is an internal evaluation build, not distribution clearance.
Use the chosen verified source tree; retained/demo/runtime files are never edited.
"""
import ast
import hashlib
import json
from pathlib import Path
import shutil


def insert(function, statements):
    offset = 1 if (function.body and isinstance(function.body[0], ast.Expr)
        and isinstance(function.body[0].value, ast.Constant) and isinstance(function.body[0].value.value, str)) else 0
    function.body[offset:offset] = ast.parse(statements).body


def transform(relative, source):
    tree = ast.parse(source)
    patches = []
    if relative == 'tools/safe_eval/evaluation.py':
        fn = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name == 'safe_eval')
        insert(fn, 'from jakh_runtime_protection import require_evaluation\nrequire_evaluation(expr, context, mode=mode)')
        patches.append('database-expression-authorization')
    elif relative == 'addons/base/models/ir_qweb.py':
        cls = next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name == 'IrQweb')
        fn = next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name == '_generate_code_uncached')
        insert(fn, 'from jakh_runtime_protection import require_template\nrequire_template(self, template)')
        patches.append('database-template-authorization')
    elif relative == 'addons/base/models/ir_attachment.py':
        cls = next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name == 'LocalBinaryFile')
        slots = next(n for n in cls.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='__slots__' for t in n.targets))
        slots.value.elts.append(ast.Constant('__jakh_root'))
        init = next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name == '__init__')
        insert(init, 'self.__jakh_root = record._filestore()')
        fn = next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name == 'open')
        # Honor cached contents first; protect the actual filesystem read,
        # never a check-then-open path susceptible to symlink replacement.
        original = next(n for n in fn.body if isinstance(n,ast.Return) and isinstance(n.value,ast.Call)
                        and isinstance(n.value.func,ast.Name) and n.value.func.id=='open')
        i = fn.body.index(original)
        fn.body[i:i] = ast.parse('from jakh_runtime_protection import active, attachment_open\nif active():\n    return attachment_open(self.__jakh_root, self.__path)').body
        patches.append('descriptor-relative-attachment-read')
        owner = next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='IrAttachment')
        http = next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name=='_to_http_stream')
        marked = 0
        for call in ast.walk(http):
            if (isinstance(call,ast.Call) and isinstance(call.func,ast.Name) and call.func.id=='Stream'
                    and any(k.arg=='type' and isinstance(k.value,ast.Constant) and k.value.value=='path' for k in call.keywords)):
                call.keywords.append(ast.keyword(arg='jakh_filestore',value=ast.parse('self._filestore()',mode='eval').body))
                marked += 1
        if marked != 1: raise ValueError('attachment-http-hook-mismatch')
        patches.append('http-attachment-root-binding')
    elif relative == 'addons/base/models/ir_module.py':
        protected = {'button_install','button_immediate_install','button_reset_state',
            'button_uninstall','button_immediate_uninstall','button_uninstall_wizard',
            'button_upgrade','button_immediate_upgrade','update_list'}
        found = set()
        for cls in tree.body:
            if isinstance(cls,ast.ClassDef):
                for fn in cls.body:
                    if isinstance(fn,ast.FunctionDef) and fn.name in protected:
                        insert(fn,'from jakh_runtime_protection import require_module_change\nrequire_module_change()')
                        found.add(fn.name)
        if found != protected:
            raise ValueError('module-control-hook-mismatch')
        patches.extend(sorted(found))
    elif relative == 'modules/module.py':
        fn = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='load_script')
        insert(fn, 'from jakh_runtime_protection import migration\nprotected = migration(path, module_name)\nif protected is not None:\n    return protected')
        patches.append('encrypted-migration-dispatch')
        load=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='load_openerp_module')
        insert(load,'from jakh_runtime_protection import require_module_load\nrequire_module_load(module_name)')
        initialize=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='initialize_sys_path')
        loop=next(n for n in initialize.body if isinstance(n,ast.For) and isinstance(n.target,ast.Name) and n.target.id=='path')
        loop.iter=ast.Call(func=ast.parse('__import__("jakh_runtime_protection").addon_paths',mode='eval').body,
                           args=[loop.iter],keywords=[])
        patches.extend(['signed-startup-module-allowlist','exclude-customer-addon-directory'])
    elif relative == 'addons/base_import_module/models/ir_module.py':
        found=set()
        for node in ast.walk(tree):
            if isinstance(node,ast.FunctionDef) and node.name in ('_import_zipfile','_import_module','button_immediate_install_app'):
                insert(node,'from jakh_runtime_protection import require_module_change\nrequire_module_change()')
                found.add(node.name)
        if len(found)!=3: raise ValueError('module-upload-hook-mismatch')
        patches.append('uploaded-module-execution-block')
    elif relative == 'http/stream.py':
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Stream')
        read=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='read')
        context=next(n for n in ast.walk(read) if isinstance(n,ast.With))
        context.items[0].context_expr=ast.parse('__import__("jakh_runtime_protection").stream_open(self)',mode='eval').body
        response=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='get_response')
        patched=0
        for call in ast.walk(response):
            if (isinstance(call,ast.Call) and isinstance(call.func,ast.Name) and call.func.id=='_send_file'
                    and call.args and isinstance(call.args[0],ast.Attribute) and call.args[0].attr=='path'):
                call.func=ast.parse('__import__("jakh_runtime_protection").send_file',mode='eval').body
                call.args=[ast.Name('_send_file',ast.Load()),ast.Name('self',ast.Load()),ast.Name('send_file_kwargs',ast.Load())]
                call.keywords=[];patched+=1
        if patched!=1: raise ValueError('http-file-response-hook-mismatch')
        patches.append('descriptor-pinned-http-stream')
    elif relative == 'http/dispatcher.py':
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='serialize_exception')
        insert(fn,'from jakh_runtime_protection import active, serialize_error\nif active():\n    return serialize_error(exception)')
        patches.append('source-free-client-exceptions')
    else:
        raise ValueError('unapproved_native_patch')
    ast.fix_missing_locations(tree)
    result = ast.unparse(tree)+'\n'
    compile(result, relative, 'exec')
    # Preserve the original file in the source offer. The generated file also
    # retains the upstream copyright/licence reference, never new ownership.
    leading=[]
    for line in source.splitlines():
        if line.strip() and not line.lstrip().startswith('#'): break
        leading.append(line)
    return '\n'.join(leading)+'\n# Modified for JAKH internal security evaluation; original licence retained.\n'+result, patches


FILES = ('tools/safe_eval/evaluation.py','addons/base/models/ir_qweb.py',
    'addons/base/models/ir_attachment.py','addons/base/models/ir_module.py','modules/module.py',
    'addons/base_import_module/models/ir_module.py','http/stream.py','http/dispatcher.py')


def prepare(source, destination):
    source, destination = Path(source).resolve(strict=True), Path(destination)
    if destination.exists() or destination.is_symlink() or destination.resolve().is_relative_to(source):
        raise ValueError('new_nonoverlapping_protected_source_required')
    if not (source/'__main__.py').is_file():
        raise ValueError('native_package_root_required')
    receipt = {'purpose':'internal-real-erp-security-evaluation', 'customer_distribution_approved':False,
               'upstream_license':'LGPL-3.0', 'files':[]}
    # Validate every patch before copying or mutating any output.
    changed = {}
    for name in FILES:
        path=source/name
        if path.is_symlink(): raise ValueError('native_source_symlink_refused')
        original=path.read_text(); updated, hooks=transform(name,original)
        changed[name]=(original,updated)
        receipt['files'].append({'path':name,'original_sha256':hashlib.sha256(original.encode()).hexdigest(),
            'modified_sha256':hashlib.sha256(updated.encode()).hexdigest(),'hooks':hooks})
    shutil.copytree(source,destination,symlinks=True)
    offer=destination/'jakh-protection-source-offer';offer.mkdir()
    for notice in ('LICENSE','COPYRIGHT'):
        if (source.parent/notice).is_file(): shutil.copyfile(source.parent/notice,offer/notice)
    for name,(original,updated) in changed.items():
        target=offer/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(original)
        (destination/name).write_text(updated)
    (offer/'modifications.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt
