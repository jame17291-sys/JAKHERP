"""Immutable evaluator policy outside customer SQL settings.

An additional defence, not a general Python sandbox. Native integration must
enforce signed policy before every DB-code/template consumption and reject
unrestricted module installs/debug modes. This module never evaluates Python.
"""
import ast
import base64
import hashlib
import json
import re

from cryptography.exceptions import InvalidSignature

DESIGNER_COMPANY_DOMAIN = "[('x_company_id', 'in', company_ids)]"

class Refused(ValueError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value.encode() if isinstance(value, str) else value).hexdigest()


class Policy:
    __slots__ = ('__entries', '__templates', '__modules', 'release')

    def __init__(self, spec):
        self.release = spec['release']
        self.__entries = frozenset((v['purpose'], v['target'], v['mode'], v['sha256']) for v in spec['expressions'])
        self.__templates = frozenset((v['template'], v['sha256']) for v in spec['templates'])
        self.__modules = frozenset(spec.get('modules',[]))

    @classmethod
    def verified(cls, envelope, trusted_key, expected_release):
        try:
            if set(envelope) != {'policy', 'signature'}:
                raise Refused('invalid_policy_envelope')
            spec = envelope['policy']
            trusted_key.verify(base64.b64decode(envelope['signature'], validate=True), canonical(spec))
            if (set(spec) not in ({'schema','release','expressions','templates'},
                                  {'schema','release','expressions','templates','modules'}) or spec['schema'] != 1
                    or spec['release'] != expected_release or len(canonical(spec)) > 2*1024*1024):
                raise Refused('invalid_runtime_policy')
            return cls(spec)
        except (InvalidSignature, ValueError, TypeError, KeyError):
            raise Refused('runtime_policy_authentication_refused') from None

    def expression(self, source, *, purpose, target, mode):
        if not isinstance(source, str) or len(source) > 65536 or mode not in ('eval','exec'):
            raise Refused('runtime_expression_refused')
        if (purpose,target,mode,digest(source)) in self.__entries:
            return
        # Screen Builder creates new model names after the release is signed.
        # Its generated domain uses only the native, validated company IDs.
        if (purpose == 'access_domain' and mode == 'eval'
                and re.fullmatch(r'x_jakh_s[1-9][0-9]*', target)
                and source == DESIGNER_COMPANY_DOMAIN):
            return
        # Data-only literals are allowed for ordinary domains/context, without
        # calls, attributes, model/ORM objects, generators or executable input.
        if purpose in ('data', 'access_domain') and mode == 'eval':
            try:
                tree = ast.parse(source, mode='eval')
                if sum(1 for _ in ast.walk(tree)) > 2048:
                    raise Refused('runtime_data_limit')
                ast.literal_eval(tree)
                return
            except (SyntaxError, ValueError, MemoryError, RecursionError):
                pass
        raise Refused('unapproved_database_code')

    def template(self, name, canonical_xml):
        if (name,digest(canonical_xml)) not in self.__templates:
            raise Refused('unapproved_database_template')

    def module(self, name):
        if name not in self.__modules:
            raise Refused('unapproved_startup_module')
