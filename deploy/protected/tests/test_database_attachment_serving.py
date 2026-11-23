"""DB-backed assets must return bytes while real URL attachments still redirect."""
import unittest
from types import SimpleNamespace
from deploy.protected.prepare_serving import database_attachment_stream

SOURCE = '''class IrAttachment:
    def _to_http_stream(self):
        if self.store_fname:
            return Stream(type='path', path=self.store_fname)
        elif self.url:
            return Stream(type='url', url=self.url)
        data = self.raw.content
        return Stream(type='data', data=data)
'''

class DatabaseAttachmentServing(unittest.TestCase):
    def stream(self, **values):
        namespace = {'Stream': lambda **kw: kw}
        exec(compile(database_attachment_stream(SOURCE), '<public-native-fixture>', 'exec'), namespace)
        record = namespace['IrAttachment']()
        defaults = dict(store_fname=False, url='/web/assets/a.css', db_datas=b'body{}', raw=SimpleNamespace(content=b'body{}'))
        defaults.update(values)
        for key, value in defaults.items():
            setattr(record, key, value)
        return record._to_http_stream()

    def test_database_asset_identifying_url_never_redirects_to_itself(self):
        self.assertEqual(self.stream(), {'type': 'data', 'data': b'body{}'})

    def test_real_url_without_database_bytes_keeps_redirect(self):
        self.assertEqual(self.stream(db_datas=False), {'type': 'url', 'url': '/web/assets/a.css'})

    def test_filestore_path_remains_native(self):
        self.assertEqual(self.stream(store_fname='abc/file'), {'type': 'path', 'path': 'abc/file'})

    def test_repeated_preparation_is_idempotent_and_unknown_shape_refused(self):
        patched = database_attachment_stream(SOURCE)
        self.assertEqual(database_attachment_stream(patched), patched)
        with self.assertRaises(ValueError):
            database_attachment_stream(SOURCE.replace('elif self.url:', 'elif self.url is not None:'))
