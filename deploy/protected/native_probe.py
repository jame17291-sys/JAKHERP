"""Owned-canary attack checks using actual selected native function bodies.

No retained ERP process/DB or real secret is touched. This reproduces the file
boundary with native functions; it is not a complete HTTP/ORM/hardware test.
"""
import ast
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from . import native_patch, runtime_hooks


def reader_namespace(source):
    tree=ast.parse(source)
    attachment=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='IrAttachment')
    full=next(n for n in attachment.body if isinstance(n,ast.FunctionDef) and n.name=='_full_path')
    full.decorator_list=[]
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='LocalBinaryFile')
    cls.body=[n for n in cls.body if (isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='__slots__' for t in n.targets))
              or (isinstance(n,ast.FunctionDef) and n.name in ('__init__','open','content'))]
    module=ast.Module(body=[ast.ImportFrom(module='__future__',names=[ast.alias(name='annotations')],level=0),full,cls],type_ignores=[])
    ast.fix_missing_locations(module)
    namespace={'os':os,'stat':stat,'re':re,'BinaryValue':object,'GC_FILE_SUFFIX':'.__gc'}
    exec(compile(module,'<native-attachment-canary>','exec'),namespace)
    return namespace


def check_attachment_boundary(native_package):
    path=Path(native_package)/'addons/base/models/ir_attachment.py'
    original=path.read_text(); modified,_=native_patch.transform('addons/base/models/ir_attachment.py',original)
    baseline=reader_namespace(original); guarded=reader_namespace(modified)
    with tempfile.TemporaryDirectory(prefix='jakh-owned-canary-') as temporary:
        root=Path(temporary).resolve();store=root/'filestore';store.mkdir()
        private=root/'private-canary';private.write_bytes(b'owned-synthetic-private-source')
        valid=store/'valid';valid.write_bytes(b'normal-customer-document')
        link=store/'linked';link.symlink_to(private)
        def read(ns,name):
            record=SimpleNamespace(store_fname=name,checksum='synthetic',name='synthetic',_filestore=lambda:str(store))
            record._full_path=lambda value:ns['_full_path'](record,value)
            return ns['LocalBinaryFile'](record).content
        baseline_leaked=read(baseline,'linked')==private.read_bytes()
        with patch.dict(sys.modules,{'jakh_runtime_protection':runtime_hooks}), patch.object(runtime_hooks,'_policy',object()):
            legitimate=read(guarded,'valid')==valid.read_bytes()
            try:
                read(guarded,'linked')
            except OSError:
                denied=True
            else:
                denied=False
        return {'scope':'actual native attachment function bodies with owned synthetic canary',
            'baseline_read_outside_filestore_via_symlink':baseline_leaked,
            'patched_native_read_denied':denied,'legitimate_document_read_unchanged':legitimate,
            'full_http_orm_tested':False,'customer_host_hardware_tested':False,'real_secrets_read':False}
