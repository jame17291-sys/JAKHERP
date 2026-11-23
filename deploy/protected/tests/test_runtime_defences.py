import base64
import json
import os
from pathlib import Path
import tempfile
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from deploy.protected import execution_policy as gate, secure_files


class RuntimeDefenceTests(unittest.TestCase):
    def policy(self):
        spec = {'schema':1, 'release':'internal-r1', 'modules':['base','jakh_estimate'], 'expressions':[
            {'purpose':'server_action','target':'jakh.estimate','mode':'exec',
             'sha256':gate.digest('model.review()')},
            {'purpose':'access_domain','target':'res.partner','mode':'eval',
             'sha256':gate.digest("[('company_id', 'in', company_ids)]")}],
            'templates':[{'template':'jakh.report','sha256':gate.digest(b'<t>trusted</t>')}]}
        key = Ed25519PrivateKey.generate()
        envelope = {'policy':spec,'signature':base64.b64encode(key.sign(gate.canonical(spec))).decode()}
        return gate.Policy.verified(envelope, key.public_key(), 'internal-r1'), envelope, key

    def test_only_signed_code_for_exact_purpose_model_and_mode_is_allowed(self):
        policy, _, _ = self.policy()
        policy.expression('model.review()',purpose='server_action',target='jakh.estimate',mode='exec')
        for purpose,target,mode,source in [('computed','jakh.estimate','exec','model.review()'),
            ('server_action','res.users','exec','model.review()'),
            ('server_action','jakh.estimate','eval','model.review()'),
            ('server_action','jakh.estimate','exec','model.read_source()')]:
            with self.assertRaises(gate.Refused):
                policy.expression(source,purpose=purpose,target=target,mode=mode)

    def test_sql_style_policy_edit_cannot_be_resigned_by_the_customer(self):
        _, envelope, key = self.policy()
        envelope['policy']['expressions'][0]['sha256'] = gate.digest('steal_source()')
        with self.assertRaises(gate.Refused):
            gate.Policy.verified(envelope,key.public_key(),'internal-r1')

    def test_literals_work_but_unapproved_calls_attributes_and_exec_are_denied(self):
        policy,_,_ = self.policy()
        policy.expression("[('active','=',True)]",purpose='data',target='',mode='eval')
        for source in ("open('/private').read()", 'env.registry', '__import__("os")', '[x for x in range(3)]'):
            with self.assertRaises(gate.Refused):
                policy.expression(source,purpose='data',target='',mode='eval')

    def test_signed_access_domain_is_limited_to_its_model_and_native_call_site(self):
        policy, _, _ = self.policy()
        domain = "[('company_id', 'in', company_ids)]"
        policy.expression(domain, purpose='access_domain', target='res.partner', mode='eval')
        policy.expression("[('active', '=', True)]", purpose='access_domain', target='res.partner', mode='eval')
        for purpose, target, source in (('data', '', domain), ('access_domain', 'res.users', domain),
                                        ('access_domain', 'res.partner', domain.replace('in', 'not in'))):
            with self.assertRaises(gate.Refused):
                policy.expression(source, purpose=purpose, target=target, mode='eval')

    def test_designer_can_apply_only_its_fixed_company_scope_to_new_screens(self):
        policy, _, _ = self.policy()
        scope = gate.DESIGNER_COMPANY_DOMAIN
        policy.expression(scope, purpose='access_domain', target='x_jakh_s42', mode='eval')
        for target, source in (('res.users', scope), ('x_jakh_s42x', scope),
                               ('x_jakh_s42', scope.replace('company_ids', 'user.company_ids.ids'))):
            with self.assertRaises(gate.Refused):
                policy.expression(source, purpose='access_domain', target=target, mode='eval')

    def test_changed_qweb_template_is_refused(self):
        policy,_,_ = self.policy()
        policy.template('jakh.report',b'<t>trusted</t>')
        for name,body in [('another.report',b'<t>trusted</t>'),('jakh.report',b'<t t-out="read_source()"/>')]:
            with self.assertRaises(gate.Refused): policy.template(name,body)

    def test_customer_cannot_add_a_startup_module_to_the_signed_list(self):
        policy,envelope,key=self.policy()
        policy.module('jakh_estimate')
        with self.assertRaises(gate.Refused):policy.module('customer_injected_code')
        envelope['policy']['modules'].append('customer_injected_code')
        with self.assertRaises(gate.Refused):
            gate.Policy.verified(envelope,key.public_key(),'internal-r1')

    def test_regular_attachment_can_be_read_but_symlink_to_private_source_is_blocked(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder).resolve(); files=root/'filestore'; files.mkdir()
            secret=root/'private-canary'; secret.write_bytes(b'private-source-canary')
            valid=files/'valid'; valid.write_bytes(b'customer-document')
            with secure_files.open_beneath(str(files),str(valid)) as stream:
                self.assertEqual(stream.read(),b'customer-document')
            link=files/'linked';link.symlink_to(secret)
            with self.assertRaises(secure_files.Refused):secure_files.open_beneath(str(files),str(link))
            directory=files/'linked-dir';directory.symlink_to(root, target_is_directory=True)
            with self.assertRaises(secure_files.Refused):secure_files.open_beneath(str(files),str(directory/'private-canary'))

    def test_absolute_escape_and_parent_traversal_are_blocked(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder).resolve();files=root/'files';files.mkdir()
            secret=root/'private';secret.write_text('synthetic')
            for path in (str(secret), str(files/'..'/'private')):
                with self.assertRaises(secure_files.Refused):secure_files.open_beneath(str(files),path)
