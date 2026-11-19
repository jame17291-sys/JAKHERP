import ast
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from deploy.protected import native_patch, native_probe, runtime_hooks


class NativeProtectionHookTests(unittest.TestCase):
    def test_native_attachment_canary_reproduction_and_defence(self):
        # The standalone runner supplies the selected native package path;
        # this portable fixture has the same relevant APIs, not a claim about
        # the whole native ERP. Actual native source is probed separately.
        source='''import os, re, stat
class IrAttachment:
    def _full_path(self, path):
        return os.path.join(self._filestore(), re.sub(r'[.:]', '', path).strip('/\\\\'))
    def _to_http_stream(self):
        return Stream(type='path',path=self._full_path(self.store_fname))
class LocalBinaryFile(BinaryValue):
    __slots__=('__path','__content')
    def __init__(self,record):
        self.__path=record._full_path(record.store_fname)
        self.__content=None
    def open(self):
        if self.__content is not None:
            return super().open()
        return open(self.__path,'rb')
    @property
    def content(self):
        with self.open() as f:
            return f.read()
'''
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);path=root/'addons/base/models/ir_attachment.py'
            path.parent.mkdir(parents=True);path.write_text(source)
            result=native_probe.check_attachment_boundary(root)
        self.assertTrue(result['baseline_read_outside_filestore_via_symlink'])
        self.assertTrue(result['patched_native_read_denied'])
        self.assertTrue(result['legitimate_document_read_unchanged'])

    def test_http_transfer_uses_pinned_descriptor_and_disables_proxy_path_handoff(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();path=root/'document';path.write_bytes(b'customer document')
            stream=type('TestStream',(),{'jakh_filestore':str(root),'path':str(path)})()
            def send(fdpath,**kwargs):
                self.assertFalse(kwargs['use_x_sendfile'])
                self.assertTrue(fdpath.startswith(('/proc/self/fd/','/dev/fd/')))
                return Path(fdpath).read_bytes()
            with patch.object(runtime_hooks,'_policy',object()):
                self.assertEqual(runtime_hooks.send_file(send,stream,{'use_x_sendfile':True}),b'customer document')

    def test_required_profile_refuses_silent_unprotected_start(self):
        with patch.dict(runtime_hooks.os.environ,{'JAKH_PROTECTED_REQUIRED':'1'}), \
                patch.object(runtime_hooks,'_policy',None):
            with self.assertRaises(ValueError):runtime_hooks.active()

    def test_unknown_native_errors_never_forward_source_or_tracebacks(self):
        result=runtime_hooks.serialize_error(ValueError('synthetic-private-source-sentinel'))
        self.assertNotIn('sentinel',str(result))
        self.assertEqual(result['debug'],'')
        self.assertEqual(result['context'],{})
