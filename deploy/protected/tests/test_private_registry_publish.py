import unittest
from deploy.protected.private_registry_publish import approved_url,NoRedirect,PREFIX,HOST,Registry,UPLOAD_PREFIX

class RegistryBoundaries(unittest.TestCase):
    def test_only_exact_private_test_repository_receives_uploads(self):
        for url in ('http://'+HOST+'/v2/x','https://attacker.invalid/'+PREFIX,
                    'https://'+HOST+'@attacker.invalid/v2/x',
                    'https://'+HOST+'/v2/production/repo/image/blobs/uploads/',
                    PREFIX+'blobs/uploads/id#fragment'):
            with self.subTest(url=url),self.assertRaises(ValueError):approved_url(url)
        self.assertEqual(approved_url(PREFIX+'blobs/uploads/id?state=synthetic'),PREFIX+'blobs/uploads/id?state=synthetic')
    def test_authentication_cannot_be_redirected_to_another_service(self):
        for url in ('https://attacker.invalid/v2/token','https://'+HOST+'/v2/other'):
            with self.assertRaises(ValueError):approved_url(url,token=True)
        self.assertEqual(approved_url('https://'+HOST+'/v2/token',token=True),'https://'+HOST+'/v2/token')
    def test_google_artifact_upload_path_is_bound_to_exact_test_repository(self):
        self.assertEqual(approved_url(UPLOAD_PREFIX+'synthetic-upload'),UPLOAD_PREFIX+'synthetic-upload')
        for url in (UPLOAD_PREFIX.replace('jakh-hardware-261124','production')+'upload',
                    UPLOAD_PREFIX+'../escape',UPLOAD_PREFIX+'%2e%2e/escape'):
            with self.assertRaises(ValueError):approved_url(url)
    def test_redirects_refused_instead_of_forwarding_auth_headers(self):
        with self.assertRaisesRegex(ValueError,'registry_redirect_refused'):NoRedirect().redirect_request(None,None,None,None,None,None)
    def test_unknown_tag_cannot_be_changed(self):
        registry=object.__new__(Registry)
        with self.assertRaisesRegex(ValueError,'unapproved_registry_tag'):registry.manifest('production',b'{}')
    def test_token_challenge_must_target_same_registry(self):
        registry=object.__new__(Registry)
        with self.assertRaises(ValueError):registry.authorize('Bearer realm="https://attacker.invalid/v2/token",service="'+HOST+'"')
