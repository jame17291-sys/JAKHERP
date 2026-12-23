"""Guided demo transport tests. Never make live requests."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('demo_gemini', Path(__file__).resolve().parents[1] /
                                             'addons/jakh_assistant/lib/demo_gemini.py')
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)


class GuidedDemo(unittest.TestCase):
    def test_key_is_scoped(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(demo, 'CREDENTIAL', Path(folder) / 'fixture'):
            self.assertIsNone(demo.key('demo'))
            demo.CREDENTIAL.write_text('demo\nfixture')
            self.assertIsNone(demo.key('subscriber'))
            self.assertEqual(demo.key('demo'), 'fixture')
            demo.CREDENTIAL.write_text('invalid')
            self.assertIsNone(demo.key('demo'))

    @patch.object(demo.http.client, 'HTTPSConnection')
    def test_bilingual(self, post):
        post.return_value.getresponse.return_value.status = 200
        for lang, name, reply in [('en', 'English', 'Margin is 15%.'), ('ar', 'Arabic', 'هامش الربح 15٪.')]:
            post.return_value.getresponse.return_value.read.return_value = json.dumps({'candidates': [{'finishReason': 'STOP', 'content': {
                'parts': [{'thought': True, 'text': 'hidden'}, {'text': reply}]}}]})
            for question in demo.QUESTIONS[lang]:
                self.assertEqual(demo.generate('fixture', lang, question), (reply, ''))
                post.assert_called_with(demo.HOST, timeout=25)
                call = post.return_value.request.call_args
                self.assertEqual(call.args, ('POST', demo.PATH))
                self.assertEqual(call.kwargs['headers']['x-goog-api-key'], 'fixture')
                self.assertNotIn(b'fixture', call.kwargs['body'])
                prompt = json.loads(call.kwargs['body'])['contents'][0]['parts'][0]['text']
                self.assertIn(name, prompt)
                self.assertTrue(prompt.endswith(question))
        self.assertEqual(post.call_count, 10)

    @patch.object(demo.http.client, 'HTTPSConnection')
    def test_blocks_custom_text_and_missing_key(self, post):
        for language in ('en', 'ar'):
            question = demo.QUESTIONS[language][0]
            self.assertEqual(demo.generate('fixture', language, question + ' private'), ('', 'invalid_sample'))
            self.assertEqual(demo.generate(None, language, question), ('', 'invalid_sample'))
        post.assert_not_called()

    @patch.object(demo.time, 'sleep')
    @patch.object(demo.http.client, 'HTTPSConnection')
    def test_one_retry(self, post, sleep):
        connection = post.return_value
        reply = connection.getresponse.return_value
        reply.status = 200
        reply.read.return_value = json.dumps({'candidates': [{'finishReason': 'STOP',
            'content': {'parts': [{'text': '76,000'}]}}]}).encode()
        connection.request.side_effect = [TimeoutError(), None]
        self.assertEqual(demo.generate('fixture', 'ar', demo.QUESTIONS['ar'][1]), ('76,000', ''))
        self.assertEqual(post.call_count, 2)
        sleep.assert_called_once_with(1)
        connection.request.side_effect = OSError()
        self.assertEqual(demo.generate('fixture', 'en', demo.QUESTIONS['en'][1]), ('', 'transport'))
        self.assertEqual(post.call_count, 4)

    @patch.object(demo.time, 'sleep')
    @patch.object(demo.http.client, 'HTTPSConnection')
    def test_no_fallback_or_redirect(self, post, sleep):
        for code in (429, 302, 500, 200):
            post.return_value.getresponse.return_value.status = code
            post.return_value.getresponse.return_value.read.return_value = json.dumps({'candidates': []})
            before = post.call_count
            expected = {429: 'rate_limited', 500: 'temporary'}.get(code, 'connection')
            self.assertEqual(demo.generate('fixture', 'en', demo.QUESTIONS['en'][0]), ('', expected))
            self.assertEqual(post.call_count - before, 2 if code == 500 else 1)
        sleep.assert_called_once_with(1)
